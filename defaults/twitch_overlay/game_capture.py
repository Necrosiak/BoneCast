"""Capture only the game from gamescope (BoneCast #40).

Since 3.17.2, gamescope draws the overlays (chat, live bar, webcam preview) into
its screen capture. It can send one application alone instead, but GStreamer has
no way to ask for it: the request is a private field of the video format. This is
a small PipeWire client that sends it, with ctypes only (nothing to install)."""
import ctypes as C
import os
import re
import struct
import subprocess
import threading
import time

OVERLAYS_IN_CAPTURE = (3, 17, 2)    # first gamescope that draws them in its capture
STEAM = 769                         # app id of the Steam interface itself

# struct layouts: pipewire/stream.h, spa/buffer/buffer.h
class _Chunk(C.Structure):
    _fields_ = [("offset", C.c_uint32), ("size", C.c_uint32), ("stride", C.c_int32), ("flags", C.c_int32)]


class _Data(C.Structure):
    _fields_ = [("type", C.c_uint32), ("flags", C.c_uint32), ("fd", C.c_int64), ("mapoffset", C.c_uint32),
                ("maxsize", C.c_uint32), ("data", C.c_void_p), ("chunk", C.POINTER(_Chunk))]


class _SpaBuffer(C.Structure):
    _fields_ = [("n_metas", C.c_uint32), ("n_datas", C.c_uint32), ("metas", C.c_void_p), ("datas", C.POINTER(_Data))]


class _PwBuffer(C.Structure):
    _fields_ = [("buffer", C.POINTER(_SpaBuffer))]


_STATE = C.CFUNCTYPE(None, C.c_void_p, C.c_int, C.c_int, C.c_char_p)
_PARAM = C.CFUNCTYPE(None, C.c_void_p, C.c_uint32, C.c_void_p)
_PROCESS = C.CFUNCTYPE(None, C.c_void_p)


class _Events(C.Structure):
    _fields_ = [("version", C.c_uint32), ("destroy", C.c_void_p), ("state_changed", _STATE),
                ("control_info", C.c_void_p), ("io_changed", C.c_void_p), ("param_changed", _PARAM),
                ("add_buffer", C.c_void_p), ("remove_buffer", C.c_void_p), ("process", _PROCESS),
                ("drained", C.c_void_p), ("command", C.c_void_p), ("trigger_done", C.c_void_p)]


# ── The video format, as PipeWire writes it (spa/pod) ──────────────────────
ID, INT, LONG, RECT, FRACTION, OBJECT, CHOICE = 3, 4, 5, 10, 11, 15, 19
PARAM_ENUM_FORMAT, PARAM_FORMAT, OBJECT_FORMAT = 3, 4, 0x40003
BGRX = 8
F_FORMAT, F_SIZE, F_RATE = 0x20001, 0x20003, 0x20004
F_FOCUS_APPID = 0x70001             # gamescope: SPA_FORMAT_VIDEO_gamescope_focus_appid


def _pod(kind, body):
    return struct.pack("<II", len(body), kind) + body + b"\0" * (-len(body) % 8)


def _range(kind, default, low, high):
    return _pod(CHOICE, struct.pack("<IIII", 1, 0, len(default), kind) + default + low + high)


def format_request(appid):
    """BGRx at any size, and only this application (0 = the whole screen)."""
    pair = lambda a, b: struct.pack("<II", a, b)
    props = [(1, _pod(ID, struct.pack("<I", 2))), (2, _pod(ID, struct.pack("<I", 1))),       # raw video
             (F_FORMAT, _pod(ID, struct.pack("<I", BGRX))),
             (F_SIZE, _range(RECT, pair(1280, 720), pair(1, 1), pair(16384, 16384))),
             (F_RATE, _range(FRACTION, pair(0, 1), pair(0, 1), pair(1000, 1))),
             (F_FOCUS_APPID, _pod(LONG, struct.pack("<q", appid)))]
    return _pod(OBJECT, struct.pack("<II", OBJECT_FORMAT, PARAM_ENUM_FORMAT)
                + b"".join(struct.pack("<II", key, 0) + value for key, value in props))


def read_format(raw):
    """{key: value bytes} of a format sent back by PipeWire (choices: the first value)."""
    size, kind = struct.unpack_from("<II", raw)
    out, at, end = {}, 16, 8 + size
    while kind == OBJECT and at + 16 <= end:
        key, _flags, n, t = struct.unpack_from("<IIII", raw, at)
        body = raw[at + 16:at + 16 + n]
        if t == CHOICE:
            body = body[16:16 + struct.unpack_from("<I", body, 8)[0]]
        out[key] = body
        at += 16 + n + (-n % 8)
    return out


