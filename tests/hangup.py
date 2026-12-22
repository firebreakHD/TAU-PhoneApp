"""Remote hangup during capture followed by a second local SRTP call."""

import asyncio
import main
import phone as lp


async def run():
    station = main.Station()
    station.cfg = {**main.DEFAULT, "auto": True}
    station.connect = lambda: None
    station.p = lp.Phone(5170)
    station.allowed = lambda addr: True
    remote = lp.Phone(5180)
    worker = asyncio.create_task(station.loop())

    async def until(predicate):
        async with asyncio.timeout(12):
            while not predicate():
                if worker.done():
                    worker.result()
                lp.iterate(remote.c)
                await asyncio.sleep(0.02)

    try:
        await asyncio.sleep(0.4)
        for phase, mode in [
            ("Hört zu", "echo"),
            ("SRTP verbunden", "echo"),
            ("Hört zu", "assist"),
            ("Hört zu", "trc"),
        ]:
            station.cfg.update(mode=mode, pipe="test", pin="")
            assert lp.invite(remote.c, b"sip:test@127.0.0.1:5170")
            await until(lambda: station.status == phase)
            job = station.job
            assert job and not job.done()
            lp.terminate(remote.c)
            await until(lambda: not station.busy() and not lp.current(remote.c))
            print(phase, "→", station.status, flush=True)
            assert station.status == "Beendet"
            assert job.cancelled() and not station.active
            assert not station.p.audio.exists() and not station.p.out.exists()
            assert not station.p.digits
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)
        remote.shutdown()
        station.p.shutdown()


asyncio.run(run())
