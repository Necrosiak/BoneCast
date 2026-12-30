#!/usr/bin/env python
# BoneCast : lancé avec --stdout, ce feeder écrit ses images brutes (YUY2
# WxH@fps, `--size WxH`, 1280x720 par défaut) sur sa sortie standard, reliée par un tuyau à l'entrée de ffmpeg.
# Plus de /dev/video42 : le module v4l2loopback n'est pas chargé sur SteamOS
# (BoneCast #1, Steam Deck OLED) et le charger exige sudo. L'écran pause (BRB)
# est alors fabriqué ici : SIGUSR1 = pause, SIGUSR2 = retour au jeu.
#
# Mode historique (sans --stdout) : feeder « webcam virtuelle » : capture l'écran gamescope (node PipeWire direct —
# le SEUL chemin qui marche en mode jeu, gamescope n'ayant pas de portail) et le
# pousse dans /dev/video42 (v4l2loopback "Steamcord Screen"). Discord l'utilise
# ensuite comme CAMÉRA (getUserMedia), ce qui contourne entièrement le partage
# d'écran Go Live (portail → écran noir en gamescope).
#
# Tourne comme sous-process (stdout/stderr capturés par stream_watcher → préfixe
# [gstcam] au journal Steamcord). Boucle de reconnexion : le node gamescope
# n'existe que pendant le jeu et change d'id → on le re-cherche tant qu'absent.

import fcntl
import os
import signal
import struct
import sys
import threading
import time
import json
import logging
from subprocess import getoutput, run, TimeoutExpired
from gi import require_version  # type: ignore

STDOUT_MODE = "--stdout" in sys.argv
PROBE_MODE = "--probe-size" in sys.argv
# BoneCast #17 : avec la webcam, ffmpeg horodate l'image du jeu par son rang
# (rang / cadence) et non plus à la lecture. Le métronome doit alors écrire
# EXACTEMENT FPS images par seconde de temps réel : en retard, il rattrape
# au lieu de sauter des images, sinon l'image prendrait de l'avance sur le son.
STEADY_MODE = "--steady" in sys.argv   # affiche la taille native de l'écran jeu, puis quitte
# #29: the catch-up used to stop at 1 s. When FFmpeg stopped reading for
# longer (1.2 to 14 s measured at the start of a live), the game picture
# stayed that far behind the webcam for the whole live, and the webcam frames
# had to wait for it: about 1 fps, in bursts. Measured on a test bench: a 2 s
# gap without catch-up left 22 webcam changes in 25 s, 341 with it.
STEADY_CATCHUP_MAX = 15.0
OUT_FD = None
if STDOUT_MODE:
    # La sortie standard ne transporte plus que des images : on la garde sur un
    # fd à part et on renvoie le fd 1 vers stderr, pour qu'un print ou un
    # message de bibliothèque ne puisse jamais s'intercaler dans une image.
    OUT_FD = os.dup(1)
    os.dup2(2, 1)
logging.basicConfig(level=logging.INFO, stream=sys.stderr if (STDOUT_MODE or PROBE_MODE) else sys.stdout,
                    format="%(levelname)s %(name)s: %(message)s", force=True)
log = logging.getLogger("screencam")

require_version("Gst", "1.0")
from gi.repository import Gst, GLib  # type: ignore

# BoneCast #40: with a recent gamescope, capture the game alone (see game_capture.py).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "twitch_overlay"))
try:
    import game_capture
except ImportError as e:
    game_capture = None
    log.warning(f"game-only capture unavailable: {e!r}")

DEVICE = "/dev/video42"
# Discord/Chromium aime un format simple et borné. YUY2 720p30 = sûr.
WIDTH, HEIGHT = 1280, 720   # mode webcam virtuelle : toujours 720p ; en mode tuyau, voir --size


def _arg_fps(default=30):
    """Cadence demandée par le backend (`--fps 60`). Avant, le feeder était figé
    à 30 i/s : le réglage « 60 fps » ne faisait que DOUBLER chaque image côté
    ffmpeg (60 fps affichés, 30 fps réels). Borné à 10-60."""
    try:
        v = int(sys.argv[sys.argv.index("--fps") + 1])
    except (ValueError, IndexError):
        return default
    return max(10, min(60, v))


FPS = _arg_fps()


def _arg_size(default=(1280, 720)):
    """Taille de capture demandée par le backend (`--size 1280x800`), pour que le
    flux soit capturé À la résolution choisie (720p = 1280x720, 800p = 1280x800,
    source = taille native) au lieu d'être toujours réduit à 1280x720 puis
    remis à l'échelle par ffmpeg. Dimensions paires (YUY2), bornées."""
    try:
        w, h = sys.argv[sys.argv.index("--size") + 1].lower().split("x")
        w, h = int(w) & ~1, int(h) & ~1
    except (ValueError, IndexError):
        return default
    if not (160 <= w <= 3840 and 120 <= h <= 2160):
        return default
    return w, h


if STDOUT_MODE:
    WIDTH, HEIGHT = _arg_size()

# Crop to 16:9 (`--crop-16-9`): equal top/bottom strips are removed from a
# captured frame taller than 16:9 (1280x800 -> 1280x720) before it is scaled.
CROP_16_9 = STDOUT_MODE and "--crop-16-9" in sys.argv

# --- Écriture write() dans le loopback (remplace v4l2sink MMAP + keepalive) ---
# v4l2loopback n'accepte qu'UN SEUL lecteur en streaming : l'ancien lecteur
# « keepalive » occupait cette place → Discord recevait NotReadableError
# (« Could not start video source ») en ouvrant la caméra → self_video annoncé
# au gateway mais AUCUNE frame envoyée = écran vide chez les autres (prouvé via
# CDP le 02/07). En sortie write() (comme ffmpeg/OBS), le writer n'a besoin
# d'AUCUN lecteur pour survivre ET le device s'annonce CAPTURE (exclusive_caps)
# tant qu'on le tient ouvert → Discord devient le lecteur unique. NB : gst
# v4l2sink io-mode=rw ne déclenche PAS le flip CAPTURE, d'où le S_FMT manuel.
VIDIOC_S_FMT = 0xC0D05605  # _IOWR('V', 5, struct v4l2_format), x86_64
V4L2_BUF_TYPE_VIDEO_OUTPUT = 2
V4L2_FIELD_NONE = 1
FOURCC_YUYV = 0x56595559


def open_device_out():
    """Ouvre DEVICE en écriture et déclare le format de sortie (YUYV WxH).
    Renvoie le fd ; chaque os.write() d'une frame complète = 1 frame publiée."""
    fd = os.open(DEVICE, os.O_RDWR)
    pix = struct.pack("<12I", WIDTH, HEIGHT, FOURCC_YUYV, V4L2_FIELD_NONE,
                      WIDTH * 2, WIDTH * 2 * HEIGHT, 8, 0, 0, 0, 0, 0)
    fmt = bytearray(struct.pack("<I4x", V4L2_BUF_TYPE_VIDEO_OUTPUT) + pix)
    fmt += b"\x00" * (208 - len(fmt))  # sizeof(struct v4l2_format) = 208
    try:
        fcntl.ioctl(fd, VIDIOC_S_FMT, fmt)
    except OSError:
        os.close(fd)
        raise
    return fd


# ── Sortie tuyau + écran pause (mode --stdout) ─────────────────────────────
_write_lock = threading.Lock()   # une image entière à la fois (pause vs capture)
BRB = {"on": False, "frame": None}
CUR = {"pipe": None, "game": None}  # capture en cours (pour l'arrêt propre)
_exiting = threading.Event()