def _library():
    pw = C.CDLL("libpipewire-0.3.so.0")
    p, i, u = C.c_void_p, C.c_int, C.c_uint32
    for name, result, args in (
            ("pw_init", None, [p, p]), ("pw_thread_loop_new", p, [C.c_char_p, p]),
            ("pw_thread_loop_get_loop", p, [p]), ("pw_thread_loop_start", i, [p]),
            ("pw_thread_loop_stop", None, [p]), ("pw_thread_loop_destroy", None, [p]),
            ("pw_thread_loop_lock", None, [p]), ("pw_thread_loop_unlock", None, [p]),
            ("pw_properties_new_string", p, [C.c_char_p]),
            ("pw_stream_new_simple", p, [p, C.c_char_p, p, C.POINTER(_Events), p]),
            ("pw_stream_connect", i, [p, i, u, i, C.POINTER(p), u]),
            ("pw_stream_update_params", i, [p, C.POINTER(p), u]),
            ("pw_stream_set_active", i, [p, C.c_bool]), ("pw_stream_disconnect", i, [p]),
            ("pw_stream_destroy", None, [p]),
            ("pw_stream_dequeue_buffer", C.POINTER(_PwBuffer), [p]),
            ("pw_stream_queue_buffer", i, [p, C.POINTER(_PwBuffer)])):
        f = getattr(pw, name)
        f.restype, f.argtypes = result, args
    pw.pw_init(None, None)
    return pw


class GameCapture:
    """on_frame(bytes, width, height, stride) for each picture, on PipeWire's thread."""

    def __init__(self, target, appid, on_frame, on_error=lambda text: None, log=lambda text: None, max_fps=0):
        self.appid, self.on_frame, self.on_error, self.log = appid, on_frame, on_error, log
        # A game can run much faster than the live: do not copy pictures nobody will see.
        self._gap, self._next = (0.8 / max_fps if max_fps else 0), 0.0
        self.size = None
        self._closed = False
        self.pw = pw = _library()
        # Kept alive here: PipeWire only holds pointers to them.
        self._events = _Events(version=2, state_changed=_STATE(self._state),
                               param_changed=_PARAM(self._param), process=_PROCESS(self._process))
        self.loop = pw.pw_thread_loop_new(b"bonecast-game", None)
        props = pw.pw_properties_new_string(
            f"media.type=Video media.category=Capture media.role=Screen target.object={target} "
            "node.dont-reconnect=true".encode())
        pw.pw_thread_loop_lock(self.loop)
        try:
            self.stream = pw.pw_stream_new_simple(pw.pw_thread_loop_get_loop(self.loop), b"bonecast-game",
                                                  props, C.byref(self._events), None)
            # AUTOCONNECT | MAP_BUFFERS | DONT_RECONNECT: another source is never taken instead.
            rc = pw.pw_stream_connect(self.stream, 0, 0xFFFFFFFF, 1 | 4 | 128, *self._request())
        finally:
            pw.pw_thread_loop_unlock(self.loop)
        if rc < 0:
            raise OSError(-rc, "pw_stream_connect")
        pw.pw_thread_loop_start(self.loop)

    def _request(self):
        self._pod = C.create_string_buffer(format_request(self.appid))
        self._params = (C.c_void_p * 1)(C.addressof(self._pod))
        return self._params, 1

    def show(self, appid):
        """Another game came to the front."""
        if appid == self.appid or self._closed:
            return
        self.appid = appid
        self.pw.pw_thread_loop_lock(self.loop)
        try:
            self.pw.pw_stream_update_params(self.stream, *self._request())
        finally:
            self.pw.pw_thread_loop_unlock(self.loop)

    def close(self):
        """gamescope can crash if a client leaves while it draws a picture: pause first."""
        if self._closed:
            return
        self._closed = True
        pw = self.pw
        pw.pw_thread_loop_lock(self.loop)
        pw.pw_stream_set_active(self.stream, False)
        pw.pw_thread_loop_unlock(self.loop)
        time.sleep(0.3)
        pw.pw_thread_loop_lock(self.loop)
        pw.pw_stream_disconnect(self.stream)
        pw.pw_stream_destroy(self.stream)
        pw.pw_thread_loop_unlock(self.loop)
        pw.pw_thread_loop_stop(self.loop)
        pw.pw_thread_loop_destroy(self.loop)

    # ── called by PipeWire ──
    def _state(self, _data, old, new, error):
        self.log(f"state {old} -> {new} {(error or b'').decode('utf-8', 'replace')}")
        if (new == -1 or (new == 0 and old > 0)) and not self._closed:
            self.on_error((error or b"disconnected").decode("utf-8", "replace"))

    def _param(self, _data, kind, param):
        if kind != PARAM_FORMAT or not param:
            return
        size = struct.unpack("<I", C.string_at(param, 4))[0]
        found = read_format(C.string_at(param, 8 + size))
        self.size = struct.unpack("<II", found[F_SIZE])
        appid = found.get(F_FOCUS_APPID)
        self.log(f"format {self.size} appid {struct.unpack('<q', appid)[0] if appid else None}")

    def _process(self, _data):
        newest = None
        while True:                                    # only the latest picture
            b = self.pw.pw_stream_dequeue_buffer(self.stream)
            if not b:
                break
            if newest:
                self.pw.pw_stream_queue_buffer(self.stream, newest)
            newest = b
        if not newest:
            return
        now = time.monotonic()
        if now < self._next:
            self.pw.pw_stream_queue_buffer(self.stream, newest)
            return
        self._next = now + self._gap
        frame = None
        try:
            d = newest.contents.buffer.contents.datas[0]
            chunk = d.chunk.contents
            if d.data and self.size and not chunk.flags & 1:
                width, height = self.size
                stride = chunk.stride or width * 4
                n = min(chunk.size or d.maxsize, d.maxsize - chunk.offset)
                if n >= stride * height:
                    frame = C.string_at(d.data + chunk.offset, stride * height), width, height, stride
        finally:
            self.pw.pw_stream_queue_buffer(self.stream, newest)
        if frame and not self._closed:
            self.on_frame(*frame)


