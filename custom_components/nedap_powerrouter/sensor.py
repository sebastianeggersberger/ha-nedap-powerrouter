"""Sensor platform for Nedap PowerRouter integration.

Sensors are created dynamically when a PowerRouter is first discovered
(i.e. its first HTTP POST arrives). Each sensor is bound to a specific
powerrouter_id so that multiple PowerRouters on the same network are
fully supported without data mixing.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import MAJOR_VERSION, MINOR_VERSION, EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started

from .const import (
    DIAGNOSTIC_SENSORS,
    DOMAIN,
    GRID_ENERGY_SENSORS,
    MODULE_PLATFORM,
    PARAM_MAP,
    STALE_AFTER_SECONDS,
    STATUS_SENSORS,
)
from .counter import CounterStore, EnergyCounter
from .migration import CORRECTED_MINOR_VERSION, async_swap_battery_counters
from .server import PowerRouterHTTPServer

_LOGGER = logging.getLogger(__name__)

# Map string device class names to SensorDeviceClass enum
DEVICE_CLASS_MAP: dict[str, SensorDeviceClass] = {
    "power": SensorDeviceClass.POWER,
    "energy": SensorDeviceClass.ENERGY,
    "energy_storage": SensorDeviceClass.ENERGY_STORAGE,
    "voltage": SensorDeviceClass.VOLTAGE,
    "current": SensorDeviceClass.CURRENT,
    "temperature": SensorDeviceClass.TEMPERATURE,
    "frequency": SensorDeviceClass.FREQUENCY,
    "battery": SensorDeviceClass.BATTERY,
}

STATE_CLASS_MAP: dict[str, SensorStateClass] = {
    "measurement": SensorStateClass.MEASUREMENT,
    "total_increasing": SensorStateClass.TOTAL_INCREASING,
    "total": SensorStateClass.TOTAL,
}

# Module human-readable names for device grouping
MODULE_NAMES: dict[int, str] = {
    16: "Platform",
    9: "Wechselrichter (DC-AC)",
    11: "Netz (Carlo Gavazzi EM24)",
    12: "Solar",
    136: "Batterie",
}

# Home Assistant 2026.8 replaced "via_device" in DeviceInfo by "via_device_id".
# The old key stops working in 2027.8.
VIA_DEVICE_ID_SUPPORTED = (MAJOR_VERSION, MINOR_VERSION) >= (2026, 8)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Nedap PowerRouter sensors from a config entry.

    Sensors are NOT created immediately. Instead, we register a discovery
    callback on the HTTP server. When a PowerRouter sends its first POST,
    the server fires the callback with the powerrouter_id, and we create
    all sensors for that device at that point.
    """
    entry_data = hass.data[DOMAIN][config_entry.entry_id]
    server: PowerRouterHTTPServer = entry_data["server"]
    counters: CounterStore = entry_data["counters"]

    # Track which powerrouter_ids already have sensors
    created_devices: set[str] = set()

    @callback
    def _on_device_discovered(powerrouter_id: str) -> None:
        """Handle discovery of a new PowerRouter."""
        if powerrouter_id in created_devices:
            return
        created_devices.add(powerrouter_id)

        _LOGGER.info("Creating sensors for PowerRouter %s", powerrouter_id)

        # The PowerRouter itself must exist before the modules refer to it
        hub_info: dict[str, Any] = {
            "identifiers": {(DOMAIN, powerrouter_id)},
            "name": f"PowerRouter ({powerrouter_id})",
            "manufacturer": "Nedap",
            "model": "PowerRouter",
        }
        hub = dr.async_get(hass).async_get_or_create(
            config_entry_id=config_entry.entry_id, **hub_info
        )
        async_add_entities(
            _create_sensors_for_device(
                server,
                counters,
                powerrouter_id,
                DeviceInfo(**hub_info),
                hub.id,
            )
        )

    @callback
    def _start_discovery() -> None:
        server.register_discovery_callback(_on_device_discovered)
        # Also create sensors for any devices that were discovered earlier
        for pr_id in server.known_devices:
            _on_device_discovered(pr_id)

    async def _correct_history_first(_hass: HomeAssistant) -> None:
        async_swap_battery_counters(hass, config_entry)
        # Registry events must be delivered before new entities listen to them
        await asyncio.sleep(0)
        _start_discovery()

    if config_entry.minor_version < CORRECTED_MINOR_VERSION:
        config_entry.async_on_unload(
            async_at_started(hass, _correct_history_first)
        )
    else:
        _start_discovery()


def _create_sensors_for_device(
    server: PowerRouterHTTPServer,
    counters: CounterStore,
    powerrouter_id: str,
    hub_info: DeviceInfo,
    hub_id: str,
) -> list[SensorEntity]:
    """Create all sensors for a single PowerRouter device."""
    sensors: list[SensorEntity] = []

    for module_id, params in PARAM_MAP.items():
        module_info = _module_device_info(powerrouter_id, module_id, hub_id)
        for param_key, (
            unique_suffix,
            name,
            unit,
            device_class_str,
            state_class_str,
            divisor,
        ) in params.items():
            common: dict[str, Any] = {
                "server": server,
                "device_info": module_info,
                "module_id": module_id,
                "param_key": param_key,
                "unique_suffix": unique_suffix,
                "name": name,
                "unit": unit,
                "device_class_str": device_class_str,
                "state_class_str": state_class_str,
                "divisor": divisor,
                "powerrouter_id": powerrouter_id,
            }
            if state_class_str == "total_increasing":
                sensors.append(PowerRouterEnergySensor(counters, **common))
            else:
                sensors.append(PowerRouterSensor(**common))

        sensors.append(
            PowerRouterStatusSensor(
                server=server,
                device_info=module_info,
                module_id=module_id,
                param_key="status",
                unique_suffix=f"module_{module_id}_status",
                name=STATUS_SENSORS[module_id],
                powerrouter_id=powerrouter_id,
            )
        )

    # Sensors for the Energy Dashboard
    for param_key, unique_suffix, name, icon in GRID_ENERGY_SENSORS:
        sensors.append(
            PowerRouterEnergySensor(
                counters,
                server=server,
                device_info=hub_info,
                module_id=MODULE_PLATFORM,
                param_key=param_key,
                unique_suffix=unique_suffix,
                name=name,
                unit="kWh",
                device_class_str="energy",
                state_class_str="total_increasing",
                divisor=1000,
                powerrouter_id=powerrouter_id,
                icon=icon,
            )
        )

    return sensors


