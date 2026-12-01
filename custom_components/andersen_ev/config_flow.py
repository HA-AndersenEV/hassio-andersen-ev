"""Config flow for Andersen EV integration."""

import logging
from collections.abc import Mapping
from datetime import date
from typing import Any

import probatio as vol
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import DateSelector, SelectSelector, SelectSelectorConfig
from homeassistant.util import dt as dt_util

from .charge_history import parse_time
from .const import (
    CONF_EMAIL,
    CONF_LIFETIME_ENERGY_DATE,
    CONF_LIFETIME_ENERGY_FROM,
    CONF_LIFETIME_ENERGY_START,
    CONF_PASSWORD,
    DOMAIN,
    LIFETIME_ENERGY_START_ALL,
    LIFETIME_ENERGY_START_DATE,
    LIFETIME_ENERGY_START_NOW,
)

# Import the konnect module from the local directory
from .konnect.client import KonnectClient
from .konnect.exceptions import AndersenAuthError, AndersenConnectionError, AndersenError

_LOGGER = logging.getLogger(__name__)

LIFETIME_ENERGY_SCHEMA = {
    vol.Required(CONF_LIFETIME_ENERGY_START, default=LIFETIME_ENERGY_START_ALL): SelectSelector(
        SelectSelectorConfig(
            options=[LIFETIME_ENERGY_START_ALL, LIFETIME_ENERGY_START_NOW, LIFETIME_ENERGY_START_DATE],
            translation_key=CONF_LIFETIME_ENERGY_START,
        )
    ),
    vol.Optional(CONF_LIFETIME_ENERGY_DATE): DateSelector(),
}

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_PASSWORD): str,
        **LIFETIME_ENERGY_SCHEMA,
    }
)


def lifetime_energy_suggested_values(options: Mapping[str, Any]) -> dict[str, Any]:
    """Return the form values that show the current Lifetime Energy start."""
    if (count_from := parse_time(options.get(CONF_LIFETIME_ENERGY_FROM))) is None:
        return {CONF_LIFETIME_ENERGY_START: LIFETIME_ENERGY_START_ALL}
    return {
        CONF_LIFETIME_ENERGY_START: LIFETIME_ENERGY_START_DATE,
        CONF_LIFETIME_ENERGY_DATE: dt_util.as_local(count_from).date().isoformat(),
    }


def lifetime_energy_options(
    user_input: Mapping[str, Any], options: Mapping[str, Any]
) -> tuple[dict[str, Any], dict[str, str]]:
    """Turn the form's Lifetime Energy start into options, or return errors.

    Returns the new options and an empty error dict, or the old options and the errors to show.
    """
    new_options = {key: value for key, value in options.items() if key != CONF_LIFETIME_ENERGY_FROM}
    start = user_input[CONF_LIFETIME_ENERGY_START]
    if start == LIFETIME_ENERGY_START_ALL:
        return new_options, {}
    if start == LIFETIME_ENERGY_START_NOW:
        return {**new_options, CONF_LIFETIME_ENERGY_FROM: dt_util.now().isoformat()}, {}
    if not (date_value := user_input.get(CONF_LIFETIME_ENERGY_DATE)):
        return dict(options), {CONF_LIFETIME_ENERGY_DATE: "date_required"}
    chosen = date.fromisoformat(date_value)
    if chosen > dt_util.now().date():
        return dict(options), {CONF_LIFETIME_ENERGY_DATE: "date_in_future"}
    current = parse_time(options.get(CONF_LIFETIME_ENERGY_FROM))
    if current is not None and dt_util.as_local(current).date() == chosen:
        # Keeps a "now" start's time of day, so saving the form unchanged doesn't move it.
        return dict(options), {}
    return {**new_options, CONF_LIFETIME_ENERGY_FROM: dt_util.start_of_local_day(chosen).isoformat()}, {}


async def validate_input(_hass: HomeAssistant, data):
    """Validate the user input allows us to connect.

    Data has the keys from STEP_USER_DATA_SCHEMA with values provided by the user.
    """
    # Validate the credentials by attempting to sign in
    try:
        client = KonnectClient(data[CONF_EMAIL], data[CONF_PASSWORD])
        await client.authenticate_user()
        devices = await client.getDevices()

        if not devices:
            raise CannotConnect("No Andersen EV devices found")

        # Return info to be stored in the config entry
        return {"title": f"Andersen EV ({data[CONF_EMAIL]})"}
    except AndersenAuthError as e:
        _LOGGER.error("Authentication error: %s", e)
        raise InvalidAuth from e
    except (AndersenConnectionError, AndersenError) as e:
        _LOGGER.error("Connection error: %s", e)
        raise CannotConnect from e
    except Exception as e:
        _LOGGER.error("Unexpected error during validation: %s", e)
        raise CannotConnect from e


class OptionsFlowHandler(OptionsFlowWithReload):
    """Handle the options, reloading the entry when they change."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose when Lifetime Energy counts from."""
        errors: dict[str, str] = {}
        if user_input is not None:
            options, errors = lifetime_energy_options(user_input, self.config_entry.options)
            if not errors:
                return self.async_create_entry(data=options)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(LIFETIME_ENERGY_SCHEMA),
                user_input or lifetime_energy_suggested_values(self.config_entry.options),
            ),
            errors=errors,
        )


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):  # pylint: disable=abstract-method
    """Handle a config flow for Andersen EV."""

    VERSION = 1
    MINOR_VERSION = 3

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlowHandler:
        """Return the options flow."""
        return OptionsFlowHandler()

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            options, errors = lifetime_energy_options(user_input, {})
            if not errors:
                credentials = {CONF_EMAIL: user_input[CONF_EMAIL], CONF_PASSWORD: user_input[CONF_PASSWORD]}
                try:
                    info = await validate_input(self.hass, credentials)
                except CannotConnect:
                    errors["base"] = "cannot_connect"
                except InvalidAuth:
                    errors["base"] = "invalid_auth"
                except Exception:  # pylint: disable=broad-except
                    _LOGGER.exception("Unexpected exception")
                    errors["base"] = "unknown"
                else:
                    await self.async_set_unique_id(user_input[CONF_EMAIL].lower())
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(title=info["title"], data=credentials, options=options)

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(STEP_USER_DATA_SCHEMA, user_input or {}),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Handle reauth when credentials become invalid."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None) -> ConfigFlowResult:
        """Handle reauth confirmation step - user re-enters password."""
        errors = {}
        reauth_entry = self._get_reauth_entry()
        if user_input is not None:
            try:
                await validate_input(
                    self.hass,
                    {
                        CONF_EMAIL: reauth_entry.data[CONF_EMAIL],
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                    },
                )
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected exception during reauth")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            description_placeholders={"email": reauth_entry.data[CONF_EMAIL]},
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input=None) -> ConfigFlowResult:
        """Handle reconfiguration - update the password without removing the integration."""
        errors = {}
        reconfigure_entry = self._get_reconfigure_entry()
        if user_input is not None:
            try:
                await validate_input(
                    self.hass,
                    {
                        CONF_EMAIL: reconfigure_entry.data[CONF_EMAIL],
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                    },
                )
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception during reconfigure")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]},
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            description_placeholders={"email": reconfigure_entry.data[CONF_EMAIL]},
            errors=errors,
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(HomeAssistantError):
    """Error to indicate there is invalid auth."""
