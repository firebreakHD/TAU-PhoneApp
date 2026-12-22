from phone import *
import math, struct, time

a, b = Phone(5110), Phone(5120)
for i in range(250):
    for x in a, b:
        iterate(x.c)
        call = current(x.c)
        if call and state(call) == 1:
            assert accept(call) == 0
        if i == 90:
            assert call and state(call) == 8 and encryption(params(call)) == 1
            hz = 440 if x == a else 880
            tone = b"".join(
                struct.pack("<h", int(12000 * math.sin(2 * math.pi * hz * j / 16000)))
                for j in range(30000)
            )
            x.speak(call, tone)
        if i == 190:
            print("incoming", x.audio.read_bytes()[:48], x.audio.stat().st_size)
    if i == 25:
        assert invite(a.c, b"sip:test@127.0.0.1:5120")
    if i == 210:
        terminate(a.c)
    time.sleep(0.02)
for x in a, b:
    with wave.open(str(x.audio)) as w:
        sr = w.getframerate()
        samples = [v[0] for v in struct.iter_unpack("<h", w.readframes(w.getnframes()))]
        scores = [
            abs(
                sum(
                    v * math.sin(2 * math.pi * i * hz / sr)
                    for i, v in enumerate(samples)
                )
            )
            + abs(
                sum(
                    v * math.cos(2 * math.pi * i * hz / sr)
                    for i, v in enumerate(samples)
                )
            )
            for hz in (440, 880)
        ]
        print(scores)
        assert scores[x == a] > max(10000, scores[x != a] * 5)
    x.shutdown()
