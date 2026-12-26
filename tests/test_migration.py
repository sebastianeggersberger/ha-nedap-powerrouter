"""Tests for the correction of the swapped battery counters."""

from datetime import UTC, datetime, timedelta

import pytest
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.history import get_significant_states
from homeassistant.components.recorder.models import StatisticMetaData
from homeassistant.components.recorder.statistics import (
    async_import_statistics,
    statistics_during_period,
)
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nedap_powerrouter.const import DOMAIN

from .conftest import SERIAL, SimulatedPowerRouter

CHARGED = "sensor.powerrouter_batterie_batterie_geladen"
DISCHARGED = "sensor.powerrouter_batterie_batterie_entladen"
START = datetime(2026, 6, 1, 10, tzinfo=UTC)


@pytest.fixture
async def mock_recorder_before_hass(async_test_recorder) -> None:
    """Prepare the recorder before Home Assistant."""


@pytest.fixture
async def old_installation(
    recorder_mock, hass: HomeAssistant, config_entry: MockConfigEntry
) -> MockConfigEntry:
    """Record values like v1.2.1: "geladen" is the discharged energy."""
    hass.config_entries.async_update_entry(config_entry, minor_version=1)
    registry = er.async_get(hass)
    for suffix, entity_id, name, value in (
        ("battery_energy_charged", CHARGED, "Laden", 83),
        ("battery_energy_discharged", DISCHARGED, None, 94),
    ):
        registry.async_get_or_create(
            "sensor",
            DOMAIN,
            f"nedap_pr_{SERIAL}_{suffix}",
            config_entry=config_entry,
            suggested_object_id=entity_id.partition(".")[2],
        )
        registry.async_update_entity(entity_id, name=name)
        hass.states.async_set(entity_id, str(value))
        async_import_statistics(
            hass,
            {
                key: value
                for key, value in {
                    "source": "recorder",
                    "statistic_id": entity_id,
                    "name": None,
                    "unit_of_measurement": "kWh",
                    "unit_class": "energy",
                    "has_mean": False,
                    "mean_type": 0,
                    "has_sum": True,
                }.items()
                # Depends on the version of Home Assistant
                if key in StatisticMetaData.__annotations__
            },
            [{"start": START, "state": value, "sum": value}],
        )
    await get_instance(hass).async_block_till_done()
    return config_entry


async def recorded(hass: HomeAssistant) -> dict[str, tuple[list[str], list]]:
    """Return the recorded states and statistics of both sensors."""
    await hass.async_block_till_done()
    instance = get_instance(hass)
    await instance.async_block_till_done()
    ids = [CHARGED, DISCHARGED]
    states = await instance.async_add_executor_job(
        lambda: get_significant_states(
            hass,
            datetime.now(UTC) - timedelta(days=1),
            None,
            ids,
            include_start_time_state=False,
        )
    )
    statistics = await instance.async_add_executor_job(
        lambda: statistics_during_period(
            hass, START, None, set(ids), "hour", None, {"state", "sum"}
        )
    )
    return {
        entity_id: (
            sorted(
                {
                    float(state.state)
                    for state in states.get(entity_id, [])
                    if state.state not in ("unavailable", "unknown", "")
                }
            ),
            [(row["state"], row["sum"]) for row in statistics[entity_id]],
        )
        for entity_id in ids
    }


async def test_recorded_values_change_places(
    hass: HomeAssistant,
    old_installation: MockConfigEntry,
    device: SimulatedPowerRouter,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """History and statistics continue with the right counter."""
    hass.states.async_set(CHARGED, "unavailable", {"restored": True})
    hass.states.async_set(DISCHARGED, "unavailable", {"restored": True})
    hass.set_state(CoreState.starting)
    assert await hass.config_entries.async_setup(old_installation.entry_id)
    await device.send()
    assert device.state("grid_import") is None

    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()

    assert device.state("battery_energy_charged").entity_id == CHARGED
    assert device.state("battery_energy_discharged").entity_id == DISCHARGED
    assert await recorded(hass) == {
        CHARGED: ([94, 94.961], [(94, 94)]),
        DISCHARGED: ([83, 83.889], [(83, 83)]),
    }
    registry = er.async_get(hass)
    assert registry.async_get(CHARGED).name == "Laden"
    assert registry.async_get(DISCHARGED).name is None
    assert "already in use" not in caplog.text

    # Only once
    assert old_installation.minor_version == 2
    assert await hass.config_entries.async_reload(old_installation.entry_id)
    await device.send()
    assert (await recorded(hass))[CHARGED][1] == [(94, 94)]


async def test_without_battery(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    device: SimulatedPowerRouter,
) -> None:
    """There may be nothing to correct."""
    hass.config_entries.async_update_entry(config_entry, minor_version=1)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await device.send()
    assert config_entry.minor_version == 2
    assert device.value("battery_energy_charged") == 94.961