# ── Chien de garde de la capture ───────────────────────────────────────────
# Changement de jeu : le pipeline PipeWire peut rester « PLAYING » sans plus
# recevoir une seule image, sans erreur ni EOS (mesuré le 30/09 : 54 s sans
# image, rien dans le journal). Le métronome répétait alors la dernière image
# → image figée sur le live. On surveille donc l'arrivée des images et on
# reconstruit la capture quand elle s'arrête.
# Journal du 01/10 : sur le MÊME node, la capture se fige toutes les 1-2 min et
# repart à 30 i/s dès qu'on la reconnecte → la relance rapide est la bonne
# réponse, et 12 s de silence avant de réagir, c'était trop. Réglable à la main
# (ex. BONECAST_STALL_S=8) si un écran immobile provoque trop de relances.
STALL_NODE_S = 2.0      # silence + le node gamescope a changé → on relance de suite
STALL_SAME_S = float(os.environ.get("BONECAST_STALL_S", "5"))  # même node → relance (puis délai doublé)
STALL_MAX_S = 120.0     # plafond du délai : écran immobile = gamescope n'envoie rien
HEALTHY_FRAMES = 60     # images reçues d'affilée pour juger la capture saine
# Changement de format de la source sans événement de caps (jeu changé) : on
# reconstruit la capture tout de suite. Après MAX_BAD_RESTARTS relances de suite
# sans amélioration, on laisse la règle de repli (« trust ») prendre le relais.
MAX_BAD_RESTARTS = 2
BAD_RESTARTS = {"n": 0}
CAP = {"live": False, "gen": 0, "loop": None, "node": None, "backend": None,
       "start": 0.0, "last": 0.0, "count": 0}
_cap_lock = threading.Lock()
RESTART = threading.Event()   # posé par le chien de garde, lu par la boucle principale
RESTART_HINT = {"node": None}  # node déjà trouvé par le chien de garde (évite un 2e pw-dump)
NODE_SERIAL = {}               # id de node → numéro de série PipeWire (seul accepté comme cible par un client)
# Game-only capture (#40). `app`: the application on screen, kept when gamescope
# names none, so that a switch never shows the overlays for a moment.
GAME = {"on": False, "app": 0}
NODE_STATE = {}                # id de node → état PipeWire vu au dernier pw-dump (diagnostic)


def graceful_exit(reason):
    """Quitte SANS arracher le flux à gamescope.

    Mesuré le 30/09 (et déjà vu le 27/09) : gamescope 3.16.28 plante (SIGSEGV
    dans paint_pipewire → vulkan_screenshot) quand un client disparaît pendant
    qu'il dessine une image : PipeWire détruit le tampon (destroy_buffer) sous
    ses pieds. Bug de gamescope (cf. PR amont #2021, jamais fusionnée : la
    gestion de ses tampons n'est pas thread-safe) → la session de jeu redémarre.
    Un os._exit en pleine image était le déclencheur. On met d'abord le flux en
    pause (gamescope arrête de nous dessiner), on laisse finir l'image en cours,
    puis on se déconnecte proprement."""
    if _exiting.is_set():
        return
    _exiting.set()
    log.info(f"arrêt propre de la capture ({reason})")
    stop_brb_video()
    pipe = CUR["pipe"]
    try:
        if CUR["game"] is not None:
            CUR["game"].close()
        if pipe is not None:
            pipe.set_state(Gst.State.PAUSED)
            pipe.get_state(1 * Gst.SECOND)
            time.sleep(0.3)
            pipe.set_state(Gst.State.NULL)
            pipe.get_state(2 * Gst.SECOND)
    except Exception as e:
        log.warning(f"arrêt propre: {e!r}")
    os._exit(0)


def write_frame(fd, data):
    """Écrit UNE image complète. Sur un tuyau, os.write peut n'en passer qu'une
    partie : sans cette boucle, ffmpeg recevrait des images décalées."""
    view = memoryview(data)
    with _write_lock:
        while view:
            n = os.write(fd, view)
            view = view[n:]


