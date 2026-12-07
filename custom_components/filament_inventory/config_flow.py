"""Config flow for Filament Inventory."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_LOW_STOCK_GRAMS, DEFAULT_LOW_STOCK_GRAMS, DOMAIN, NAME

_LOW_STOCK = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=0,
        max=5000,
        step=10,
        unit_of_measurement="g",
        mode="box",
    )
)


class FilamentInventoryConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up one filament inventory for this Home Assistant."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")
        if user_input is not None:
            return self.async_create_entry(
                title=NAME,
                data={},
                options={CONF_LOW_STOCK_GRAMS: user_input[CONF_LOW_STOCK_GRAMS]},
            )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_LOW_STOCK_GRAMS, default=DEFAULT_LOW_STOCK_GRAMS): _LOW_STOCK}
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return FilamentInventoryOptionsFlow()


class FilamentInventoryOptionsFlow(OptionsFlow):
    """Change the weight that counts as low stock."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(CONF_LOW_STOCK_GRAMS, DEFAULT_LOW_STOCK_GRAMS)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({vol.Required(CONF_LOW_STOCK_GRAMS, default=current): _LOW_STOCK}),
        )
