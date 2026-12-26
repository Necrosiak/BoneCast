#!/usr/bin/env python3
"""Relais de la webcam (BoneCast #29).

ffmpeg lisait la caméra lui-même : un faux contact USB suffisait à la perdre
jusqu'au live suivant, car elle revient sous un autre nom (/dev/video0 →
/dev/video1). Ce processus se place entre les deux. Il lit la caméra, la
retrouve quand elle revient, et donne toujours une image au live, qui n'est
donc jamais interrompu.

Chaque image part dès qu'elle arrive et ffmpeg la date à la réception, comme
quand il lisait la caméra : mesuré au banc, 0,1 s de retard sur le jeu, contre
0,2 s avec des images datées par leur rang. Si la caméra tarde, la dernière image
est répétée pour que le live n'attende jamais.

État, une ligne sur stderr : @ready, @lost, @back <nom>. Le plugin masque la
webcam tant qu'elle manque.

Zoom (#38) : le centre de l'image de la caméra est recadré avant d'être mis à
la taille de l'incrustation, qui ne change donc pas. Pendant le live, SIGUSR1
relit le zoom dans --zoom-file et rouvre la caméra ; la dernière image reste à
l'antenne pendant ce temps.
"""
import argparse
import ctypes
import os
import select
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

FPS = 30
STALL_S = 5.0                 # caméra branchée mais muette : on la rouvre
RETRY_S = 2.0
REPEAT_S = 1.5 / FPS          # sans nouvelle image, on répète la dernière
READY_S = 3.0                 # au-delà, le live démarre sans attendre la caméra
ZOOMS = (100, 125, 150, 200, 250, 300)  # en % ; 100 = image entière


def clean_zoom(z):
    try:
        z = int(z)
    except (TypeError, ValueError):
        return 100
    return z if z in ZOOMS else 100


def read_zoom(path):
    try:
        with open(path, encoding="utf-8") as f:
            return clean_zoom(f.read().strip())
    except (OSError, TypeError):
        return 100


def find_webcam(prefer="", base="/sys/class/video4linux"):
    """Première vraie caméra V4L2 (ou celle nommée `prefer`) : nœud d'image
    (index 0, pas celui des métadonnées) d'un périphérique matériel. Les caméras
    virtuelles (v4l2loopback, OBS) sont écartées. {"dev", "name"} ou None."""
    try:
        nodes = sorted(Path(base).glob("video*"), key=lambda q: int(q.name[5:] or 0))
    except (OSError, ValueError):
        return None
    first = None
    for n in nodes:
        try:
            if (n / "index").read_text().strip() != "0":
                continue
            name = (n / "name").read_text().strip()
            drv = os.path.realpath(n / "device" / "driver")
        except OSError:
            continue
        if "loopback" in name.lower() or "loopback" in drv or "virtual" in name.lower():
            continue
        dev = f"/dev/{n.name}"
        if os.path.exists(dev) and os.access(dev, os.R_OK | os.W_OK):
            cam = {"dev": dev, "name": name}
            if not prefer or name == prefer:
                return cam
            first = first or cam
    return first


def list_args(dev):
    return ["ffmpeg", "-hide_banner", "-f", "v4l2", "-list_formats", "all", "-i", dev]


def webcam_mode(listing, want_w):
    """Choisit format et taille dans la liste de ffmpeg (-list_formats all) :
    MJPEG de préférence (léger sur l'USB), la plus petite taille au moins
    aussi large que l'incrustation, sinon la plus grande. Le 16:9 passe
    avant le 4:3 quand la caméra sait faire les deux."""
    modes = {}
    for line in listing.splitlines():
        if ":" not in line or ("Compressed" not in line and "Raw" not in line):
            continue
        parts = [x.strip() for x in line.split(":")]
        fmt = parts[1] if len(parts) > 1 else ""
        sizes = []
        for tok in parts[-1].split():
            try:
                a, b = tok.split("x")
                sizes.append((int(a), int(b)))
            except ValueError:
                pass
        if fmt and sizes:
            modes[fmt] = sizes
    for fmt in ("mjpeg", "yuyv422"):
        sizes = sorted(modes.get(fmt) or [])
        if not sizes:
            continue
        # 16:9 d'abord (comme l'image du jeu), sinon ce que la caméra propose.
        wide = [z for z in sizes if abs(z[0] / z[1] - 16 / 9) < 0.05]
        sizes = wide or sizes
        big = [z for z in sizes if z[0] >= want_w]
        return fmt, (big[0] if big else sizes[-1])
    return None