# ── When to use it, and for which application ──────────────────────────────

def overlays_in_capture(version=None):
    """Does this gamescope draw the overlays in its capture? BONECAST_GAME_ONLY=0/1 decides by hand."""
    forced = os.environ.get("BONECAST_GAME_ONLY")
    if forced in ("0", "1"):
        return forced == "1"
    if version is None:
        try:
            r = subprocess.run(["gamescope", "--version"], capture_output=True, text=True, timeout=5)
            version = r.stdout + r.stderr
        except (OSError, subprocess.SubprocessError):
            return False
    found = re.search(r"version v?(\d+)\.(\d+)(?:\.(\d+))?", version)
    return bool(found) and tuple(int(n or 0) for n in found.groups()) >= OVERLAYS_IN_CAPTURE


class FocusedApp:
    """The application gamescope shows, from its X property. `read()` gives its id or 0."""

    def __init__(self, display=b":0"):
        x = self.x = C.CDLL("libX11.so.6")
        p, i, l, ul = C.c_void_p, C.c_int, C.c_long, C.c_ulong
        for name, result, args in (
                ("XOpenDisplay", p, [C.c_char_p]), ("XDefaultRootWindow", ul, [p]),
                ("XInternAtom", ul, [p, C.c_char_p, i]), ("XFree", i, [p]),
                ("XGetWindowProperty", i, [p, ul, ul, l, l, i, ul, C.POINTER(ul), C.POINTER(i),
                                           C.POINTER(ul), C.POINTER(ul), C.POINTER(p)])):
            f = getattr(x, name)
            f.restype, f.argtypes = result, args
        self.d = x.XOpenDisplay(display)
        if not self.d:
            raise OSError("no X display")
        self.root = x.XDefaultRootWindow(self.d)
        # _GFX: the application whose picture is shown. The other one follows the
        # buttons: it names Steam as soon as its menu opens over the game.
        self.atoms = [x.XInternAtom(self.d, name, 0) for name in (b"GAMESCOPE_FOCUSED_APP_GFX", b"GAMESCOPE_FOCUSED_APP")]

    def read(self):
        return next(filter(None, map(self._number, self.atoms)), 0)

    def _number(self, atom):
        kind, fmt, n, left, data = C.c_ulong(), C.c_int(), C.c_ulong(), C.c_ulong(), C.c_void_p()
        rc = self.x.XGetWindowProperty(self.d, self.root, atom, 0, 1, 0, 6, C.byref(kind), C.byref(fmt),
                                       C.byref(n), C.byref(left), C.byref(data))
        try:
            return C.cast(data, C.POINTER(C.c_ulong))[0] & 0xFFFFFFFF if rc == 0 and n.value and data else 0
        finally:
            if data:
                self.x.XFree(data)
