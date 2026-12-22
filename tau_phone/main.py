import os, asyncio, time, re, secrets, json, hashlib, hmac
from pathlib import Path
from aiohttp import web
import phone as lp
import brain
from listener import Listener

DATA = Path("/data/tau.json")
DOMAIN = "sip.linphone.org"
DEFAULT = dict(
    user="",
    password="",
    contacts=[],
    auto=False,
    live=False,
    mode="echo",
    pipe="",
    url="",
    profile="jarvis",
    token="",
    pin="",
    key="",
)
SECRET = {"password", "token", "pin", "key"}


def validate(raw, old):
    cfg = {**DEFAULT, **old}
    for k in DEFAULT:
        if k not in raw or (k in SECRET and not raw[k]):
            continue
        if type(raw[k]) != type(DEFAULT[k]):
            raise ValueError
        cfg[k] = raw[k]
    if cfg["mode"] not in ("echo", "assist", "trc") or cfg["profile"] not in (
        "jarvis",
        "friday",
    ):
        raise ValueError
    check = lambda u: re.fullmatch("[a-z0-9_.-]{1,64}", u)
    if not check(cfg["user"]) or not cfg["password"] or len(cfg["password"]) > 256:
        raise ValueError
    users = set()
    for c in cfg["contacts"]:
        if (
            not check(c["user"])
            or c["user"] in users
            or c["user"] == cfg["user"]
            or not isinstance(c["name"], str)
            or not c["name"].strip()
            or type(c["on"]) != bool
        ):
            raise ValueError
        users.add(c["user"])
    if raw.get("remove_pin") is True:
        if raw.get("pin"):
            raise web.HTTPBadRequest(
                text="PIN ändern oder entfernen, bitte nur eine Option wählen."
            )
        cfg["pin"] = ""
    if raw.get("pin"):
        if not re.fullmatch("[0-9]{6,10}", raw["pin"]):
            raise ValueError
        salt = secrets.token_hex(16)
        cfg["pin"] = salt + ":" + digest(salt, raw["pin"])
    if cfg["mode"] != "echo" and not cfg["pipe"]:
        raise web.HTTPBadRequest(text="Bitte eine Sprachpipeline auswählen.")
    if cfg["url"] and not re.fullmatch(
        r"https?://[A-Za-z0-9._-]+(:[0-9]+)?/?", cfg["url"]
    ):
        raise ValueError
    if cfg["mode"] == "trc" and not (cfg["url"] and cfg["token"]):
        raise web.HTTPBadRequest(
            text="TRC-Adresse und Chat-Token fehlen oder sind unvollständig."
        )
    if cfg["key"] and not re.fullmatch("[A-Za-z0-9_-]{32,128}", cfg["key"]):
        raise ValueError
    return cfg


def digest(salt, pin):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 200000).hex()


def loud(data):
    samples = memoryview(data).cast("h")
    return bool(samples) and sum(x * x for x in samples) > len(samples) * 420**2


