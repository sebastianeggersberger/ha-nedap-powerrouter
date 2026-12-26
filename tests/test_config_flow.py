"""Tests for the config flow."""

from datetime import UTC, datetime

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nedap_powerrouter.const import DOMAIN

from .conftest import SimulatedPowerRouter

BEFORE = datetime(2026, 12, 26, tzinfo=UTC)
AFTER = datetime(2027, 1, 2, tzinfo=UTC)


@pytest.mark.parametrize(
    ("now", "fields"),
    [
        (BEFORE, {"port", "forward_enabled", "forward_ip"}),
        (AFTER, {"port"}),
    ],
)
async def test_user(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    unused_tcp_port: int,
    now: datetime,
    fields: set[str],
) -> None:
    """Forwarding is only offered as long as the cloud exists."""
    freezer.move_to(now)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert {str(key) for key in result["data_schema"].schema} == fields

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"port": unused_tcp_port}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["port"] == unused_tcp_port
    # Nothing to correct in a new installation
    assert result["result"].minor_version == 2


async def test_only_one_instance(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """A second instance is refused."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize("now", [BEFORE, AFTER])
async def test_reconfigure(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    powerrouter: SimulatedPowerRouter,
    unused_tcp_port_factory,
    now: datetime,
) -> None:
    """The port can be changed without losing the sensors."""
    powerrouter.freezer.move_to(now)
    await powerrouter.send()
    result = await config_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM

    powerrouter.port = unused_tcp_port_factory()
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"port": powerrouter.port}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()

    await powerrouter.next(16, param_5=78_400)
    assert powerrouter.value("grid_import") == 78.4