def _pause_frame():
    """Image de pause en YUY2 : fond sombre et deux barres blanches centrées,
    la même que l'ancien écran pause dessiné par ffmpeg."""
    bg_y, bar_y, chroma = 37, 205, 128
    row_bg = bytes([bg_y, chroma, bg_y, chroma]) * (WIDTH // 2)
    row_bar = bytearray(row_bg)
    for x0 in (WIDTH // 2 - 70, WIDTH // 2 + 20):
        for x in range(x0, x0 + 50):
            row_bar[2 * x] = bar_y       # en YUY2, la luminance du pixel x est à 2x
    top, bottom = HEIGHT // 2 - 90, HEIGHT // 2 + 90
    return b"".join(bytes(row_bar) if top <= y < bottom else row_bg
                    for y in range(HEIGHT))


PAUSE_FRAME = _pause_frame() if STDOUT_MODE else None

# Écran pause perso : une image déposée à la main (mode Bureau) dans ce dossier.
# Relue à CHAQUE pause → la changer ne demande ni redémarrage ni réglage.
# Absente ou illisible = l'écran pause par défaut ci-dessus.
# #15 : une scène = un dossier, sous ~/BoneCast/scenes/ (brb aujourd'hui,
# d'autres scènes plus tard). L'ancien ~/BoneCast-BRB est migré tout seul.
SCENES_DIR = os.path.expanduser("~/BoneCast/scenes")
BRB_DIR = os.path.join(SCENES_DIR, "brb")
OLD_BRB_DIR = os.path.expanduser("~/BoneCast-BRB")
BRB_NAMES = ("brb.png", "brb.jpg", "brb.jpeg", "brb.webp")
# Animé (#1) : décodé par ffmpeg, déjà requis pour streamer, plutôt que par les
# décodeurs GStreamer, qui varient d'un système à l'autre. Une vidéo passe avant
# une image fixe. ⚠️ ffmpeg ne décode pas le webp ANIMÉ (limite connue) → gif/mp4.
BRB_VIDEO_NAMES = ("brb.mp4", "brb.webm", "brb.mkv", "brb.mov", "brb.gif")
BRB_README = """BoneCast - custom pause screen (BRB)

Put a file named brb.png (or brb.jpg / brb.webp) in this folder, or an
animated one: brb.mp4, brb.webm, brb.mkv, brb.mov or brb.gif (it loops).
BoneCast shows it on your stream when you press Pause (BRB).

- 16:9 works best (1280x720 or 1920x1080); other sizes get black bars.
- A video's sound is not used: your stream keeps its own audio.
- Animated .webp files are not supported: convert them to .gif or .mp4.
- A new file is picked up the next time you press Pause.
- Delete it to get the default pause screen back.
"""


def migrate_old_brb_dir(old=None, new=None):
    """Déplace les fichiers de l'ancien dossier ~/BoneCast-BRB vers
    ~/BoneCast/scenes/brb (#15). Rien n'est écrasé : un fichier déjà présent
    dans le nouveau dossier reste, l'ancien aussi. L'ancien dossier n'est
    retiré que s'il ne contient plus que notre README."""
    old = old or OLD_BRB_DIR
    new = new or BRB_DIR
    if not os.path.isdir(old):
        return
    os.makedirs(new, exist_ok=True)
    for name in os.listdir(old):
        src, dst = os.path.join(old, name), os.path.join(new, name)
        if name == "README.txt" or os.path.exists(dst):
            continue
        try:
            os.rename(src, dst)
            log.info(f"écran pause : {name} déplacé vers {new}")
        except OSError as e:
            log.warning(f"migration BRB {name}: {e!r}")
    left = set(os.listdir(old))
    if left <= {"README.txt"}:
        try:
            if left:
                os.remove(os.path.join(old, "README.txt"))
            os.rmdir(old)
        except OSError:
            pass


def ensure_brb_dir():
    try:
        migrate_old_brb_dir()
        os.makedirs(BRB_DIR, exist_ok=True)
        readme = os.path.join(BRB_DIR, "README.txt")
        # Réécrit s'il a changé : c'est notre fichier, il suit les versions.
        try:
            with open(readme) as f:
                current = f.read()
        except OSError:
            current = None
        if current != BRB_README:
            with open(readme, "w") as f:
                f.write(BRB_README)
    except OSError as e:
        log.warning(f"dossier BRB: {e!r}")


BRB_VIDEO = {"proc": None}


def stop_brb_video():
    p = BRB_VIDEO["proc"]
    BRB_VIDEO["proc"] = None
    if p is not None and p.poll() is None:
        # kill direct : ce ffmpeg ne fait que décoder (rien à finaliser), et plus
        # personne ne lit son tuyau → bloqué en écriture, il ignorait le SIGTERM
        # et le retour au jeu attendait 2 s (mesuré le 30/09).
        try:
            p.kill()
            p.wait(timeout=1)
        except Exception:
            pass


def start_brb_video():
    """Lance la vidéo de pause en boucle ; chaque image décodée remplace
    BRB["frame"], que le métronome envoie. True si la 1re image est arrivée."""
    import subprocess
    path = next((os.path.join(BRB_DIR, n) for n in BRB_VIDEO_NAMES
                 if os.path.isfile(os.path.join(BRB_DIR, n))), None)
    if not path:
        return False
    stop_brb_video()
    BRB["frame"] = None              # sinon une image restée d une pause précédente passerait pour « démarré »
    size = WIDTH * HEIGHT * 2
    vf = (f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,"
          f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2,fps={FPS}")
    try:
        p = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-nostdin", "-stream_loop", "-1", "-re", "-i", path,
             "-an", "-vf", vf, "-pix_fmt", "yuyv422", "-f", "rawvideo", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
    except OSError as e:
        log.warning(f"écran pause animé impossible ({path}): {e!r}")
        return False
    BRB_VIDEO["proc"] = p
    first = threading.Event()

    def reader():
        while BRB_VIDEO["proc"] is p:
            buf = bytearray()
            while len(buf) < size:
                chunk = p.stdout.read(size - len(buf))
                if not chunk:
                    err = (p.stderr.read() or b"").decode(errors="ignore").strip()
                    if BRB_VIDEO["proc"] is p:
                        log.warning(f"écran pause animé arrêté ({path}): {err[:200]}")
                    first.set()
                    return
                buf += chunk
            BRB["frame"] = bytes(buf)
            first.set()
    threading.Thread(target=reader, daemon=True).start()
    first.wait(3)
    if BRB["frame"] is None:
        log.warning(f"écran pause animé illisible ({path}) → image fixe ou écran par défaut")
        stop_brb_video()
        return False
    log.info(f"écran pause animé : {path}")
    return True


def load_brb_image():
    """Image perso convertie en YUY2 WIDTHxHEIGHT (bandes noires si le format
    diffère), ou None. GStreamer est déjà là : pas de dépendance en plus."""
    path = next((os.path.join(BRB_DIR, n) for n in BRB_NAMES
                 if os.path.isfile(os.path.join(BRB_DIR, n))), None)
    if not path:
        return None
    pipe = None
    try:
        pipe = Gst.parse_launch(
            "filesrc name=src ! decodebin ! videoconvert ! videoscale ! "
            f"video/x-raw,format=YUY2,width={WIDTH},height={HEIGHT},"
            "pixel-aspect-ratio=1/1 ! appsink name=sink sync=false")
        pipe.get_by_name("src").set_property("location", path)
        pipe.set_state(Gst.State.PLAYING)
        sample = pipe.get_by_name("sink").emit("try-pull-sample", 5 * Gst.SECOND)
        if sample is None:
            raise RuntimeError("aucune image décodée")
        buf = sample.get_buffer()
        data = buf.extract_dup(0, buf.get_size())
        if len(data) != WIDTH * HEIGHT * 2:
            raise RuntimeError(f"taille inattendue {len(data)}")
        log.info(f"écran pause perso : {path}")
        return data
    except Exception as e:
        log.warning(f"écran pause perso illisible ({path}): {e!r} → écran par défaut")
        return None
    finally:
        if pipe is not None:
            pipe.set_state(Gst.State.NULL)
# Dernière image du jeu écrite + quand : le métronome la répète si gamescope
# ne livre plus rien (écran immobile, menu en pause, chargement, capture qui se
# relance). Noir tant qu'aucune n'est arrivée, pour que ffmpeg démarre tout de
# suite au lieu d'attendre la première image.
LAST = {"frame": bytes([16, 128]) * (WIDTH * HEIGHT) if STDOUT_MODE else None}

# BoneCast #17, mesuré le 07/12 sur la BC-250 (Cronos + webcam réelle) : avec
# la webcam, ffmpeg lit le tuyau par à-coups (bloqué 60 à 140 ms, puis 2 à 4
# images d'un coup). Les images d'un même à-coup partaient au même instant,
# donc identiques : 15,7 nouvelles images/s sur 30, au lieu de 27 sans webcam.
# En mode --steady, chaque image est horodatée par son rang. Mesuré : ffmpeg
# lit avec ~0,5 s de retard constant sur l'échéance du tick (le temps d'ouvrir
# webcam et son après la 1re image : c'est ce retard qui garde le son calé),
# plus les à-coups (≤ 0,15 s). Le métronome vise donc l'échéance + le plus
# petit retard des 2 dernières secondes : des images régulières, jamais plus
# récentes que la capture, et le son reste calé (à ~0,1 s près).
RECENT = []                  # [(instant de capture, image)], du plus ancien au plus récent
RECENT_KEEP = 0.4
RECENT_GAP = 0.5 / FPS


def keep_recent(ring, t, frame, keep=RECENT_KEEP, gap=RECENT_GAP):
    # Trop proche de la dernière gardée : ignorée (LAST garde la plus récente).
    if ring and t - ring[-1][0] < gap:
        return
    ring.append((t, frame))
    while len(ring) > 1 and ring[0][0] < t - keep:
        ring.pop(0)


_PTS0 = {}


def capture_time(pts, now=None):
    """Instant de capture (horloge monotonic) d'après l'horodatage GStreamer
    de l'image : le rappel Python peut arriver en retard ou par paquets, son
    heure d'arrivée ne dit pas quand l'image a été prise."""
    now = time.monotonic() if now is None else now
    if not isinstance(pts, int) or pts < 0 or pts >= 2 ** 63:
        return now                           # pas d'horodatage (CLOCK_TIME_NONE)
    if "pts" not in _PTS0:
        _PTS0.update(pts=pts, t=now)
    t = _PTS0["t"] + (pts - _PTS0["pts"]) / 1e9
    if abs(t - now) > 1.0:                   # horloge relancée : on se recale
        _PTS0.update(pts=pts, t=now)
        t = now
    return t


class SteadyTarget:
    """Instant de capture visé pour un tick : échéance + plus petit retard
    observé sur `window` ticks (au moment du choix)."""

    def __init__(self, window=60):
        self.window = window
        self.lags = []

    def __call__(self, now, due):
        self.lags.append(now - due)
        if len(self.lags) > self.window:
            self.lags.pop(0)
        return due + min(self.lags)


def frame_at(ring, t, fallback):
    """L'image la plus récente capturée au plus tard à `t`. Plus ancienne que
    tout ce qu'on garde : la plus ancienne. Rien en réserve : `fallback`."""
    best = None
    for ts, frame in list(ring):   # copie : le thread de capture ajoute pendant ce temps
        if ts > t:
            break
        best = frame
    if best is not None:
        return best
    return ring[0][1] if ring else fallback


def catch_up(delay, steady, limit=STEADY_CATCHUP_MAX):
    """En retard de `-delay` s : rattraper (écrire sans attendre jusqu'à
    revenir à l'heure) ou repartir de maintenant. Sans --steady, ffmpeg
    horodate à la lecture : jamais de rafale."""
    return steady and -delay <= limit


def start_metronome():
    """Garantit 30 images/s dans le tuyau, quoi que fasse la capture.

    Mesuré le 29/09 : écran immobile = gamescope n'envoie AUCUNE image ; ffmpeg
    restait bloqué sur sa lecture, ne démarrait qu'à l'écran pause, et ne
    traitait même plus le SIGINT d'arrêt (tué au bout de 6 s, fichier illisible).
    Sur un live, ce trou coupe le flux vidéo chez Twitch/YouTube."""
    period = 1.0 / FPS

    def run():
        # Échéances absolues : un sleep(period) après chaque écriture dériverait
        # d'autant que dure l'écriture (1,8 Mo par image).
        nxt = time.monotonic()
        # BoneCast #5/#10 : ce que ffmpeg reçoit VRAIMENT. Images écrites,
        # dont combien de nouvelles (pas la répétition de la précédente), et
        # temps passé dans l'écriture : une écriture longue = ffmpeg ne lit
        # pas assez vite et le tuyau est plein.
        st = {"t": time.monotonic(), "n": 0, "new": 0, "w": 0.0, "wmax": 0.0, "prev": None,
              "lag": 0.0}
        target = SteadyTarget(int(2 * FPS))
        while True:
            nxt += period
            delay = nxt - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            elif not catch_up(delay, STEADY_MODE):
                nxt = time.monotonic()       # en retard : on repart, sans rafale
            try:
                if BRB["on"]:
                    frame = BRB["frame"] or PAUSE_FRAME
                elif STEADY_MODE:
                    frame = frame_at(RECENT, target(time.monotonic(), nxt), LAST["frame"])
                else:
                    frame = LAST["frame"]
                t0 = time.monotonic()
                write_frame(OUT_FD, frame)
                t1 = time.monotonic()
                st["n"] += 1
                st["lag"] = max(st["lag"], t1 - nxt)
                st["new"] += frame is not st["prev"]
                st["prev"] = frame
                st["w"] += t1 - t0
                st["wmax"] = max(st["wmax"], t1 - t0)
                if t1 - st["t"] >= 10.0:
                    dt = t1 - st["t"]
                    log.info(f"envoi à ffmpeg : {st['n'] / dt:.1f} images/s dont "
                             f"{st['new'] / dt:.1f} nouvelles, écriture "
                             f"{1000 * st['w'] / max(1, st['n']):.1f} ms en moyenne "
                             f"({1000 * st['wmax']:.0f} ms max)"
                             + (f", retard {1000 * st['lag']:.0f} ms max" if STEADY_MODE else ""))
                    st.update(t=t1, n=0, new=0, w=0.0, wmax=0.0, lag=0.0)
            except BrokenPipeError:
                graceful_exit("tuyau fermé par ffmpeg")
            except OSError:
                pass
    threading.Thread(target=run, daemon=True).start()


def start_brb_listener():
    """Écran pause piloté par signaux, reçus par un thread dédié (sigwait) :
    indépendant de la boucle GLib, donc aussi pendant qu'une capture se relance.
    Les deux signaux sont bloqués AVANT que GStreamer ne crée ses threads."""
    # SIGTERM aussi (arrêt demandé par le backend) : reçu ici, il passe par
    # l'arrêt propre au lieu de tuer le process au milieu d'une image.
    sigs = {signal.SIGUSR1, signal.SIGUSR2, signal.SIGTERM}
    signal.pthread_sigmask(signal.SIG_BLOCK, sigs)

    def run():
        while True:
            sig = signal.sigwait(sigs)
            if sig == signal.SIGTERM:
                graceful_exit("SIGTERM")
                continue
            if sig == signal.SIGUSR1:
                # Chargée AVANT d'afficher : jamais une image à moitié prête.
                BRB["frame"] = None
                if not start_brb_video():
                    BRB["frame"] = load_brb_image()
            else:
                stop_brb_video()
            BRB["on"] = sig == signal.SIGUSR1
            log.info("écran pause " + ("affiché" if BRB["on"] else "retiré"))
    ensure_brb_dir()
    threading.Thread(target=run, daemon=True).start()


def teardown(pipe):
    """Arrête un pipeline SANS arracher le flux à gamescope (voir graceful_exit :
    pause, laisser finir l'image en cours, puis NULL). Dans un thread borné : un
    pipewiresrc bloqué ne doit pas figer la boucle principale."""
    def _t():
        try:
            pipe.set_state(Gst.State.PAUSED)
            pipe.get_state(1 * Gst.SECOND)
            time.sleep(0.3)
        except Exception as e:
            log.warning(f"arrêt du pipeline (pause): {e!r}")
        pipe.set_state(Gst.State.NULL)
        pipe.get_state(2 * Gst.SECOND)
    t = threading.Thread(target=_t, daemon=True)
    t.start()
    t.join(6)
    if t.is_alive():
        log.warning("arrêt du pipeline bloqué (>6 s) — on continue sans l'attendre")


def request_restart(gen, reason, node_hint=None):
    """Demande la reconstruction de la capture ; sans effet si elle a déjà changé."""
    with _cap_lock:
        if gen != CAP["gen"] or not CAP["live"] or RESTART.is_set():
            return False
        RESTART_HINT["node"] = node_hint
        RESTART.set()
        loop = CAP["loop"]
    log.warning(f"capture figée → relance : {reason}")
    if loop is not None:
        loop.quit()      # thread-safe : fait sortir run_backend
    return True


def start_watchdog():
    """Surveille l'arrivée des images (même si l'écran pause est affiché : au
    retour au jeu, la capture doit déjà être revenue).

    Écran immobile = gamescope n'envoie rien, c'est normal : on ne relance donc
    sur le MÊME node qu'après STALL_SAME_S, avec un délai qui double à chaque
    relance sans images soutenues (donc pas de reconnexions en rafale sur un
    menu fixe). Si le node a changé ou réapparu, on relance tout de suite."""
    def run():
        backoff = STALL_SAME_S
        next_probe = 0.0
        next_upgrade = 0.0
        while not _exiting.is_set():
            time.sleep(1.0)
            with _cap_lock:
                live, gen = CAP["live"], CAP["gen"]
                node, backend = CAP["node"], CAP["backend"]
                last, start, count = CAP["last"], CAP["start"], CAP["count"]
            if not live:
                continue
            now = time.monotonic()
            idle = now - last
            if count >= HEALTHY_FRAMES:
                backoff = STALL_SAME_S          # elle coule vraiment : on repart à zéro
            # Repli (pipewiresrc nu / ximagesrc) alors que le node gamescope est
            # (re)venu : on repasse dessus. Test rare, pour ménager pw-dump.
            if node is None and now - start > 10 and now >= next_upgrade:
                next_upgrade = now + 15
                found = find_screen_node()
                if found:
                    request_restart(gen, "le node gamescope est de retour", found)
                    continue
            if idle < STALL_NODE_S or now < next_probe:
                continue
            next_probe = now + 2
            cur = find_screen_node()
            if cur and cur != node:
                request_restart(gen, f"node gamescope {node} → {cur} "
                                     f"(plus d'image depuis {idle:.0f}s)", cur)
            elif idle >= backoff:
                # état du node (running / idle / suspended) : dit si gamescope a
                # cessé de produire ou si c'est notre côté qui est bloqué.
                if request_restart(gen, f"aucune image depuis {idle:.0f}s "
                                        f"(backend={backend}, node={node}, "
                                        f"état={NODE_STATE.get(str(node), '?')})", cur):
                    backoff = min(backoff * 2, STALL_MAX_S)
    threading.Thread(target=run, daemon=True).start()


def _pw_dump(timeout=5):
    """Sortie de `pw-dump`, ou None. JAMAIS `getoutput()` nu ici.

    Un `pw-dump` coincé ne rend jamais la main et ne lève rien : le `except`
    d'en dessous ne se déclenchait donc pas, et le feeder restait pendu jusqu'au
    redémarrage du plugin. Et le blocage se propage — un seul client pendu fait
    taire tous les `pw-dump` suivants, donc on le purge avant de renoncer.

    Mesuré le 31/08 sur la BC-250 : `pactl` répondait parfaitement pendant que
    `pw-dump` et `pw-cli` étaient muets ; il y avait UN client pendu, et le tuer
    a tout rétabli sur-le-champ. Ce n'est pas PipeWire qui meurt.
    """
    try:
        return run(["pw-dump"], capture_output=True, text=True,
                   timeout=timeout).stdout
    except TimeoutExpired:
        log.warning(f"pw-dump muet après {timeout}s — purge des clients pendus")
        try:
            run(["pkill", "-x", "pw-dump"], timeout=5)
        except Exception:
            pass
    except Exception as e:
        log.warning(f"pw-dump KO: {e!r}")
    return None


def find_screen_node():
    """Node PipeWire de l'écran gamescope (publie l'écran complet en mode jeu).
    Renvoie l'id (str) ou None."""
    out = _pw_dump()
    if out is None:
        return None
    try:
        data = json.loads(out)
    except Exception as e:
        log.warning(f"pw-dump illisible: {e!r}")
        return None
    vids = []
    for n in data:
        if not str(n.get("type", "")).endswith("Node"):
            continue
        p = (n.get("info", {}) or {}).get("props", {}) or {}
        mc = str(p.get("media.class", ""))
        name = str(p.get("node.name", ""))
        desc = str(p.get("node.description", ""))
        blob = (mc + " " + name + " " + desc).lower()
        # NE JAMAIS capturer notre PROPRE loopback (/dev/video42 « Steamcord Screen »)
        # ni un autre périphérique v4l2 : sinon le feeder se filme lui-même = écran
        # noir. Le node 58 (v4l2_input…video42, classe Video/Source, nom « …screen »)
        # matchait à la fois "screen" ET "video/source" → il était choisi à tort,
        # en Bureau ET potentiellement en gamemode (selon l'ordre de pw-dump).
        if ("video42" in blob or "steamcord" in blob or "loopback" in blob
                or "v4l2" in name.lower()):
            continue
        if "video/source" in mc.lower() or "gamescope" in blob or "screen" in blob or "video/output" in mc.lower():
            vids.append((n.get("id"), name, mc))
            NODE_STATE[str(n.get("id"))] = (n.get("info", {}) or {}).get("state")
            NODE_SERIAL[str(n.get("id"))] = p.get("object.serial")
    if vids:
        log.info(f"nodes vidéo candidats: {vids}")
    for nid, name, mc in vids:
        if "gamescope" in name.lower() or "screen" in name.lower():
            return str(nid)
    for nid, name, mc in vids:
        if "video/source" in mc.lower():
            return str(nid)
    return None


def _dims(size):
    """{"width":W,"height":H} ou {"default":{...},"min":..,"max":..} → (W, H) | None."""
    if isinstance(size, dict) and isinstance(size.get("default"), dict):
        size = size["default"]
    try:
        w, h = int(size["width"]), int(size["height"])
    except (TypeError, KeyError, ValueError):
        return None
    return (w & ~1, h & ~1) if w > 1 and h > 1 else None


def probe_source_size():
    """Taille native de l'écran jeu (gamescope) : (W, H) ou None.
    1) les formats annoncés par le node PipeWire gamescope (Format négocié, sinon
    EnumFormat) ; 2) à défaut, la taille du display X imbriqué. Sans toucher au
    flux : se connecter à gamescope pour « voir » la taille le planterait."""
    for _ in range(4):
        nid = find_screen_node()
        if nid:
            try:
                data = json.loads(_pw_dump() or "[]")
            except Exception:
                data = []
            for n in data:
                if str(n.get("id")) != str(nid):
                    continue
                params = (n.get("info", {}) or {}).get("params", {}) or {}
                for key in ("Format", "EnumFormat"):
                    for prm in params.get(key) or []:
                        d = _dims(prm.get("size")) if isinstance(prm, dict) else None
                        if d:
                            return d
            break
        time.sleep(1)
    try:
        import re
        disp = find_x_display()
        out = run(["xdpyinfo", "-display", disp], capture_output=True, text=True,
                  timeout=4).stdout
        m = re.search(r"dimensions:\s+(\d+)x(\d+)", out)
        if m:
            return int(m.group(1)) & ~1, int(m.group(2)) & ~1
    except Exception as e:
        log.warning(f"taille X illisible: {e!r}")
    return None


def find_x_display():
    """Display X imbriqué de gamescope où le JEU est rendu. gamescope crée un X
    nested (typiquement :1) pour le contenu jeu, :0 = UI Steam. On préfère :1.
    Inspiré de decky-streamer (ximagesrc DISPLAY=:1, capture fiable sans portail
    ni node PipeWire). Renvoie ":1"/":0" ou None."""
    try:
        socks = getoutput("ls /tmp/.X11-unix/ 2>/dev/null")
    except Exception as e:
        log.warning(f"ls .X11-unix KO: {e!r}")
        socks = ""
    order = []
    if "X1" in socks:
        order.append(":1")
    if "X0" in socks:
        order.append(":0")
    if not order:
        order = [":0"]
    log.info(f"displays X candidats: {socks!r} → essai {order}")
    return order[0]


def crop_16_9_margins(width, height):
    """(top, bottom) rows to drop so a width x height frame becomes 16:9.
    (0, 0) when the frame is already 16:9 or wider: only frames taller than
    16:9 are cropped, and never on the left or right. Less than 1 % too tall
    counts as 16:9 (1360x768 TVs): there is no bar to remove there. The kept
    height is even (YUY2/4:2:0); when the removed rows are odd, the bottom gets
    one more."""
    if width <= 0 or height <= 0 or width * 900 >= height * 16 * 99:
        return 0, 0
    keep = (width * 9 // 16) & ~1
    if keep < 2:
        return 0, 0
    top = (height - keep) // 2
    return top, height - keep - top


def follow_crop_16_9(pipe):
    """Sets videocrop `crop` from the size of the frames entering it, and again
    whenever that size changes (game switch). The caps event is read on the
    cropper's sink pad before the cropper sees it, so the first frame is
    already cropped."""
    crop = pipe.get_by_name("crop")
    gv = _source_video_api()
    if crop is None or gv is None:
        log.warning("crop to 16:9 unavailable (videocrop or GstVideo missing)")
        return

    def on_caps(_pad, info):
        ev = info.get_event()
        if ev is None or ev.type != Gst.EventType.CAPS:
            return Gst.PadProbeReturn.OK
        try:
            vi = gv.VideoInfo.new_from_caps(ev.parse_caps())
            width, height = vi.width, vi.height
        except Exception:
            return Gst.PadProbeReturn.OK
        if width > 0 and height > 0:
            top, bottom = crop_16_9_margins(width, height)
            crop.set_property("top", top)
            crop.set_property("bottom", bottom)
            log.info(f"crop to 16:9: source {width}x{height}, top={top} bottom={bottom}")
        return Gst.PadProbeReturn.OK
    crop.get_static_pad("sink").add_probe(Gst.PadProbeType.EVENT_DOWNSTREAM, on_caps)


def start_focus_watch():
    """Follow the game on screen (#40). False: capture everything, as before."""
    if game_capture is None or not STDOUT_MODE or not game_capture.overlays_in_capture():
        return False
    try:
        focused = game_capture.FocusedApp()
    except Exception as e:
        log.warning(f"game-only capture: no focused app ({e!r})")
        return False
    GAME.update(on=True, app=focused.read() or game_capture.STEAM)

    def run():
        while not _exiting.is_set():
            time.sleep(0.25)
            app = focused.read()
            if not app or app == GAME["app"]:
                continue
            log.info(f"application à l'écran : {GAME['app']} → {app}")
            GAME["app"] = app
            capture = CUR["game"]
            if capture is not None:
                capture.show(app)
            else:                            # captured another way since a failure: try again
                with _cap_lock:
                    gen, plain = CAP["gen"], CAP["backend"] == "pipewire"
                if plain:
                    request_restart(gen, "autre application à l'écran", None)
    threading.Thread(target=run, daemon=True).start()
    log.info(f"capture du jeu seul (application {GAME['app']})")
    return True


def open_game_capture(pipe, node, on_error):
    """Feed the pipeline (appsrc) with the pictures of the game alone."""
    src = pipe.get_by_name("capsrc")
    state = {"size": None}

    def on_frame(data, width, height, stride):
        if stride != width * 4:
            data = b"".join(data[y * stride:y * stride + width * 4] for y in range(height))
        if state["size"] != (width, height):
            state["size"] = (width, height)
            src.set_property("caps", Gst.Caps.from_string(
                f"video/x-raw,format=BGRx,width={width},height={height},framerate=0/1"))
        # Converting falls behind: skip this picture rather than fill the memory.
        if src.get_property("current-level-bytes") < 2 * len(data):
            src.emit("push-buffer", Gst.Buffer.new_wrapped(data))

    capture = game_capture.GameCapture(NODE_SERIAL.get(str(node)) or node, GAME["app"], on_frame,
                                       on_error, lambda text: log.info(f"jeu seul : {text}"), FPS)
    CUR["game"] = capture
    capture.show(GAME["app"])               # changed while it was opening
    return capture


def build_pipeline(backend, node=None, display=None):
    """backend = 'game' (le jeu seul, #40) | 'pipewire' (node gamescope) | 'ximagesrc' (X nested :1)."""
    if backend == "game":
        src = "appsrc is-live=true format=time max-bytes=0 do-timestamp=true"
    elif backend == "ximagesrc":
        src = (f"ximagesrc display-name={display} use-damage=0 "
               f"show-pointer=false do-timestamp=true")
    else:
        src = (f"pipewiresrc path={node}" if node else "pipewiresrc") + " do-timestamp=true"
    desc = (
        f"{src.replace(' do-timestamp', ' name=capsrc do-timestamp', 1)} ! "
        f"videoconvert name=conv ! " + ("videocrop name=crop ! " if CROP_16_9 else "")
        + f"videoscale name=scale ! videorate ! "
        f"video/x-raw,format=YUY2,width={WIDTH},height={HEIGHT},framerate={FPS}/1 ! "
        f"appsink name=asink emit-signals=true max-buffers=4 drop=true sync=false"
    )
    log.info(f"Pipeline ({backend}): " + desc)
    pipe = Gst.parse_launch(desc)
    # BoneCast #5 : videoconvert et videoscale tournent sur UN cœur par défaut.
    # Tous les cœurs = ~4× plus vite (mesuré : 240 → 1050 img/s pour
    # 1920×1200 BGRx → 1280×720 YUY2). Propriété absente des vieux GStreamer :
    # on ne la pose que si elle existe.
    for name in ("conv", "scale"):
        el = pipe.get_by_name(name)
        if el is not None and el.find_property("n-threads") is not None:
            el.set_property("n-threads", 0)
    if CROP_16_9:
        follow_crop_16_9(pipe)
    return pipe


def source_frame_problem(expected, size, meta, corrupted=False):
    """BoneCast #16 : au changement de jeu, la capture du Deck a envoyé quelques
    images du jeu répétées en mosaïque. Une image dont la taille réelle ne
    correspond pas au format annoncé par la source est relue avec le mauvais pas
    de ligne, ce qui donne exactement ce motif. On écarte donc ces images.

    expected = (largeur, hauteur, taille minimale en octets) d'après les caps de
    la source, ou None si inconnu ; meta = (largeur, hauteur) de la métadonnée
    vidéo du buffer, ou None. Renvoie la raison du rejet, ou None si l'image
    est bonne."""
    if corrupted:
        return "image marquée corrompue par PipeWire"
    if expected is None:
        return None
    width, height, min_size = expected
    if meta is not None and (meta[0], meta[1]) != (width, height):
        return f"image {meta[0]}x{meta[1]} pour une source annoncée en {width}x{height}"
    # La taille est contrôlée MÊME quand la métadonnée est présente : au changement
    # de jeu, gamescope bascule BGRx (4 o/px) <-> NV12 (1,5 o/px) sans nouvel
    # événement de caps et avec la même métadonnée 1280x800. Une image plus petite
    # que le format annoncé, ou nettement plus grande (marge 20 % pour le
    # remplissage de lignes), n'est pas de ce format : relue ainsi, elle donne la
    # mosaïque N&B étirée.
    if min_size and size < min_size:
        return f"image de {size} octets, {min_size} attendus pour {width}x{height}"
    if min_size and size > min_size * 1.2:
        return f"image de {size} octets, {min_size} attendus pour {width}x{height} (format changé ?)"
    return None


def _source_video_api():
    """GstVideo, ou None s'il manque (la vérification est alors sautée)."""
    try:
        require_version("GstVideo", "1.0")
        from gi.repository import GstVideo  # type: ignore
        return GstVideo
    except Exception:
        return None


def watch_source_rate(pipe, log_every=10.0):
    """Compte les images réellement LIVRÉES par la source (gamescope/X), avant
    que videorate ne les duplique pour tenir la cadence. C'est le chiffre qui
    dit si un live saccadé manque d'images à la capture (BoneCast #5 : 60 i/s
    envoyées, ~8 différentes).

    BoneCast #16 : journalise aussi chaque changement de format ou de taille de
    la source, et écarte les images qui ne correspondent pas au format annoncé
    (voir source_frame_problem). L'image précédente reste alors à l'antenne."""
    src = pipe.get_by_name("capsrc")
    pad = src.get_static_pad("src") if src is not None else None
    if pad is None:
        return
    gv = _source_video_api()
    corrupted_flag = getattr(getattr(Gst, "BufferFlags", None), "CORRUPTED", None)
    st = {"n": 0, "t": time.monotonic(), "expected": None, "sig": None,
          "dropped": 0, "why": None, "bad_since": None, "trust": True}

    def on_caps(caps):
        log.info(f"source : format {caps.to_string() if caps else '?'}")
        st["expected"] = None
        st["bad_since"], st["trust"] = None, True
        if gv is None or caps is None:
            return
        try:
            info = gv.VideoInfo.new_from_caps(caps)
        except Exception:
            info = None
        if info is not None and info.width > 0 and info.height > 0:
            st["expected"] = (info.width, info.height, info.size)

    def probe(_pad, info):
        if info.type & Gst.PadProbeType.EVENT_DOWNSTREAM:
            ev = info.get_event()
            if ev is not None and ev.type == Gst.EventType.CAPS:
                on_caps(ev.parse_caps())
            return Gst.PadProbeReturn.OK
        buf = info.get_buffer()
        if buf is None:
            return Gst.PadProbeReturn.OK
        meta = None
        if gv is not None:
            try:
                m = gv.buffer_get_video_meta(buf)
            except Exception:
                m = None
            if m is not None:
                meta = (m.width, m.height)
        size = buf.get_size()
        corrupted = bool(corrupted_flag is not None and buf.has_flags(corrupted_flag))
        sig = (size, meta)
        if sig != st["sig"]:
            if st["sig"] is not None:
                log.info(f"source : image de {size} octets, métadonnée {meta or 'aucune'} "
                         f"(avant : {st['sig'][0]} octets, {st['sig'][1] or 'aucune'})")
                # Taille changée sans événement de caps : la source a changé de
                # format sans le dire. On reconstruit tout de suite (renégociation).
                if (source_frame_problem(st["expected"], size, meta, False)
                        and BAD_RESTARTS["n"] < MAX_BAD_RESTARTS):
                    BAD_RESTARTS["n"] += 1
                    with _cap_lock:
                        gen = CAP["gen"]
                    request_restart(gen, f"format de la source changé sans caps "
                                         f"({size} octets), relance {BAD_RESTARTS['n']}/{MAX_BAD_RESTARTS}")
            st["sig"] = sig
        why = source_frame_problem(st["expected"], size, meta, corrupted)
        now = time.monotonic()
        # Filet : si TOUTES les images sont écartées plus de 2 s, la règle se
        # trompe sur cette source ; mieux vaut une image douteuse qu'un live figé.
        if why and st["trust"]:
            if st["bad_since"] is None:
                st["bad_since"] = now
            elif now - st["bad_since"] > 2.0:
                st["trust"] = False
                log.warning(f"source : toutes les images écartées depuis 2 s ({why}) "
                            f"— vérification désactivée pour cette capture")
        elif not why:
            st["bad_since"] = None
            st["good_run"] = st.get("good_run", 0) + 1
            if st["good_run"] >= HEALTHY_FRAMES:
                BAD_RESTARTS["n"] = 0
        if why:
            st["good_run"] = 0
        if not st["trust"]:
            why = None
        if why:
            if st["dropped"] == 0:
                log.warning(f"source : image écartée ({why})")
            st["dropped"] += 1
            st["why"] = why
        else:
            st["n"] += 1
        if now - st["t"] >= log_every:
            log.info(f"capture : {st['n']} images reçues de la source en "
                     f"{now - st['t']:.0f} s ({st['n'] / (now - st['t']):.1f}/s)")
            if st["dropped"]:
                log.warning(f"capture : {st['dropped']} image(s) écartée(s) en "
                            f"{now - st['t']:.0f} s, dernière raison : {st['why']}")
            st["n"], st["t"], st["dropped"] = 0, now, 0
        return Gst.PadProbeReturn.DROP if why else Gst.PadProbeReturn.OK
    pad.add_probe(Gst.PadProbeType.BUFFER | Gst.PadProbeType.EVENT_DOWNSTREAM, probe)


def run_backend(backend, node, display):
    """Lance un pipeline pour un backend donné. Renvoie "normal" (EOS/stop),
    "error" (erreur GStreamer → l'appelant bascule de backend) ou "restart"
    (le chien de garde a vu la capture se figer → on la reconstruit)."""
    loop = GLib.MainLoop()
    ok = {"value": True}
    pipe = build_pipeline(backend, node=node, display=display)
    watch_source_rate(pipe)
    CUR["pipe"], CUR["game"] = pipe, None
    with _cap_lock:
        CAP.update(live=True, gen=CAP["gen"] + 1, loop=loop, node=node,
                   backend=backend, start=time.monotonic(),
                   last=time.monotonic(), count=0)
    bus = pipe.get_bus()
    bus.add_signal_watch()

    # GLib.timeout_add pose ses callbacks sur le contexte GLOBAL, pas sur ce loop.
    # Sans nettoyage, les retries en attente d'une itération qui a échoué se
    # redéclenchent TOUS dans l'itération suivante (« 7× démarré d'un coup » +
    # tempête → fuite FD). On trace chaque source et on les retire à la sortie.
    sources = []

    def add_timeout(ms, fn):
        sid = GLib.timeout_add(ms, fn)
        sources.append(sid)
        return sid

    # Le device doit être ouvert + S_FMT AVANT que Discord n'énumère : c'est la
    # présence du writer qui fait annoncer CAPTURE (exclusive_caps=1).
    if STDOUT_MODE:
        dev_fd = OUT_FD
    else:
        try:
            dev_fd = open_device_out()
            log.info(f"{DEVICE} ouvert en écriture (S_FMT YUYV {WIDTH}x{HEIGHT}) — "
                     f"device annoncé CAPTURE, Discord sera le lecteur unique")
        except OSError as e:
            log.error(f"ouverture {DEVICE} KO: {e!r}")
            with _cap_lock:
                CAP["live"] = False
            return "error"
    out_name = "stdout" if STDOUT_MODE else DEVICE

    def on_error(_bus, msg):
        err, dbg = msg.parse_error()
        log.error(f"gst error ({backend}): {err} | {dbg}")
        ok["value"] = False
        loop.quit()

    bus.connect("message::error", on_error)
    bus.connect("message::eos", lambda *_: (log.info("EOS"), loop.quit()))

    # --- Écriture des frames + compteur -----------------------------------
    # set_state(PLAYING) ne prouve PAS que gamescope livre des buffers : on
    # compte les frames réellement écrites + on loggue les caps négociées une
    # seule fois. Verdict net : >0 frames/s = ça coule (problème côté Discord) ;
    # 0 frame = gamescope ne capture rien (source à changer). Log ~1×/10s.
    stats = {"n": 0, "logged_caps": False, "last_log": 0.0}
    # Snapshot diag : on copie la ~90e frame réellement écrite et on l'encode en
    # JPEG hors du thread de streaming. (Un 2e lecteur v4l2src est proscrit :
    # v4l2loopback n'accepte qu'un lecteur, ce serait voler la place de Discord.)
    snapbuf = {"data": None, "caps": None}

    def on_sample(sink):
        sample = sink.emit("pull-sample")
        if sample is None:
            return Gst.FlowReturn.OK
        buf = sample.get_buffer()
        got, mi = buf.map(Gst.MapFlags.READ)
        if not got:
            return Gst.FlowReturn.OK
        try:
            data = bytes(mi.data)
        finally:
            buf.unmap(mi)
        try:
            if STDOUT_MODE:
                # On DÉPOSE l'image, on n'écrit pas : ce thread est celui de
                # PipeWire, et une écriture dans le tuyau bloque dès que ffmpeg
                # prend du retard. Seul le métronome écrit. (29/09 : un premier
                # enregistrement a fait boucler l'audio de tout le système, sans
                # erreur PipeWire mesurable ensuite ; précaution, cause non prouvée.)
                LAST["frame"] = data
                if STEADY_MODE:
                    keep_recent(RECENT, capture_time(buf.pts), data)
            else:
                os.write(dev_fd, data)
        except BrokenPipeError:
            # ffmpeg est parti (live arrêté) : plus rien à alimenter.
            log.info("tuyau fermé par ffmpeg — arrêt du feeder")
            os._exit(0)
        except OSError as e:
            log.error(f"write {out_name} KO: {e!r}")
            ok["value"] = False
            loop.quit()
            return Gst.FlowReturn.ERROR
        stats["n"] += 1
        CAP["last"] = time.monotonic()
        CAP["count"] += 1
        # 90e frame → snapshot diag one-shot ; ensuite copie rafraîchie toutes
        # les ~60 frames (2s) pour l'aperçu QAM encodé par write_preview.
        if not STDOUT_MODE and (stats["n"] == 90 or stats["n"] % 60 == 0):
            snapbuf["data"] = data
            snapbuf["caps"] = sample.get_caps()
            if stats["n"] == 90:
                add_timeout(0, write_snapshot)
        now = time.monotonic()
        if not stats["logged_caps"]:
            caps = sample.get_caps()
            log.info(f"PREMIÈRE FRAME écrite vers {out_name} — caps négociées: "
                     f"{caps.to_string() if caps else '?'}")
            stats["logged_caps"] = True
            stats["last_log"] = now
        elif now - stats["last_log"] >= 10.0:
            log.info(f"frames écrites vers {out_name}: total={stats['n']}")
            stats["last_log"] = now
        return Gst.FlowReturn.OK

    asink = pipe.get_by_name("asink")
    if asink is not None:
        asink.connect("new-sample", on_sample)
    # Filet : si AUCUNE frame n'est arrivée après 5s, on le crie fort.
    def warn_if_no_frames():
        if stats["n"] == 0:
            log.warning(f"AUCUNE frame poussée vers {out_name} après 5s "
                        f"(backend={backend}, node={node}) — gamescope ne livre "
                        f"rien sur cette source → écran noir garanti.")
        return False
    add_timeout(5000, warn_if_no_frames)

    # --- Snapshot diagnostic --------------------------------------------
    # Encode en JPEG la frame copiée par la sonde (voir snapbuf). Permet de
    # TRANCHER : image noire → gamescope ne livre rien d'utile (changer de
    # source) ; vraie image → le contenu est bon, le noir vient de Discord.
    SNAP = os.path.expanduser("~/steamcord-snap.jpg")

    def encode_snapbuf(path):
        """Encode la frame copiée par la sonde en JPEG → path. (ok, détail)."""
        sp = Gst.parse_launch(
            f"appsrc name=snapsrc ! videoconvert ! jpegenc ! "
            f"filesink location={path}")
        asrc = sp.get_by_name("snapsrc")
        asrc.set_property("caps", snapbuf["caps"])
        asrc.set_property("format", Gst.Format.TIME)
        sp.set_state(Gst.State.PLAYING)
        asrc.emit("push-buffer", Gst.Buffer.new_wrapped(snapbuf["data"]))
        asrc.emit("end-of-stream")
        msg = sp.get_bus().timed_pop_filtered(
            5 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR)
        sp.set_state(Gst.State.NULL)
        size = os.path.getsize(path) if os.path.exists(path) else 0
        if msg is not None and msg.type == Gst.MessageType.ERROR:
            e, d = msg.parse_error()
            return False, f"encode: {e} | {d}"
        if size <= 0:
            return False, f"fichier vide ({path})"
        return True, f"{size} octets"

    def write_snapshot():
        try:
            ok2, detail = encode_snapbuf(SNAP)
            if ok2:
                log.info(f"snapshot écrit → {SNAP} ({detail}) — frame "
                         f"réellement poussée vers {DEVICE}")
            else:
                log.warning(f"snapshot KO: {detail}")
        except Exception as e:
            log.warning(f"snapshot KO: {e!r}")
        return False

    # --- Aperçu QAM -------------------------------------------------------
    # Le CEF de Steam (QAM) ne peut PAS ouvrir /dev/video42 par getUserMedia
    # en gamescope (pas d'accès caméra) — vu 02/07 : le SelfPreview affichait
    # « aucun écran mode jeu » alors que le pipeline coulait. À la place, on
    # encode la dernière frame copiée toutes les 2s vers PREVIEW (tmpfs,
    # écriture atomique), servi en base64 par main.get_camera_preview().
    PREVIEW = "/tmp/steamcord-preview.jpg"

    def write_preview():
        if snapbuf["data"] is None:
            return True
        try:
            ok2, _ = encode_snapbuf(PREVIEW + ".tmp")
            if ok2:
                os.replace(PREVIEW + ".tmp", PREVIEW)
        except Exception:
            pass
        return True  # timer répétitif

    if not STDOUT_MODE:
        add_timeout(2000, write_preview)

    ret = pipe.set_state(Gst.State.PLAYING)
    if backend == "game":
        def on_game_error(text):
            log.warning(f"capture du jeu seul interrompue : {text}")
            # It worked: the source went away, find it again. It never did: another way.
            if not (CAP["count"] and request_restart(CAP["gen"], text)):
                ok["value"] = False
                GLib.idle_add(loop.quit)     # may come before loop.run()
        try:
            open_game_capture(pipe, node, on_game_error)
        except Exception as e:
            log.warning(f"capture du jeu seul impossible : {e!r}")
            ok["value"] = False
            GLib.idle_add(loop.quit)
    log.info(f"set_state(PLAYING) → {ret} (backend={backend}, device={DEVICE}, node={node}, display={display})")
    try:
        loop.run()
    finally:
        # Retirer TOUS les timeouts encore en attente (sinon ils refireront dans
        # l'itération suivante → tempête de pipelines + fuite FD).
        for sid in sources:
            try:
                # Un timeout déjà déclenché s'est retiré tout seul : le retirer
                # encore faisait un « Source ID n was not found » à chaque relance.
                if GLib.MainContext.default().find_source_by_id(sid) is not None:
                    GLib.source_remove(sid)
            except Exception:
                pass
        with _cap_lock:
            CAP["live"] = False
        capture, CUR["game"] = CUR["game"], None
        if capture is not None:
            capture.close()
        # Pause → fin de l'image en cours → NULL (cf. graceful_exit), et jamais
        # bloquant : un pipewiresrc figé ne doit pas figer la relance.
        teardown(pipe)
        try:
            bus.remove_signal_watch()
        except Exception:
            pass
        # Fermer le writer EN DERNIER : le device repasse OUTPUT-only à la
        # fermeture (exclusive_caps) et disparaît des videoinputs de Discord.
        # En mode tuyau, on le GARDE : le pipeline suivant écrit dans le même.
        if not STDOUT_MODE:
            try:
                os.close(dev_fd)
            except OSError:
                pass
    if RESTART.is_set():
        return "restart"
    return "normal" if ok["value"] else "error"


def pick_strategies(hint=None):
    """Stratégies de capture, par ordre de préférence. Recalculées à CHAQUE
    tentative : le node gamescope change d'id (jeu changé, session relancée) et
    une liste figée au démarrage ne le retrouvait jamais (journal du 30/09 :
    « target not found » en boucle jusqu'à l'arrêt du live).
      1. pipewiresrc path=<node gamescope>   (si node trouvé)
      2. pipewiresrc nu (PipeWire choisit la source par défaut)
      3. ximagesrc display=:1                (X nested du jeu — dernier recours)"""
    node = hint or find_screen_node()
    display = find_x_display()
    strategies = []
    if node and GAME["on"]:
        strategies.append(("game", node, None))
    if node:
        strategies.append(("pipewire", node, None))
    strategies.append(("pipewire", None, None))
    strategies.append(("ximagesrc", None, display))
    return strategies


def main():
    if STDOUT_MODE:
        start_brb_listener()             # avant Gst.init : masque hérité par ses threads
        start_metronome()
    Gst.init(None)
    start_watchdog()
    start_focus_watch()

    # Au démarrage, le node gamescope peut tarder : attente courte (~30 s).
    for _ in range(15):
        if find_screen_node():
            break
        log.info("aucun node écran PipeWire pour l'instant, attente…")
        time.sleep(2)

    attempt = 0     # rang de la stratégie dans la série d'échecs en cours
    fails = 0
    hint = None     # node déjà connu après une relance : pas de pw-dump de plus
    while True:
        strategies = pick_strategies(hint)
        hint = None
        backend, n, disp = strategies[attempt % len(strategies)]
        result = run_backend(backend, n, disp)
        if result == "normal":
            # En stream (tuyau vers ffmpeg), SEUL graceful_exit arrête le feeder :
            # une fin de flux (node disparu au changement de jeu) n'est pas un
            # arrêt demandé → on se rebranche, sinon le live meurt.
            if STDOUT_MODE:
                attempt = 0
                time.sleep(0.5)
                continue
            break  # arrêt demandé (process tué par stop_screen_camera)
        if result == "restart":
            # Capture figée : on repart du début (node re-cherché), sans le
            # délai des échecs — le chien de garde a déjà attendu.
            RESTART.clear()
            hint = RESTART_HINT["node"]
            RESTART_HINT["node"] = None
            attempt = 0
            fails = 0
            time.sleep(0.1)
            continue
        # erreur → stratégie suivante, petite pause anti-boucle-folle.
        attempt += 1
        fails += 1
        # Backoff progressif : quand AUCUNE source ne marche (typiquement hors
        # gamescope, en Bureau), spinner à 2s épuisait les FD. On plafonne à 30s.
        time.sleep(min(2 + fails, 30))


if __name__ == "__main__":
    if PROBE_MODE:
        sz = probe_source_size()
        if not sz:
            sys.exit(1)
        print(f"{sz[0]}x{sz[1]}")
        sys.exit(0)
    main()
