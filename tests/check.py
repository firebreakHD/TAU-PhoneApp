import os, asyncio, unittest, json
from unittest.mock import patch, AsyncMock
from aiohttp import web
from aiohttp.test_utils import TestServer
import main, brain


class Checks(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.s = main.Station()
        self.s.cfg = main.validate(
            dict(
                user="agent",
                password="dummy",
                contacts=[
                    dict(user="one", name="A", on=True),
                    dict(user="two", name="B", on=False),
                ],
            ),
            main.DEFAULT,
        )

    def test_contacts(self):
        self.assertTrue(self.s.allowed("one@sip.linphone.org"))
        for user in ["one@invalid", "two@sip.linphone.org", "none@sip.linphone.org"]:
            self.assertFalse(self.s.allowed(user))

    def test_options(self):
        options = self.s.options()
        self.assertEqual([o["label"] for o in options], ["A"])
        ref = options[0]["value"]
        self.s.cfg["contacts"][0]["name"] = "New"
        self.assertEqual(self.s.resolve(ref), "one")
        self.s.cfg["contacts"][0]["on"] = False
        with self.assertRaises(web.HTTPBadRequest):
            self.s.resolve(ref)

    def test_config(self):
        for part in [
            dict(user="a\nb"),
            dict(mode="assist"),
            dict(mode="trc", pipe="1", pin="123456"),
            dict(pin="1"),
            dict(url="https://user@example.com"),
        ]:
            with self.assertRaises((ValueError, web.HTTPBadRequest)):
                main.validate(part, self.s.cfg)
        cfg = main.validate(dict(mode="assist", pipe="p", pin="012345"), self.s.cfg)
        self.assertNotEqual(cfg["pin"], "012345")
        self.assertEqual(main.validate({"password": ""}, cfg)["password"], "dummy")

    async def test_save_reload(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from aiohttp.test_utils import TestClient

        app = web.Application()
        app.router.add_route("*", "/{action}", main.endpoint)
        with (
            TemporaryDirectory() as tmp,
            patch.object(main, "DATA", Path(tmp) / "tau.json"),
            patch.object(main, "station", self.s),
            patch.object(self.s, "connect"),
        ):
            async with TestClient(TestServer(app)) as client:
                for pin in ("", "012345", ""):
                    response = await client.post(
                        "/save",
                        json=dict(mode="assist", pipe="voice-1", pin=pin),
                        headers={"X-Tau": "1"},
                    )
                    self.assertEqual(response.status, 200)
                    state = await (await client.get("/state")).json()
                    self.assertEqual(state["config"]["mode"], "assist")
                    self.assertEqual(state["config"]["pipe"], "voice-1")
                    self.assertNotIn("pin", state["config"])
                    self.assertEqual(main.Station().cfg, self.s.cfg)
                self.assertIn("pin", state["saved"])
                response = await client.post(
                    "/save", json=dict(remove_pin=True), headers={"X-Tau": "1"}
                )
                self.assertEqual(response.status, 200)
                restored = main.Station()
                self.assertFalse(restored.cfg["pin"])
                self.assertTrue(restored.unlocked())
                self.assertFalse(restored.allowed("unknown@sip.linphone.org"))

    async def test_actions(self):
        from aiohttp.test_utils import TestClient

        app = web.Application()
        app.router.add_post("/call", main.automation)
        app.router.add_get("/contacts", main.automation)
        app.router.add_post("/{action}", main.endpoint)
        self.s.cfg.update(mode="assist", pipe="voice", key="k" * 64)
        with (
            patch.object(main, "station", self.s),
            patch.object(self.s, "registered", return_value=2),
            patch.object(self.s, "dial") as dial,
        ):
            async with TestClient(TestServer(app)) as client:
                self.assertEqual((await client.post("/call", json={})).status, 403)

                async def send(contact="a", **kwargs):
                    return (
                        await client.post(
                            "/call",
                            json=dict(contact=contact, **kwargs),
                            headers={"Authorization": "Bearer " + "k" * 64},
                        )
                    ).status

                assert (await client.get("/contacts")).status == 403
                options = await (
                    await client.get(
                        "/contacts", headers={"Authorization": "Bearer " + "k" * 64}
                    )
                ).json()
                assert options == self.s.options()
                for name in ("B", "unknown"):
                    self.assertEqual(await send(name), 400)
                self.assertEqual(await send(after="hangup"), 400)
                dial.assert_not_called()
                assert await send(options[0]["value"]) == 200
                dial.assert_called_with("one", False, "", "conversation")
                for mode in ("wait", "hangup", "conversation"):
                    response = await client.post(
                        "/dial",
                        json=dict(
                            echo=False, delay=0, user="one", message="Hi", after=mode
                        ),
                        headers={"X-Tau": "1"},
                    )
                    assert response.status == 200
                    dial.assert_called_with("one", False, "Hi", mode)
                    self.assertEqual(await send(after=mode, message="Hallo"), 200)
                    dial.assert_called_with("one", False, "Hallo", mode)
                self.assertEqual(
                    await send("one", conversation=False, message="Hi"), 200
                )
                dial.assert_called_with("one", False, "Hi", "hangup")
                self.s.cfg["contacts"].append(dict(name="A", user="third", on=True))
                self.assertEqual(await send(), 400)

    async def test_cancel(self):
        with patch.object(self.s, "dial") as dial:
            self.s.timer = asyncio.create_task(self.s.later("one", 1, True))
            await asyncio.sleep(0.01)
            self.s.stop()
            await asyncio.sleep(0.01)
            dial.assert_not_called()
            self.assertFalse(self.s.busy())
            await self.s.later("one", 0.01, True)
            dial.assert_called_once_with("one", True, "", "conversation")
            await self.s.later("one", 0.01, False, "Hinweis", "wait")
            dial.assert_called_with("one", False, "Hinweis", "wait")

    async def test_pipeline(self):
        events = []

        async def socket(req):
            ws = web.WebSocketResponse()
            await ws.prepare(req)
            await ws.send_json(dict(type="auth_required"))
            assert (await ws.receive_json())["access_token"] == "test"
            await ws.send_json(dict(type="auth_ok"))
            msg = await ws.receive_json()
            if msg["type"].endswith("list"):
                await ws.send_json(
                    dict(
                        result=dict(
                            pipelines=[
                                dict(
                                    id="p", name="A", stt_engine="stt", tts_engine="tts"
                                )
                            ],
                            preferred_pipeline="p",
                        )
                    )
                )
                return ws
            events.append(msg)

            async def emit(name, **data):
                await ws.send_json(dict(event=dict(type=name, data=data)))

            await emit(
                "run-start",
                conversation_id="testid",
                runner_data={"stt_binary_handler_id": 12},
            )
            if msg["start_stage"] == "stt":
                assert await ws.receive_bytes() == b"\x0cabc"
                if msg["pipeline"] != "early":
                    assert await ws.receive_bytes() == b"\x0c"
                await emit("stt-end", stt_output=dict(text="test"))
            if msg["end_stage"] == "tts":
                await emit("tts-end", tts_output=dict(url="/api/tts_proxy/a.wav"))
            return ws

        async def audio(req):
            return web.Response(body=b"audio")

        app = web.Application()
        app.router.add_get("/websocket", socket)
        app.router.add_get("/api/tts_proxy/a.wav", audio)
        async with TestServer(app) as srv:
            with (
                patch.dict(os.environ, SUPERVISOR_TOKEN="test"),
                patch.object(brain, "BASE", str(srv.make_url("")).rstrip("/")),
                patch.object(brain, "pcm", AsyncMock(return_value=b"ok")),
            ):
                self.assertTrue((await brain.pipelines())[0]["ready"])
                a = brain.Brain(dict(mode="assist", pipe="p"))
                b = brain.Brain(dict(mode="trc", pipe="p"))
                b.trc = AsyncMock(return_value="text")
                for instance in [a, a, b]:
                    self.assertEqual(await instance.answer(b"abc"), b"ok")
                b.trc.assert_awaited_once_with("test")
                self.assertNotIn("conversation_id", events[2])
                self.assertEqual(events[1]["conversation_id"], "testid")
                self.assertEqual(events[2]["end_stage"], "stt")
                self.assertEqual(events[3]["start_stage"], "tts")

                async def stream():
                    yield b"abc"

                self.assertEqual(await a.answer((48000, stream())), b"ok")
                self.assertEqual(events[-1]["input"]["sample_rate"], 48000)
                cancelled = asyncio.Event()

                async def endless():
                    try:
                        yield b"abc"
                        await asyncio.Event().wait()
                    finally:
                        cancelled.set()

                a.cfg["pipe"] = "early"
                self.assertEqual(
                    await asyncio.wait_for(a.answer((16000, endless())), 2), b"ok"
                )
                self.assertTrue(cancelled.is_set())

    async def test_trc(self):
        failed = False

        async def handler(req):
            assert req.headers["Authorization"] == "Bearer test"
            if req.path.endswith("session"):
                return web.json_response(
                    dict(
                        role="chat",
                        chat_available=True,
                        message_streaming=True,
                        profiles={"jarvis": {}},
                    )
                )
            if req.path.endswith("events"):
                return web.Response(
                    text="event: done\ndata: "
                    + json.dumps(
                        dict(speech="ok", state="failed" if failed else "done")
                    )
                    + "\n\n",
                    content_type="text/event-stream",
                )
            return web.json_response(dict(id="a" * 32))

        app = web.Application()
        app.router.add_route("*", "/{any:.*}", handler)
        async with TestServer(app) as srv:
            b = brain.Brain(
                dict(profile="jarvis", url=str(srv.make_url("")), token="test")
            )
            self.assertEqual(await b.trc("hello"), "ok")
            failed = True
            with self.assertRaises(RuntimeError):
                await b.trc("hello")


if __name__ == "__main__":
    unittest.main()
