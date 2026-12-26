"""One-time correction of the swapped battery energy counters.

Up to v1.2.1 "Batterie Geladen" showed the discharged energy and vice versa.
Since the sensors now read the right counter, the recorded values have to
change places too: otherwise both sensors would jump to the level of the other
counter, and the past would stay wrong in the Energy Dashboard.

Home Assistant moves the recorded states and statistics along when an entity
gets a new entity ID. So both registry entries trade their entity IDs (and
their unique IDs, so that everything else is the same as before).
"""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

_LOGGER = logging.getLogger(__name__)

CHARGED = "_battery_energy_charged"
DISCHARGED = "_battery_energy_discharged"

# Minor version of config entries that do not need the correction (any more)
CORRECTED_MINOR_VERSION = 2


@callback
def async_swap_battery_counters(
    hass: HomeAssistant, config_entry: ConfigEntry
) -> None:
    """Swap the recorded battery counters, once per config entry.

    Must run after the start of Home Assistant, because the recorder does not
    follow changed entity IDs earlier, and before the sensors are added.
    """
    if config_entry.minor_version >= CORRECTED_MINOR_VERSION:
        return

    registry = er.async_get(hass)
    entries = {
        entry.unique_id: entry
        for entry in er.async_entries_for_config_entry(
            registry, config_entry.entry_id
        )
    }
    for unique_id, charged in entries.items():
        if not unique_id.endswith(CHARGED):
            continue
        discharged = entries.get(unique_id.removesuffix(CHARGED) + DISCHARGED)
        if discharged is not None:
            _swap(hass, registry, charged, discharged)

    hass.config_entries.async_update_entry(
        config_entry, minor_version=CORRECTED_MINOR_VERSION
    )


@callback
def _swap(
    hass: HomeAssistant,
    registry: er.EntityRegistry,
    first: er.RegistryEntry,
    second: er.RegistryEntry,
) -> None:
    """Let two registry entries trade places."""
    _LOGGER.info(
        "Swapping the recorded values of %s and %s",
        first.entity_id,
        second.entity_id,
    )
    # An entity ID can only be assigned while it has no state. The sensors are
    # not loaded yet, so these are just "unavailable" placeholders.
    hass.states.async_remove(first.entity_id)
    hass.states.async_remove(second.entity_id)

    temporary_id = f"{first.entity_id}_swap"
    registry.async_update_entity(
        first.entity_id,
        new_entity_id=temporary_id,
        new_unique_id=f"{first.unique_id}_swap",
    )
    registry.async_update_entity(
        second.entity_id,
        new_entity_id=first.entity_id,
        new_unique_id=first.unique_id,
        name=first.name,
    )
    registry.async_update_entity(
        temporary_id,
        new_entity_id=second.entity_id,
        new_unique_id=second.unique_id,
        name=second.name,
    )
