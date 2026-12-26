"""Tests for the HTTP server and the setup of the integration."""

import asyncio
import logging
from datetime import UTC, datetime

import pytest
from aiohttp import web
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nedap_powerrouter.const import DOMAIN

from .conftest import SimulatedPowerRouter

ACK = (201, b'{"next-log-level":2,"status":"ok"}')


async def forwards_done(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Wait for messages that are being forwarded in the background."""
    server = hass.data[DOMAIN][entry.entry_id]["server"]
    await asyncio.gather(*server._forward_tasks)


@pytest.mark.parametrize("path", ["/logs.json", "/events.json"])
async def test_reply_is_that_of_the_real_server(
    powerrouter: SimulatedPowerRouter, path: str
) -> None:
    """The reply is byte for byte the one of the Nedap server."""
    assert await powerrouter.post(path, json=powerrouter.message) == ACK


@pytest.mark.parametrize(
    "message",
    [
        [],
        {},
        {"header": None},
        {"header": {"powerrouter_id": "X"}},
        {"header": {"powerrouter_id": "X"}, "module_statuses": None},
        {"header": {"powerrouter_id": "X"}, "module_statuses": [None, {}]},
        {
            "header": {"powerrouter_id": "X"},
            "module_statuses": [
                {"module_id": 16, "param_0": "a", "param_1": None}
            ],
        },
    ],
)
async def test_unexpected_messages(
    powerrouter: SimulatedPowerRouter,
    caplog: pytest.LogCaptureFixture,
    message: object,
) -> None:
    """Unexpected content is confirmed and does not cause errors."""
    assert await powerrouter.post(json=message) == ACK
    assert await powerrouter.post(json=message) == ACK
    assert [
        record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.ERROR
        and record.name.startswith("custom_components")
    ] == []


async def test_invalid_json(powerrouter: SimulatedPowerRouter) -> None:
    """Something that is not JSON is rejected."""
    assert (await powerrouter.post(data=b"{"))[0] == 400


async def test_port_in_use(
    hass: HomeAssistant, config_entry: MockConfigEntry, unused_tcp_port: int
) -> None:
    """The setup is tried again later if the port is in use."""
    blocker = await asyncio.start_server(
        lambda reader, writer: None, "0.0.0.0", unused_tcp_port
    )
    async with blocker:
        await hass.config_entries.async_setup(config_entry.entry_id)
        assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.LOADED


async def test_unload_closes_the_port(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    powerrouter: SimulatedPowerRouter,
    unused_tcp_port: int,
) -> None:
    """The port is free again after unloading."""
    await powerrouter.send()
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    server = await asyncio.start_server(
        lambda reader, writer: None, "0.0.0.0", unused_tcp_port
    )
    server.close()


async def test_remove(
    hass: HomeAssistant,
    hass_storage: dict,
    config_entry: MockConfigEntry,
    powerrouter: SimulatedPowerRouter,
) -> None:
    """Deleting the entry deletes the stored counters."""
    await powerrouter.send()
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert "nedap_powerrouter" in hass_storage
    assert await hass.config_entries.async_remove(config_entry.entry_id)
    assert "nedap_powerrouter" not in hass_storage


@pytest.mark.parametrize(
    ("now", "forwarded"),
    [
        (datetime(2026, 12, 31, 23, 0, tzinfo=UTC), 1),
        (datetime(2027, 1, 1, 0, 0, tzinfo=UTC), 0),
    ],
)
async def test_forwarding_ends_with_the_cloud(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    device: SimulatedPowerRouter,
    monkeypatch: pytest.MonkeyPatch,
    unused_tcp_port_factory,
    now: datetime,
    forwarded: int,
) -> None:
    """Messages are forwarded unchanged, but only until the end of 2026."""
    received = []

    async def handler(request: web.Request) -> web.Response:
        received.append((request.host, await request.json()))
        return web.Response(status=201)

    app = web.Application()
    app.router.add_post("/logs.json", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    port = unused_tcp_port_factory()
    await web.TCPSite(runner, "127.0.0.1", port).start()

    device.freezer.move_to(datetime(2026, 12, 31, 22, 0, tzinfo=UTC))
    hass.config_entries.async_update_entry(
        config_entry,
        data={
            **config_entry.data,
            "forward_enabled": True,
            "forward_ip": f"127.0.0.1:{port}",
        },
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    device.freezer.move_to(now)
    await device.send()
    await forwards_done(hass, config_entry)
    assert received == [
        ("logging1.powerrouter.com", device.message)
    ] * forwarded
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await runner.cleanup()


async def test_failing_forward_is_logged_once(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    device: SimulatedPowerRouter,
    caplog: pytest.LogCaptureFixture,
    unused_tcp_port_factory,
) -> None:
    """An outage of the Nedap server does not flood the log."""
    device.freezer.move_to(datetime(2026, 12, 30, tzinfo=UTC))
    hass.config_entries.async_update_entry(
        config_entry,
        data={
            **config_entry.data,
            "forward_enabled": True,
            "forward_ip": f"127.0.0.1:{unused_tcp_port_factory()}",
        },
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    for _ in range(3):
        await device.send()
        await forwards_done(hass, config_entry)
    warnings = [
        r
        for r in caplog.records
        if r.levelno >= logging.WARNING and "Forward" in r.getMessage()
    ]
    assert len(warnings) == 1
