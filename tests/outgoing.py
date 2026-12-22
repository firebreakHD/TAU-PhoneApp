"""Use the production scheduler, DTMF gate and dialogue with local SIP transport."""

import asyncio
from unittest.mock import patch
import main, phone as lp


async def run(pin, after):
    s = main.Station()
    s.cfg = main.validate(
        dict(
            mode="assist",
            pin=pin,
            pipe="mock",
            user="agent",
            password="test",
            contacts=[dict(user="one", on=True, name="One")],
        ),
        main.DEFAULT,
    )
    s.connect = lambda: None
    s.registered = lambda: 2
    s.p = lp.Phone(5150)
    remote = lp.Phone(5160)
    original = lp.invite

    def route(c, addr):
        assert addr == b"sip:one@sip.linphone.org"
        return original(c, b"sip:one@127.0.0.1:5160")

    task = asyncio.create_task(s.loop())
    await asyncio.sleep(0.5)
    heard = []

    async def speak(self, start, end, text):
        heard.append(text)
        return b"\x00" * 8000

    with (
        patch.object(lp, "invite", route),
        patch.object(s.p, "remote", lambda call: "one@sip.linphone.org"),
        patch.object(main.brain.Brain, "run", speak),
    ):
        s.dial("one", False, "Hallo", after)
        digits = list(pin)
        when = 0
        for i in range(650):
            lp.iterate(remote.c)
            call = lp.current(remote.c)
            if call and lp.state(call) == 1:
                assert lp.accept(call) == 0
            if (
                call
                and lp.state(call) == 8
                and s.status == "Wartet auf PIN"
                and digits
                and i > 65
                and i >= when
            ):
                lp.integer("call_send_dtmf", lp.I)(call, ord(digits.pop(0)))
                when = i + 17
            if heard and (
                (after == "hangup" and not s.busy())
                or (after == "wait" and s.status == "Wartet auf Auflegen")
                or (after == "conversation" and s.status == "Hört zu")
            ):
                break
            await asyncio.sleep(0.02)
        print(s.status, len(s.p.digits), heard)
        assert heard == ["Hallo"]
        if after == "hangup":
            assert not s.busy() and s.status == "Gespräch beendet"
        elif after == "wait":
            assert s.busy() and s.status == "Wartet auf Auflegen"
            lp.terminate(remote.c)
            for _ in range(60):
                lp.iterate(remote.c)
                await asyncio.sleep(0.02)
                if not s.busy():
                    break
            assert not s.busy() and s.status == "Beendet"
        else:
            assert s.status == "Hört zu"
        s.stop()
        await asyncio.sleep(0.3)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    s.p.shutdown()
    remote.shutdown()


asyncio.run(run("", "wait"))
asyncio.run(run("", "conversation"))
asyncio.run(run("531728", "hangup"))
