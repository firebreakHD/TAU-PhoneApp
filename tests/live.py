"""SRTP barge-in: incoming speech during output and a pending backend turn."""

import asyncio
import time
from unittest.mock import patch
import main, phone as lp, brain


async def run():
    s = main.Station()
    s.cfg = {
        **main.DEFAULT,
        "live": True,
        "auto": True,
        "mode": "assist",
        "pipe": "local-test",
    }
    s.connect = lambda: None
    s.allowed = lambda _: True
    s.p = lp.Phone(5190)
    peer = lp.Phone(5200)
    task = asyncio.create_task(s.loop())
    sentence = await brain.prompt("Bitte schalte das Licht ein.")
    reply = await brain.prompt(
        "Hier kommt eine sehr lange Antwort, die noch lange nicht zu Ende ist. Eins zwei drei vier fünf sechs sieben acht neun zehn."
    )
    correction = await brain.prompt("Stopp, ich meinte die Küche.")
    turns = []
    cancelled = asyncio.Event()

    async def answer(self, payload):
        sr, stream = payload
        data = b"".join([chunk async for chunk in stream])
        assert main.loud(data)
        turns.append((sr, len(data)))
        if len(turns) == 2:
            try:
                await asyncio.sleep(10)
            finally:
                cancelled.set()
        return reply

    async def until(predicate):
        async with asyncio.timeout(12):
            while not predicate():
                if task.done():
                    task.result()
                lp.iterate(peer.c)
                await asyncio.sleep(0.02)

    try:
        with patch.object(brain.Brain, "answer", answer):
            await asyncio.sleep(0.35)
            assert lp.invite(peer.c, b"sip:tau@127.0.0.1:5190")
            await until(lambda: s.status == "Hört zu")
            peer.speak(lp.current(peer.c), sentence)
            await until(lambda: s.status == "Spricht")
            start = time.monotonic()
            await until(lambda: time.monotonic() - start > 0.65)
            assert s.status == "Spricht"
            t = time.monotonic()
            peer.speak(lp.current(peer.c), correction)
            await until(lambda: s.status == "Hört zu")
            elapsed = time.monotonic() - t
            print("Playback interruption in seconds:", round(elapsed, 3), flush=True)
            assert elapsed < 2
            await until(lambda: len(turns) == 2)
            assert turns[1][1] / (2 * turns[1][0]) > len(correction) / 32000 - 0.25
            peer.speak(lp.current(peer.c), sentence)
            await until(cancelled.is_set)
            await until(lambda: len(turns) == 3)
            print("PCM sample rates and byte counts:", turns)
            lp.terminate(peer.c)
            await until(lambda: not s.busy())
            assert s.status == "Beendet"
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        s.stop()
        peer.shutdown()
        s.p.shutdown()


asyncio.run(run())
