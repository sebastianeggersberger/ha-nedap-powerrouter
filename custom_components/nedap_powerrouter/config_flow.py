"""Config flow for Nedap PowerRouter integration."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import (
    CONF_FORWARD_ENABLED,
    CONF_FORWARD_IP,
    DEFAULT_FORWARD_ENABLED,
    DEFAULT_FORWARD_IP,
    DEFAULT_PORT,
    DOMAIN,
    forwarding_available,
)
from .migration import CORRECTED_MINOR_VERSION


def _data_schema(current: Mapping[str, Any]) -> vol.Schema:
    """Return the form, prefilled with the current settings."""
    schema: dict[vol.Marker, Any] = {
        vol.Required("port", default=current.get("port", DEFAULT_PORT)): vol.All(
            int, vol.Range(min=1, max=65535)
        ),
    }
    if forwarding_available():
        schema[
            vol.Optional(
                CONF_FORWARD_ENABLED,
                default=current.get(
                    CONF_FORWARD_ENABLED, DEFAULT_FORWARD_ENABLED
                ),
            )
        ] = bool
        # A suggested value can be cleared, unlike a default
        schema[
            vol.Optional(
                CONF_FORWARD_IP,
                default=DEFAULT_FORWARD_IP,
                description={
                    "suggested_value": current.get(
                        CONF_FORWARD_IP, DEFAULT_FORWARD_IP
                    )
                },
            )
        ] = str
    return vol.Schema(schema)


class NedapPowerRouterConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Nedap PowerRouter."""

    VERSION = 1
    MINOR_VERSION = CORRECTED_MINOR_VERSION

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        # Only allow one instance
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")

        if user_input is not None:
            return self.async_create_entry(
                title="Nedap PowerRouter",
                data=user_input,
            )

        return self.async_show_form(
            step_id="user", data_schema=_data_schema({})
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the settings of the existing entry."""
        entry = self._get_reconfigure_entry()

        if user_input is not None:
            return self.async_update_reload_and_abort(
                entry, data={**entry.data, **user_input}
            )

        return self.async_show_form(
            step_id="reconfigure", data_schema=_data_schema(entry.data)
        )
