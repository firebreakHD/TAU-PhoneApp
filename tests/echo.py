"""End-to-end test of the station loop without registrar, accounts or Internet."""

import asyncio, math, wave, struct
import main, phone as lp


async def run():
    s = main.Station()
    s.cfg = {**main.DEFAULT, "auto": True}
    s.connect = lambda: None
    s.p = lp.Phone(5130)
    s.allowed = lambda addr: True
    remote = lp.Phone(5140)
    worker = asyncio.create_task(s.loop())
    await asyncio.sleep(0.5)
    assert lp.invite(remote.c, b"sip:test@127.0.0.1:5130")
    signal = b"".join(
        struct.pack("<h", int(12000 * math.sin(2 * math.pi * 660 * j / 16000)))
        for j in range(40000)
    )
    sent = False
    for _ in range(1000):
        lp.iterate(remote.c)
        call = lp.current(remote.c)
        if s.status == "Hört zu" and not sent:
            remote.speak(call, signal)
            sent = True
        if not call:
            break
        await asyncio.sleep(0.02)
    print(s.status)
    assert sent and s.status == "Echo gesendet"
    with wave.open(str(remote.audio)) as w:
        rate = w.getframerate()
        w.setpos(w.getnframes() - rate * 4)
        buf = [x[0] for x in struct.iter_unpack("<h", w.readframes(rate * 4))]
        power = abs(
            sum(
                x
                * complex(
                    math.cos(i * 660 * 2 * math.pi / rate),
                    math.sin(i * 660 * 2 * math.pi / rate),
                )
                for i, x in enumerate(buf)
            )
        ) / len(buf)
        print("Echo 660 Hz:", power)
        assert power > 100
    worker.cancel()
    await asyncio.gather(worker, return_exceptions=True)
    s.p.shutdown()
    remote.shutdown()


asyncio.run(run())
