#!/usr/bin/env python3
"""PNG avatar (PNGtuber) for the stream (BoneCast #18).

Takes the place of cam_relay.py in the live: same pipe, same position and size
settings, but the picture is one of 2 to 4 PNG files, chosen from the level of
the microphone. Frames are RGBA, already at their final size, so FFmpeg only
has to blend them. The images are decoded once, at the start.

State file (JSON, read again when it changes):
  source     PulseAudio source to listen to
  muted      the viewers can't hear the microphone: the avatar stays quiet
  threshold  level (dBFS) above which the avatar talks

One line on stderr, "@ready", tells the plugin that frames are coming.
"""
import argparse
import array
import ctypes
import json
import math
import os
import random
import signal
import struct
import subprocess
import sys
import threading
import time

FPS = 30
SLOTS = ("idle", "talk", "idle_blink", "talk_blink")
RATE = 16000
CHUNK = RATE // 50 * 2          # 20 ms, 16 bits, mono
HOLD_S = 0.22                   # keeps talking between two syllables
BLINK_S = 0.14
BLINK_EVERY = (2.5, 6.0)
RETRY_S = 2.0
MAX_SIDE = 8192


def png_size(path):
    """(width, height) of a PNG file, or None if it isn't one."""
    try:
        with open(path, "rb") as f:
            head = f.read(24)
    except OSError:
        return None
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    w, h = struct.unpack(">II", head[16:24])
    return (w, h) if 0 < w <= MAX_SIDE and 0 < h <= MAX_SIDE else None


def box(image, cap, size):
    """Even size of the avatar in the picture. `size` is a share of the width,
    like the webcam; a tall image is limited by its height instead, otherwise a
    full-length character would cover the screen from top to bottom."""
    (iw, ih), (cw, ch) = image, cap
    k = min(cw * size / 100 / iw, ch * min(0.9, size / 50) / ih)
    return max(2, int(iw * k) & ~1), max(2, int(ih * k) & ~1)


def level_db(data):
    """RMS level of 16-bit samples, in dBFS (-100 = silence)."""
    s = array.array("h")
    s.frombytes(data[:len(data) // 2 * 2])
    if not s:
        return -100.0
    rms = math.sqrt(sum(v * v for v in s) / len(s)) / 32768
    return 20 * math.log10(rms) if rms > 1e-5 else -100.0


def pick(slots, talking, blinking):
    """Best available image; a missing one falls back to the closest."""
    order = {(False, False): ("idle",),
             (True, False): ("talk", "idle"),
             (False, True): ("idle_blink", "idle"),
             (True, True): ("talk_blink", "talk", "idle")}[(bool(talking), bool(blinking))]
    return next((s for s in order if s in slots), "idle")


def decode(path, size):
    """PNG → RGBA of exactly `size`, proportions kept, resting on the bottom."""
    w, h = size
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-i", path,
         "-frames:v", "1", "-vf",
         f"format=rgba,scale={w}:{h}:force_original_aspect_ratio=decrease,"
         f"pad={w}:{h}:(ow-iw)/2:oh-ih:color=black@0,format=rgba",
         "-f", "rawvideo", "pipe:1"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=20)
    if len(r.stdout) != w * h * 4:
        raise ValueError(f"{os.path.basename(path)}: unreadable image")
    return r.stdout


def _die_with_parent():
    try:
        ctypes.CDLL(None).prctl(1, signal.SIGKILL)      # PR_SET_PDEATHSIG
    except Exception:
        pass


class Mic:
    """Listens to the microphone; `talking(now)` is true while it is loud enough."""

    def __init__(self, state_path, say):
        self.path, self.say = state_path, say
        self.state, self.mtime = {}, 0
        self.until = 0.0
        self.proc = None
        self.source = None

    def read_state(self):
        try:
            m = os.stat(self.path).st_mtime_ns
            if m != self.mtime:
                with open(self.path, encoding="utf-8") as f:
                    self.state = json.load(f)
                self.mtime = m
        except (OSError, ValueError):
            pass

    def talking(self, now):
        return not self.state.get("muted") and now < self.until

    def feed(self, data, now):
        if level_db(data) >= float(self.state.get("threshold", -38)):
            self.until = now + HOLD_S

    def watch(self):
        """Another microphone was chosen during the live: listen to that one."""
        self.read_state()
        p = self.proc
        if p is not None and self.state.get("source") != self.source and p.poll() is None:
            p.kill()

    def loop(self):
        while True:
            self.source = self.state.get("source")
            # Nothing is recorded while the viewers can't hear the microphone.
            if self.source and not self.state.get("muted"):
                try:
                    self.listen()
                except Exception as e:
                    self.say(f"microphone: {e!r}")
            time.sleep(RETRY_S if not self.state.get("muted") else 0.2)

    def listen(self):
        self.proc = p = subprocess.Popen(
            ["parec", "-d", self.source, "--raw", "--format=s16le", f"--rate={RATE}",
             "--channels=1", "--latency-msec=20"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, preexec_fn=_die_with_parent)
        try:
            while not self.state.get("muted"):
                data = p.stdout.read(CHUNK)
                if not data:
                    return
                self.feed(data, time.monotonic())
        finally:
            p.kill()
            p.wait()
            p.stdout.close()
            self.proc = None


def run(fd, frames, mic, say, ticks=None):
    """Writes FPS frames a second, forever (or `ticks` frames, for the tests)."""
    say("@ready")
    nxt = time.monotonic()
    blink_at = nxt + random.uniform(*BLINK_EVERY)
    n = 0
    while ticks is None or n < ticks:
        now = time.monotonic()
        if n % 8 == 0:
            mic.watch()
        if now >= blink_at + BLINK_S:
            blink_at = now + random.uniform(*BLINK_EVERY)
        left = memoryview(frames[pick(frames, mic.talking(now), now >= blink_at)])
        while left:
            left = left[os.write(fd, left):]
        n += 1
        nxt += 1 / FPS
        wait = nxt - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        elif wait < -1:
            nxt = time.monotonic()                      # the live was paused


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", required=True)
    ap.add_argument("--state", required=True)
    for s in SLOTS:
        ap.add_argument("--" + s.replace("_", "-"), default="")
    a = ap.parse_args()
    size = tuple(int(v) for v in a.size.split("x"))
    # Frames go out on their own descriptor: a stray message never mixes in.
    fd = os.dup(1)
    os.dup2(2, 1)
    os.set_inheritable(fd, False)

    def say(m):
        print(m, file=sys.stderr, flush=True)
    frames = {}
    for s in SLOTS:
        path = getattr(a, s)
        if path:
            try:
                frames[s] = decode(path, size)
            except Exception as e:
                say(f"{s}: {e}")
    if "idle" not in frames:
        raise SystemExit("no idle image")
    mic = Mic(a.state, say)
    mic.read_state()

    def bye(*_):
        p = mic.proc
        if p is not None and p.poll() is None:
            p.kill()
        os._exit(0)
    signal.signal(signal.SIGTERM, bye)
    threading.Thread(target=mic.loop, daemon=True).start()
    try:
        run(fd, frames, mic, say)
    except OSError:
        pass                                            # the live ended: pipe closed
    bye()


if __name__ == "__main__":
    main()