def _module_device_info(
    powerrouter_id: str, module_id: int, hub_id: str
) -> DeviceInfo:
    """Return the device information of a module of a PowerRouter."""
    via: dict[str, Any]
    if VIA_DEVICE_ID_SUPPORTED:
        via = {"via_device_id": hub_id}
    else:
        via = {"via_device": (DOMAIN, powerrouter_id)}
    return DeviceInfo(
        identifiers={(DOMAIN, f"{powerrouter_id}_{module_id}")},
        name=f"PowerRouter {MODULE_NAMES[module_id]} ({powerrouter_id})",
        manufacturer="Nedap",
        model="PowerRouter",
        **via,
    )


class PowerRouterSensor(SensorEntity):
    """A sensor reading one parameter from a specific PowerRouter.

    The value is only valid for a short time: without new data (e.g. because
    the PowerRouter sleeps at night) the sensor becomes unavailable.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    _expires = True

    def __init__(
        self,
        *,
        server: PowerRouterHTTPServer,
        device_info: DeviceInfo,
        module_id: int,
        param_key: str,
        unique_suffix: str,
        name: str,
        powerrouter_id: str,
        unit: str | None = None,
        device_class_str: str | None = None,
        state_class_str: str | None = None,
        divisor: float = 1,
        icon: str | None = None,
    ) -> None:
        """Initialise the sensor."""
        self._server = server
        self._module_id = module_id
        self._param_key = param_key
        self._divisor = divisor
        self._powerrouter_id = powerrouter_id
        self._last_update: float = 0

        self._attr_device_info = device_info
        self._attr_unique_id = f"nedap_pr_{powerrouter_id}_{unique_suffix}"
        self._attr_name = name
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon

        if device_class_str:
            self._attr_device_class = DEVICE_CLASS_MAP[device_class_str]
        if state_class_str:
            self._attr_state_class = STATE_CLASS_MAP[state_class_str]
        if unique_suffix in DIAGNOSTIC_SENSORS:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    async def async_added_to_hass(self) -> None:
        """Register per-device callback when added to hass."""
        self._server.register_device_callback(
            self._powerrouter_id, self._handle_data
        )
        if self._expires:
            self.async_on_remove(
                async_track_time_interval(
                    self.hass, self._check_expired, timedelta(minutes=1)
                )
            )
        # The message that led to the discovery arrived before this callback
        # was registered. The state is written right after this method.
        if (data := self._server.last_data(self._powerrouter_id)) is not None:
            self._process(data)

    async def async_will_remove_from_hass(self) -> None:
        """Remove per-device callback when removed from hass."""
        self._server.remove_device_callback(
            self._powerrouter_id, self._handle_data
        )

    @callback
    def _handle_data(self, data: dict[str, Any]) -> None:
        """Handle data from THIS PowerRouter only."""
        if self._process(data):
            self.async_write_ha_state()

    @callback
    def _check_expired(self, _now: datetime) -> None:
        """Become unavailable if there was no new data for a while."""
        if (
            self._attr_available
            and self._attr_native_value is not None
            and time.time() - self._last_update > STALE_AFTER_SECONDS
        ):
            self._attr_available = False
            self.async_write_ha_state()

    def _process(self, data: dict[str, Any]) -> bool:
        """Take over the parameter. Return True if there is a new state."""
        for module in data["module_statuses"]:
            if module.get("module_id") == self._module_id:
                raw = module.get(self._param_key)
                if isinstance(raw, bool) or not isinstance(raw, (int, float)):
                    return False
                return self._process_raw(raw)
        return False

    def _process_raw(self, raw: float) -> bool:
        """Take over a raw value. Return True if there is a new state."""
        self._last_update = time.time()
        self._attr_native_value = self._convert(raw)
        self._attr_available = True
        return True

    def _convert(self, raw: float) -> float:
        """Convert a raw value to the unit of the sensor."""
        return raw if self._divisor == 1 else round(raw / self._divisor, 3)


class PowerRouterStatusSensor(PowerRouterSensor):
    """The raw status code of a module."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC


class PowerRouterEnergySensor(PowerRouterSensor):
    """A lifetime energy counter, made continuous by :class:`EnergyCounter`.

    The last reading stays valid while the PowerRouter sleeps.
    """

    _expires = False

    def __init__(self, counters: CounterStore, **kwargs: Any) -> None:
        """Initialise the sensor."""
        super().__init__(**kwargs)
        self._counters = counters
        self._counter: EnergyCounter = counters.get(
            f"{kwargs['powerrouter_id']}_{kwargs['unique_suffix']}"
        )
        # Restored after a restart of Home Assistant
        if self._counter.value is not None:
            self._attr_native_value = self._convert(self._counter.value)

    def _process_raw(self, raw: float) -> bool:
        """Take over a raw value. Return True if there is a new state."""
        if not self._counter.update(raw, time.time()):
            return False
        self._attr_native_value = self._convert(self._counter.value)
        self._counters.async_schedule_save()
        return True
