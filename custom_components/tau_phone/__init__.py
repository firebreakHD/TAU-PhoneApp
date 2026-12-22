"""Optional local HA actions. Only administrators can initiate calls."""

import aiohttp, asyncio
from datetime import timedelta
from pathlib import Path
from copy import deepcopy
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.service import async_set_service_schema
from homeassistant.util.yaml import load_yaml
import voluptuous as vol
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.exceptions import HomeAssistantError
from homeassistant.core import SupportsResponse

DOMAIN = "tau_phone"
CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Required("host"): vol.All(str, vol.Match(r"^[a-z0-9-]+$")),
                vol.Required("key"): vol.All(
                    str, vol.Match(r"^[a-zA-Z0-9_-]{32,128}$")
                ),
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)


async def async_setup(hass, config):
    if DOMAIN in config:
        await register(hass, config[DOMAIN])
    return True


async def async_setup_entry(hass, entry):
    if hass.services.has_service(DOMAIN, "call"):
        raise HomeAssistantError("TAU Phone ist bereits über YAML eingerichtet.")
    await register(hass, entry.data)
    return True


async def async_unload_entry(hass, entry):
    hass.data.pop(DOMAIN)()
    for name in ("call", "stop", "status"):
        hass.services.async_remove(DOMAIN, name)
    return True


async def register(hass, settings):
    session = async_get_clientsession(hass)

    async def handler(call):
        status = call.service == "status"
        try:
            async with session.request(
                "GET" if status else "POST",
                "http://" + settings["host"] + ":8098/" + call.service,
                headers={"Authorization": "Bearer " + settings["key"]},
                json=None if status else dict(call.data),
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=6),
            ) as response:
                if response.status != 200:
                    if response.status in (400, 409):
                        raise HomeAssistantError((await response.text())[:160])
                    raise HomeAssistantError(
                        "TAU Phone hat die Anfrage abgelehnt. Schlüssel prüfen."
                    )
                data = await response.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise HomeAssistantError("TAU Phone nicht erreichbar") from err
        if status:
            return data
        hass.bus.async_fire(
            "tau_phone_command", {"command": call.service, "accepted": True}
        )

    async_register_admin_service(
        hass,
        DOMAIN,
        "call",
        handler,
        schema=vol.Schema(
            {
                vol.Required("contact"): vol.All(str, vol.Length(min=1, max=128)),
                vol.Optional("message", default=""): vol.All(str, vol.Length(max=600)),
                vol.Optional("conversation"): cv.boolean,
                vol.Optional("after"): vol.In(("conversation", "hangup", "wait")),
            }
        ),
    )
    async_register_admin_service(hass, DOMAIN, "stop", handler, schema=vol.Schema({}))
    async_register_admin_service(
        hass,
        DOMAIN,
        "status",
        handler,
        schema=vol.Schema({}),
        supports_response=SupportsResponse.ONLY,
    )
    description = (
        await hass.async_add_executor_job(
            load_yaml, str(Path(__file__).with_name("services.yaml"))
        )
    )["call"]
    previous = None

    async def refresh(now=None):
        nonlocal previous
        try:
            async with session.get(
                "http://" + settings["host"] + ":8098/contacts",
                headers={"Authorization": "Bearer " + settings["key"]},
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=5),
            ) as response:
                if response.status != 200:
                    return
                options = await response.json()
        except (aiohttp.ClientError, TimeoutError, ValueError):
            return
        if (
            not isinstance(options, list)
            or options == previous
            or (now is not None and hass.data.get(DOMAIN) is not cancel)
        ):
            return
        schema = deepcopy(description)
        schema["fields"]["contact"]["selector"] = {
            "select": {"mode": "dropdown", "options": options}
        }
        async_set_service_schema(hass, DOMAIN, "call", schema)
        previous = options

    cancel = async_track_time_interval(hass, refresh, timedelta(seconds=30))
    hass.data[DOMAIN] = cancel
    await refresh()
