"""Tests for the sensors."""

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import SERIAL, SimulatedPowerRouter

# What the Nedap portal showed for the message in conftest.py, from
# https://github.com/trebb/p-rout/blob/master/re/2014-04-05T07:42:01_v5.1.4.xml
PORTAL = {
    "battery_power": 513.0,
    "battery_charge_current": 44.99,
    "battery_charge_voltage": 28.95,
    "battery_current": 21.51,
    "battery_discharge_current": 0.0,
    "battery_discharge_voltage": 23.0,
    "battery_energy_charged": 94.961,  # battery_energy_consumed
    "battery_energy_discharged": 83.889,  # battery_energy_produced
    "battery_module_temperature": 45.0,
    "battery_temperature": 12.9,
    "battery_soc": 53.0,
    "module_136_status": 16707,
    "battery_voltage": 24.03,
    "dcac_bus_voltage": 389.75,
    "dcac_energy_consumed": 0.855,
    "dcac_energy_produced": 243.437,
    "dcac_frequency": 49.99,
    "dcac_grid_power": -443.0,
    "dcac_grid_voltage": 239.4,
    "dcac_local_energy_consumed": 1.825,
    "dcac_local_power": 0.0,
    "dcac_local_voltage": 239.1,
    "module_9_status": 7955,
    "dcac_temperature": 31.3,
    "grid_current_l1": 0.0,
    "grid_current_l2": 0.65,
    "grid_current_l3": 0.32,
    "grid_energy_l1": 15.8,
    "grid_energy_l2": 119.5,
    "grid_energy_l3": 109.3,
    "grid_power_l1": 0.0,
    "grid_power_l2": -30.0,
    "grid_power_l3": 43.0,
    "module_11_status": 1299,
    "grid_voltage_l1": 234.3,
    "grid_voltage_l2": 239.1,
    "grid_voltage_l3": 236.5,
    "platform_energy_consumed": 78.318,
    "platform_energy_produced": 92.279,
    "platform_frequency": 49.98,
    "grid_power_total": 13.0,
    "platform_grid_voltage": 239.7,
    "module_16_status": 18707,
    "platform_temperature": 17.0,
    "solar_current_2": 0.04,
    "solar_energy_total": 304.391,
    "solar_energy_2": 304.363,
    "solar_power_total": 17.0,
    "solar_power_2": 17.0,
    "module_12_status": 32771,
    "solar_temperature_2": 14.0,
    "solar_voltage_2": 378.96,
    # Energy Dashboard
    "grid_import": 78.318,
    "grid_export": 92.279,
}


async def test_first_message_gives_the_values_of_the_portal(
    powerrouter: SimulatedPowerRouter,
) -> None:
    """All sensors have the right value after a single message."""
    await powerrouter.send()
    values = {suffix: powerrouter.value(suffix) for suffix in PORTAL}
    assert values == pytest.approx(PORTAL)


async def test_entity_ids(
    hass: HomeAssistant, powerrouter: SimulatedPowerRouter
) -> None:
    """The entity IDs are those mentioned in the README."""
    await powerrouter.send()
    serial = SERIAL.lower()
    for entity_id in (
        f"sensor.powerrouter_{serial}_netzbezug",
        f"sensor.powerrouter_{serial}_netzeinspeisung",
        f"sensor.powerrouter_solar_{serial}_solar_energie_gesamt",
        f"sensor.powerrouter_batterie_{serial}_batterie_geladen",
        f"sensor.powerrouter_batterie_{serial}_batterie_entladen",
        f"sensor.powerrouter_batterie_{serial}_batterie_status",
    ):
        assert hass.states.get(entity_id) is not None, entity_id


