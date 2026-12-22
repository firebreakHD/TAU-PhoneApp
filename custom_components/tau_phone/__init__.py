"""Optional local HA actions. Only administrators can initiate calls."""

import aiohttp, asyncio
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
    settings = config[DOMAIN]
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
                    raise HomeAssistantError("TAU Phone hat die Anfrage abgelehnt.")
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
                vol.Required("contact"): vol.All(
                    str, vol.Match(r"^[a-z0-9_.-]{1,64}$")
                ),
                vol.Optional("message", default=""): vol.All(str, vol.Length(max=600)),
                vol.Optional("conversation", default=True): cv.boolean,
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
    return True
