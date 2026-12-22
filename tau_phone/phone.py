"""Small single-threaded binding for Debian trixie liblinphone 5.3."""

import ctypes as ct
import os, tempfile, wave
from pathlib import Path

P, S, I = ct.c_void_p, ct.c_char_p, ct.c_int
lib = ct.CDLL("liblinphone.so.12")


def api(name, result, *args):
    func = getattr(lib, "linphone_" + name)
    func.argtypes, func.restype = args, result
    return func


def ptr(name, *args):
    return api(name, P, *args)


def setval(name, *args):
    return api(name, None, P, *args)


def integer(name, *args):
    return api(name, I, P, *args)


iterate = setval("core_iterate")
current = ptr("core_get_current_call", P)
state = integer("call_get_state")
accept = integer("call_accept")
terminate = integer("core_terminate_all_calls")
invite = ptr("core_invite", P, S)
reg = integer("proxy_config_get_state")
player = ptr("call_get_player", P)
close = setval("player_close")
openfile = integer("player_open", S)
start = integer("player_start")
params = ptr("call_get_current_params", P)
encryption = integer("call_params_get_media_encryption")
dtmf_type = ct.CFUNCTYPE(None, P, P, I)

# Liblinphone caches data paths across core restarts. Keep the parent alive
# across reconfiguration, in tmpfs only.
_home = tempfile.TemporaryDirectory(dir="/dev/shm")
os.environ["HOME"] = _home.name
(Path(_home.name) / ".local/share/linphone").mkdir(parents=True)


class Phone:
    def __init__(self, port=0):
        self.dir = tempfile.TemporaryDirectory(dir="/dev/shm")
        root = Path(self.dir.name)
        cfg = root / "core.cfg"
        cfg.write_text(
            f"[sip]\nsip_port={port}\nsip_tcp_port=0\nsip_tls_port={0 if port else -1}\n[rtp]\naudio_rtp_port={port + 2000 if port else -1}\n"
        )
        self.c = c = ptr("core_new", P, S, S, P)(None, bytes(cfg), None, None)
        if not c:
            raise RuntimeError("Core")
        self.proxy = None
        self.digits = ""
        self.audio = root / "in.wav"
        self.out = root / "send.wav"
        setval("core_set_use_files", I)(c, 1)
        setval("core_set_record_file", S)(c, bytes(self.audio))
        setval("core_set_max_calls", I)(c, 1)
        setval("core_enable_video_capture", I)(c, 0)
        setval("core_enable_video_display", I)(c, 0)
        integer("core_set_media_encryption", I)(c, 1)
        setval("core_set_media_encryption_mandatory", I)(c, 1)
        setval("core_set_root_ca", S)(c, b"/etc/ssl/certs/ca-certificates.crt")
        setval("core_verify_server_certificates", I)(c, 1)
        setval("core_verify_server_cn", I)(c, 1)
        factory = ptr("factory_get")()
        cb = ptr("factory_create_core_cbs", P)(factory)

        def digit(core, call, code):
            if code == 42:
                self.skip = True
            if 48 <= code <= 57:
                self.digits = (self.digits + chr(code))[-16:]

        self.callback = dtmf_type(digit)
        setval("core_cbs_set_dtmf_received", dtmf_type)(cb, self.callback)
        setval("core_add_callbacks", P)(c, cb)
        setval("core_cbs_unref")(cb)

    def register(self, user, password):
        c = self.c
        domain = b"sip.linphone.org"
        addr = ptr("address_new", S)(b"sip:" + user.encode() + b"@" + domain)
        auth = ptr("auth_info_new", S, S, S, S, S, S)(
            user.encode(), None, password.encode(), None, None, domain
        )
        setval("core_add_auth_info", P)(c, auth)
        setval("auth_info_unref")(auth)
        proxy = ptr("core_create_proxy_config", P)(c)
        if not addr or integer("proxy_config_set_identity_address", P)(proxy, addr):
            raise ValueError("SIP")
        setval("address_unref")(addr)
        server = b"sip:sip.linphone.org;transport=tls"
        if integer("proxy_config_set_server_addr", S)(proxy, server):
            raise ValueError("SIP")
        integer("proxy_config_set_route", S)(proxy, server)
        setval("proxy_config_enable_register", I)(proxy, 1)
        nat = ptr("core_create_nat_policy", P)(c)
        setval("nat_policy_set_stun_server", S)(nat, b"stun.linphone.org")
        for mode in ("stun", "ice"):
            setval("nat_policy_enable_" + mode, I)(nat, 1)
        setval("core_set_nat_policy", P)(c, nat)
        setval("nat_policy_unref")(nat)
        if integer("core_add_proxy_config", P)(c, proxy):
            raise ValueError("SIP")
        setval("core_set_default_proxy_config", P)(c, proxy)
        self.proxy = proxy

    def remote(self, call):
        addr = ptr("call_get_remote_address", P)(call)
        fields = [
            api("address_get_" + key, S, P)(addr) or b""
            for key in ("username", "domain")
        ]
        return b"@".join(fields).decode(errors="replace")

    def speak(self, call, audio):
        p = player(call)
        if not p:
            raise RuntimeError("Player")
        if self.out.exists():
            close(p)
        with wave.open(str(self.out), "wb") as w:
            w.setparams((1, 2, 16000, 0, "NONE", ""))
            w.writeframes(audio)
        if openfile(p, bytes(self.out)) or start(p):
            raise RuntimeError("Audio")
        return len(audio) / 32000

    def shutdown(self):
        terminate(self.c)
        setval("core_stop")(self.c)
        if self.proxy:
            setval("proxy_config_unref")(self.proxy)
        setval("core_unref")(self.c)
        self.dir.cleanup()
        if self.proxy is None:
            return
        for item in (Path(_home.name) / ".local/share/linphone").glob("*"):
            if item.is_file():
                item.unlink()


def rate(call):
    codec = ptr("call_params_get_used_audio_payload_type", P)(params(call))
    if not codec:
        raise RuntimeError("codec")
    return integer("payload_type_get_clock_rate")(codec)