def probe(dev, want_w):
    try:
        r = subprocess.run(list_args(dev), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return webcam_mode(r.stderr.decode(errors="replace"), want_w)


def zoom_filter(zoom):
    """Recadrage centré, aux proportions de la caméra, en tailles paires."""
    zoom = clean_zoom(zoom)
    if zoom == 100:
        return ""
    return f"crop=trunc(iw*100/{zoom}/2)*2:trunc(ih*100/{zoom}/2)*2,"


def capture_args(dev, fmt, size, out, zoom=100):
    """#29 : sans cadence demandée, la caméra garde celle de son pilote, parfois
    3 à 8 images/s. Une cadence qu'elle ne sait pas tenir n'est pas une erreur :
    le pilote prend la plus proche. Une autre caméra, d'un autre format, est
    centrée dans l'image prévue au départ du live."""
    w, h = out
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
            "-f", "v4l2", "-input_format", fmt, "-video_size", f"{size[0]}x{size[1]}",
            "-framerate", str(FPS), "-i", dev, "-an", "-vf",
            f"{zoom_filter(zoom)}scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2:out_range=tv,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,format=yuyv422",
            "-fps_mode", "passthrough", "-f", "rawvideo", "pipe:1"]


def _die_with_parent():
    try:
        ctypes.CDLL(None).prctl(1, signal.SIGKILL)      # PR_SET_PDEATHSIG
    except Exception:
        pass


class Relay:
    def __init__(self, out, cam, mode, say, zoom=100, zoom_file=None):
        self.out, self.cam, self.mode, self.say = out, cam, mode, say
        self.zoom, self.zoom_file = clean_zoom(zoom), zoom_file
        self.reopen = False
        self.size = out[0] * out[1] * 2
        self.frame = b"\x10\x80" * (self.size // 2)     # noir
        self.ready = threading.Event()
        self.fresh = threading.Event()
        self.lost = False
        self.proc = None

    def set_lost(self):
        if not self.lost:
            self.lost = True
            self.say("@lost")

    def capture(self):
        """Lit la caméra jusqu'à ce qu'elle décroche. Nombre d'images lues."""
        self.proc = p = subprocess.Popen(
            capture_args(self.cam["dev"], *self.mode, self.out, self.zoom), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, bufsize=0, preexec_fn=_die_with_parent)
        n, buf = 0, bytearray(self.size)
        try:
            while True:
                got = 0
                while got < self.size:
                    if not select.select([p.stdout], [], [], STALL_S)[0]:
                        self.say(f"caméra muette depuis {STALL_S:.0f} s, on la rouvre")
                        return n
                    k = p.stdout.readinto(memoryview(buf)[got:])
                    if not k:
                        return n
                    got += k
                self.frame = bytes(buf)
                self.fresh.set()
                n += 1
                if n == 1:
                    if self.reopen:
                        self.reopen = False
                    elif self.lost:
                        self.lost = False
                        self.say(f"@back {self.cam['name']} ({self.cam['dev']})")
                    elif not self.ready.is_set():
                        self.say("@ready")
                    self.ready.set()
        finally:
            p.kill()
            p.wait()
            p.stdout.close()

    def camera_loop(self):
        while True:
            if self.cam and self.mode:
                try:
                    self.capture()
                except Exception as e:
                    self.say(f"lecture impossible : {e!r}")
                if self.reopen:
                    continue                            # nouveau zoom : même caméra, tout de suite
                self.set_lost()
            time.sleep(RETRY_S)
            self.cam = find_webcam(self.name)
            self.mode = probe(self.cam["dev"], self.out[0]) if self.cam else None

    def run(self, fd):
        self.name = self.cam["name"]
        threading.Thread(target=self.camera_loop, daemon=True).start()
        if not self.ready.wait(READY_S):
            self.set_lost()
        try:
            while True:
                self.fresh.wait(REPEAT_S)
                self.fresh.clear()
                left = memoryview(self.frame)
                while left:
                    left = left[os.write(fd, left):]
        except OSError:
            pass                                        # live terminé : tuyau fermé
        self.stop()

    def rezoom(self, *_):
        """SIGUSR1 : nouveau zoom lu dans le fichier, la caméra est rouverte."""
        z = read_zoom(self.zoom_file) if self.zoom_file else self.zoom
        if z == self.zoom:
            return
        self.zoom = z
        p = self.proc
        if p is not None and p.poll() is None and not self.lost:
            self.reopen = True
            p.kill()

    def stop(self, *_):
        p = self.proc
        if p is not None and p.poll() is None:
            p.kill()
        os._exit(0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", required=True)
    ap.add_argument("--name", default="")
    ap.add_argument("--format", required=True)
    ap.add_argument("--camera-size", required=True)
    ap.add_argument("--size", required=True)
    ap.add_argument("--zoom", default="100")
    ap.add_argument("--zoom-file", default=None)
    a = ap.parse_args()
    cam_size, out = (tuple(int(v) for v in s.split("x")) for s in (a.camera_size, a.size))
    # Les images partent sur un fd à part : un message égaré ne s'y mêle jamais.
    fd = os.dup(1)
    os.dup2(2, 1)
    os.set_inheritable(fd, False)
    relay = Relay(out, {"dev": a.dev, "name": a.name}, (a.format, cam_size),
                  lambda m: print(m, file=sys.stderr, flush=True),
                  zoom=a.zoom, zoom_file=a.zoom_file)
    signal.signal(signal.SIGTERM, relay.stop)
    signal.signal(signal.SIGUSR1, relay.rezoom)
    relay.run(fd)


if __name__ == "__main__":
    main()
