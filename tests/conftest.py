"""Fixtures: Home Assistant with the integration and a simulated PowerRouter."""

from __future__ import annotations

import copy
import logging
from datetime import timedelta
from typing import Any

import aiohttp
import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.nedap_powerrouter.const import DOMAIN

SERIAL = "TEST0H00000001"

# Raw data as sent by a PowerRouter, from
# https://github.com/trebb/p-rout/blob/master/re/2014-04-05T07:42:01_v5.1.4.json
MESSAGE: dict[str, Any] = {
    "header": {
        "powerrouter_id": SERIAL,
        "time_send": "2014-04-05T07:42:01+01:00",
        "version": 3,
        "period": 60,
    },
    "module_statuses": [
        {
            "module_id": 16, "status": 18707, "version": 1,
            "param_0": 4998, "param_1": 2397, "param_2": 170, "param_3": 13,
            "param_4": 92279, "param_5": 78318,
        },
        {
            "module_id": 9, "status": 7955, "version": 1,
            "param_0": 4999, "param_1": 2394, "param_2": -443,
            "param_3": 243437, "param_4": 855, "param_5": 2391, "param_6": 0,
            "param_7": 1825, "param_8": 38975, "param_9": -446,
            "param_10": 313,
        },
        {
            "module_id": 136, "status": 16707, "version": 1,
            "param_0": 2403, "param_1": 2151, "param_2": 513,
            "param_3": 83889, "param_4": 94961, "param_5": 53, "param_6": 15,
            "param_7": 129, "param_8": 450, "param_9": 2895,
            "param_10": 4499, "param_11": 2300, "param_12": 0,
        },
        {
            "module_id": 12, "status": 32771, "version": 1,
            "param_0": 0, "param_1": 1, "param_2": 0, "param_3": 28,
            "param_4": 100, "param_5": 37896, "param_6": 4, "param_7": 17,
            "param_8": 304363, "param_9": 140, "param_10": 17,
            "param_11": 304391,
        },
        {
            "module_id": 11, "status": 1299, "version": 1,
            "param_0": 2343, "param_1": 0, "param_2": 0, "param_3": 15800,
            "param_4": 2391, "param_5": 65, "param_6": -30,
            "param_7": 119500, "param_8": 2365, "param_9": 32,
            "param_10": 43, "param_11": 109300,
        },
    ],
}  # fmt: skip


class SimulatedPowerRouter:
    """Send messages like a PowerRouter and look at the resulting sensors."""

    def __init__(
        self, hass: HomeAssistant, freezer: FrozenDateTimeFactory, port: int
    ) -> None:
        """Initialise the simulated PowerRouter."""
        self.hass = hass
        self.freezer = freezer
        self.port = port
        self.message = copy.deepcopy(MESSAGE)

    def set(self, module_id: int, **params: int) -> None:
        """Change values of a module for all following messages."""
        for module in self.message["module_statuses"]:
            if module["module_id"] == module_id:
                module.update(params)

    async def post(
        self, path: str = "/logs.json", **kwargs: Any
    ) -> tuple[int, bytes]:
        """Send any POST request. Return status and body of the reply."""
        async with (
            aiohttp.ClientSession() as session,
            session.post(
                f"http://127.0.0.1:{self.port}{path}", **kwargs
            ) as response,
        ):
            result = response.status, await response.read()
        await self.hass.async_block_till_done()
        return result

    async def send(self) -> None:
        """Send the message."""
        assert (await self.post(json=self.message))[0] == 201

    async def wait(self, **kwargs: float) -> None:
        """Let time go by without any message."""
        self.freezer.tick(timedelta(**kwargs))
        async_fire_time_changed(self.hass)
        await self.hass.async_block_till_done()

    async def next(self, module_id: int, **params: int) -> None:
        """Send the message of the next minute."""
        await self.wait(minutes=1)
        self.set(module_id, **params)
        await self.send()

    def state(self, unique_suffix: str) -> State | None:
        """Return the state of a sensor."""
        entity_id = er.async_get(self.hass).async_get_entity_id(
            "sensor", DOMAIN, f"nedap_pr_{SERIAL}_{unique_suffix}"
        )
        return self.hass.states.get(entity_id) if entity_id else None

    def value(self, unique_suffix: str) -> float:
        """Return the numeric state of a sensor."""
        return float(self.state(unique_suffix).state)


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations: None, socket_enabled: None) -> None:
    """Allow custom integrations and local connections."""
    # Same as in Home Assistant. Besides, the log does not work in frozen time.
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)


@pytest.fixture
def config_entry(
    hass: HomeAssistant, unused_tcp_port: int
) -> MockConfigEntry:
    """Return a config entry that is not set up yet."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Nedap PowerRouter",
        data={"port": unused_tcp_port, "forward_enabled": False, "forward_ip": ""},
        minor_version=2,
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def device(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, unused_tcp_port: int
) -> SimulatedPowerRouter:
    """Return a simulated PowerRouter."""
    return SimulatedPowerRouter(hass, freezer, unused_tcp_port)


@pytest.fixture
async def powerrouter(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    device: SimulatedPowerRouter,
) -> SimulatedPowerRouter:
    """Return a simulated PowerRouter with the integration set up."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return device