async def test_devices(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    powerrouter: SimulatedPowerRouter,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The modules are connected to the PowerRouter, without warnings."""
    await powerrouter.send()
    devices = {
        identifier: device
        for device in dr.async_entries_for_config_entry(
            dr.async_get(hass), config_entry.entry_id
        )
        for _domain, identifier in device.identifiers
    }
    hub = devices.pop(SERIAL)
    assert hub.via_device_id is None
    assert set(devices) == {f"{SERIAL}_{n}" for n in (16, 9, 11, 12, 136)}
    assert {device.via_device_id for device in devices.values()} == {hub.id}
    assert "Detected that custom integration" not in caplog.text


async def test_two_powerrouters(
    hass: HomeAssistant, powerrouter: SimulatedPowerRouter
) -> None:
    """Data of several PowerRouters is kept apart."""
    await powerrouter.send()
    powerrouter.message["header"]["powerrouter_id"] = "TEST0H00000002"
    powerrouter.set(16, param_5=1_000)
    await powerrouter.send()
    assert powerrouter.value("grid_import") == 78.318
    other = hass.states.get("sensor.powerrouter_test0h00000002_netzbezug")
    assert float(other.state) == 1


async def test_going_back_after_the_night(
    powerrouter: SimulatedPowerRouter,
) -> None:
    """Grid import continues if the device wakes up with an old counter."""
    powerrouter.set(16, param_5=5_020_000)
    await powerrouter.send()
    await powerrouter.wait(hours=8)
    values = []
    for raw in range(5_000_000, 5_000_100, 10):
        await powerrouter.next(16, param_5=raw)
        values.append(powerrouter.value("grid_import"))
    assert values == sorted(values)
    assert values[0] == 5020
    assert values[-1] == pytest.approx(5020.09)


async def test_zeros_for_hours(powerrouter: SimulatedPowerRouter) -> None:
    """Energy counters ignore zeros, no matter how long they last."""
    await powerrouter.send()
    for _ in range(100):
        await powerrouter.next(136, param_4=0)
        assert powerrouter.value("battery_energy_charged") == 94.961
    await powerrouter.next(136, param_4=94_970)
    assert powerrouter.value("battery_energy_charged") == 94.97


async def test_without_data(powerrouter: SimulatedPowerRouter) -> None:
    """Measurements become unavailable, energy counters keep their value."""
    await powerrouter.send()
    await powerrouter.wait(minutes=9)
    assert powerrouter.value("grid_power_total") == 13
    await powerrouter.wait(minutes=2)
    assert powerrouter.state("grid_power_total").state == "unavailable"
    assert powerrouter.state("module_16_status").state == "unavailable"
    assert powerrouter.value("grid_import") == 78.318

    await powerrouter.next(16, param_3=20)
    assert powerrouter.value("grid_power_total") == 20


async def test_missing_module(powerrouter: SimulatedPowerRouter) -> None:
    """Without battery, the battery sensors are unknown."""
    powerrouter.message["module_statuses"] = [
        module
        for module in powerrouter.message["module_statuses"]
        if module["module_id"] != 136
    ]
    await powerrouter.send()
    await powerrouter.wait(minutes=20)
    await powerrouter.send()
    assert powerrouter.state("battery_power").state == "unknown"
    assert powerrouter.state("battery_energy_charged").state == "unknown"
    assert powerrouter.value("grid_power_total") == 13


async def test_counters_survive_a_reload(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    powerrouter: SimulatedPowerRouter,
) -> None:
    """A device that goes back during a restart is recognised as well."""
    powerrouter.set(16, param_5=5_020_000)
    await powerrouter.send()
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    await powerrouter.next(16, param_5=5_000_000)
    assert powerrouter.value("grid_import") == 5020
    for raw in (5_000_010, 5_000_020):
        await powerrouter.next(16, param_5=raw)
    assert powerrouter.value("grid_import") == pytest.approx(5020.02)


async def test_status_sensors_are_diagnostic(
    hass: HomeAssistant, powerrouter: SimulatedPowerRouter
) -> None:
    """Status codes are listed under diagnostics."""
    await powerrouter.send()
    entity_id = powerrouter.state("module_136_status").entity_id
    entry = er.async_get(hass).async_get(entity_id)
    assert entry.entity_category == "diagnostic"
