"""The HTTP server waits for partial playback before sending the rest."""

import asyncio, io, wave, os
from aiohttp import web
from aiohttp.test_utils import TestServer
import brain


async def run():
    played = asyncio.Event()
    pieces = []

    async def playback(data):
        pieces.append(data)
        played.set()

    raw = await brain.prompt("Erster Teil der Antwort. Zweiter Teil der Antwort. " * 3)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", ""))
        w.writeframes(raw)

    async def socket(req):
        ws = web.WebSocketResponse()
        await ws.prepare(req)
        await ws.send_json(dict(type="auth_required"))
        await ws.receive_json()
        await ws.send_json(dict(type="auth_ok"))
        await ws.receive_json()
        await ws.send_json(
            dict(
                event=dict(
                    type="run-start",
                    data=dict(
                        runner_data={"stt_binary_handler_id": 1},
                        tts_output=dict(
                            stream_response=True, url="/api/tts_proxy/test.wav"
                        ),
                    ),
                )
            )
        )
        await ws.receive_bytes()
        await ws.receive_bytes()
        await ws.send_json(
            dict(
                event=dict(type="intent-progress", data=dict(tts_start_streaming=True))
            )
        )
        await played.wait()
        return ws

    async def audio(req):
        res = web.StreamResponse()
        await res.prepare(req)
        await res.write(buf.getvalue()[:160000])
        await asyncio.wait_for(played.wait(), 5)
        await res.write(buf.getvalue()[160000:])
        return res

    app = web.Application()
    app.router.add_get("/websocket", socket)
    app.router.add_get("/api/tts_proxy/test.wav", audio)
    async with TestServer(app) as srv:
        brain.BASE = str(srv.make_url("")).rstrip("/")
        os.environ["SUPERVISOR_TOKEN"] = "test"
        a = brain.Brain(dict(mode="assist", pipe="test"))
        a.play_stream = playback
        assert await asyncio.wait_for(a.answer(b"ab"), 9) is None
        assert b"".join(pieces) == raw
        print("Playback before HTTP EOF, complete PCM:", len(pieces), len(raw))


asyncio.run(run())
