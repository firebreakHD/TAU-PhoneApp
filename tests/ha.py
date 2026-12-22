"""HA Core with local authenticated HTTP stand-in. No calls leave the host."""

import asyncio, tempfile
from types import SimpleNamespace
from aiohttp import web
from homeassistant.core import HomeAssistant
from custom_components import tau_phone
from custom_components.tau_phone.config_flow import TauPhoneFlow


async def run():
    with tempfile.TemporaryDirectory() as path:
        hass = HomeAssistant(path)
        from homeassistant.config_entries import ConfigEntries

        hass.config_entries = ConfigEntries(hass, {})
        from homeassistant.components import network

        await network.async_setup(hass, {})
        key = "z" * 40
        requests = []

        async def handler(req):
            if req.headers.get("Authorization") != "Bearer " + key:
                raise web.HTTPForbidden
            if req.path == "/status":
                return web.json_response({"registered": True})
            requests.append((req.path, await req.json()))
            return web.json_response({"ok": True})

        app = web.Application()
        app.router.add_route("*", "/{method}", handler)
        runner = web.AppRunner(app)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", 8098).start()
        try:
            settings = {"host": "localhost", "key": key}
            assert await tau_phone.async_setup(hass, {})
            flow = TauPhoneFlow()
            flow.hass = hass
            flow.context = {"source": "user"}
            form = await flow.async_step_user()
            assert form["type"] == "form"
            result = await flow.async_step_user(settings)
            assert result["data"] == settings
            entry = SimpleNamespace(data=settings)
            assert await tau_phone.async_setup_entry(hass, entry)
            status = await hass.services.async_call(
                "tau_phone", "status", {}, blocking=True, return_response=True
            )
            assert status["registered"]
            for mode in ("wait", "hangup", "conversation"):
                data = dict(contact="Test Person", message="Test", after=mode)
                await hass.services.async_call("tau_phone", "call", data, blocking=True)
                assert requests[-1] == ("/call", data)
            await hass.services.async_call("tau_phone", "stop", {}, blocking=True)
            assert requests[-1] == ("/stop", {})
            assert await tau_phone.async_unload_entry(hass, entry)
            assert not hass.services.has_service("tau_phone", "call")
            print("HA Core OK")
        finally:
            await runner.cleanup()
            await hass.async_stop(force=True)


asyncio.run(run())
