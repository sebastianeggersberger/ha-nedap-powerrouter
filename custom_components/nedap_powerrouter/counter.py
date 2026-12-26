"""Continuous energy counters for the Nedap PowerRouter.

The lifetime energy counters sent by the PowerRouter are not reliable enough
to be handed to Home Assistant as they are:

* Some counters occasionally drop to ``0``, for a single message or for hours.
* The platform counters (module 16, grid import/export) are only stored by the
  device from time to time. When a PowerRouter that sleeps at night wakes up,
  they restart from the last stored reading, i.e. a few kWh *below* the last
  reported value – possibly every single day.

Home Assistant books each drop of a ``total_increasing`` sensor either as
negative energy (small drops) or as a new meter that starts at zero (large
drops). Both corrupt the Energy Dashboard.

:class:`EnergyCounter` therefore adds up the plausible increments and never
goes backwards. As long as the device counter behaves, the value is identical
to the raw reading.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

# Number of consecutive readings that must agree with each other before the
# counter continues from an unexpected new level.
CONFIRMATIONS = 3

# An increase is plausible if it stays below this average power since the last
# accepted reading, plus some slack for the coarse resolution of the counters.
MAX_POWER_W = 50_000
SLACK_WH = 1_000

STORAGE_VERSION = 1
SAVE_DELAY_SECONDS = 15 * 60


def _is_plausible(
    old: float, old_time: float, new: float, new_time: float
) -> bool:
    """Return True if a counter can have moved from old to new."""
    hours = max(0.0, new_time - old_time) / 3600
    return 0 <= new - old <= MAX_POWER_W * hours + SLACK_WH


class EnergyCounter:
    """Turn raw counter readings (Wh) into a value that never decreases."""

    def __init__(self, name: str) -> None:
        """Initialise the counter."""
        self._name = name
        self._offset: float = 0
        # Last accepted reading and its time
        self._raw: float | None = None
        self._time: float = 0
        # Unexpected readings waiting for confirmation
        self._pending_first: float | None = None
        self._pending_raw: float = 0
        self._pending_time: float = 0
        self._pending_count = 0

    @property
    def value(self) -> float | None:
        """Return the continuous reading in Wh, None before the first one."""
        if self._raw is None:
            return None
        return self._raw + self._offset

    def update(self, raw: float, now: float) -> bool:
        """Process a raw reading taken at ``now`` (Unix time).

        Return True if the reading was accepted, i.e. ``value`` is current.
        """
        if raw <= 0:
            # A lifetime counter that is in use never reads zero.
            return False

        if self._raw is None or _is_plausible(self._raw, self._time, raw, now):
            self._accept(raw, now)
            return True

        if self._pending_first is None or not _is_plausible(
            self._pending_raw, self._pending_time, raw, now
        ):
            self._pending_first = raw
            self._pending_count = 0
        self._pending_raw = raw
        self._pending_time = now
        self._pending_count += 1

        if self._pending_count < CONFIRMATIONS:
            _LOGGER.debug(
                "%s: ignoring unexpected reading %s (last accepted: %s)",
                self._name,
                raw,
                self._raw,
            )
            return False

        # The device really counts from a different level now. Continue from
        # the last value and add only what was counted at the new level.
        _LOGGER.info(
            "%s: device counter moved from %s to %s, continuing from there",
            self._name,
            self._raw,
            self._pending_first,
        )
        self._offset += self._raw - self._pending_first
        self._accept(raw, now)
        return True

    def _accept(self, raw: float, now: float) -> None:
        self._raw = raw
        self._time = now
        self._pending_first = None
        self._pending_count = 0

    def as_dict(self) -> dict[str, float | None]:
        """Return the state to be stored."""
        return {"raw": self._raw, "time": self._time, "offset": self._offset}

    def restore(self, stored: dict[str, float | None]) -> None:
        """Restore the state returned by :meth:`as_dict`."""
        self._raw = stored["raw"]
        self._time = stored["time"] or 0
        self._offset = stored["offset"] or 0


class CounterStore:
    """Keep the energy counters across restarts of Home Assistant."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialise the store."""
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, DOMAIN
        )
        self._counters: dict[str, EnergyCounter] = {}
        self._save_scheduled = False

    async def async_load(self) -> None:
        """Load the stored counters."""
        for key, stored in ((await self._store.async_load()) or {}).items():
            self.get(key).restore(stored)

    def get(self, key: str) -> EnergyCounter:
        """Return the counter for a key, creating it if necessary."""
        return self._counters.setdefault(key, EnergyCounter(key))

    @callback
    def async_schedule_save(self) -> None:
        """Save within SAVE_DELAY_SECONDS, or when Home Assistant stops."""
        if not self._save_scheduled:
            self._save_scheduled = True
            self._store.async_delay_save(self._data, SAVE_DELAY_SECONDS)

    async def async_save(self) -> None:
        """Save now."""
        await self._store.async_save(self._data())

    async def async_remove(self) -> None:
        """Delete the stored counters."""
        await self._store.async_remove()

    @callback
    def _data(self) -> dict[str, Any]:
        self._save_scheduled = False
        return {key: cnt.as_dict() for key, cnt in self._counters.items()}
