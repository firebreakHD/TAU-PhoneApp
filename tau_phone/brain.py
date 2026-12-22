import os, asyncio, json, uuid, aiohttp
from contextlib import asynccontextmanager

BASE = "http://supervisor/core"


def token():
    return os.environ["SUPERVISOR_TOKEN"]


@asynccontextmanager
async def socket(session):
    async with session.ws_connect(
        BASE + "/websocket", headers={"Authorization": "Bearer " + token()}
    ) as ws:
        await ws.receive_json()
        await ws.send_json(dict(type="auth", access_token=token()))
        if (await ws.receive_json())["type"] != "auth_ok":
            raise PermissionError
        yield ws


async def pipelines():
    async with (
        asyncio.timeout(8),
        aiohttp.ClientSession() as session,
        socket(session) as ws,
    ):
        await ws.send_json(dict(id=1, type="assist_pipeline/pipeline/list"))
        obj = (await ws.receive_json())["result"]
        return [
            dict(
                id=p["id"],
                name=p["name"],
                ready=bool(p.get("stt_engine") and p.get("tts_engine")),
                preferred=p["id"] == obj.get("preferred_pipeline"),
            )
            for p in obj["pipelines"]
        ]


async def process(args, data=b""):
    p = await asyncio.create_subprocess_exec(*args, stdin=-1, stdout=-1, stderr=-3)
    try:
        out, _ = await p.communicate(data)
        if p.returncode or not out:
            raise ValueError("audio")
        return out
    finally:
        if p.returncode is None:
            p.kill()
            await p.wait()


async def pcm(data, rate=None):
    raw = ["-f", "s16le", "-ac", "1", "-ar", str(rate)] if rate else []
    return await process(
        [
            "ffmpeg",
            "-nostdin",
            "-protocol_whitelist",
            "pipe",
            *raw,
            "-i",
            "pipe:0",
            "-t",
            "90",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "s16le",
            "pipe:1",
        ],
        data,
    )


async def prompt(text):
    return await pcm(
        await process(
            ["espeak-ng", "--stdout", "-v", "de", "-s", "150", "--stdin"], text.encode()
        )
    )


class Brain:
    def __init__(self, cfg):
        self.cfg = cfg
        self.conversation = None
        self.chat = None

    async def run(self, first, last, data):
        inp = (
            {"sample_rate": data[0] if isinstance(data, tuple) else 16000}
            if first == "stt"
            else {"text": data}
        )
        cmd = dict(
            id=1,
            type="assist_pipeline/run",
            pipeline=self.cfg["pipe"],
            start_stage=first,
            end_stage=last,
            input=inp,
        )
        if self.conversation:
            cmd["conversation_id"] = self.conversation
        async with asyncio.timeout(85), aiohttp.ClientSession() as s, socket(s) as ws:
            await ws.send_json(cmd)
            while True:
                obj = await ws.receive_json()
                if obj.get("success") is False:
                    raise RuntimeError("pipeline")
                event = obj.get("event", {})
                kind = event.get("type")
                row = event.get("data") or {}
                if kind == "run-start":
                    self.conversation = row.get("conversation_id") or self.conversation
                    if first == "stt":
                        tag = bytes([row["runner_data"]["stt_binary_handler_id"]])
                        if isinstance(data, tuple):
                            async for chunk in data[1]:
                                await ws.send_bytes(tag + chunk)
                        else:
                            for i in range(0, len(data), 3200):
                                await ws.send_bytes(tag + data[i : i + 3200])
                        await ws.send_bytes(tag)
                if kind == "stt-end" and last == "stt":
                    return row["stt_output"]["text"]
                if kind == "tts-end":
                    path = row["tts_output"]["url"]
                    if not path.startswith("/api/tts_proxy/"):
                        raise ValueError("tts")
                    async with s.get(
                        BASE + path,
                        headers={"Authorization": "Bearer " + token()},
                        allow_redirects=False,
                    ) as r:
                        if r.status != 200:
                            raise RuntimeError("tts")
                        return await pcm(await r.read())
                if kind in ("error", "run-end"):
                    raise RuntimeError("assist")

    async def trc(self, text):
        cfg = self.cfg
        profile = cfg["profile"]
        mode = "knowledge"
        base = cfg["url"].rstrip("/") + "/api/v1/intelligence/"
        headers = {"Authorization": "Bearer " + cfg["token"]}
        async with (
            asyncio.timeout(60),
            aiohttp.ClientSession(headers=headers, raise_for_status=True) as s,
        ):

            async def post(path, **values):
                async with s.post(base + path, json=values, allow_redirects=False) as r:
                    return uuid.UUID((await r.json())["id"]).hex

            if not self.chat:
                async with s.get(base + "session", allow_redirects=False) as r:
                    info = await r.json()
                if (
                    info["role"] != "chat"
                    or not info["chat_available"]
                    or not info["message_streaming"]
                    or profile not in info["profiles"]
                ):
                    raise PermissionError
                self.chat = await post("chats", profile=profile, mode=mode)
            path = f"chats/{self.chat}/messages"
            mid = await post(
                path,
                request_id=uuid.uuid4().hex,
                text=text,
                channel="voice",
                timezone="Europe/Vienna",
                expected_profile=profile,
                expected_mode=mode,
                home_proof=None,
            )
            async with s.get(
                base + path + "/" + mid + "/events",
                headers={"Accept": "text/event-stream"},
                allow_redirects=False,
            ) as r:
                event = b""
                async for line in r.content:
                    if line.startswith(b"event:"):
                        event = line[6:].strip()
                    if event == b"done" and line.startswith(b"data:"):
                        result = json.loads(line[5:])
                        if result["state"] == "confirmation":
                            return "Bitte im TRC Chat bestätigen."
                        if result["state"] == "done" and result.get("speech"):
                            return result["speech"]
                        break
            raise RuntimeError("TRC")

    async def answer(self, audio):
        if self.cfg["mode"] == "assist":
            return await self.run("stt", "tts", audio)
        text = await self.run("stt", "stt", audio)
        return await self.run("tts", "tts", await self.trc(text))