class Station:
    def __init__(self):
        self.cfg = {
            **DEFAULT,
            **(json.loads(DATA.read_text()) if DATA.exists() else {}),
        }
        self.p = None
        self.job = self.timer = None
        self.due = 0
        self.status = "Bereit zur Einrichtung"
        self.active = False
        self.pending = None
        self.failures = []
        self.until = 0
        self.ringing = 0
        self.retry = 0
        self.backoff = 15
        self.touched = time.monotonic()

    def connect(self):
        if self.p:
            self.p.shutdown()
        self.retry = 0
        self.backoff = 15
        self.p = None
        if self.cfg["user"]:
            self.p = lp.Phone()
            self.p.register(self.cfg["user"], self.cfg["password"])
            self.status = "Warte auf Anruf"

    def registered(self):
        return lp.reg(self.p.proxy) if self.p and self.p.proxy else 0

    def allowed(self, addr):
        return any(
            c["on"] and addr == c["user"] + "@" + DOMAIN for c in self.cfg["contacts"]
        )

    def contact_id(self, c):
        return "tau:" + hashlib.sha256(c["user"].encode()).hexdigest()[:32]

    def options(self):
        active = [c for c in self.cfg["contacts"] if c["on"]]
        names = [c["name"].strip().casefold() for c in active]
        options = []
        for c in active:
            label = c["name"].strip()
            value = self.contact_id(c)
            if names.count(label.casefold()) > 1:
                label += f" · {value[-6:]}"
            options.append(dict(label=label, value=value))
        return options

    def resolve(self, contact):
        if not isinstance(contact, str) or not contact.strip():
            raise ValueError
        ref = contact.strip().casefold()
        matches = [
            c
            for c in self.cfg["contacts"]
            if (
                ref == self.contact_id(c)
                if ref.startswith("tau:")
                else ref in (c["user"].casefold(), c["name"].strip().casefold())
            )
        ]
        if len(matches) != 1 or not matches[0]["on"]:
            raise web.HTTPBadRequest(text="Kontakt unbekannt, inaktiv oder mehrdeutig.")
        return matches[0]["user"]

    def unlocked(self):
        return self.cfg["mode"] != "echo" and bool(self.cfg["pipe"])

    def dial(self, user, echo=True, message="", after="conversation"):
        addr = user + "@" + DOMAIN
        if not self.allowed(addr) or self.registered() != 2 or self.busy():
            raise ValueError
        if not echo and not self.unlocked():
            raise ValueError
        self.pending = (echo, message, after)
        self.ringing = time.monotonic() + 42
        if not lp.invite(self.p.c, ("sip:" + addr).encode()):
            self.pending = None
            raise ValueError
        self.status = "Wählt …"

    def busy(self):
        return bool(
            self.job or self.timer or self.pending or (self.p and lp.current(self.p.c))
        )

    async def later(self, user, seconds, echo, message="", after="conversation"):
        self.due = time.time() + seconds
        try:
            await asyncio.sleep(seconds)
            self.timer = None
            self.dial(user, echo, message, after)
        except ValueError:
            self.status = "Rückruf ausgefallen · Registrierung oder Leitung prüfen"
        finally:
            self.due = 0

    def stop(self):
        if self.timer:
            self.timer.cancel()
        self.timer = None
        self.due = 0
        self.pending = None
        if self.job:
            self.job.cancel()
        if self.p:
            lp.terminate(self.p.c)
        self.status = "Beendet"

    async def talk(self, call, echo, message, after):
        p = self.p
        cfg = self.cfg

        class SkipVoice(Exception):
            pass

        live = cfg["live"] and after == "conversation" and not echo
        resume = None
        monitor = None

        def stop_audio():
            if lp.current(p.c) == call and lp.state(call) == 8:
                player = lp.player(call)
                if player:
                    lp.close(player)

        async def run_turn(work):
            # One owner for the active turn. Cancel the sender before opening
            # the next turn so an old reply cannot play over a correction.
            nonlocal resume, monitor
            if not live:
                await work
                return
            monitor = asyncio.Event()
            sample_rate = lp.rate(call)

            async def detect():
                await monitor.wait()
                return await Listener(p.audio, sample_rate).watch()

            sender = asyncio.create_task(work)
            watcher = asyncio.create_task(detect())
            try:
                done, _ = await asyncio.wait(
                    (sender, watcher), return_when=asyncio.FIRST_COMPLETED
                )
                if watcher in done:
                    resume = watcher.result()
                    stop_audio()
                    self.status = "Unterbrochen"
                else:
                    try:
                        await sender
                    except SkipVoice:
                        pass
            finally:
                for task in (sender, watcher):
                    task.cancel()
                await asyncio.gather(sender, watcher, return_exceptions=True)

        async def play(audio, interruptible=False, segment=False):
            if lp.current(p.c) != call or lp.state(call) != 8:
                raise RuntimeError
            if monitor:
                monitor.set()
            duration = p.speak(call, audio)
            p.skip = False
            stop = time.monotonic() + duration + (0.045 if segment else 0.42)
            while time.monotonic() < stop:
                await asyncio.sleep(0.075)
                if interruptible and p.skip:
                    if lp.current(p.c) == call and lp.state(call) == 8:
                        player = lp.player(call)
                        if player:
                            lp.close(player)
                    if segment:
                        raise SkipVoice
                    break

        async def say(text):
            await play(await brain.prompt(text))

        async def chunks(seconds, exact=False):
            nonlocal resume
            self.status = "Hört zu"
            sr = lp.rate(call)
            if sr not in (8000, 12000, 16000, 24000, 32000, 44100, 48000):
                raise ValueError
            begin = time.monotonic()
            voice = 0
            with p.audio.open("rb") as file:
                if resume is not None:
                    file.seek(resume)
                    resume = None
                else:
                    file.seek(0, 2)
                while time.monotonic() - begin < seconds:
                    await asyncio.sleep(0.03 if live else 0.08)
                    chunk = file.read()
                    if chunk:
                        for i in range(0, len(chunk), sr // 5):
                            yield chunk[i : i + sr // 5]
                    if loud(chunk):
                        voice = time.monotonic()
                    if live and not voice and time.monotonic() - begin > 14:
                        break
                    if (
                        voice
                        and not exact
                        and time.monotonic() - voice > (0.65 if live else 1)
                    ):
                        break
            if not exact:
                self.status = "Verarbeitet Antwort"
                if monitor:
                    monitor.set()

        try:
            if lp.encryption(lp.params(call)) != 1:
                raise PermissionError
            self.status = "SRTP verbunden"
            await asyncio.sleep(0.6)
            if echo:
                await say("TAU Audiotest. Bitte sprechen Sie jetzt vier Sekunden.")
                buf = b"".join([part async for part in chunks(4.5, True)])
                data = await brain.pcm(buf, lp.rate(call)) if loud(buf) else None
                if data:
                    self.status = "Spielt Echo"
                    await play(data)
                    self.status = "Echo gesendet"
                else:
                    await say("Kein Sprachsignal erkannt.")
                    self.status = "Kein Sprachsignal"
                return
            if cfg["pin"]:
                now = time.monotonic()
                self.failures = [x for x in self.failures if now - x < 300]
                if len(self.failures) >= 3:
                    self.status = "PIN für fünf Minuten gesperrt"
                    return
                self.status = "Wartet auf PIN"
                p.digits = ""
                await say("Bitte PIN eingeben und kurz warten.")
                deadline = time.monotonic() + 18
                previous = ""
                while time.monotonic() < deadline:
                    if p.digits != previous:
                        previous = p.digits
                        changed = time.monotonic()
                    if len(previous) >= 6 and time.monotonic() - changed > 1.5:
                        break
                    await asyncio.sleep(0.1)
                salt, expected = cfg["pin"].split(":")
                if not hmac.compare_digest(
                    expected, await asyncio.to_thread(digest, salt, p.digits)
                ):
                    self.failures.append(time.monotonic())
                    self.status = "PIN abgelehnt"
                    return
            agent = brain.Brain(cfg)
            if live:

                async def segment(data):
                    self.status = "Spricht"
                    await play(data, True, True)

                agent.play_stream = segment

                def processing():
                    self.status = "Verarbeitet Antwort"
                    monitor.set()

                agent.on_stt_end = processing

            async def opening():
                if message:
                    self.status = "Spricht Nachricht"
                    await play(await agent.run("tts", "tts", message), live)
                elif after == "conversation":
                    await play(await brain.prompt("Hallo, ich höre zu."), live)

            await run_turn(opening())
            if after == "wait":
                self.status = "Wartet auf Auflegen"
                # A remote BYE, local stop or the call deadline cancels this job.
                await asyncio.Event().wait()
            if after == "conversation":
                while True:
                    if lp.current(p.c) != call or lp.state(call) != 8:
                        break
                    sr = lp.rate(call)
                    # Start immediately so speech during the HA websocket handshake is buffered.
                    stream = chunks(35 if live else 14)
                    first = await anext(stream, None)
                    if not first:
                        break

                    async def speech():
                        yield first
                        async for part in stream:
                            yield part

                    async def respond():
                        try:
                            audio = await agent.answer((sr, speech()))
                        finally:
                            await stream.aclose()
                        if audio is not None:
                            self.status = "Spricht"
                            await play(audio, True)

                    await run_turn(respond())
            self.status = "Gespräch beendet"
        except Exception as e:
            self.status = "Gesprächsfehler · " + self.status + " · " + type(e).__name__
        finally:
            p.digits = ""
            if lp.current(p.c) == call:
                lp.terminate(p.c)

    async def loop(self):
        self.connect()
        while True:
            await asyncio.sleep(0.02)
            self.touched = now = time.monotonic()
            if not self.p:
                continue
            p = self.p
            lp.iterate(p.c)
            if self.registered() == 4 and now >= self.retry:
                self.retry = now + self.backoff
                self.backoff = min(600, self.backoff * 2)
                lp.setval("core_refresh_registers")(p.c)
            elif self.registered() == 2:
                self.backoff = 15
            call = lp.current(p.c)
            if not call:
                if self.job:
                    # A remote BYE cancels talk() before it can set a final status.
                    # Preserve results from calls that already finished on their own.
                    if not self.job.done() or self.job.cancelled():
                        self.status = "Beendet"
                    self.job.cancel()
                    await asyncio.gather(self.job, return_exceptions=True)
                    self.job = None
                if self.active or self.pending:
                    if not self.active:
                        self.status = "Kein Gespräch zustande gekommen"
                    self.pending = None
                    self.active = False
                    self.ringing = self.until = 0
                    p.digits = ""
                    p.skip = False
                    p.audio.unlink(missing_ok=True)
                    p.out.unlink(missing_ok=True)
                continue
            st = lp.state(call)
            if st == 1:
                if (
                    self.pending
                    or self.timer
                    or not self.cfg["auto"]
                    or (self.cfg["mode"] != "echo" and not self.unlocked())
                    or not self.allowed(p.remote(call))
                ):
                    lp.terminate(p.c)
                    continue
                self.pending = (self.cfg["mode"] == "echo", "", "conversation")
                self.ringing = now + 35
                lp.accept(call)
            elif st == 8 and not self.job:
                if not self.pending or not self.allowed(p.remote(call)):
                    lp.terminate(p.c)
                    continue
                self.active = True
                self.until = now + 240
                self.job = asyncio.create_task(self.talk(call, *self.pending))
            if (self.active and now > self.until) or (
                not self.active and self.ringing and now > self.ringing
            ):
                self.stop()


station = Station()


async def endpoint(req):
    s = station
    action = req.match_info["action"]
    if action == "state":
        return web.json_response(
            dict(
                status=s.status,
                registration=s.registered(),
                due=s.due,
                busy=s.busy(),
                saved=[k for k in SECRET if s.cfg[k]],
                config={k: v for k, v in s.cfg.items() if k not in SECRET},
            )
        )
    if action == "pipes":
        try:
            return web.json_response(await brain.pipelines())
        except Exception:
            raise web.HTTPServiceUnavailable
    if req.method != "POST" or req.headers.get("X-Tau") != "1":
        raise web.HTTPForbidden
    try:
        body = await req.json()
        if action == "stop":
            s.stop()
        elif action == "save" and not s.busy():
            cfg = validate(body, s.cfg)
            tmp = DATA.with_suffix(".tmp")
            tmp.write_text(json.dumps(cfg))
            tmp.replace(DATA)
            reconnect = (
                not s.p
                or s.registered() != 2
                or any(cfg[k] != s.cfg[k] for k in ("user", "password"))
            )
            s.cfg = cfg
            if reconnect:
                s.connect()
        elif action == "dial" and not s.busy():
            delay = int(body["delay"])
            if (
                type(body["echo"]) != bool
                or not 0 <= delay <= 3600
                or not s.allowed(body["user"] + "@" + DOMAIN)
            ):
                raise ValueError
            if not body["echo"] and not s.unlocked():
                raise web.HTTPBadRequest(text="Gesprächsmodus noch nicht eingerichtet.")
            message, after = (
                ("", "conversation") if body["echo"] else call_options(body)
            )
            if delay:
                s.timer = asyncio.create_task(
                    s.later(body["user"], delay, body["echo"], message, after)
                )
            else:
                s.dial(body["user"], body["echo"], message, after)
        else:
            raise ValueError
    except (ValueError, TypeError, KeyError):
        raise web.HTTPBadRequest
    return web.json_response({"ok": True})


def call_options(body):
    message = body.get("message", "")
    after = body.get(
        "after", "conversation" if body.get("conversation", True) else "hangup"
    )
    if (
        after not in ("conversation", "wait", "hangup")
        or not isinstance(message, str)
        or len(message) > 600
    ):
        raise web.HTTPBadRequest(text="Ungültiger Modus oder Nachricht zu lang.")
    if after == "hangup" and not message.strip():
        raise web.HTTPBadRequest(text="Für die Ansage fehlt der Text.")
    return message.strip(), after


async def automation(req):
    s = station
    if not s.cfg["key"] or not hmac.compare_digest(
        req.headers.get("Authorization", ""), "Bearer " + s.cfg["key"]
    ):
        raise web.HTTPForbidden
    if req.path == "/contacts":
        return web.json_response(s.options())
    if req.method == "GET":
        return web.json_response(
            dict(status=s.status, busy=s.busy(), registered=s.registered() == 2)
        )
    body = await req.json()
    if req.path == "/stop":
        s.stop()
    else:
        try:
            user = s.resolve(body["contact"])
            message, after = call_options(body)
            if not s.unlocked():
                raise web.HTTPConflict(
                    text="Zuerst Assist oder TRC mit Sprachpipeline auswählen."
                )
            if s.busy():
                raise web.HTTPConflict(text="Leitung belegt.")
            if s.registered() != 2:
                raise web.HTTPConflict(text="SIP ist nicht registriert.")
            s.dial(user, False, message.strip(), after)
        except (ValueError, TypeError, KeyError):
            raise web.HTTPConflict
    return web.json_response({"ok": True})


async def run():
    os.umask(0o077)
    DATA.parent.mkdir(exist_ok=True)

    async def health(req):
        return web.Response(
            status=200 if time.monotonic() - station.touched < 20 else 503
        )

    async def index(req):
        return web.FileResponse(Path(__file__).with_name("index.html"))

    @web.middleware
    async def ingress(request, handler):
        if request.remote != "172.30.32.2":
            raise web.HTTPForbidden
        response = await handler(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    ui = web.Application(middlewares=[ingress])
    ui.router.add_get("/", index)
    ui.router.add_route("*", "/{action}", endpoint)
    internal = web.Application()
    internal.router.add_get("/health", health)
    internal.router.add_get("/status", automation)
    internal.router.add_get("/contacts", automation)
    for path in ["/call", "/stop"]:
        internal.router.add_post(path, automation)
    for app, port in [(ui, 8099), (internal, 8098)]:
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        await web.TCPSite(runner, "0.0.0.0", port).start()
    await station.loop()


if __name__ == "__main__":
    lp.api("core_disable_logs", None)()
    asyncio.run(run())
