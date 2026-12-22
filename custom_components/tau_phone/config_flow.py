"""Pair one local add-on by checking the shared key against /status."""

import re
import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from . import DOMAIN


class TauPhoneFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if self.hass.services.has_service(DOMAIN, "call"):
            return self.async_abort(reason="already_configured")
        errors = {}
        host = ""
        if user_input:
            host = user_input["host"].strip().lower()
            key = user_input["key"].strip()
            if not re.fullmatch(r"[a-z0-9-]{1,63}", host):
                errors["host"] = "invalid_host"
            elif not re.fullmatch(r"[a-zA-Z0-9_-]{32,128}", key):
                errors["key"] = "invalid_auth"
            else:
                try:
                    async with async_get_clientsession(self.hass).get(
                        f"http://{host}:8098/status",
                        headers={"Authorization": "Bearer " + key},
                        allow_redirects=False,
                        timeout=aiohttp.ClientTimeout(total=6),
                    ) as response:
                        if response.status == 403:
                            errors["key"] = "invalid_auth"
                        elif (
                            response.status == 200
                            and "registered" in await response.json()
                        ):
                            return self.async_create_entry(
                                title="TAU Phone", data={"host": host, "key": key}
                            )
                        else:
                            errors["base"] = "cannot_connect"
                except (aiohttp.ClientError, TimeoutError, ValueError, TypeError):
                    errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="user",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required("host", default=host): str,
                    vol.Required("key"): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD
                        )
                    ),
                }
            ),
        )
