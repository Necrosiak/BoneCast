"""BoneCast — backend Twitch (OAuth device flow + titre/catégorie Helix + overlay chat).
Incrément 1 : login, titre, catégorie, overlay. Le streaming RTMP arrive à l'incrément 2.
Config PAR COMPTE Steam : ~/.config/bonecast-<accountid>.json (tokens = secrets, chmod 600)."""
import os
import shutil
import sys
from json import load, dump, dumps as json_dumps
from pathlib import Path
from asyncio import Lock, create_task, current_task as _current_task
from time import time

from decky import logger, DECKY_PLUGIN_DIR  # type: ignore

sys.path.append(DECKY_PLUGIN_DIR)
import bonecast_env as bcenv  # noqa: E402
import ssl as _ssl

# plugin_loader est un binaire PyInstaller figé : son python n'expose pas les CA
# du système par défaut → toute requête HTTPS échoue avec « Cannot connect to host
# X:443 ssl:default [certificate verify failed] ». On construit un contexte SSL
# pointant explicitement sur le bundle CA système (même astuce que Steamcord/updater.py).
_SSL_CTX = None


def _ssl_context():
    global _SSL_CTX
    if _SSL_CTX is not None:
        return _SSL_CTX
    for ca in ("/etc/pki/tls/certs/ca-bundle.crt",
               "/etc/ssl/certs/ca-certificates.crt",
               "/etc/ssl/cert.pem"):
        try:
            if os.path.exists(ca):
                _SSL_CTX = _ssl.create_default_context(cafile=ca)
                return _SSL_CTX
        except Exception:
            pass
    _SSL_CTX = _ssl.create_default_context()
    return _SSL_CTX


def sys_python():
    """Python SYSTÈME (pour les bindings gi/Gst de gst_camera.py).
    /usr/bin/python n'existe pas sur Debian/Ubuntu (sauf python-is-python3) →
    résoudre python3 du PATH d'abord."""
    import shutil as _sh
    return _sh.which("python3") or _sh.which("python") or "/usr/bin/python"


async def stream_watcher(stream, is_err=False, prefix="[bonecast]", secrets=()):
    """Recopie stdout/stderr d'un sous-process dans le journal Decky.

    secrets : chaînes masquées avant écriture (clé de stream que ffmpeg
    recopie dans ses erreurs avec l'adresse RTMP complète)."""
    if stream is None:
        return
    secrets = [x for x in secrets if isinstance(x, str) and len(x) >= 4]
    while True:
        line = await stream.readline()
        if not line:
            break
        msg = line.decode(errors="ignore").rstrip()
        for x in secrets:
            msg = msg.replace(x, "***")
        if msg:
            (logger.warning if is_err else logger.info)(f"{prefix} {msg}")


# Decky enregistre son PROPRE module `updater` dans sys.modules → un simple
# `import updater` renverrait celui-là (sans is_autoupdate_enabled). On charge
# notre fichier par chemin sous un nom unique pour éviter la collision. Depuis
# defaults/ (toujours dans le zip + synchronisé par le deploy).
import importlib.util as _ilu  # noqa: E402
_upath = Path(DECKY_PLUGIN_DIR) / "defaults" / "updater.py"
if not _upath.exists():
    _upath = Path(DECKY_PLUGIN_DIR) / "updater.py"
try:
    _uspec = _ilu.spec_from_file_location("bc_updater", str(_upath))
    updater = _ilu.module_from_spec(_uspec)
    _uspec.loader.exec_module(updater)
except Exception as _e:                       # best-effort : le plugin survit sans updater
    logger.warning(f"[updater] indisponible : {_e!r}")
    updater = None


_overlay_mods = {}


def _load_overlay_module(name):
    """Modules rangés dans twitch_overlay/ (jamais à la racine du plugin :
    l'updater ne peut pas y créer de fichier). Chargés une seule fois."""
    if name in _overlay_mods:
        return _overlay_mods[name]
    for base in (Path(DECKY_PLUGIN_DIR) / "twitch_overlay",
                 Path(DECKY_PLUGIN_DIR) / "defaults" / "twitch_overlay"):
        f = base / f"{name}.py"
        if f.exists():
            spec = _ilu.spec_from_file_location(f"bc_{name}", str(f))
            mod = _ilu.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _overlay_mods[name] = mod
            return mod
    raise FileNotFoundError(f"{name}.py")


def _load_audio_split():
    """Séparation du son du jeu et de Discord."""
    return _load_overlay_module("audio_split")


def _load_alert_feed():
    """#28 : module des alertes."""
    return _load_overlay_module("alert_feed")


# Nombre de vérifications de release et délai entre deux. La vérif part quelques
# secondes après le backend, c'est-à-dire souvent AVANT que le réseau soit
# joignable : les journaux de la machine de test montrent trois démarrages sur
# quatre qui meurent sur « Temporary failure in name resolution ». Rien ne
# réessayait, donc le plugin restait sur sa version jusqu'au démarrage
# suivant — qui échouait de la même façon.
UPDATE_CHECK_TRIES = 10
UPDATE_CHECK_DELAY_S = 30


async def _recheck(updater):
    """`updater.check()`, réessayé tant que c'est le réseau qui manque."""
    from asyncio import sleep as _sleep
    info = await updater.check()
    for _ in range(UPDATE_CHECK_TRIES - 1):
        if not info.get("error"):
            break
        await _sleep(UPDATE_CHECK_DELAY_S)
        info = await updater.check()
    return info


def _decky_loader_identity():
    """(pid, start time) of the Decky Loader process this backend runs under, or
    None (not on Linux, or not started by Decky)."""
    import os
    pid = os.getppid()
    for _ in range(8):
        if pid <= 1:
            return None
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                cmdline = f.read()
            with open(f"/proc/{pid}/stat") as f:
                fields = f.read().rsplit(")", 1)[1].split()
        except (OSError, IndexError):
            return None
        if cmdline.startswith(b"Decky Loader"):
            return pid, fields[19]
        pid = int(fields[1])
    return None


async def _exit_with_decky_loader(log, interval=15):
    """A restart of plugin_loader leaves the old plugin backends running on
    their own (measured 02/11/2026: eight orphans, one growing to 4.5 GB).
    Leave as soon as the Decky Loader that started this backend is gone."""
    import asyncio
    import os
    identity = _decky_loader_identity()
    if identity is None:
        return
    pid, started = identity
    while True:
        await asyncio.sleep(interval)
        try:
            with open(f"/proc/{pid}/stat") as f:
                alive = f.read().rsplit(")", 1)[1].split()[19] == started
        except (OSError, IndexError):
            alive = False
        if not alive:
            log("Decky Loader is gone: stopping this orphaned plugin backend")
            os._exit(0)


class Plugin:
    # ── OAuth Twitch (device code flow, client public — pas de secret) ───────
    _TWITCH_CLIENT_ID = "idbnwqbkqyrzesxct1ztkejyf5aj6z"
    # clips:edit = bouton « Clip » ; user:write:chat = envoi de messages chat ;
    # user:read:follows = liste des chaînes suivies actuellement en direct.
    # moderator:read:followers = nouveaux followers affichés dans l'overlay.
    # Les logins existants n'ont PAS ces scopes → les endpoints renvoient 401 et
    # le front invite à se reconnecter (device flow re-demande tout).
    _TWITCH_SCOPES = ("channel:read:stream_key channel:manage:broadcast "
                      "clips:edit user:write:chat user:read:follows")
    # moderator:read:followers (follows dans l overlay) : code prêt mais PAS
    # encore demandé — à ajouter ici quand la fonction sera testée et livrée.
    _TWITCH_JUST_CHATTING = "509658"          # game_id « Just Chatting »
    _tw_device = None                          # état transitoire du device flow
    _overlay_proc = None
    _overlay_platform = None                   # "twitch" | "youtube" (un overlay à la fois)
    _watch_proc = None                          # helper GTK : lives Twitch par-dessus le jeu
    _watch_start_lock = None                    # évite deux starts QAM simultanés
    _start_stream_lock = None                   # un seul lancement de live à la fois
    _start_overlay_lock = None                  # un seul lancement d'overlay à la fois
    _stream_proc = None                        # ffmpeg RTMP (live Twitch ou YouTube)
    _stream_platform = None                    # "twitch" | "youtube" | "custom" | "record" (un seul à la fois)
    _camera_feeder = None                      # gst_camera.py --stdout → tuyau → ffmpeg
    # Reprise du live (BoneCast #1, demandé par dreemur-e) : réseau coupé, ffmpeg
    # mort, « Arrêter » par erreur ou redémarrage de la machine → pendant
    # `resume_window` secondes le live peut reprendre SANS en créer un nouveau
    # (même live YouTube, même lien pour les spectateurs).
    _RESUME_CHOICES = (0, 15, 30, 60, 120)
    _resume = None                             # {"platform", "until"} : reconnexion auto en cours
    _yt_end_task = None                        # fin YouTube différée (arrêt manuel / reboot)
    _stream_started = 0.0
    _pending_stream_alert = None
    _stream_alert_seq = 0
    _TWITCH_INGEST = "rtmp://ingest.global-contribute.live-video.net/app"
    _OVERLAY_DEFAULTS = {"opacity": 62, "fontSize": 13, "width": 360,
                         "height": 460, "pos": "tl", "badges": True, "thirdParty": True,
                         "withLive": False, "border": True, "outline": 0}
    _OVERLAY_POS = ("tl", "tr", "bl", "br", "left", "right")   # left/right = barre (#14)
    _UI_LOCALES = ("en", "fr", "de", "es", "it", "pt", "nl", "pl", "ru", "zh-CN", "zh-TW", "ja", "ko")
    _WATCH_DEFAULTS = {"streams": [], "layout": "corner_br", "scale": 1.0,
                       "opacity": 0.5, "max_fps": 30, "audio": "", "volume": 1.0}
    # ── Réglages du stream (par compte Steam) ────────────────────────────────
    _RES_PRESETS = {"720p": (1280, 720), "800p": (1280, 800),
                    "900p": (1600, 900), "1080p": (1920, 1080), "source": (0, 0)}
    _STREAM_DEFAULTS = {"resolution": "720p", "fps": 30, "bitrate": 4500,
                        "audio_bitrate": 160, "keyframe": 2,
                        "encoder": "auto", "mic": False, "discord_audio": False,
                        "record": False, "effort": "balanced",
                        # #19 : mixeur (volumes en %, réglables en direct) et
                        # réduction du bruit du micro (au démarrage du live).
                        "vol_game": 100, "vol_mic": 100, "vol_discord": 100,
                        "mic_denoise": "off",
                        # #33 : micro et sortie à diffuser ("" = automatique).
                        "mic_device": "", "game_device": "",
                        "crop_16_9": False}
    _MIX_KEYS = {"vol_game": "game", "vol_mic": "mic", "vol_discord": "discord"}
    # Mesuré le 01/12 (bruit rose -60 dB) : léger -13 dB, fort -22 dB de bruit,
    # niveau de la voix inchangé ; ~2 % d'un cœur sur la BC-250. highpass coupe
    # en plus le grondement sous 80 Hz (souffle, bureau, ventilateur).
    _DENOISE = {"light": "highpass=f=80,afftdn=nr=12:nf=-50",
                "strong": "highpass=f=80,afftdn=nr=20:nf=-45"}
    # Webcam : réglage de l'appareil, commun à Twitch, YouTube et RTMP.
    _WEBCAM_DEFAULTS = {"on": False, "pos": "mr", "size": 25,
                        "preview": True, "opacity": 0.8,
                        # #24 : bascule webcam plein écran / jeu pendant le live
                        "full": False, "full_start": False, "full_buttons": [],
                        # #18 : avatar PNG à la place de la caméra, et niveau du
                        # micro (dBFS) à partir duquel il parle
                        "source": "camera", "avatar_db": -38,
                        # #38 : zoom de la caméra en %, recadré au centre
                        "zoom": 100}
    _AVATAR_SLOTS = ("idle", "talk", "idle_blink", "talk_blink")
    _AVATAR_DB = (-60, -15)
    _AVATAR_MAX_BYTES = 20 * 1024 * 1024
    _WEBCAM_POS = ("tl", "tr", "ml", "mr", "bl", "br")
    _WEBCAM_SIZES = (15, 20, 25, 33)
    # Effort de l'encodeur LOGICIEL (x264) : moins d'effort = moins de CPU (le jeu
    # garde ses images sur un Deck), plus d'effort = image plus nette au même débit.
    # Idée de dreemur-e (BoneCast #1).
    _X264_PRESETS = {"light": "superfast", "balanced": "veryfast", "quality": "faster"}
    _vaapi_ok = None                           # cache détection VAAPI (AMD/Intel)
    _nvenc_ok = None                           # cache détection NVENC (Nvidia)
    _x264_ok = None                            # cache détection libx264 (ffmpeg-free Fedora = absent)
    _gst_py_ok = False                         # cache : bindings gi/Gst du python système OK
    # ── Mute micro à la volée (n'affecte QUE le stream, pas le vocal Discord) ──
    _mic_active = False                        # micro inclus dans le stream courant ?
    _mic_so_idx = None                         # source-output ffmpeg qui capte le micro
    _mic_muted = False                         # micro coupé sur le stream (live)
    # ── BRB (pause à l'antenne) + enregistrement local ────────────────────────
    _brb_on = False                            # écran pause affiché par le feeder (SIGUSR1/2)
    _brb_restore_mic = False                   # micro auto-muté par le BRB → à rétablir
    _record_path = None                        # fichier mkv du live/enregistrement courant
    _cam_zmq_port = None                       # commande ffmpeg (zmq) de la webcam incrustée
    _cam_relay = None                          # processus qui lit la webcam (cam_relay.py, #29)
    _cam_lost = False                          # webcam débranchée pendant le live
    _cam_full = None                           # #24 : webcam en plein écran à l'antenne
    _cam_full_w = None                         # (largeur en coin, largeur plein écran) ou None
    _cam_full_busy = False
    _last_cam = None                           # dernière bascule par raccourci
    _cam_preview_proc = None                   # aperçu de la webcam à l'écran (cam_preview.py)
    _cam_preview_size = None                   # taille des images d'aperçu écrites par ffmpeg
    _avatar_pct = None                         # #18 : largeur de l'avatar (% de l'image), ou None
    _avatar_src = None                         # #18 : micro écouté par l'avatar
    # #7 : pastille « en direct » en haut de l'écran
    _LIVEBAR_DEFAULTS = {"on": False, "pos": "tc", "status": True, "timer": True, "opacity": 0.7}
    _LIVEBAR_POS = ("tl", "tc", "tr", "bl", "bc", "br")
    # #37 : lecture du chat à voix haute (chat_tts.py), pendant un live seulement
    _TTS_DEFAULTS = {"on": False, "stream": False, "names": True, "volume": 80,
                     "speed": 100, "gap": 3, "voice": "auto", "natural": ""}
    _TTS_LIMITS = {"volume": (10, 100), "speed": (60, 160), "gap": (1, 30)}
    _tts_proc = None
    _tts_say = None                            # essai de la voix
    _tts_lock = None
    _tts_dl = None                             # voix naturelle en téléchargement : {"id", "pct"}
    _livebar_task = None
    _livebar_proc = None
    _record_only = False                       # session sans RTMP (enregistrement seul)
    _alert_feed = None                         # #28 : page d'alertes incrustée dans le live
    # #30 : raccourci manette du clip (lecteur actif seulement en live Twitch)
    _pad_watcher = None
    _pad_rescan_task = None
    _pad_chords = {}                           # {"clip": (boutons…), "cam": (boutons…)}
    _pad_active = frozenset()                  # raccourcis dont tous les boutons sont tenus
    _pad_holds = {}                            # raccourci -> minuterie d'appui
    _pad_last_fire = 0.0
    _last_clip = None
    _CLIP_HOLD_S = 0.5                         # appui tenu : pas de clip par erreur
    _CLIP_COOLDOWN_S = 10                      # un clip à la fois
    # ── Pont audio Discord (activable si Steamcord présent) ───────────────────
    _DISCORD_SINK = "bonecast_discord"         # sortie virtuelle : voix Discord
    _GAME_SINK = "bonecast_game"               # sortie virtuelle : tout le reste
    _ba_args = ("", True)                      # (sortie choisie, Discord à part)
    _ba_watch = None                           # tâche qui relie les nouveaux programmes

    # ── Config par compte Steam ─────────────────────────────────────────────
    @classmethod
    def _cfg_path(cls):
        try:
            acc = bcenv.steam_account_id()
        except Exception:
            acc = "default"
        return os.path.expanduser(f"~/.config/bonecast-{acc}.json")

    @classmethod
    def _load_cfg(cls):
        try:
            with open(cls._cfg_path()) as f:
                return load(f)
        except Exception:
            return {}

    @classmethod
    def _save_cfg(cls, cfg):
        p = cls._cfg_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            dump(cfg, f)
        os.chmod(p, 0o600)     # tokens + clé = secrets

    # Steam main-menu entry (same option as Steamcord #86). Steam's localStorage
    # can come back with an older value after a restart, so this file decides.
    @classmethod
    def _menu_path(cls):
        import decky  # type: ignore
        return os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "menu-entry.json")

    @classmethod
    async def get_menu_entry(cls):
        try:
            with open(cls._menu_path(), encoding="utf-8") as f:
                value = load(f).get("menu")
        except Exception:
            return None
        return value if value in ("on", "off") else None

    @classmethod
    async def set_menu_entry(cls, on=True):
        p = cls._menu_path()
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                dump({"menu": "on" if on else "off"}, f)
            os.replace(p + ".tmp", p)
        except Exception as e:
            logger.warning(f"save {p} failed: {e!r}")
            return {"ok": False}
        return {"ok": True}

    @classmethod
    async def get_config(cls):
        """État exposé au frontend — JAMAIS de token/clé en clair."""
        cfg = cls._load_cfg()
        oauth = cfg.get("oauth") or {}
        yt = cfg.get("youtube") or {}
        ov = cls._overlay_proc
        ov_on = ov is not None and ov.returncode is None
        ov_pf = cls._overlay_platform if ov_on else None
        return {
            "steamcord_overlay": cls._steamcord_overlay_running(),
            "logged_in": bool(oauth.get("access_token")),
            "login": oauth.get("login", ""),
            "session_expired": bool(oauth.get("expired")),
            "key_set": bool(cfg.get("key")),
            "title": cfg.get("title", ""),
            "game_name": cfg.get("game_name", ""),
            "clip_duration": cls._clip_duration(cfg),
            "clip_shortcut": cls._clip_shortcut_cfg(cfg),
            # #28 : jamais l'adresse elle-même (elle contient le jeton du service).
            "alerts": cls._alerts_public(cfg),
            # Chaîne de l'overlay : override manuel sinon = ta propre chaîne (login OAuth).
            "channel": cfg.get("channel") or oauth.get("login", ""),
            "overlay_on": ov_pf == "twitch",
            "overlay_platform": ov_pf,
            "overlay": {**cls._OVERLAY_DEFAULTS, **(cfg.get("overlay") or {})},
            "watching": cls._watch_proc is not None and cls._watch_proc.returncode is None,
            "watch": {**cls._WATCH_DEFAULTS, **(cfg.get("watch") or {})},
            "streaming": cls._stream_proc is not None
            and cls._stream_proc.returncode is None,
            "stream": cls._shared_stream(cfg),
            "steamcord": cls._steamcord_present(),
            "webcam": cls._webcam_cfg(cfg),
            "livebar": cls._livebar_cfg(cfg),
            "tts": cls._tts_public(cfg),
            "platform": cls._stream_platform if (cls._stream_proc is not None
                                                 and cls._stream_proc.returncode is None) else None,
            "youtube": {
                "login_available": cls._yt_login_available(),
                "logged_in": bool((yt.get("oauth") or {}).get("access_token")),
                "channel": yt.get("channel_title", ""),
                "key_set": bool(yt.get("key")),
                "title": yt.get("title", ""),
                "privacy": yt.get("privacy") if yt.get("privacy") in cls._YT_PRIVACY else "public",
                "latency": yt.get("latency") if yt.get("latency") in cls._YT_LATENCY else "normal",
                "stream": cls._shared_stream(cfg),
                "chat_channel": yt.get("chat_channel", ""),
                "chat_source": cls._yt_chat_source(cfg),
                "can_send": bool((yt.get("oauth") or {}).get("access_token")),
                "overlay_on": ov_pf == "youtube",
                "overlay": {**cls._OVERLAY_DEFAULTS, **(yt.get("overlay") or {})},
            },
            # RTMP personnalisé (TikTok, Kick… BoneCast #4) : l'adresse du
            # serveur est affichée, la clé jamais.
            "custom": {
                "url": (cfg.get("custom") or {}).get("url", ""),
                "key_set": bool((cfg.get("custom") or {}).get("key")),
                "stream": cls._shared_stream(cfg),
            },
        }

    @staticmethod
    def _valid_rtmp_url(url):
        from urllib.parse import urlparse
        if not isinstance(url, str) or len(url) > 500 or any(c.isspace() or ord(c) < 32 for c in url):
            return False
        try:
            u = urlparse(url)
            u.port
        except ValueError:
            return False
        return u.scheme in ("rtmp", "rtmps") and bool(u.hostname)

    @classmethod
    async def custom_set_settings(cls, settings=None):
        """Serveur RTMP(S) et clé de stream personnalisés. Chaîne vide = effacer."""
        s = settings if isinstance(settings, dict) else {}
        cfg = cls._load_cfg()
        cu = cfg.setdefault("custom", {})
        if isinstance(s.get("url"), str):
            url = s["url"].strip()
            if url and not cls._valid_rtmp_url(url):
                return {"ok": False, "error": "bad_url"}
            if url:
                cu["url"] = url
            else:
                cu.pop("url", None)
        if isinstance(s.get("key"), str):
            k = s["key"].strip()
            if len(k) > 500 or any(c.isspace() or ord(c) < 32 for c in k):
                return {"ok": False, "error": "bad_key"}
            if k:
                cu["key"] = k
            else:
                cu.pop("key", None)
        cls._save_cfg(cfg)
        return {"ok": True}

    @staticmethod
    def _secure_ingest(url):
        """#11 : adresse RTMP en clair de Twitch ou YouTube → leur équivalent
        chiffré (RTMPS, port 443), pour que la clé de stream ne circule jamais
        en clair. Toute autre adresse est rendue telle quelle."""
        from urllib.parse import urlparse
        try:
            u = urlparse(url or "")
        except ValueError:
            return url
        if u.scheme != "rtmp" or u.port not in (None, 1935):
            return url
        host = (u.hostname or "").lower()
        tail = u.path + (f"?{u.query}" if u.query else "")
        if host.endswith((".contribute.live-video.net", ".global-contribute.live-video.net")):
            return f"rtmps://{host}:443{tail}"
        if host in ("a.rtmp.youtube.com", "b.rtmp.youtube.com"):
            return f"rtmps://{host[0]}.rtmps.youtube.com:443{tail}"
        return url

    _rtmps_ok = None

    @classmethod
    async def _rtmps_available(cls):
        """ffmpeg sait-il parler RTMPS (compilé avec TLS) ? Testé une fois."""
        if cls._rtmps_ok is not None:
            return cls._rtmps_ok
        from asyncio import create_subprocess_exec, wait_for
        from subprocess import PIPE, DEVNULL
        ok = False
        try:
            p = await create_subprocess_exec("ffmpeg", "-hide_banner", "-protocols",
                                             stdout=PIPE, stderr=DEVNULL,
                                             env=bcenv.user_env())
            out, _ = await wait_for(p.communicate(), timeout=10)
            # La liste « Output: » suit celle des entrées.
            outputs = out.decode(errors="ignore").split("Output:", 1)[-1]
            ok = "rtmps" in outputs.split()
        except Exception:
            ok = False
        cls._rtmps_ok = ok
        logger.info(f"[stream] RTMPS (connexion chiffrée) = {'dispo' if ok else 'ABSENT'}")
        return ok

    _librtmp = None

    @classmethod
    async def _stream_env(cls, ingest):
        """Environnement du ffmpeg du live. Sur Fedora/Bazzite, ffmpeg parle RTMP
        avec librtmp, qui prend le premier message de TLS 1.3 pour une coupure :
        « handshake failed » et aucun live, ni Twitch ni YouTube (mesuré avec
        librtmp 2.6). On limite alors ce seul processus à TLS 1.2 : la connexion
        reste chiffrée."""
        env = dict(bcenv.user_env())
        if not (ingest or "").lower().startswith("rtmps://"):
            return env
        if cls._librtmp is None:
            from asyncio import create_subprocess_exec, wait_for
            from subprocess import PIPE, DEVNULL
            try:
                p = await create_subprocess_exec("ffmpeg", "-hide_banner", "-buildconf",
                                                 stdout=PIPE, stderr=DEVNULL, env=env)
                out, _ = await wait_for(p.communicate(), timeout=10)
                cls._librtmp = b"--enable-librtmp" in out
                logger.info(f"[stream] RTMP par librtmp = {'oui (TLS 1.2)' if cls._librtmp else 'non'}")
            except Exception as e:
                logger.warning(f"[stream] ffmpeg -buildconf : {e!r}")
        if cls._librtmp:
            for base in (Path(DECKY_PLUGIN_DIR), Path(DECKY_PLUGIN_DIR) / "defaults"):
                conf = base / "twitch_overlay" / "gnutls-tls12.conf"
                if conf.is_file():
                    env["GNUTLS_SYSTEM_PRIORITY_FILE"] = str(conf)
                    break
        return env

    @staticmethod
    def _rtmp_target(ingest, key):
        """Adresse finale : serveur + « / » + clé (la clé peut être vide quand le
        service la met déjà dans l'adresse)."""
        return f"{ingest.rstrip('/')}/{key}" if key else ingest

    @staticmethod
    def _steamcord_present():
        """Steamcord installé ? → active l'option « son Discord dans le stream »."""
        return os.path.isdir(os.path.expanduser("~/homebrew/plugins/Steamcord"))

    # ── HTTP ────────────────────────────────────────────────────────────────
    @classmethod
    async def _http(cls, method, url, *, headers=None, data=None,
                    params=None, json_body=None):
        import aiohttp
        from json import loads
        conn = aiohttp.TCPConnector(ssl=_ssl_context())
        async with aiohttp.ClientSession(connector=conn) as s:
            async with s.request(method, url, headers=headers, data=data,
                                 params=params, json=json_body) as r:
                txt = await r.text()
                try:
                    body = loads(txt) if txt else {}
                except Exception:
                    body = {"raw": txt}
                return r.status, body

    # ── OAuth device flow ───────────────────────────────────────────────────
    @classmethod
    async def _store_tokens(cls, tok):
        cfg = cls._load_cfg()
        oauth = cfg.get("oauth") or {}
        oauth.pop("expired", None)
        oauth["access_token"] = tok["access_token"]
        if tok.get("refresh_token"):
            oauth["refresh_token"] = tok["refresh_token"]
        oauth["expires_at"] = time() + int(tok.get("expires_in", 3600))
        st, v = await cls._http(
            "GET", "https://id.twitch.tv/oauth2/validate",
            headers={"Authorization": f"Bearer {tok['access_token']}"})
        if st == 200:
            oauth["user_id"] = v.get("user_id", "")
            oauth["login"] = v.get("login", "")
            oauth["scopes"] = v.get("scopes", [])
        cfg["oauth"] = oauth
        cls._save_cfg(cfg)
        try:
            await cls.fetch_stream_key()
        except Exception as e:
            logger.warning(f"[twitch] fetch key: {e!r}")

    @classmethod
    async def auth_start(cls):
        """Démarre le device flow → code à saisir sur twitch.tv/activate."""
        try:
            st, body = await cls._http(
                "POST", "https://id.twitch.tv/oauth2/device",
                data={"client_id": cls._TWITCH_CLIENT_ID, "scopes": cls._TWITCH_SCOPES})
            if st != 200 or "device_code" not in body:
                return {"ok": False, "error": body.get("message") or f"http {st}"}
            cls._tw_device = {
                "device_code": body["device_code"],
                "interval": int(body.get("interval", 5)),
                "expires_at": time() + int(body.get("expires_in", 1800)),
            }
            return {"ok": True, "user_code": body["user_code"],
                    "verification_uri": body.get("verification_uri")
                    or "https://www.twitch.tv/activate",
                    "interval": int(body.get("interval", 5))}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    @classmethod
    async def auth_poll(cls):
        """Poll-é par le frontend : 'pending' jusqu'à l'autorisation, puis 'ok'."""
        dev = cls._tw_device
        if not dev:
            return {"status": "idle"}
        if time() > dev["expires_at"]:
            cls._tw_device = None
            return {"status": "expired"}
        try:
            st, body = await cls._http(
                "POST", "https://id.twitch.tv/oauth2/token",
                data={"client_id": cls._TWITCH_CLIENT_ID,
                      "scopes": cls._TWITCH_SCOPES,
                      "device_code": dev["device_code"],
                      "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
            if st == 200 and body.get("access_token"):
                cls._tw_device = None
                await cls._store_tokens(body)
                cfg = cls._load_cfg()
                return {"status": "ok", "login": (cfg.get("oauth") or {}).get("login", "")}
            msg = str(body.get("message", "")).lower()
            if "expired" in msg:
                cls._tw_device = None
                return {"status": "expired"}
            if "denied" in msg:
                cls._tw_device = None
                return {"status": "denied"}
            return {"status": "pending"}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    @classmethod
    async def logout(cls):
        try:
            cfg = cls._load_cfg()
            cfg.pop("oauth", None)
            cfg.pop("key", None)
            cls._save_cfg(cfg)
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ── Helix ────────────────────────────────────────────────────────────────
    @classmethod
    async def _bearer(cls):
        cfg = cls._load_cfg()
        oauth = cfg.get("oauth") or {}
        at = oauth.get("access_token")
        if not at:
            return None
        if time() < oauth.get("expires_at", 0) - 60:
            return at
        # Un seul renouvellement à la fois : un jeton de renouvellement Twitch peut
        # ne servir qu'une fois, un second appel simultané perdrait la session.
        if cls._tw_refresh_lock is None:
            cls._tw_refresh_lock = Lock()
        async with cls._tw_refresh_lock:
            oauth = cls._load_cfg().get("oauth") or {}
            if time() < oauth.get("expires_at", 0) - 60:
                return oauth.get("access_token")     # renouvelé pendant l'attente
            rt = oauth.get("refresh_token")
            if not rt or oauth.get("expired"):
                return None
            st, body = await cls._http(
                "POST", "https://id.twitch.tv/oauth2/token",
                data={"client_id": cls._TWITCH_CLIENT_ID,
                      "grant_type": "refresh_token", "refresh_token": rt})
            if st == 200 and body.get("access_token"):
                await cls._store_tokens(body)
                return body["access_token"]
            logger.warning(f"[twitch] renouvellement refusé : http {st}")
            if st in (400, 401):
                # Refus définitif (pas une panne réseau) : le menu propose de se
                # reconnecter. La clé de stream, elle, reste enregistrée.
                cfg = cls._load_cfg()
                if (cfg.get("oauth") or {}).get("refresh_token") == rt:
                    cfg["oauth"]["expired"] = True
                    cls._save_cfg(cfg)
            return None

    _tw_refresh_lock = None

    @classmethod
    async def twitch_session(cls):
        """État de la session Twitch, demandé à l'ouverture de l'onglet Live."""
        try:
            await cls._bearer()
        except Exception as e:                       # hors ligne : on ne conclut rien
            logger.warning(f"[twitch] session : {e!r}")
        return {"expired": bool((cls._load_cfg().get("oauth") or {}).get("expired"))}

    @classmethod
    async def _api(cls, method, path, *, params=None, json_body=None):
        at = await cls._bearer()
        if not at:
            return None, {"error": "not_logged_in"}
        headers = {"Authorization": f"Bearer {at}", "Client-Id": cls._TWITCH_CLIENT_ID}
        return await cls._http(method, "https://api.twitch.tv/helix/" + path,
                               headers=headers, params=params, json_body=json_body)

    @classmethod
    def _broadcaster_id(cls):
        return (cls._load_cfg().get("oauth") or {}).get("user_id", "")

    @classmethod
    async def get_followed_live(cls):
        """Retourne les lives des chaînes suivies, rafraîchis à la demande.

        L'endpoint Helix est paginé : on le parcourt entièrement plutôt que de
        masquer les lives au-delà de la première centaine. Seules les données
        utiles au QAM sont renvoyées, jamais le token OAuth.
        """
        cfg = cls._load_cfg()
        oauth = cfg.get("oauth") or {}
        if not oauth.get("access_token") or not oauth.get("user_id"):
            return {"ok": False, "error": "not_logged_in"}
        if "user:read:follows" not in (oauth.get("scopes") or []):
            return {"ok": False, "error": "missing_follow_scope"}
        lives, after = [], None
        # Une limite haute protège le QAM d'une réponse anormalement paginée,
        # tout en couvrant largement plus que les lives suivis usuels.
        for _page in range(20):
            params = {"user_id": oauth["user_id"], "first": 100}
            if after:
                params["after"] = after
            status, body = await cls._api("GET", "streams/followed", params=params)
            if status != 200:
                logger.warning(f"[watch] followed lives failed: http {status} {body!r}")
                if status in (401, 403):
                    return {"ok": False, "error": "missing_follow_scope"}
                return {"ok": False, "error": "followed_live_failed"}
            for stream in (body or {}).get("data") or []:
                login = str(stream.get("user_login") or "").lower()
                if login:
                    lives.append({
                        "login": login,
                        "name": stream.get("user_name") or login,
                        "title": stream.get("title") or "",
                        "game": stream.get("game_name") or "",
                        "viewers": int(stream.get("viewer_count") or 0),
                        # URL modèle Twitch ({width}×{height}), rendue par le
                        # frontend à une taille légère adaptée au QAM.
                        "thumbnail": stream.get("thumbnail_url") or "",
                    })
            after = ((body or {}).get("pagination") or {}).get("cursor")
            if not after:
                break
        return {"ok": True, "streams": lives}

    @classmethod
    async def fetch_stream_key(cls):
        """Récupère la clé de stream via l'API → cfg['key'] (jamais renvoyée au front)."""
        bid = cls._broadcaster_id()
        if not bid:
            return None
        st, body = await cls._api("GET", "streams/key", params={"broadcaster_id": bid})
        data = (body or {}).get("data") or []
        if st == 200 and data and data[0].get("stream_key"):
            cfg = cls._load_cfg()
            cfg["key"] = data[0]["stream_key"]
            cls._save_cfg(cfg)
            return cfg["key"]
        return None

    @classmethod
    async def _resolve_game(cls, name):
        name = (name or "").strip()
        if not name:
            return cls._TWITCH_JUST_CHATTING
        st, body = await cls._api("GET", "games", params={"name": name})
        data = (body or {}).get("data") or []
        return data[0].get("id") if data else None

    @classmethod
    async def update_channel(cls, title=None, game_name=None):
        """MAJ titre et/ou catégorie (PATCH /helix/channels) — marche en direct."""
        bid = cls._broadcaster_id()
        if not bid:
            return {"ok": False, "error": "not_logged_in"}
        cfg = cls._load_cfg()
        payload = {}
        if title is not None:
            payload["title"] = str(title)[:140]
            cfg["title"] = payload["title"]
        if game_name is not None:
            gid = await cls._resolve_game(game_name)
            cfg["game_name"] = game_name
            if gid:
                payload["game_id"] = gid   # sinon jeu absent du catalogue → on garde l'ancienne
        cls._save_cfg(cfg)
        if not payload:
            return {"ok": True, "no_change": True}
        st, body = await cls._api("PATCH", "channels",
                                  params={"broadcaster_id": bid}, json_body=payload)
        if st in (200, 204):
            return {"ok": True, "game_matched": "game_id" in payload}
        return {"ok": False, "error": (body or {}).get("message") or f"http {st}"}

    @classmethod
    async def set_title(cls, title: str = ""):
        return await cls.update_channel(title=title)

    @classmethod
    async def set_game(cls, game_name: str = ""):
        return await cls.update_channel(game_name=game_name)

    # ── YouTube ──────────────────────────────────────────────────────────────
    # Même modèle que Twitch : connexion par code (google.com/device), puis la
    # clé de stream et le live sont créés par l'API. La clé MANUELLE reste en
    # secours : tant que Google n'a pas vérifié l'appli, la connexion est
    # plafonnée (comptes de test) et les jetons expirent au bout de 7 jours.
    #
    # Client « TV et appareils à saisie limitée » : Google exige le secret dans
    # ce flux, mais le déclare lui-même non confidentiel pour ce type de client
    # (il est embarqué dans chaque appli de TV). Vide = connexion masquée.
    _YT_CLIENT_ID = "617671992109-u15vhd4phh25qgjnnp0j20ej42i39b1h.apps.googleusercontent.com"
    _YT_CLIENT_SECRET = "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"
    _YT_SCOPE = "https://www.googleapis.com/auth/youtube"
    _YT_INGEST = "rtmp://a.rtmp.youtube.com/live2"
    _YT_API = "https://www.googleapis.com/youtube/v3/"
    _YT_GAMING = "20"                          # catégorie « Jeux vidéo »
    _YT_PRIVACY = ("public", "unlisted", "private")
    # contentDetails.latencyPreference de liveBroadcasts. « normal » ≈ 20 s de
    # retard (mesuré par dreemur-e, #1) ; ultraLow ≈ 5 s mais YouTube y coupe
    # certaines options (sous-titres, 1440p et plus). Défaut YouTube = normal.
    _YT_LATENCY = ("normal", "low", "ultraLow")
    _yt_device = None

    @classmethod
    def _yt_cfg(cls, cfg=None):
        cfg = cfg if cfg is not None else cls._load_cfg()
        return cfg.setdefault("youtube", {})

    @classmethod
    def _yt_login_available(cls):
        return bool(cls._YT_CLIENT_ID and cls._YT_CLIENT_SECRET)

    @classmethod
    async def yt_auth_start(cls):
        if not cls._yt_login_available():
            return {"ok": False, "error": "login_unavailable"}
        try:
            st, body = await cls._http(
                "POST", "https://oauth2.googleapis.com/device/code",
                data={"client_id": cls._YT_CLIENT_ID, "scope": cls._YT_SCOPE})
            if st != 200 or "device_code" not in body:
                return {"ok": False, "error": body.get("error_description")
                        or body.get("error") or f"http {st}"}
            cls._yt_device = {
                "device_code": body["device_code"],
                "interval": int(body.get("interval", 5)),
                "expires_at": time() + int(body.get("expires_in", 1800)),
            }
            return {"ok": True, "user_code": body["user_code"],
                    "verification_uri": body.get("verification_url")
                    or "https://www.google.com/device"}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    @classmethod
    async def yt_auth_poll(cls):
        dev = cls._yt_device
        if not dev:
            return {"status": "idle"}
        if time() > dev["expires_at"]:
            cls._yt_device = None
            return {"status": "expired"}
        try:
            st, body = await cls._http(
                "POST", "https://oauth2.googleapis.com/token",
                data={"client_id": cls._YT_CLIENT_ID,
                      "client_secret": cls._YT_CLIENT_SECRET,
                      "device_code": dev["device_code"],
                      "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
            if st == 200 and body.get("access_token"):
                cls._yt_device = None
                await cls._yt_store_tokens(body)
                return {"status": "ok", "login": cls._yt_cfg().get("channel_title", "")}
            err = str(body.get("error", ""))
            if err == "expired_token":
                cls._yt_device = None
                return {"status": "expired"}
            if err == "access_denied":
                cls._yt_device = None
                return {"status": "denied"}
            return {"status": "pending"}       # authorization_pending / slow_down
        except Exception as e:
            return {"status": "error", "error": str(e)}

    @classmethod
    async def _yt_store_tokens(cls, tok):
        cfg = cls._load_cfg()
        yt = cls._yt_cfg(cfg)
        oauth = yt.get("oauth") or {}
        oauth["access_token"] = tok["access_token"]
        if tok.get("refresh_token"):
            oauth["refresh_token"] = tok["refresh_token"]
        oauth["expires_at"] = time() + int(tok.get("expires_in", 3600))
        yt["oauth"] = oauth
        cls._save_cfg(cfg)
        # Nom de la chaîne, pour l'afficher comme « @login » côté Twitch.
        st, body = await cls._yt_api("GET", "channels",
                                     params={"part": "snippet", "mine": "true"})
        items = (body or {}).get("items") or []
        if st == 200 and items:
            sn = items[0].get("snippet") or {}
            cfg = cls._load_cfg()
            yt = cls._yt_cfg(cfg)
            yt["channel_title"] = sn.get("title", "")
            yt["channel_id"] = items[0].get("id", "")
            yt["channel_handle"] = sn.get("customUrl", "")
            cls._save_cfg(cfg)

    @classmethod
    async def yt_logout(cls):
        cfg = cls._load_cfg()
        yt = cls._yt_cfg(cfg)
        for k in ("oauth", "channel_title", "channel_handle", "channel_id", "stream_id",
                  "api_key", "api_ingest", "broadcast_id", "live_chat_id"):
            yt.pop(k, None)
        cls._save_cfg(cfg)
        return {"ok": True}

    @classmethod
    async def _yt_bearer(cls):
        oauth = cls._yt_cfg().get("oauth") or {}
        at = oauth.get("access_token")
        if not at:
            return None
        if time() < oauth.get("expires_at", 0) - 60:
            return at
        rt = oauth.get("refresh_token")
        if not rt:
            return None
        st, body = await cls._http(
            "POST", "https://oauth2.googleapis.com/token",
            data={"client_id": cls._YT_CLIENT_ID,
                  "client_secret": cls._YT_CLIENT_SECRET,
                  "grant_type": "refresh_token", "refresh_token": rt})
        if st == 200 and body.get("access_token"):
            cfg = cls._load_cfg()
            o = cls._yt_cfg(cfg).setdefault("oauth", {})
            o["access_token"] = body["access_token"]
            o["expires_at"] = time() + int(body.get("expires_in", 3600))
            cls._save_cfg(cfg)
            return body["access_token"]
        if (body or {}).get("error") == "invalid_grant":
            # Jeton révoqué ou expiré (7 jours en mode test chez Google) :
            # on se déconnecte proprement plutôt que d'échouer à chaque live.
            logger.info("[youtube] refresh refusé (invalid_grant) — déconnexion")
            await cls.yt_logout()
        return None

    @classmethod
    async def _yt_api(cls, method, path, *, params=None, json_body=None):
        at = await cls._yt_bearer()
        if not at:
            return None, {"error": "not_logged_in"}
        return await cls._http(method, cls._YT_API + path,
                               headers={"Authorization": f"Bearer {at}"},
                               params=params, json_body=json_body)

    @staticmethod
    def _yt_error(body, st):
        err = (body or {}).get("error")
        if isinstance(err, dict):
            reason = ((err.get("errors") or [{}])[0]).get("reason") or ""
            return reason or err.get("message") or f"http {st}"
        return str(err or f"http {st}")

    @classmethod
    async def _yt_ensure_stream(cls):
        """Flux d'ingestion réutilisable → (clé, url d'ingestion), créé une fois."""
        yt = cls._yt_cfg()
        sid = yt.get("stream_id")
        if sid:
            st, body = await cls._yt_api("GET", "liveStreams",
                                         params={"part": "cdn", "id": sid})
            items = (body or {}).get("items") or []
            if st == 200 and items:
                ing = (items[0].get("cdn") or {}).get("ingestionInfo") or {}
                if ing.get("streamName"):
                    return ing["streamName"], ing.get("ingestionAddress") or cls._YT_INGEST
        st, body = await cls._yt_api(
            "POST", "liveStreams", params={"part": "snippet,cdn,contentDetails"},
            json_body={"snippet": {"title": "BoneCast"},
                       "cdn": {"ingestionType": "rtmp", "resolution": "variable",
                               "frameRate": "variable"},
                       "contentDetails": {"isReusable": True}})
        if st not in (200, 201):
            raise RuntimeError(cls._yt_error(body, st))
        ing = (body.get("cdn") or {}).get("ingestionInfo") or {}
        cfg = cls._load_cfg()
        y = cls._yt_cfg(cfg)
        y["stream_id"] = body.get("id")
        cls._save_cfg(cfg)
        return ing.get("streamName"), ing.get("ingestionAddress") or cls._YT_INGEST

    @classmethod
    async def _yt_create_broadcast(cls):
        """Crée le live (titre, visibilité), démarrage/arrêt auto, lié au flux."""
        cfg = cls._load_cfg()
        yt = cls._yt_cfg(cfg)
        title = (yt.get("title") or "").strip() or "BoneCast live"
        privacy = yt.get("privacy") if yt.get("privacy") in cls._YT_PRIVACY else "public"
        latency = yt.get("latency") if yt.get("latency") in cls._YT_LATENCY else "normal"
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        st, body = await cls._yt_api(
            "POST", "liveBroadcasts", params={"part": "snippet,status,contentDetails"},
            json_body={"snippet": {"title": title[:100], "scheduledStartTime": now},
                       "status": {"privacyStatus": privacy,
                                  "selfDeclaredMadeForKids": False},
                       # autoStart : YouTube passe le live à l'antenne dès que
                       # le flux arrive ; pas de phase « test » sans moniteur.
                       "contentDetails": {"latencyPreference": latency,
                                          "enableAutoStart": True,
                                          "enableAutoStop": cls._resume_window() < 60,
                                          "monitorStream": {"enableMonitorStream": False}}})
        if st not in (200, 201):
            raise RuntimeError(cls._yt_error(body, st))
        bid = body.get("id")
        sid = yt.get("stream_id")
        st, b2 = await cls._yt_api("POST", "liveBroadcasts/bind",
                                   params={"part": "id", "id": bid, "streamId": sid})
        if st != 200:
            raise RuntimeError(cls._yt_error(b2, st))
        cfg = cls._load_cfg()
        y = cls._yt_cfg(cfg)
        y["broadcast_id"] = bid
        y["live_chat_id"] = (body.get("snippet") or {}).get("liveChatId", "")
        cls._save_cfg(cfg)
        cls._yt_write_live_hint(y.get("channel_id", ""), bid)
        # Catégorie « Jeux vidéo » : l'API ne permet pas de choisir le jeu.
        await cls._yt_api("PUT", "videos", params={"part": "snippet"},
                          json_body={"id": bid, "snippet": {"title": title[:100],
                                                            "categoryId": cls._YT_GAMING}})
        return bid

    @classmethod
    def _yt_schedule_end(cls, delay):
        """Termine le live YouTube dans `delay` s, sauf reprise d'ici là. L'échéance
        est aussi écrite dans la config : après un redémarrage, _main la reprend."""
        from asyncio import sleep
        if cls._yt_end_task is not None:
            cls._yt_end_task.cancel()
        cfg = cls._load_cfg()
        if not cls._yt_cfg(cfg).get("broadcast_id"):
            return
        cls._yt_cfg(cfg)["broadcast_end_at"] = int(time() + delay)
        cls._save_cfg(cfg)

        async def _later():
            await sleep(delay)
            cls._yt_end_task = None
            if cls._stream_platform == "youtube" or (cls._resume or {}).get("platform") == "youtube":
                return                           # repris entre-temps
            logger.info("[youtube] pas de reprise → live terminé")
            await cls._yt_end_broadcast()
        cls._yt_end_task = create_task(_later())

    @classmethod
    async def _yt_reuse_broadcast(cls):
        """Un live YouTube de cette session est encore ouvert (coupure, Arrêter par
        erreur, redémarrage) → on le reprend au lieu d'en créer un nouveau."""
        bid = cls._yt_cfg().get("broadcast_id")
        if not bid:
            return False
        try:
            st, body = await cls._yt_api("GET", "liveBroadcasts",
                                         params={"part": "status", "id": bid})
            items = (body or {}).get("items") or [] if st == 200 else []
            life = ((items[0].get("status") or {}).get("lifeCycleStatus") if items else None)
        except Exception as e:
            logger.warning(f"[youtube] état du live précédent: {e!r}")
            life = None
        if life in ("ready", "testStarting", "testing", "liveStarting", "live"):
            if cls._yt_end_task is not None:
                cls._yt_end_task.cancel()
                cls._yt_end_task = None
            cfg = cls._load_cfg()
            cls._yt_cfg(cfg).pop("broadcast_end_at", None)
            cls._save_cfg(cfg)
            logger.info(f"[youtube] reprise du live {bid} ({life})")
            return True
        logger.info(f"[youtube] live précédent {bid} non repris ({life})")
        await cls._yt_end_broadcast()            # range broadcast_id / indice du chat
        return False

    @classmethod
    async def _yt_end_broadcast(cls):
        """Termine le live côté YouTube (l'arrêt auto prend sinon ~1 min)."""
        if cls._yt_end_task is not None and cls._yt_end_task is not _current_task():
            cls._yt_end_task.cancel()
        cls._yt_end_task = None
        bid = cls._yt_cfg().get("broadcast_id")
        if not bid:
            return
        try:
            await cls._yt_api("POST", "liveBroadcasts/transition",
                              params={"part": "id", "id": bid, "broadcastStatus": "complete"})
        except Exception:
            pass
        cfg = cls._load_cfg()
        cls._yt_cfg(cfg).pop("broadcast_id", None)
        cls._yt_cfg(cfg).pop("broadcast_end_at", None)
        cls._save_cfg(cfg)
        cls._yt_write_live_hint("", "")

    # Un live privé ou non répertorié n'apparaît PAS sur /channel/<id>/live :
    # l'overlay attendait à l'infini (test 29/09). On lui donne l'ID de la vidéo
    # qu'on vient de créer ; yt_chat.py relit ce fichier à chaque tentative, donc
    # un overlay ouvert avant le live le trouve aussi. Vide = plus de live.
    _YT_LIVE_HINT = "/tmp/bonecast-yt-live.json"

    @classmethod
    def _yt_write_live_hint(cls, channel_id, video_id):
        try:
            if not video_id:
                if os.path.exists(cls._YT_LIVE_HINT):
                    os.remove(cls._YT_LIVE_HINT)
                return
            with open(cls._YT_LIVE_HINT, "w") as f:
                dump({"channel": channel_id, "video": video_id}, f)
        except Exception as e:
            logger.warning(f"[youtube] live hint: {e!r}")

    @classmethod
    def _yt_chat_source(cls, cfg=None):
        """Chaîne dont l'overlay lit le chat : saisie manuelle, sinon sa propre
        chaîne quand on est connecté (comme pour Twitch)."""
        yt = (cfg if cfg is not None else cls._load_cfg()).get("youtube") or {}
        return (yt.get("chat_channel") or yt.get("channel_id") or "").strip()

    @classmethod
    async def yt_send_chat(cls, message: str = ""):
        """Message dans le chat de SON live YouTube (connexion requise)."""
        message = (message or "").strip()
        if not message:
            return {"ok": False, "error": "empty"}
        yt = cls._yt_cfg()
        if not (yt.get("oauth") or {}).get("access_token"):
            return {"ok": False, "error": "not_logged_in"}
        chat_id = yt.get("live_chat_id")
        if not chat_id or cls._stream_platform != "youtube":
            return {"ok": False, "error": "not_live"}
        st, body = await cls._yt_api(
            "POST", "liveChat/messages", params={"part": "snippet"},
            json_body={"snippet": {"liveChatId": chat_id, "type": "textMessageEvent",
                                   "textMessageDetails": {"messageText": message[:200]}}})
        if st in (200, 201):
            return {"ok": True}
        return {"ok": False, "error": cls._yt_error(body, st)}

    @classmethod
    async def yt_set_settings(cls, settings=None):
        """Titre, visibilité, clé manuelle (chaîne vide = effacer la clé)."""
        cfg = cls._load_cfg()
        yt = cls._yt_cfg(cfg)
        s = settings if isinstance(settings, dict) else {}
        if isinstance(s.get("title"), str):
            yt["title"] = s["title"].strip()[:100]
        if s.get("privacy") in cls._YT_PRIVACY:
            yt["privacy"] = s["privacy"]
        if s.get("latency") in cls._YT_LATENCY:
            yt["latency"] = s["latency"]
        if isinstance(s.get("chat_channel"), str):
            yt["chat_channel"] = s["chat_channel"].strip()
        if isinstance(s.get("key"), str):
            k = s["key"].strip()
            if k:
                yt["key"] = k
            else:
                yt.pop("key", None)
        cls._save_cfg(cfg)
        title_live = False
        # En direct : le titre part aussi sur le live en cours.
        if "title" in s and cls._stream_platform == "youtube" and yt.get("broadcast_id") \
                and (yt.get("oauth") or {}).get("access_token"):
            st, _ = await cls._yt_api(
                "PUT", "videos", params={"part": "snippet"},
                json_body={"id": yt["broadcast_id"],
                           "snippet": {"title": yt.get("title") or "BoneCast live",
                                       "categoryId": cls._YT_GAMING}})
            title_live = st == 200
        return {"ok": True, "title_live": title_live}

    # ── Overlay chat ─────────────────────────────────────────────────────────
    @classmethod
    def _overlay_state_dir(cls, platform="twitch"):
        try:
            acc = bcenv.steam_account_id()
        except Exception:
            acc = "default"
        sub = "youtube_overlay" if platform == "youtube" else "twitch_overlay"
        return os.path.expanduser(f"~/.local/share/bonecast/{sub}/{acc}")

    @classmethod
    def _overlay_holder(cls, cfg, platform):
        """Réglages d'apparence : ceux de Twitch à la racine, ceux de YouTube à part."""
        return cls._yt_cfg(cfg) if platform == "youtube" else cfg

    @classmethod
    def _write_overlay_state(cls, cfg=None, platform="twitch"):
        cfg = cls._load_cfg() if cfg is None else cfg
        d = cls._overlay_state_dir(platform)
        os.makedirs(d, exist_ok=True)
        st = {**cls._OVERLAY_DEFAULTS, **(cls._overlay_holder(cfg, platform).get("overlay") or {})}
        st["lang"] = cfg.get("ui_locale") if cfg.get("ui_locale") in cls._UI_LOCALES else "en"
        with open(os.path.join(d, "overlay_state.json"), "w") as f:
            dump(st, f)

    @staticmethod
    def _scope_error(st, body):
        """401/403 Helix = token sans le scope (login antérieur à l'ajout) →
        le front invite à se reconnecter (le device flow re-demande tout)."""
        if st in (401, 403):
            return {"ok": False, "error": "missing_scope",
                    "detail": (body or {}).get("message", "")}
        return None

    # ── Alertes (#28) ────────────────────────────────────────────────────────
    @classmethod
    def _alerts_cfg(cls, cfg=None):
        a = (cfg if cfg is not None else cls._load_cfg()).get("alerts") or {}
        return {"on": bool(a.get("on")), "url": a.get("url") or ""}

    @classmethod
    def _alerts_public(cls, cfg=None):
        a = cls._alerts_cfg(cfg)
        host = ""
        if a["url"]:
            try:
                host = _load_alert_feed().url_host(a["url"])
            except Exception:
                host = "?"
        return {"on": a["on"], "url_set": bool(a["url"]), "host": host,
                "active": cls._alert_feed is not None}

    @classmethod
    async def set_alerts(cls, settings=None):
        """Adresse de l'Alert Box (StreamElements, Streamlabs…) et interrupteur.
        url "" = effacer. Prise en compte au prochain live."""
        if not isinstance(settings, dict):
            return {"ok": False, "error": "invalid"}
        cfg = cls._load_cfg()
        a = cls._alerts_cfg(cfg)
        if "url" in settings and settings["url"] is not None:
            raw = str(settings["url"]).strip()
            if raw:
                url = _load_alert_feed().safe_alert_url(raw)
                if not url:
                    return {"ok": False, "error": "invalid_url"}
                a["url"] = url
                a["on"] = True
            else:
                a["url"], a["on"] = "", False
        if settings.get("on") is not None:
            a["on"] = bool(settings["on"]) and bool(a["url"])
        cfg["alerts"] = a
        cls._save_cfg(cfg)
        return {"ok": True, "alerts": cls._alerts_public(cfg)}

    @classmethod
    async def _stop_alerts(cls):
        feed, cls._alert_feed = cls._alert_feed, None
        if feed is not None:
            try:
                await feed.stop()
            except Exception as e:
                logger.warning(f"[alertes] arrêt : {e!r}")

    # #30 : durée du clip, choisie dans l'onglet Twitch. Twitch accepte de 5 à
    # 60 s (30 par défaut) via le paramètre `duration` de POST /helix/clips.
    _CLIP_DURATIONS = (15, 30, 45, 60)

    @classmethod
    def _clip_duration(cls, cfg=None):
        d = (cfg if cfg is not None else cls._load_cfg()).get("clip_duration")
        return d if d in cls._CLIP_DURATIONS else 30

    @classmethod
    async def set_clip_duration(cls, seconds=30):
        try:
            seconds = int(seconds)
        except (TypeError, ValueError):
            return {"ok": False, "error": "invalid"}
        if seconds not in cls._CLIP_DURATIONS:
            return {"ok": False, "error": "invalid"}
        cfg = cls._load_cfg()
        cfg["clip_duration"] = seconds
        cls._save_cfg(cfg)
        return {"ok": True, "clip_duration": seconds}

    # ── Raccourci manette du clip (#30) ──────────────────────────────────────
    @classmethod
    def _clip_shortcut_cfg(cls, cfg=None):
        sc = (cfg if cfg is not None else cls._load_cfg()).get("clip_shortcut") or {}
        buttons = [b for b in (sc.get("buttons") or []) if isinstance(b, int)]
        return {"enabled": bool(sc.get("enabled")) and bool(buttons), "buttons": buttons}

    @classmethod
    async def set_clip_shortcut(cls, settings=None):
        """{"buttons": [...]} enregistre et active ; [] efface ; {"enabled": b}."""
        if not isinstance(settings, dict):
            return {"ok": False, "error": "invalid"}
        cfg = cls._load_cfg()
        sc = cls._clip_shortcut_cfg(cfg)
        if settings.get("buttons") is not None:
            raw = settings["buttons"]
            if not isinstance(raw, list) or len(raw) > 4 \
                    or not all(isinstance(b, int) for b in raw):
                return {"ok": False, "error": "invalid"}
            buttons = sorted(set(raw))
            if err := cls._chord_error(buttons, cls._webcam_cfg(cfg)["full_buttons"]):
                return {"ok": False, "error": err}
            sc = {"enabled": bool(buttons), "buttons": buttons}
        if settings.get("enabled") is not None:
            sc["enabled"] = bool(settings["enabled"]) and bool(sc["buttons"])
        cfg["clip_shortcut"] = sc
        cls._save_cfg(cfg)
        cls._pad_refresh()
        return {"ok": True, "clip_shortcut": sc}

    @staticmethod
    def _chord_error(buttons, other):
        """Un raccourci lisible en jeu, différent de l'autre."""
        supported = _load_overlay_module("pad_watch").HID_SUPPORTED_BUTTONS
        if any(b not in supported for b in buttons):
            return "unsupported"
        return "taken" if buttons and buttons == sorted(other) else ""

    # Réglage d'un raccourci : Steam ne transmet pas au menu les palettes de
    # certaines manettes (#30, 8BitDo Ultimate 2C). On lit donc aussi les
    # manettes en direct, seulement le temps du réglage.
    _CHORD_GRACE_S = 0.25          # le A qui a cliqué « Définir » ne compte pas
    _CHORD_TIMEOUT_S = 10
    _chord_fut = None

    @classmethod
    async def capture_pad_chord(cls):
        """Boutons du prochain accord, une fois tous relâchés ; [] sinon."""
        from asyncio import TimeoutError as AioTimeout, get_running_loop, wait_for
        cls._cancel_chord()
        loop = get_running_loop()
        fut = cls._chord_fut = loop.create_future()
        start, pre, acc = loop.time(), set(), set()

        def on_change(held):
            if loop.time() - start < cls._CHORD_GRACE_S:
                pre.update(held)
            pre.intersection_update(held)
            acc.update(held - pre)
            if acc and not held and not fut.done():
                fut.set_result(sorted(acc))

        watcher = None
        try:
            pw = _load_overlay_module("pad_watch")
            watcher = pw.HidControllerWatcher(loop, on_change, log=logger.info)
            watcher.rescan()
            ids = await wait_for(fut, cls._CHORD_TIMEOUT_S)
            logger.info(f"[pad] réglage du raccourci : {len(ids)} bouton(s) lus en direct")
            return {"ok": True, "buttons": ids}
        except AioTimeout:
            return {"ok": True, "buttons": []}
        except Exception as e:
            logger.warning(f"[pad] réglage du raccourci : {e!r}")
            return {"ok": False, "buttons": []}
        finally:
            if watcher is not None:
                watcher.close()
            if cls._chord_fut is fut:
                cls._chord_fut = None

    @classmethod
    def _cancel_chord(cls):
        fut, cls._chord_fut = cls._chord_fut, None
        if fut is not None and not fut.done():
            fut.set_result([])

    @classmethod
    async def cancel_pad_chord(cls):
        cls._cancel_chord()
        return {"ok": True}

    @classmethod
    def _pad_wanted(cls):
        """Raccourcis utiles maintenant : le clip en live Twitch, la webcam
        plein écran (#24) dès qu'elle est dans le live ou l'enregistrement."""
        p = cls._stream_proc
        if p is None or p.returncode is not None:
            return {}
        cfg, chords = cls._load_cfg(), {}
        sc = cls._clip_shortcut_cfg(cfg)
        if sc["enabled"] and not cls._record_only and cls._stream_platform == "twitch":
            chords["clip"] = tuple(sc["buttons"])
        cam = cls._webcam_cfg(cfg)["full_buttons"]
        if cam and cls._cam_full_w:
            chords["cam"] = tuple(cam)
        return chords

    @classmethod
    def _pad_refresh(cls):
        """Lecteur de manette ouvert seulement pendant un live avec un raccourci
        réglé : rien n'est lu le reste du temps."""
        want = cls._pad_wanted()
        cls._pad_cancel_hold()
        cls._pad_chords = want
        cls._pad_active = frozenset()
        if not want:
            if cls._pad_watcher is not None:
                cls._pad_watcher.close()
                cls._pad_watcher = None
                logger.info("[pad] raccourcis manette : lecture arrêtée")
            if cls._pad_rescan_task is not None:
                cls._pad_rescan_task.cancel()
                cls._pad_rescan_task = None
            return
        try:
            if cls._pad_watcher is None:
                from asyncio import get_running_loop
                pw = _load_overlay_module("pad_watch")
                cls._pad_watcher = pw.HidControllerWatcher(
                    get_running_loop(), cls._on_pad_change, log=logger.info)
                logger.info("[pad] raccourcis manette : lecture démarrée")
            cls._pad_watcher.rescan()
            if cls._pad_rescan_task is None:
                cls._pad_rescan_task = create_task(cls._pad_rescan_loop())
        except Exception as e:
            logger.warning(f"[pad] raccourcis manette indisponibles : {e!r}")

    @classmethod
    async def _pad_rescan_loop(cls):
        """Manette branchée ou rallumée pendant le live : on la rouvre."""
        from asyncio import sleep
        try:
            while cls._pad_watcher is not None:
                await sleep(10)
                if cls._pad_watcher is not None:
                    cls._pad_watcher.rescan()
        finally:
            from asyncio import current_task
            if cls._pad_rescan_task is current_task():
                cls._pad_rescan_task = None

    @classmethod
    def _pad_cancel_hold(cls, *names):
        for name in names or tuple(cls._pad_holds):
            if h := cls._pad_holds.pop(name, None):
                h.cancel()

    @classmethod
    def _on_pad_change(cls, held):
        """Appelé par le lecteur à chaque changement des boutons tenus."""
        from asyncio import get_running_loop
        active = frozenset(n for n, b in cls._pad_chords.items() if all(x in held for x in b))
        # Un raccourci contenu dans un autre (L4 et L4 + R4) : le plus long gagne.
        active = frozenset(n for n in active if not any(
            set(cls._pad_chords[n]) < set(cls._pad_chords[m]) for m in active))
        cls._pad_cancel_hold(*(cls._pad_active - active) or ("",))
        for name in active - cls._pad_active:
            cls._pad_holds[name] = get_running_loop().call_later(
                cls._CLIP_HOLD_S, cls._pad_fire, name)
        cls._pad_active = active

    @classmethod
    def _pad_fire(cls, name="clip"):
        cls._pad_holds.pop(name, None)
        if name == "cam":
            create_task(cls._cam_full_by_shortcut())
            return
        now = time()
        if now - cls._pad_last_fire < cls._CLIP_COOLDOWN_S:
            logger.info("[clip] raccourci ignoré : clip déjà demandé il y a moins de 10 s")
            return
        cls._pad_last_fire = now
        create_task(cls._clip_by_shortcut())

    @classmethod
    async def _clip_by_shortcut(cls):
        try:
            r = await cls.create_clip()
        except Exception as e:
            r = {"ok": False, "error": repr(e)}
        prev = (cls._last_clip or {}).get("id", 0)
        cls._last_clip = {"id": prev + 1, "ok": bool(r.get("ok")),
                          "error": r.get("error", ""), "by": "shortcut"}
        logger.info(f"[clip] raccourci manette : {'clip créé' if r.get('ok') else r.get('error')}")

    @classmethod
    async def create_clip(cls):
        """Clip des dernières secondes du live (POST /helix/clips), durée #30."""
        bid = cls._broadcaster_id()
        if not bid:
            return {"ok": False, "error": "not_logged_in"}
        st, body = await cls._api("POST", "clips", params={
            "broadcaster_id": bid, "duration": str(cls._clip_duration())})
        if err := cls._scope_error(st, body):
            return err
        data = (body or {}).get("data") or []
        if st == 202 and data and data[0].get("id"):
            logger.info(f"[clip] créé: {data[0]['id']}")
            return {"ok": True, "id": data[0]["id"],
                    "edit_url": data[0].get("edit_url", "")}
        # 404 = pas en live (Twitch ne peut clipper qu'un stream actif)
        if st == 404:
            return {"ok": False, "error": "not_live"}
        return {"ok": False, "error": (body or {}).get("message") or f"http {st}"}

    @classmethod
    async def send_chat(cls, message: str = ""):
        """Envoie un message dans SON chat (POST /helix/chat/messages)."""
        message = (message or "").strip()
        if not message:
            return {"ok": False, "error": "empty"}
        bid = cls._broadcaster_id()
        if not bid:
            return {"ok": False, "error": "not_logged_in"}
        st, body = await cls._api(
            "POST", "chat/messages",
            json_body={"broadcaster_id": bid, "sender_id": bid,
                       "message": message[:500]})
        if err := cls._scope_error(st, body):
            return err
        data = (body or {}).get("data") or []
        if st == 200 and data and data[0].get("is_sent"):
            return {"ok": True}
        drop = (data[0].get("drop_reason") or {}) if data else {}
        return {"ok": False,
                "error": drop.get("message") or (body or {}).get("message")
                or f"http {st}"}

    @classmethod
    async def set_channel(cls, channel: str = ""):
        try:
            cfg = cls._load_cfg()
            cfg["channel"] = (channel or "").strip().lstrip("#").lower()
            cls._save_cfg(cfg)
            return {"ok": True, "channel": cfg["channel"]}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    @classmethod
    async def set_overlay_settings(cls, settings=None, platform="twitch"):
        try:
            cfg = cls._load_cfg()
            holder = cls._overlay_holder(cfg, platform)
            ov = {**cls._OVERLAY_DEFAULTS, **(holder.get("overlay") or {})}
            was_with_live = bool(ov.get("withLive"))
            for k in cls._OVERLAY_DEFAULTS:
                if isinstance(settings, dict) and settings.get(k) is not None:
                    ov[k] = settings[k]
            if ov.get("pos") not in cls._OVERLAY_POS:
                ov["pos"] = "tr"
            try:
                ov["opacity"] = max(0, min(95, int(ov["opacity"])))
            except (TypeError, ValueError):
                ov["opacity"] = cls._OVERLAY_DEFAULTS["opacity"]
            try:
                ov["outline"] = max(0, min(4, int(ov["outline"])))
            except (TypeError, ValueError):
                ov["outline"] = 0
            holder["overlay"] = ov
            cls._save_cfg(cfg)
            cls._write_overlay_state(cfg, platform)   # poll live par chat.html
            if bool(ov.get("withLive")) != was_with_live:
                await cls._overlay_apply_with_live(platform, bool(ov.get("withLive")))
            return {"ok": True, "overlay": ov}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    @classmethod
    async def start_overlay(cls, platform="twitch"):
        # Même course que start_stream (le processus n'existe qu'après l'await
        # de create_subprocess_exec) : un seul overlay, Twitch OU YouTube.
        if cls._start_overlay_lock is None:
            cls._start_overlay_lock = Lock()
        async with cls._start_overlay_lock:
            return await cls._start_overlay_unlocked(platform)

    @classmethod
    async def _start_overlay_unlocked(cls, platform="twitch"):
        platform = "youtube" if platform == "youtube" else "twitch"
        if cls._overlay_proc is not None and cls._overlay_proc.returncode is None:
            if cls._overlay_platform == platform:
                return {"ok": True, "already": True}
            return {"ok": False, "error": "busy", "platform": cls._overlay_platform}
        cfg = cls._load_cfg()
        if platform == "youtube":
            channel = cls._yt_chat_source(cfg)
            extra = ["--platform", "youtube", "--yt-source", channel]
        else:
            # Override manuel sinon = ta propre chaîne (login OAuth) → aucun pseudo à saisir.
            channel = (cfg.get("channel") or (cfg.get("oauth") or {}).get("login") or "").strip()
            extra = ["--channel", channel]
        if not channel:
            return {"ok": False, "error": "no_channel"}
        hint = await cls._overlay_python_hint()
        if hint:
            logger.warning(f"[overlay] {hint}")
            return {"ok": False, "error": "missing_deps", "hint": hint}
        from asyncio import create_subprocess_exec
        from subprocess import PIPE
        script = Path(DECKY_PLUGIN_DIR) / "twitch_overlay" / "overlay.py"
        if not script.exists():
            script = Path(DECKY_PLUGIN_DIR) / "defaults" / "twitch_overlay" / "overlay.py"
        d = cls._overlay_state_dir(platform)
        cls._write_overlay_state(cfg, platform)
        try:
            # Base = user_env() DIRECTEMENT (pas de .update() sur os.environ :
            # update ne peut pas RETIRER le LD_LIBRARY_PATH PyInstaller, et ce
            # /tmp/_MEI* casse libcurl/gio dans WebKit).
            try:
                env = dict(bcenv.user_env())
            except Exception:
                env = dict(os.environ)
            try:
                # DISPLAY/XAUTHORITY de la vraie session (env plugin_loader = pas
                # de cookie X → « Authorization required » et GTK meurt).
                env.update(bcenv.steam_display_env())
            except Exception:
                pass
            env.setdefault("DISPLAY", ":0")     # XWayland gamescope (over-game) ou KWin
            env["BONECAST_LIVE_BAR"] = cls._livebar_path()
            env["BONECAST_CAM_VIEW"] = cls._cam_preview_dir()
            cls._overlay_proc = await create_subprocess_exec(
                "/usr/bin/python3", str(script), *extra, "--state-dir", d,
                env=env, stdout=PIPE, stderr=PIPE)
            cls._overlay_platform = platform
            create_task(stream_watcher(cls._overlay_proc.stdout, prefix="[overlay]"))
            create_task(stream_watcher(cls._overlay_proc.stderr, True, prefix="[overlay]"))
            create_task(cls._chat_takes_cam_preview(cls._overlay_proc))
            logger.info(f"[overlay] démarré ({platform}: {channel})")
            # Un overlay qui meurt au démarrage (GTK/WebKit/X) laissait le QAM
            # afficher « activé » sans rien à l'écran (BoneCast #5) : on attend
            # un court instant et on remonte l'échec.
            from asyncio import wait_for as _wf
            proc = cls._overlay_proc
            try:
                await _wf(proc.wait(), 2.5)
            except Exception:
                pass
            if cls._overlay_proc is not proc:
                # #29: closed during these 2.5 s (stop_overlay doesn't take
                # the start lock); this used to end in an AttributeError.
                return {"ok": False, "error": "overlay_stopped"}
            if proc.returncode is not None:
                code = proc.returncode
                cls._overlay_proc = None
                cls._overlay_platform = None
                logger.warning(f"[overlay] arrêté au démarrage (code {code})")
                return {"ok": False, "error": "overlay_exited"}
            if platform == "twitch":
                cls._start_follows(d, cls._overlay_proc)
            return {"ok": True}
        except Exception as e:
            logger.warning(f"[overlay] start failed: {e!r}")
            return {"ok": False, "error": str(e)}

    @classmethod
    async def _chat_takes_cam_preview(cls, proc):
        """L'aperçu de la webcam passe dans la fenêtre du chat, puis retrouve la
        sienne quand le chat se ferme ou plante (#7)."""
        try:
            await cls._apply_cam_preview(cls._webcam_cfg())
            await proc.wait()
            await cls._apply_cam_preview(cls._webcam_cfg())
        except Exception as e:
            logger.warning(f"[campv] chat : {e!r}")

    # ── Nouveaux followers Twitch → overlay ────────────────────────────────
    # Les follows ne passent PAS par l'IRC (contrairement aux subs/raids/bits) :
    # Helix /channels/followers, lu toutes les 15 s tant que l'overlay Twitch
    # tourne. Le 1er appel sert de référence (pas de rafale d'anciens follows),
    # la suite est écrite dans follows.json, que chat.html relit comme son
    # fichier de réglages. Sans le scope (login antérieur) : rien, et le QAM
    # propose de se reconnecter.
    _follows_task = None
    _FOLLOWS_EVERY = 15

    @classmethod
    def _start_follows(cls, d, proc):
        oauth = cls._load_cfg().get("oauth") or {}
        if "moderator:read:followers" not in (oauth.get("scopes") or []):
            return
        if cls._follows_task is not None and not cls._follows_task.done():
            cls._follows_task.cancel()
        cls._follows_task = create_task(cls._follows_loop(d, proc))

    @classmethod
    def _write_follows(cls, d, events):
        path = os.path.join(d, "follows.json")
        try:
            with open(path + ".tmp", "w") as f:
                dump({"events": events}, f)
            os.replace(path + ".tmp", path)
        except Exception as e:
            logger.warning(f"[follows] écriture: {e!r}")

    @classmethod
    async def _follows_loop(cls, d, proc):
        from asyncio import sleep
        bid = cls._broadcaster_id()
        if not bid:
            return
        seen, events = None, []
        cls._write_follows(d, events)
        while cls._overlay_proc is proc and proc.returncode is None:
            try:
                st, body = await cls._api("GET", "channels/followers",
                                          params={"broadcaster_id": bid, "first": 20})
                if st in (401, 403):
                    logger.info(f"[follows] refusé (http {st}) — arrêt")
                    return
                if st == 200:
                    data = (body or {}).get("data") or []
                    if seen is None:
                        seen = {x.get("user_id") for x in data}
                    else:
                        new = [x for x in reversed(data) if x.get("user_id") not in seen]
                        for x in new:
                            seen.add(x.get("user_id"))
                            events.append({"id": x.get("user_id", ""),
                                           "name": x.get("user_name") or x.get("user_login", ""),
                                           "at": x.get("followed_at", "")})
                        if new:
                            events = events[-30:]
                            cls._write_follows(d, events)
            except Exception as e:
                logger.warning(f"[follows] {e!r}")
            await sleep(cls._FOLLOWS_EVERY)

    @classmethod
    async def stop_overlay(cls):
        proc = cls._overlay_proc
        cls._overlay_proc = None
        cls._overlay_auto = False                # fermé à la main = plus lié au live
        cls._overlay_platform = None
        if cls._follows_task is not None and not cls._follows_task.done():
            cls._follows_task.cancel()
        cls._follows_task = None
        if proc is not None and proc.returncode is None:
            try:
                proc.terminate()
                from asyncio import wait_for
                try:
                    await wait_for(proc.wait(), timeout=2)
                except Exception:
                    proc.kill()
            except Exception:
                pass
        return {"ok": True}

    @staticmethod
    def _steamcord_overlay_running():
        """#20 : l'overlay vocal/POV de Steamcord est-il ouvert ? gamescope
        n'affiche qu'UNE fenêtre « overlay externe » à la fois (celle
        d'opacité la plus haute, vu dans steamcompmgr.cpp) : avec celle de
        Steamcord, le chat de BoneCast ne peut pas s'afficher en même temps."""
        try:
            for pid in os.listdir("/proc"):
                if not pid.isdigit():
                    continue
                try:
                    with open(f"/proc/{pid}/cmdline", "rb") as f:
                        argv = f.read().split(b"\0")
                except OSError:
                    continue
                if any(x.endswith(b"/Steamcord/game_overlay/overlay.py") for x in argv[:3]):
                    return True
        except OSError:
            pass
        return False

    @classmethod
    async def get_overlay_status(cls):
        ov = cls._overlay_proc
        on = ov is not None and ov.returncode is None
        return {"overlay_on": on, "platform": cls._overlay_platform if on else None}

    # ── Visionnage Twitch : helper GTK/Cairo au-dessus de gamescope ─────────
    @classmethod
    def _watch_state_dir(cls):
        """État sans secret, relu à chaud par watch_overlay.py."""
        return os.path.expanduser("~/.local/share/bonecast/watch")

    @classmethod
    def _watch_settings(cls, cfg):
        raw = {**cls._WATCH_DEFAULTS, **(cfg.get("watch") or {})}
        # Les logins Twitch ne contiennent que lettres, chiffres et _. Cette
        # validation évite d'écrire des valeurs surprenantes dans le helper.
        import re
        streams = []
        for login in raw.get("streams") or []:
            login = str(login).strip().lower().lstrip("@")
            if re.fullmatch(r"[a-z0-9_]{1,25}", login) and login not in streams:
                streams.append(login)
            if len(streams) == 4:
                break
        return {
            "streams": streams,
            "layout": str(raw.get("layout") or "corner_br"),
            "scale": max(0.4, min(1.6, float(raw.get("scale", 1.0)))),
            "opacity": max(0.15, min(1.0, float(raw.get("opacity", 1.0)))),
            "max_fps": 60 if int(raw.get("max_fps", 30)) >= 60 else 30,
            "audio": str(raw.get("audio") or "").strip().lower().lstrip("@"),
            "volume": max(0.0, min(2.0, float(raw.get("volume", 1.0)))),
        }

    @classmethod
    def _write_watch_state(cls, cfg):
        d = cls._watch_state_dir()
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "state.json")
        tmp = p + ".new"
        with open(tmp, "w") as f:
            dump(cls._watch_settings(cfg), f)
        os.replace(tmp, p)  # le helper ne lit jamais un JSON à moitié écrit

    @classmethod
    async def set_watch_settings(cls, settings=None):
        try:
            cfg = cls._load_cfg()
            watch = {**cls._WATCH_DEFAULTS, **(cfg.get("watch") or {})}
            if isinstance(settings, dict):
                for key in cls._WATCH_DEFAULTS:
                    if key in settings:
                        watch[key] = settings[key]
            cfg["watch"] = watch
            cls._save_cfg(cfg)
            cls._write_watch_state(cfg)
            return {"ok": True, "watch": cls._watch_settings(cfg)}
        except Exception as e:
            logger.warning(f"[watch] settings failed: {e!r}")
            return {"ok": False, "error": str(e)}

    @classmethod
    async def start_watch(cls):
        # Le frontend peut réémettre l'action avant que create_subprocess_exec
        # ait renvoyé son PID. Sans verrou, les deux appels voient `_watch_proc`
        # à None et créent deux fenêtres GTK superposées.
        if cls._watch_start_lock is None:
            cls._watch_start_lock = Lock()
        async with cls._watch_start_lock:
            cfg = cls._load_cfg()
            watch = cls._watch_settings(cfg)
            if not watch["streams"]:
                return {"ok": False, "error": "no_watch_stream"}
            if cls._watch_proc is not None and cls._watch_proc.returncode is None:
                return {"ok": True, "already": True}
            script = Path(DECKY_PLUGIN_DIR) / "watch_overlay.py"
            if not script.exists():
                script = Path(DECKY_PLUGIN_DIR) / "defaults" / "watch_overlay.py"
            if not script.exists():
                return {"ok": False, "error": "watch_helper_missing"}
            cls._write_watch_state(cfg)
            from asyncio import create_subprocess_exec
            from subprocess import PIPE
            try:
                env = dict(bcenv.user_env())
                env.update(bcenv.steam_display_env())
                env.setdefault("DISPLAY", ":0")
                env["BONECAST_LIVE_BAR"] = cls._livebar_path()
                cls._watch_proc = await create_subprocess_exec(
                    sys_python(), str(script), "--state-dir", cls._watch_state_dir(),
                    env=env, stdout=PIPE, stderr=PIPE)
                create_task(stream_watcher(cls._watch_proc.stdout, prefix="[watch]"))
                create_task(stream_watcher(cls._watch_proc.stderr, True, prefix="[watch]"))
                logger.info(f"[watch] démarré : {', '.join(watch['streams'])}")
                return {"ok": True}
            except Exception as e:
                logger.warning(f"[watch] start failed: {e!r}")
                return {"ok": False, "error": str(e)}

    @classmethod
    async def stop_watch(cls):
        proc = cls._watch_proc
        cls._watch_proc = None
        if proc is not None and proc.returncode is None:
            try:
                proc.terminate()
                from asyncio import wait_for
                await wait_for(proc.wait(), timeout=3)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        return {"ok": True}

    # ── Streaming (RTMP via ffmpeg, images du jeu par un tuyau) ────────────────
    # Le jeu est capturé par gst_camera.py --stdout, qui écrit dans un tuyau lu par ffmpeg
    # (node PipeWire gamescope → seul chemin qui marche en mode jeu, gamescope
    # n'ayant pas de portail) ; ffmpeg le lit + le son du jeu (monitor du sink
    # par défaut), encode h264/aac et pousse en RTMP vers Twitch avec la clé
    # récupérée en OAuth. Réglages par compte Steam dans le cfg.
    @classmethod
    def _gst_environment(cls):
        """Env pour gst_camera.py : user_env (bus/affichage user + purge des LD_*
        PyInstaller) + VAAPI radeonsi."""
        try:
            env = dict(bcenv.user_env())
        except Exception:
            env = dict(os.environ)
        env["GST_VAAPI_ALL_DRIVERS"] = "1"
        env["LIBVA_DRIVER_NAME"] = "radeonsi"
        return env

    @classmethod
    async def _pactl_default(cls, what):
        """`pactl get-default-sink|get-default-source` (env user)."""
        from asyncio import create_subprocess_exec
        from subprocess import PIPE, DEVNULL
        try:
            p = await create_subprocess_exec(
                "pactl", what, stdout=PIPE, stderr=DEVNULL, env=bcenv.user_env())
            out, _ = await p.communicate()
            return out.decode().strip()
        except Exception:
            return ""

    # ── Micro et sortie à diffuser (BoneCast #33, th3tricster) ───────────────
    @staticmethod
    def _parse_devices(text):
        """`pactl list sinks|sources` (texte) → [(nom, description)]. Le format
        JSON de pactl vide les descriptions accentuées (« (null) », 17/12)."""
        out, name = [], None
        for line in text.splitlines():
            key, sep, val = line.strip().partition(": ")
            if not sep or not line.startswith("\t") or line.startswith("\t\t"):
                continue
            if key == "Name":
                name = val.strip()
            elif key == "Description" and name:
                desc = val.strip()
                out.append((name, desc if desc and desc != "(null)" else name))
                name = None
        return out

    @classmethod
    async def _audio_devices(cls, kind):
        """Micros (« sources ») ou sorties (« sinks ») qu'on peut choisir."""
        ok = cls._is_real_mic if kind == "sources" else cls._is_real_sink
        try:
            return [d for d in cls._parse_devices(await cls._pactl("list", kind)) if ok(d[0])]
        except Exception as e:
            logger.warning(f"[audio] liste des appareils : {e!r}")
            return []

    @staticmethod
    def _is_real_sink(name):
        return bool(name) and not name.startswith(("steamcord_", "bonecast_"))

    @classmethod
    async def _default_monitor(cls, choice=""):
        """Moniteur de la sortie choisie si elle est branchée, sinon de la
        sortie par défaut (= son du jeu)."""
        if choice:
            if any(n == choice for n, _ in await cls._audio_devices("sinks")):
                return f"{choice}.monitor"
            logger.warning(f"[audio] sortie choisie absente ({choice}) → sortie par défaut")
        sink = await cls._pactl_default("get-default-sink")
        return f"{sink}.monitor" if sink else "@DEFAULT_MONITOR@"

    @classmethod
    async def _default_source(cls, choice=""):
        """Source micro de l'option « ajouter le micro » : celle choisie si elle
        est branchée, sinon celle par défaut, sauf si c'est une source virtuelle
        (micro muet de Steamcord pendant un Go Live, monitor…) : on prend alors
        le vrai micro branché."""
        names = [n for n, _ in await cls._audio_devices("sources")]
        if choice:
            if choice in names:
                return choice
            logger.warning(f"[mic] micro choisi absent ({choice}) → micro automatique")
        default = await cls._pactl_default("get-default-source")
        mic = cls._pick_mic(default, names)
        if mic and mic != default:
            logger.info(f"[mic] source par défaut virtuelle ({default}) → micro réel {mic}")
        elif not mic:
            # Pas de vrai micro : capter le moniteur doublerait le son du jeu.
            logger.warning(f"[mic] aucun micro branché (défaut : {default or 'aucun'})")
        return mic or ""

    @classmethod
    async def get_audio_devices(cls):
        """Appareils proposés dans le menu, et ceux que « automatique » prendrait."""
        mics = await cls._audio_devices("sources")
        outs = await cls._audio_devices("sinks")
        auto = cls._pick_mic(await cls._pactl_default("get-default-source"), [n for n, _ in mics])
        sink = await cls._pactl_default("get-default-sink")
        return {"mics": [{"id": n, "name": d} for n, d in mics],
                "outputs": [{"id": n, "name": d} for n, d in outs],
                "auto_mic": dict(mics).get(auto, ""), "auto_output": dict(outs).get(sink, "")}

    # Test du micro (#33) : on parle, puis on s'entend. Le son reste en mémoire,
    # rien n'est écrit sur le disque.
    _MIC_TEST_S = 4
    _MIC_TEST_RATE = 48000
    _mic_test_pcm = None
    _mic_test_busy = False

    @staticmethod
    def _mic_verdict(db):
        """Crête en dBFS → « none », « low », « ok » ou « high »."""
        return "none" if db is None or db < -55 else "low" if db < -24 else "high" if db > -1 else "ok"

    @staticmethod
    def _peak_db(data):
        from array import array
        from math import log10
        samples = array("h")
        samples.frombytes(data[: len(data) // 2 * 2])
        if not samples:
            return None
        peak = max(max(samples), -min(samples)) / 32768.0
        return -90.0 if peak <= 0 else max(-90.0, 20.0 * log10(peak))

    @classmethod
    async def mic_test_record(cls):
        """Enregistre quelques secondes du micro du live, avec sa réduction de
        bruit et son volume. Refusé pendant un live : la réécoute y passerait."""
        from asyncio import create_subprocess_exec, wait_for
        from subprocess import PIPE, DEVNULL
        if cls._stream_proc is not None and cls._stream_proc.returncode is None:
            return {"ok": False, "error": "live"}
        if cls._mic_test_busy:
            return {"ok": False, "error": "busy"}
        cls._mic_test_busy = True
        cls._mic_test_pcm = p = None
        try:
            st = cls._shared_stream(cls._load_cfg())
            src = await cls._default_source(st.get("mic_device"))
            if not cls._is_real_mic(src):
                return {"ok": False, "error": "no_mic"}
            # PulseAudio applique un volume cubique : 50 % = un huitième.
            vol = (max(0, min(150, int(st.get("vol_mic", 100)))) / 100) ** 3
            chain = [f for f in (cls._DENOISE.get(st.get("mic_denoise")), f"volume={vol:.4f}") if f]
            p = await create_subprocess_exec(
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", *cls._PULSE_IN,
                "-i", src, "-t", str(cls._MIC_TEST_S), "-af", ",".join(chain),
                "-ac", "1", "-ar", str(cls._MIC_TEST_RATE), "-f", "s16le", "pipe:1",
                stdout=PIPE, stderr=DEVNULL, env=bcenv.user_env())
            data, _ = await wait_for(p.communicate(), cls._MIC_TEST_S + 6)
            db = cls._peak_db(data)
            if db is None:
                return {"ok": False, "error": "no_sound"}
            cls._mic_test_pcm = data
            name = dict(await cls._audio_devices("sources")).get(src, src)
            return {"ok": True, "device": name, "level_db": round(db, 1),
                    "verdict": cls._mic_verdict(db)}
        except Exception as e:
            logger.warning(f"[mic] test : {e!r}")
            return {"ok": False, "error": "failed"}
        finally:
            if p is not None and p.returncode is None:
                p.kill()
                await p.wait()
            cls._mic_test_busy = False

    @classmethod
    async def mic_test_play(cls):
        """Fait réentendre le test sur la sortie par défaut, puis l'oublie."""
        from asyncio import create_subprocess_exec, wait_for
        from subprocess import PIPE, DEVNULL
        data, cls._mic_test_pcm = cls._mic_test_pcm, None
        if not data or (cls._stream_proc is not None and cls._stream_proc.returncode is None):
            return {"ok": False}
        p = None
        try:
            # --volume : sans lui, le système redonne à pacat son dernier volume
            # mémorisé, parfois 0 % (constaté le 17/12).
            p = await create_subprocess_exec(
                "pacat", "--playback", "--volume=65536", "--client-name=BoneCast", "--raw",
                "--format=s16le", f"--rate={cls._MIC_TEST_RATE}", "--channels=1",
                stdin=PIPE, stdout=DEVNULL, stderr=DEVNULL, env=bcenv.user_env())
            await wait_for(p.communicate(data), cls._MIC_TEST_S + 6)
            return {"ok": p.returncode == 0}
        except Exception as e:
            logger.warning(f"[mic] réécoute : {e!r}")
            return {"ok": False}
        finally:
            if p is not None and p.returncode is None:
                p.kill()
                await p.wait()

    @staticmethod
    def _is_real_mic(name):
        n = (name or "").lower()
        return bool(n) and not n.startswith("@") and not n.endswith(".monitor") \
            and not n.startswith("steamcord_")

    @classmethod
    def _pick_mic(cls, default, names):
        """Le défaut s'il est un vrai micro, sinon le premier micro matériel."""
        if cls._is_real_mic(default):
            return default
        for n in names:
            if cls._is_real_mic(n) and n.startswith(("alsa_input.", "bluez_input.")):
                return n
        return None

    # ── Détection des encodeurs (matériel VAAPI si dispo, sinon logiciel) ─────
    @classmethod
    async def _vaapi_available(cls):
        """True si ffmpeg peut encoder en H264 matériel (VAAPI) sur ce GPU.
        Testé une fois puis mis en cache. Sur BC-250 (cyan_skillfish) = False
        (pas d'encode matériel) → on reste en logiciel x264."""
        if cls._vaapi_ok is not None:
            return cls._vaapi_ok
        from asyncio import create_subprocess_exec, wait_for
        from subprocess import DEVNULL
        ok = False
        dev = "/dev/dri/renderD128"
        if os.path.exists(dev):
            try:
                p = await create_subprocess_exec(
                    "ffmpeg", "-hide_banner", "-loglevel", "error",
                    "-init_hw_device", f"vaapi=va:{dev}", "-filter_hw_device", "va",
                    "-f", "lavfi", "-i", "testsrc=size=640x480:rate=30",
                    "-vf", "format=nv12,hwupload", "-c:v", "h264_vaapi",
                    "-t", "0.3", "-f", "null", "-",
                    stdout=DEVNULL, stderr=DEVNULL, env=bcenv.user_env())
                ok = (await wait_for(p.wait(), timeout=12)) == 0
            except Exception:
                ok = False
        cls._vaapi_ok = ok
        logger.info(f"[stream] encode matériel VAAPI = {'dispo' if ok else 'indisponible'}")
        return ok

    @classmethod
    async def _nvenc_available(cls):
        """True si ffmpeg peut encoder en H264 matériel NVENC (GPU Nvidia).
        Testé une fois puis mis en cache."""
        if cls._nvenc_ok is not None:
            return cls._nvenc_ok
        from asyncio import create_subprocess_exec, wait_for
        from subprocess import DEVNULL
        ok = False
        try:
            p = await create_subprocess_exec(
                "ffmpeg", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc=size=640x480:rate=30",
                "-c:v", "h264_nvenc", "-t", "0.3", "-f", "null", "-",
                stdout=DEVNULL, stderr=DEVNULL, env=bcenv.user_env())
            ok = (await wait_for(p.wait(), timeout=12)) == 0
        except Exception:
            ok = False
        cls._nvenc_ok = ok
        logger.info(f"[stream] encode matériel NVENC = {'dispo' if ok else 'indisponible'}")
        return ok

    @classmethod
    async def _x264_available(cls):
        """True si le ffmpeg présent embarque libx264 (l'encodeur logiciel du
        fallback). Le `ffmpeg` par défaut de Fedora (ffmpeg-free) ne l'a PAS —
        il faut le ffmpeg complet de RPM Fusion. Testé une fois puis en cache."""
        if cls._x264_ok is not None:
            return cls._x264_ok
        from asyncio import create_subprocess_exec, wait_for
        from subprocess import DEVNULL
        ok = False
        try:
            p = await create_subprocess_exec(
                "ffmpeg", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10",
                "-c:v", "libx264", "-t", "0.2", "-f", "null", "-",
                stdout=DEVNULL, stderr=DEVNULL, env=bcenv.user_env())
            ok = (await wait_for(p.wait(), timeout=12)) == 0
        except Exception:
            ok = False
        cls._x264_ok = ok
        logger.info(f"[stream] encode logiciel libx264 = {'dispo' if ok else 'ABSENT (ffmpeg-free ?)'}")
        return ok

    _overlay_py_ok = False

    @classmethod
    async def _overlay_python_hint(cls):
        """None si /usr/bin/python3 peut afficher l'overlay du chat, sinon le
        hint d'install pour cet OS. Il faut GTK 3 et libX11, plus WebKitGTK
        (4.1 ou 4.0) ou, à défaut, Pango, GdkPixbuf et pycairo pour le rendu
        Cairo (SteamOS n'a aucun WebKitGTK, BoneCast #5)."""
        if cls._overlay_py_ok:
            return None
        from asyncio import create_subprocess_exec
        from subprocess import DEVNULL, PIPE
        try:
            p = await create_subprocess_exec(
                "/usr/bin/python3", "-c",
                "import gi, ctypes\n"
                "miss=[]\n"
                "for n,v in (('Gtk','3.0'),('Gdk','3.0')):\n"
                "  try: gi.require_version(n,v)\n"
                "  except Exception: miss.append(n+' '+v)\n"
                "wk=False\n"
                "for v in ('4.1','4.0'):\n"
                "  try: gi.require_version('WebKit2',v); wk=True; break\n"
                "  except Exception: pass\n"
                "if not wk:\n"
                "  for n,v in (('Pango','1.0'),('PangoCairo','1.0'),('GdkPixbuf','2.0')):\n"
                "    try: gi.require_version(n,v)\n"
                "    except Exception: miss.append(n+' '+v)\n"
                "  try: import cairo\n"
                "  except Exception: miss.append('pycairo')\n"
                "try: ctypes.cdll.LoadLibrary('libX11.so.6')\n"
                "except Exception: miss.append('libX11')\n"
                "print(', '.join(miss))",
                stdout=PIPE, stderr=DEVNULL, env=bcenv.user_env())
            out, _ = await p.communicate()
            missing = out.decode().strip() if p.returncode == 0 else "python-gobject"
        except Exception:
            missing = "python3"
        if not missing:
            cls._overlay_py_ok = True
            return None
        logger.info(f"[overlay] modules manquants : {missing}")
        return (f"Chat overlay needs {missing}: "
                + cls._pkg_hint("python-gobject python-cairo",
                                "python3-gobject python3-cairo",
                                "python3-gi python3-gi-cairo gir1.2-gtk-3.0"))

    @classmethod
    async def _gst_python_hint(cls):
        """None si le python système a gi + Gst + pipewiresrc (requis par
        gst_camera.py), sinon le hint d'install pour cet OS. Présents sur
        Bazzite/SteamOS, pas sur Arch/Fedora/Debian de base."""
        if cls._gst_py_ok:
            return None
        from asyncio import create_subprocess_exec
        from subprocess import DEVNULL
        try:
            p = await create_subprocess_exec(
                sys_python(), "-c",
                "import gi; gi.require_version('Gst','1.0'); "
                "from gi.repository import Gst; Gst.init(None); "
                "raise SystemExit(0 if Gst.ElementFactory.find('pipewiresrc') else 1)",
                stdout=DEVNULL, stderr=DEVNULL, env=bcenv.user_env())
            if (await p.wait()) == 0:
                cls._gst_py_ok = True
                return None
        except Exception:
            pass
        return ("GStreamer/PipeWire Python bindings missing for the game capture: "
                + cls._pkg_hint("python-gobject gst-plugin-pipewire",
                                "python3-gobject pipewire-gstreamer",
                                "python3-gi gir1.2-gstreamer-1.0 gstreamer1.0-pipewire"))

    @classmethod
    async def get_encoders(cls):
        """Liste des encodeurs utilisables + recommandation (pour le QAM).
        Ordre de préférence matériel : NVENC (Nvidia) > VAAPI (AMD/Intel) > x264."""
        nv = await cls._nvenc_available()
        va = await cls._vaapi_available()
        x2 = await cls._x264_available()
        avail = ["software"]
        if nv:
            avail.append("nvenc")
        if va:
            avail.append("vaapi")
        rec = "nvenc" if nv else ("vaapi" if va else "software")
        return {"available": avail, "nvenc": nv, "vaapi": va, "x264": x2,
                "recommended": rec}

    @classmethod
    def _shared_stream(cls, cfg):
        """#21 : réglages de sortie (qualité, encodeur, audio) COMMUNS à Twitch,
        YouTube et RTMP, rangés à la racine. Avant, chaque plateforme avait les
        siens : la première fois, on reprend ceux de Twitch, sinon ceux de
        YouTube ou du RTMP. Les anciens restent dans le fichier, intacts."""
        st = cfg.get("stream")
        if not isinstance(st, dict):
            for old in ((cfg.get("youtube") or {}).get("stream"),
                        (cfg.get("custom") or {}).get("stream")):
                if isinstance(old, dict):
                    st = old
                    break
        return {**cls._STREAM_DEFAULTS, **(st or {})}

    @classmethod
    async def set_stream_settings(cls, settings=None, platform="twitch"):
        """Persiste les réglages de sortie, communs aux trois plateformes (#21)."""
        cfg = cls._load_cfg()
        holder = cfg
        st = cls._shared_stream(cfg)
        old_mic = st.get("mic_device")
        if isinstance(settings, dict):
            for k in cls._STREAM_DEFAULTS:
                if settings.get(k) is not None:
                    st[k] = settings[k]
        holder["stream"] = st
        cls._save_cfg(cfg)
        # #19 : volumes du mixeur changés pendant le live = appliqués tout de suite.
        if isinstance(settings, dict) and cls._stream_proc is not None \
                and cls._stream_proc.returncode is None:
            for key, kind in cls._MIX_KEYS.items():
                if settings.get(key) is not None:
                    cls._mix_vol[kind] = st[key]
                    await cls._apply_mix_volume(kind)
        # #8 : réglage micro changé pendant le live = appliqué tout de suite.
        if isinstance(settings, dict) and settings.get("mic") is not None \
                and cls._mic_active and cls._stream_proc is not None \
                and cls._stream_proc.returncode is None:
            await cls.set_mic_mute(not settings["mic"])
        # #33 : autre micro choisi pendant le live = changé tout de suite. La
        # sortie du jeu, elle, attend le prochain live : PipeWire ne déplace pas
        # toujours la capture d'un moniteur (mesuré le 17/12).
        if st.get("mic_device") != old_mic and cls._mic_so_idx is not None:
            src = await cls._default_source(st.get("mic_device"))
            if src:
                await cls._pactl("move-source-output", str(cls._mic_so_idx), src)
                if cls._avatar_pct is not None:
                    cls._avatar_src = src
                    cls._write_avatar_state()
                logger.info(f"[mic] micro changé pendant le live → {src}")
        return {"ok": True, "stream": st}

    # ── Pont audio Discord ───────────────────────────────────────────────────
    # Jeu et Discord jouent sur la même sortie : son moniteur contient les deux.
    # On relie donc chaque programme, en plus de sa sortie habituelle, à une
    # sortie virtuelle muette : `bonecast_discord` pour Vesktop, `bonecast_game`
    # pour le reste. Le live capte la 2e, et la 1re seulement si la case « son
    # Discord » est cochée. Rien n'est déplacé (voir audio_split.py).
    @classmethod
    async def _pactl(cls, *args, want_json=False):
        from asyncio import create_subprocess_exec
        from subprocess import PIPE, DEVNULL
        pre = ("-f", "json") if want_json else ()
        p = await create_subprocess_exec(
            "pactl", *pre, *args, stdout=PIPE, stderr=DEVNULL,
            env={**bcenv.user_env(), "LC_ALL": "C.UTF-8"})   # libellés anglais, accents gardés
        out, _ = await p.communicate()
        return out.decode("utf-8", "replace")

    @classmethod
    async def _source_index(cls, name):
        from json import loads
        try:
            for s in loads(await cls._pactl("list", "sources", want_json=True) or "[]"):
                if s.get("name") == name:
                    return s.get("index")
        except Exception:
            pass
        return None

    @classmethod
    async def _audio_bridge_cleanup(cls):
        """Décharge tout résidu de pont (survit à un restart plugin_loader).
        NB : `pactl list modules -f json` n'a pas d'index fiable → format court."""
        try:
            out = await cls._pactl("list", "short", "modules")
            for line in out.splitlines():
                if cls._DISCORD_SINK in line or cls._GAME_SINK in line:
                    idx = line.split("\t", 1)[0].strip()
                    if idx.isdigit():
                        await cls._pactl("unload-module", idx)
        except Exception:
            pass

    @classmethod
    async def _pw_run(cls, *args):
        """Commande PipeWire bornée à 4 s : un pw-dump peut rester pendu, et il
        bloque alors tous les suivants (mesuré dans Steamcord)."""
        from asyncio import create_subprocess_exec, wait_for
        from subprocess import PIPE, DEVNULL
        p = await create_subprocess_exec(*args, stdout=PIPE, stderr=DEVNULL, env=bcenv.user_env())
        try:
            out, _ = await wait_for(p.communicate(), 4)
            return p.returncode, out
        finally:
            if p.returncode is None:
                p.kill()
                await p.wait()

    @classmethod
    async def _audio_bridge_sync(cls, only_sink=""):
        """Pose les liens manquants, retire ceux qui n'ont plus lieu d'être.
        False si les sorties virtuelles ne sont pas (ou plus) là."""
        from json import loads
        _, out = await cls._pw_run("pw-dump")
        res = _load_audio_split().plan(loads(out.decode("utf-8", "replace") or "[]"),
                                       cls._GAME_SINK, cls._DISCORD_SINK, only_sink,
                                       cls._ba_args[1], cls._tts_cfg()["stream"])
        if res is None:
            return False
        wanted, have = res
        for o, i in sorted(wanted - have):
            await cls._pw_run("pw-link", str(o), str(i))
        for o, i in sorted(have - wanted):
            await cls._pw_run("pw-link", "-d", str(o), str(i))
        return True

    @classmethod
    async def _audio_bridge_start(cls, only_sink="", split_discord=True):
        """Sépare le jeu de Discord ; renvoie leurs deux moniteurs, ou None si ce
        système ne le permet pas (le live capte alors la sortie entière)."""
        from asyncio import create_task, sleep
        await cls._audio_bridge_stop()
        cls._ba_args = (only_sink, split_discord)
        if not shutil.which("pw-dump") or not shutil.which("pw-link"):
            logger.warning("[audio] pw-dump ou pw-link absent → Discord reste mêlé au son du jeu")
            return None
        for name, desc in ((cls._GAME_SINK, "BoneCast-Game"), (cls._DISCORD_SINK, "BoneCast-Discord")):
            await cls._pactl("load-module", "module-null-sink", f"sink_name={name}",
                             f"sink_properties=device.description={desc}")
        for _ in range(10):                      # les ports arrivent juste après le module
            if await cls._audio_bridge_sync(only_sink):
                break
            await sleep(0.2)
        else:
            logger.warning("[audio] sorties virtuelles introuvables → Discord reste mêlé au son du jeu")
            await cls._audio_bridge_cleanup()
            return None

        async def _watch():
            # Un programme lancé pendant le live doit s'entendre vite : liste des
            # flux (légère) chaque seconde, état complet seulement si elle change,
            # et toutes les 15 s au cas où un lien aurait sauté.
            last, turn = None, 0
            while True:
                try:
                    now = await cls._pactl("list", "short", "sink-inputs")
                    if now != last or turn % 15 == 0:
                        await cls._audio_bridge_sync(only_sink)
                        last = now
                except Exception as e:
                    logger.warning(f"[audio] séparation : {e!r}")
                turn += 1
                await sleep(1)
        cls._ba_watch = create_task(_watch())
        return {"game": f"{cls._GAME_SINK}.monitor", "discord": f"{cls._DISCORD_SINK}.monitor"}

    @classmethod
    async def _audio_bridge_stop(cls):
        if cls._ba_watch is not None:
            cls._ba_watch.cancel()
            cls._ba_watch = None
        await cls._audio_bridge_cleanup()        # les liens partent avec les sorties

    @classmethod
    async def _capture_size(cls, w, h):
        """Taille à laquelle le feeder capture : 720p/800p/1080p telles quelles ;
        « source » (0, 0) = taille native de l'écran jeu, lue par le feeder dans
        les formats annoncés par PipeWire SANS s'y connecter (idée et code de
        dreemur-e, BoneCast #1), plafonnée à 1080p : en 4K, le tuyau devrait
        faire passer ~500 Mo/s."""
        if w:
            return w, h
        from asyncio import create_subprocess_exec, wait_for
        from subprocess import PIPE, DEVNULL
        try:
            p = await create_subprocess_exec(
                sys_python(), str(cls._feeder_script()), "--probe-size",
                env=cls._gst_environment(), stdin=DEVNULL, stdout=PIPE, stderr=DEVNULL)
            out, _ = await wait_for(p.communicate(), timeout=15)
            cw, ch = (int(v) for v in out.decode().strip().split("x"))
            if cw > 0 and ch > 0:
                k = min(1.0, 1920 / cw, 1080 / ch)
                return int(cw * k) & ~1, int(ch * k) & ~1
        except Exception as e:
            logger.warning(f"[stream] taille native illisible ({e!r}) → 1280x720")
        return 1280, 720

    @staticmethod
    def _crop_16_9_size(size):
        """size with its height cut to the centered even 16:9 height when it is
        taller than 16:9 (1280x800 -> 1280x720), otherwise size itself. Same
        1 % margin as crop_16_9_margins in gst_camera.py."""
        w, h = size
        if w <= 0 or h <= 0 or w * 900 >= h * 16 * 99:
            return w, h
        keep = (w * 9 // 16) & ~1
        return (w, keep) if keep >= 2 else (w, h)

    @classmethod
    async def _start_camera_feeder(cls, out_fd, size=(1280, 720), fps=30, steady=False,
                                   crop_16_9=False):
        """Lance gst_camera.py --stdout : il capture l'écran gamescope et écrit
        les images brutes (YUY2 1280x720@30) dans `out_fd`, un tuyau dont ffmpeg
        lit l'autre bout. Plus de /dev/video42 : v4l2loopback n'est pas chargé
        sur SteamOS et le charger demande sudo (BoneCast #1)."""
        from asyncio import create_subprocess_exec
        from subprocess import PIPE, DEVNULL
        await cls._stop_camera_feeder()
        cls._camera_feeder = await create_subprocess_exec(
            sys_python(), str(cls._feeder_script()), "--stdout",
            "--size", f"{size[0]}x{size[1]}", "--fps", str(int(fps)),
            *(["--steady"] if steady else []),
            *(["--crop-16-9"] if crop_16_9 else []),
            env=cls._gst_environment(), stdin=DEVNULL, stdout=out_fd, stderr=PIPE)
        create_task(stream_watcher(cls._camera_feeder.stderr, True, prefix="[gstcam]"))
        return True

    # ── Webcam incrustée dans un coin (BoneCast #3) ─────────────────────────
    @staticmethod
    def _find_webcam():
        return _load_overlay_module("cam_relay").find_webcam()

    @staticmethod
    def _webcam_mode(listing, want_w):
        return _load_overlay_module("cam_relay").webcam_mode(listing, want_w)

    _input_queue_ok = None

    @classmethod
    async def _input_queue(cls):
        """`-thread_queue_size 512` pour une entrée, si ce ffmpeg l'accepte
        encore. Mesuré le 30/11 : ffmpeg 9.1 refuse cette option sur une
        entrée (« cannot be applied to input url »), et le live entier ne
        démarrait plus ; 9.0.2 l'accepte. Testé une fois puis en cache."""
        if cls._input_queue_ok is None:
            from asyncio import create_subprocess_exec, wait_for
            from subprocess import DEVNULL
            p = None
            try:
                p = await create_subprocess_exec(
                    "ffmpeg", "-hide_banner", "-loglevel", "error",
                    "-thread_queue_size", "512", "-f", "lavfi", "-i", "anullsrc",
                    "-t", "0.05", "-f", "null", "-",
                    stdout=DEVNULL, stderr=DEVNULL, env=bcenv.user_env())
                cls._input_queue_ok = (await wait_for(p.wait(), timeout=10)) == 0
            except Exception:
                cls._input_queue_ok = False
            finally:
                # wait_for cancels wait(), not the child. Also clean up when
                # the plugin is unloaded while probing, without swallowing
                # CancelledError or leaving an FFmpeg process behind.
                if p is not None and p.returncode is None:
                    try:
                        p.kill()
                    except ProcessLookupError:
                        pass
                    await p.wait()
            logger.info(f"[stream] thread_queue_size en entrée = "
                        f"{'accepté' if cls._input_queue_ok else 'refusé (ffmpeg récent)'}")
        return ["-thread_queue_size", "512"] if cls._input_queue_ok else []

    # Entrée PulseAudio par paquets de 20 ms (48 kHz, stéréo, 16 bits).
    # BoneCast #5/#10, mesuré le 30/11 : avec les paquets par défaut, son du
    # jeu + micro mélangés bridaient la lecture des images à ~13/s.
    _PULSE_IN = ["-fragment_size", "3840", "-f", "pulse"]

    @classmethod
    async def _webcam_probe(cls, dev, want_w):
        """(format, (largeur, hauteur)) à demander à la caméra, ou None."""
        from asyncio import create_subprocess_exec, wait_for
        from subprocess import PIPE, DEVNULL
        try:
            p = await create_subprocess_exec(
                *_load_overlay_module("cam_relay").list_args(dev),
                stdin=DEVNULL, stdout=DEVNULL, stderr=PIPE, env=bcenv.user_env())
            _, err = await wait_for(p.communicate(), timeout=10)
        except Exception as e:
            logger.warning(f"[webcam] formats illisibles ({e!r})")
            return None
        return cls._webcam_mode(err.decode(errors="replace"), want_w)

    @staticmethod
    def _webcam_out_size(mode, cap_w, size):
        """Taille de l'incrustation, paire, aux proportions de la caméra."""
        (mw, mh), w = mode[1], max(2, int(cap_w * size / 100) & ~1)
        return w, max(2, round(w * mh / max(1, mw) / 2) * 2)

    @classmethod
    async def _start_cam_relay(cls, out_fd, argv):
        """Lance le relais de la webcam (#29) ou l'avatar (#18) et attend sa
        première image : la caméra met jusqu'à une seconde à s'ouvrir, autant
        que ffmpeg ne la voie pas."""
        from asyncio import Event, create_subprocess_exec, wait_for
        from subprocess import PIPE, DEVNULL
        await cls._stop_cam_relay()
        cls._cam_lost = False
        p = cls._cam_relay = await create_subprocess_exec(
            sys_python(), *argv,
            env=bcenv.user_env(), stdin=DEVNULL, stdout=out_fd, stderr=PIPE)
        first = Event()
        create_task(cls._watch_cam_relay(p, first))
        try:
            await wait_for(first.wait(), timeout=5)
        except Exception:
            logger.warning("[webcam] pas d'image au démarrage")

    @classmethod
    def _cam_relay_argv(cls, cam, mode, out, zoom=100):
        return [str(_load_overlay_module("cam_relay").__file__),
                "--dev", cam["dev"], "--name", cam["name"], "--format", mode[0],
                "--camera-size", f"{mode[1][0]}x{mode[1][1]}", "--size", f"{out[0]}x{out[1]}",
                "--zoom", str(zoom), "--zoom-file", cls._cam_zoom_path()]

    @classmethod
    def _cam_zoom_path(cls):
        return os.path.join(cls._cam_preview_dir(), "zoom")

    @classmethod
    def _cam_rezoom(cls, zoom):
        """#38 : nouveau zoom pendant le live. Le relais le lit dans un fichier
        et rouvre la caméra ; l'image envoyée garde sa taille."""
        p = cls._cam_relay
        if p is None or p.returncode is not None or cls._avatar_pct is not None:
            return False
        path = cls._cam_zoom_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                f.write(str(zoom))
            os.replace(path + ".tmp", path)
            import signal as _sig
            p.send_signal(_sig.SIGUSR1)
        except (OSError, ProcessLookupError) as e:
            logger.warning(f"[webcam] zoom : {e!r}")
            return False
        logger.info(f"[webcam] zoom {zoom} %")
        return True

    # ── Avatar PNG à la place de la webcam (BoneCast #18) ───────────────────
    # 2 à 4 images (repos / parle, et les mêmes yeux fermés) copiées chez
    # BoneCast : déplacer ou effacer l'original ne casse pas l'avatar.
    @staticmethod
    def _avatar_dir():
        return os.path.expanduser("~/.local/share/bonecast/avatar")

    @classmethod
    def _avatar_images(cls):
        d = cls._avatar_dir()
        files = {k: os.path.join(d, k + ".png") for k in cls._AVATAR_SLOTS}
        return {k: p for k, p in files.items() if os.path.isfile(p)}

    @classmethod
    def _avatar_ready(cls):
        """Il faut au moins les deux images qui font parler l'avatar."""
        return {"idle", "talk"} <= set(cls._avatar_images())

    @classmethod
    def _avatar_state_path(cls):
        return os.path.join(cls._cam_preview_dir(), "avatar.json")

    @classmethod
    def _write_avatar_state(cls, w=None):
        """L'avatar ne parle que si les spectateurs entendent le micro : micro
        absent du live ou coupé = bouche fermée, et rien n'est écouté."""
        if cls._avatar_pct is None:
            return
        w = w or cls._webcam_cfg()
        p = cls._avatar_state_path()
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                dump({"source": cls._avatar_src, "threshold": w["avatar_db"],
                      "muted": not cls._avatar_src or bool(cls._mic_muted)}, f)
            os.replace(p + ".tmp", p)
        except OSError as e:
            logger.warning(f"[avatar] état : {e!r}")

    @classmethod
    async def set_avatar_image(cls, slot, path=""):
        """Copie l'image choisie (PNG seulement) ; chemin vide = la retirer."""
        if slot not in cls._AVATAR_SLOTS:
            return {"ok": False, "error": "invalid"}
        dst = os.path.join(cls._avatar_dir(), slot + ".png")
        try:
            if not path:
                if os.path.exists(dst):
                    os.unlink(dst)
            else:
                if not os.path.isfile(path) or not _load_overlay_module("avatar_feed").png_size(path):
                    return {"ok": False, "error": "not_png"}
                if os.path.getsize(path) > cls._AVATAR_MAX_BYTES:
                    return {"ok": False, "error": "too_big"}
                os.makedirs(cls._avatar_dir(), exist_ok=True)
                shutil.copyfile(path, dst + ".tmp")
                os.replace(dst + ".tmp", dst)
        except OSError as e:
            logger.warning(f"[avatar] {slot} : {e!r}")
            return {"ok": False, "error": "failed"}
        return {"ok": True, **await cls.get_avatar()}

    @classmethod
    async def get_avatar(cls):
        """Vignettes des images choisies, pour le menu."""
        from asyncio import gather
        have = cls._avatar_images()
        thumbs = await gather(*(cls._avatar_thumb(p) for p in have.values()))
        return {"images": dict(zip(have, thumbs)), "ready": cls._avatar_ready()}

    @classmethod
    async def get_home(cls):
        """Point de départ du sélecteur de fichiers."""
        return os.path.expanduser("~")

    @staticmethod
    async def _avatar_thumb(path):
        from asyncio import create_subprocess_exec, wait_for
        from base64 import b64encode
        from subprocess import PIPE, DEVNULL
        p = None
        try:
            p = await create_subprocess_exec(
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-i", path,
                "-frames:v", "1", "-vf", "scale=128:128:force_original_aspect_ratio=decrease",
                "-c:v", "png", "-f", "image2pipe", "pipe:1",
                stdin=DEVNULL, stdout=PIPE, stderr=DEVNULL, env=bcenv.user_env())
            data, _ = await wait_for(p.communicate(), 10)
            return "data:image/png;base64," + b64encode(data).decode() if data else ""
        except Exception as e:
            logger.warning(f"[avatar] vignette : {e!r}")
            return ""
        finally:
            if p is not None and p.returncode is None:
                p.kill()

    @classmethod
    async def _watch_cam_relay(cls, p, first):
        while line := await p.stderr.readline():
            msg = line.decode(errors="ignore").strip()
            if not msg or p is not cls._cam_relay:
                continue
            if msg == "@lost":
                cls._cam_lost = True
                logger.warning("[webcam] caméra perdue, masquée en attendant son retour")
                create_task(cls._webcam_sync())
            elif msg.startswith("@back"):
                cls._cam_lost = False
                logger.info(f"[webcam] caméra revenue : {msg[6:]}")
                create_task(cls._webcam_sync())
            elif msg != "@ready":
                logger.warning(f"[webcam] {msg}")
            if msg.startswith("@"):
                first.set()
        first.set()

    @classmethod
    async def _webcam_sync(cls):
        """Remet l'incrustation et l'aperçu dans l'état voulu. Plusieurs essais :
        au tout début du live, ffmpeg n'écoute pas encore."""
        from asyncio import sleep
        for _ in range(5):
            if not cls._webcam_in_live():
                return
            w = cls._webcam_cfg()
            if await cls._webcam_show(cls._webcam_visible(w)):
                await cls._apply_cam_preview(w)
                return
            await sleep(1)

    @classmethod
    async def _cam_full_by_shortcut(cls):
        r = await cls.set_webcam_full()
        cls._last_cam = {"id": (cls._last_cam or {}).get("id", 0) + 1,
                         "ok": r["ok"], "full": bool(cls._cam_full)}

    @classmethod
    async def set_webcam_full(cls, on=None):
        """#24 : passe la webcam en plein écran, ou la remet dans son coin
        (None = l'autre des deux). Le live n'est pas interrompu."""
        if not cls._cam_full_w or not cls._webcam_in_live():
            return {"ok": False, "error": "not_ready"}
        if cls._cam_full_busy:
            return {"ok": False, "error": "busy"}
        on = not cls._cam_full if on is None else bool(on)
        cls._cam_full_busy = True
        was = cls._cam_full
        try:
            cls._cam_full = on
            # Masquée d'abord si elle doit l'être : jamais de petite webcam
            # affichée un instant alors qu'elle est coupée ou perdue.
            vis = cls._webcam_visible()
            ok = vis or await cls._webcam_show(False)
            ok = ok and await cls._webcam_cmd(f"scale@bcsize w {cls._cam_full_w[on]}")
            if ok and vis:
                ok = await cls._webcam_show(True)
        finally:
            cls._cam_full_busy = False
        if not ok:
            cls._cam_full = was
            return {"ok": False, "error": "failed"}
        logger.info(f"[webcam] {'plein écran' if on else 'retour au jeu'}")
        if cls._cam_preview_size:
            cls._write_cam_preview_state(cls._webcam_cfg())     # cadre rouge de l'aperçu
        return {"ok": True, "full": on}

    @classmethod
    def _webcam_visible(cls, w=None):
        """En plein écran, la webcam reste à l'antenne même coupée dans son coin
        ou débranchée (dernière image) : sinon le jeu réapparaîtrait alors que
        le streamer pense le cacher."""
        if cls._brb_on:
            return False
        if cls._cam_full and cls._cam_full_w:
            return True
        return bool((w or cls._webcam_cfg())["on"]) and not cls._cam_lost

    @classmethod
    async def _stop_cam_relay(cls):
        from asyncio import wait_for
        p = cls._cam_relay
        cls._cam_relay = None
        cls._cam_lost = False
        if p is not None and p.returncode is None:
            try:
                p.terminate()
                await wait_for(p.wait(), timeout=2)
            except Exception:
                try:
                    p.kill()
                except ProcessLookupError:
                    pass

    @classmethod
    def _webcam_overlay(cls, idx, cap_w, cap_h, pos, size, zmq_port=None, preview=None,
                        full_w=None, full=False, avatar=False):
        """Graphe d'incrustation : la webcam réduite à `size` % de la largeur de
        l'image, posée dans le coin choisi avec une petite marge. Avec
        `zmq_port`, ffmpeg écoute en local pour masquer la webcam pendant
        l'écran pause sans couper le live."""
        pos = pos if pos in cls._WEBCAM_POS else "br"
        size = size if size in cls._WEBCAM_SIZES else 25
        cw = max(2, int(cap_w * size / 100) & ~1)
        m = max(4, int(cap_h * 0.025) & ~1)
        x = f"{m}" if pos[1] == "l" else f"W-w-{m}"
        y = {"t": f"{m}", "m": "(H-h)/2"}.get(pos[0], f"H-h-{m}")
        # deux niveaux d'échappement (graphe puis option) : « \\: » côté ffmpeg
        zmq = f",zmq=bind_address=tcp\\\\://127.0.0.1\\\\:{int(zmq_port)}" if zmq_port else ""
        # Aperçu pour le streamer : une copie réduite à 15 i/s, en BGRA, sortie [pv].
        pv = (f",split=2[cam][cpv];[cpv]fps=15,scale={preview[0]}:{preview[1]},format=bgra[pv];"
              if preview else "[cam];")
        if avatar:
            # #18 : images RVBA déjà à leur taille finale, posées au bord du bas.
            # L'aperçu attend des couleurs déjà multipliées par la transparence.
            if pos[0] == "b":
                y = "H-h"
            pv = (f",split=2[cam][cpv];[cpv]fps=15,scale={preview[0]}:{preview[1]},format=gbrap,"
                  f"premultiply=inplace=1,format=bgra[pv];" if preview else "[cam];")
            return (f"[{idx}:v]setpts=PTS-STARTPTS,format=yuva422p{zmq}{pv}"
                    f"[0:v]setpts=PTS-STARTPTS,format=yuv422p[scr];"
                    f"[scr][cam]overlay@bccam=x={x}:y={y}:eof_action=pass:format=yuv422")
        if full_w:
            # #24 : la taille change en direct par une seule commande (largeur de
            # bcsize) ; la hauteur et la position en découlent, donc aucune image
            # déformée au passage. Plus large que l'image = coupée au centre.
            pv = (f"split=2[c0][cpv];[cpv]fps=15,scale={preview[0]}:{preview[1]},format=bgra[pv];[c0]"
                  if preview else "")
            return (f"[{idx}:v]setpts=PTS-STARTPTS,format=yuv422p,{pv}"
                    f"scale@bcsize=w={full_w if full else cw}:h=-2{zmq}[cam];"
                    f"[0:v]setpts=PTS-STARTPTS,format=yuv422p[scr];"
                    f"[scr][cam]overlay@bccam=x='if(gte(w,W),(W-w)/2,{x})'"
                    f":y='if(gte(w,W),(H-h)/2,{y})':eof_action=pass:format=yuv422")
        # Horodatages ramenés à 0 des deux côtés (BoneCast #17) : l'image du
        # jeu est horodatée par son rang, la webcam à la lecture.
        return (f"[{idx}:v]setpts=PTS-STARTPTS,scale={cw}:-2,format=yuv422p{zmq}{pv}"
                f"[0:v]setpts=PTS-STARTPTS,format=yuv422p[scr];"
                f"[scr][cam]overlay@bccam=x={x}:y={y}:eof_action=pass:format=yuv422")

    @staticmethod
    def _webcam_full_width(cam_size, cap_w, cap_h):
        """Largeur (paire) à laquelle la caméra couvre toute l'image."""
        cw, ch = cam_size
        w = (cap_w + 1) // 2 * 2
        while round(w * ch / cw / 2) * 2 < cap_h:
            w += 2
        return w

    @staticmethod
    def _free_port():
        import socket as _so
        with _so.socket() as sk:
            sk.bind(("127.0.0.1", 0))
            return sk.getsockname()[1]

    @staticmethod
    async def _zmq_request(port, text, timeout=2.0):
        """Client ZMTP 3.0 minimal (socket REQ, mécanisme NULL) pour le filtre
        zmq de ffmpeg : évite d'ajouter pyzmq au plugin."""
        import asyncio as _aio
        import struct as _st
        r, w = await _aio.wait_for(_aio.open_connection("127.0.0.1", port), timeout)
        try:
            w.write(b"\xff" + b"\x00" * 8 + b"\x7f\x03\x00" + b"NULL".ljust(20, b"\x00")
                    + b"\x00" * 32)
            await w.drain()
            await _aio.wait_for(r.readexactly(64), timeout)
            body = b"\x05READY\x0bSocket-Type" + _st.pack(">I", 3) + b"REQ"
            w.write(bytes([0x04, len(body)]) + body)
            await w.drain()

            async def frame():
                flags = (await _aio.wait_for(r.readexactly(1), timeout))[0]
                n = (_st.unpack(">Q", await r.readexactly(8))[0] if flags & 0x02
                     else (await r.readexactly(1))[0])
                return flags, await r.readexactly(n)
            await frame()                                   # READY du serveur
            data = text.encode()[:255]
            w.write(b"\x01\x00" + bytes([0x00, len(data)]) + data)
            await w.drain()
            parts = []
            while True:
                flags, b = await frame()
                if flags & 0x04:
                    continue
                parts.append(b)
                if not flags & 0x01:
                    break
            return b"".join(parts).decode(errors="replace")
        finally:
            w.close()

    @classmethod
    def _webcam_in_live(cls):
        """La caméra fait partie du live en cours (on peut la couper/remettre)."""
        return bool(cls._cam_zmq_port and cls._stream_proc is not None
                    and cls._stream_proc.returncode is None)

    @classmethod
    async def _webcam_show(cls, on):
        """Affiche ou masque la webcam incrustée pendant le live. Une caméra
        débranchée reste masquée : ses images sont figées (#29), sauf en plein
        écran (voir _webcam_visible)."""
        on = on and (not cls._cam_lost or bool(cls._cam_full and cls._cam_full_w))
        return await cls._webcam_cmd(f"overlay@bccam enable {1 if on else 0}")

    @classmethod
    async def _webcam_cmd(cls, text):
        port = cls._cam_zmq_port
        if not port or cls._stream_proc is None or cls._stream_proc.returncode is not None:
            return False
        try:
            rep = await cls._zmq_request(port, text)
            ok = rep.startswith("0 ")
            if not ok:
                logger.warning(f"[webcam] commande refusée : {rep!r}")
            return ok
        except Exception as e:
            logger.warning(f"[webcam] commande impossible : {e!r}")
            return False

    @staticmethod
    def _cam_preview_dir():
        try:
            rt = bcenv.user_env().get("XDG_RUNTIME_DIR") or ""
        except Exception:
            rt = ""
        return str(Path(rt or f"/run/user/{os.getuid()}") / "bonecast-cam")

    @classmethod
    def _cam_preview_wanted(cls, st):
        return bool(cls._cam_preview_size and cls._stream_proc is not None
                    and cls._stream_proc.returncode is None
                    and st.get("preview") and st.get("on", True) and not cls._cam_lost)

    @classmethod
    def _chat_window_open(cls):
        return cls._overlay_proc is not None and cls._overlay_proc.returncode is None

    @classmethod
    def _write_cam_preview_state(cls, st):
        w, h = cls._cam_preview_size or (0, 0)
        d = Path(cls._cam_preview_dir())
        try:
            d.mkdir(parents=True, exist_ok=True)
            tmp = d / "state.json.tmp"
            tmp.write_text(json_dumps({
                "w": w, "h": h, "pos": st.get("pos", "br"),
                "visible": cls._cam_preview_wanted(st),
                "size": cls._avatar_pct or st.get("size", 25),
                "flush": cls._avatar_pct is not None,
                "full": bool(cls._cam_full and cls._cam_full_w),
                "opacity": cls._clamp_opacity(st.get("opacity"))}))
            tmp.replace(d / "state.json")
        except OSError as e:
            logger.warning(f"[campv] état illisible : {e!r}")

    @staticmethod
    def _clamp_opacity(v):
        try:
            return max(0.1, min(1.0, float(v)))
        except (TypeError, ValueError):
            return 0.8

    @classmethod
    async def _start_cam_preview(cls, st):
        """Fenêtre d'aperçu par-dessus le jeu ; elle ne lit que le fichier
        d'images écrit par ffmpeg, jamais la caméra elle-même."""
        from asyncio import create_subprocess_exec
        from subprocess import PIPE, DEVNULL
        p = cls._cam_preview_proc
        if p is not None and p.returncode is None:
            return
        script = Path(DECKY_PLUGIN_DIR) / "watch_overlay.py"
        if not script.exists():
            script = Path(DECKY_PLUGIN_DIR) / "defaults" / "watch_overlay.py"
        if not script.exists():
            return
        cls._write_cam_preview_state(st)
        try:
            env = dict(bcenv.user_env())
            env.update(bcenv.steam_display_env())
            env.setdefault("DISPLAY", ":0")
            env["BONECAST_LIVE_BAR"] = cls._livebar_path()
            cls._cam_preview_proc = await create_subprocess_exec(
                sys_python(), str(script), "--cam-preview", "--state-dir", cls._cam_preview_dir(),
                env=env, stdin=DEVNULL, stdout=PIPE, stderr=PIPE)
            create_task(stream_watcher(cls._cam_preview_proc.stdout, prefix="[campv]"))
            create_task(stream_watcher(cls._cam_preview_proc.stderr, True, prefix="[campv]"))
        except Exception as e:
            logger.warning(f"[campv] lancement impossible : {e!r}")
            cls._cam_preview_proc = None

    @classmethod
    def _clear_cam_frame(cls):
        for name in ("frame.raw", "frame.raw.tmp"):
            try:
                (Path(cls._cam_preview_dir()) / name).unlink()
            except FileNotFoundError:
                pass
            except Exception as e:
                logger.warning(f"[webcam] aperçu non effacé : {e!r}")

    @classmethod
    async def _stop_cam_preview(cls):
        from asyncio import wait_for
        p = cls._cam_preview_proc
        cls._cam_preview_proc = None
        if p is not None and p.returncode is None:
            try:
                p.terminate()
                await wait_for(p.wait(), timeout=3)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass

    @classmethod
    async def _apply_cam_preview(cls, st):
        """Réglages changés pendant le live : opacité appliquée à chaud,
        aperçu affiché ou retiré sans toucher au stream. gamescope n'affiche
        qu'une fenêtre : si le chat est ouvert, c'est lui qui dessine l'aperçu
        (#7), sinon l'aperçu a la sienne."""
        if not cls._cam_preview_size or cls._stream_proc is None \
                or cls._stream_proc.returncode is not None:
            return
        cls._write_cam_preview_state(st)
        if cls._cam_preview_wanted(st) and not cls._chat_window_open():
            await cls._start_cam_preview(st)
        else:
            await cls._stop_cam_preview()

    @classmethod
    def _webcam_cfg(cls, cfg=None):
        cfg = cls._load_cfg() if cfg is None else cfg
        w = {**cls._WEBCAM_DEFAULTS, **(cfg.get("webcam") or {})}
        if w["pos"] not in cls._WEBCAM_POS:
            w["pos"] = "br"
        if w["size"] not in cls._WEBCAM_SIZES:
            w["size"] = 25
        w["zoom"] = _load_overlay_module("cam_relay").clean_zoom(w["zoom"])
        w["opacity"] = cls._clamp_opacity(w["opacity"])
        for k in ("on", "preview", "full", "full_start"):
            w[k] = bool(w[k])
        if w["source"] != "avatar":
            w["source"] = "camera"
        try:
            w["avatar_db"] = max(cls._AVATAR_DB[0], min(cls._AVATAR_DB[1], int(w["avatar_db"])))
        except (TypeError, ValueError):
            w["avatar_db"] = cls._WEBCAM_DEFAULTS["avatar_db"]
        raw = w["full_buttons"] if isinstance(w["full_buttons"], list) else []
        w["full_buttons"] = sorted({b for b in raw if isinstance(b, int)})
        return w

    @classmethod
    async def get_webcam(cls):
        cam = cls._find_webcam()
        streaming = cls._stream_proc is not None and cls._stream_proc.returncode is None
        return {"found": bool(cam), "name": (cam or {}).get("name", ""),
                "settings": cls._webcam_cfg(), "streaming": streaming,
                "avatar_ready": cls._avatar_ready(),
                # #18 : ce qui est VRAIMENT dans le live en cours
                "live_source": ("avatar" if cls._avatar_pct is not None else "camera")
                if cls._webcam_in_live() else None,
                "live": cls._webcam_in_live(),
                "full_ready": cls._webcam_in_live() and bool(cls._cam_full_w),
                "full": cls._webcam_in_live() and bool(cls._cam_full and cls._cam_full_w),
                "lost": cls._webcam_in_live() and cls._cam_lost}

    @classmethod
    async def set_webcam_settings(cls, settings=None):
        """Coin, taille et aperçu de la webcam. Pendant un live, l'opacité,
        l'aperçu et la coupure de la caméra changent à chaud ; coin et taille
        valent pour le prochain live (ils font partie de l'image envoyée).
        Une caméra absente du live en cours ne peut pas y être ajoutée :
        elle le sera au prochain."""
        cfg = cls._load_cfg()
        w = cls._webcam_cfg(cfg)
        was_on, was_zoom = w["on"], w["zoom"]
        if isinstance(settings, dict):
            raw = settings.get("full_buttons")
            if raw is not None:
                if not isinstance(raw, list) or len(raw) > 4 \
                        or not all(isinstance(b, int) for b in raw):
                    return {"ok": False, "error": "invalid"}
                if err := cls._chord_error(sorted(set(raw)), cls._clip_shortcut_cfg(cfg)["buttons"]):
                    return {"ok": False, "error": err}
            for k in cls._WEBCAM_DEFAULTS:
                if settings.get(k) is not None:
                    w[k] = settings[k]
        cfg["webcam"] = w
        cls._save_cfg(cfg)
        w = cls._webcam_cfg(cfg)
        live = False
        if cls._cam_zmq_port and w["on"] != was_on and not cls._brb_on:
            live = await cls._webcam_show(cls._webcam_visible(w))
        if w["zoom"] != was_zoom:
            live = cls._cam_rezoom(w["zoom"]) or live
        await cls._apply_cam_preview(w)
        cls._write_avatar_state(w)               # sensibilité appliquée tout de suite
        cls._pad_refresh()
        return {"ok": True, "settings": w, "live": live or cls._webcam_in_live()}

    @staticmethod
    def _feeder_script():
        script = Path(DECKY_PLUGIN_DIR) / "gst_camera.py"
        if not script.exists():
            script = Path(DECKY_PLUGIN_DIR) / "defaults" / "gst_camera.py"
        return script

    @classmethod
    async def _stop_camera_feeder(cls):
        # pkill ciblé sur NOTRE script : un « pkill -f gst_camera.py » tuait aussi
        # le feeder de Steamcord (même nom de fichier, autre plugin).
        from asyncio import create_subprocess_exec, sleep, wait_for
        from subprocess import DEVNULL
        # D'abord SIGTERM et on LAISSE le feeder se déconnecter proprement de
        # gamescope (pause, fin de l'image en cours, puis NULL) : l'arracher en
        # pleine image fait planter gamescope (30/09, SIGSEGV paint_pipewire →
        # session de jeu relancée). Le kill ne sert plus que de filet.
        fd0 = cls._camera_feeder
        if fd0 is not None and fd0.returncode is None:
            try:
                fd0.terminate()
                await wait_for(fd0.wait(), timeout=3)
            except Exception:
                pass
        try:
            killer = await create_subprocess_exec(
                "pkill", "-f", str(cls._feeder_script()),
                stdout=DEVNULL, stderr=DEVNULL, env=bcenv.user_env())
            await killer.wait()
        except Exception:
            pass
        fd = cls._camera_feeder
        cls._camera_feeder = None
        cls._brb_on = False
        if fd is not None:
            try:
                fd.kill()
                await fd.wait()
            except Exception:
                pass

    # ── stand-alone : une seule version pour tous les OS ────────────────────────
    # Le plugin vérifie ce que la machine a et dit exactement quoi installer.
    @staticmethod
    def _pkg_hint(arch, fedora, debian):
        """Commande d'installation pour CET OS — en anglais : ces textes vont tels
        quels dans le QAM (BoneCast #1 : un Deck en anglais recevait du français)."""
        import shutil as _sh
        # SteamOS a pacman mais un système en lecture seule : proposer
        # « sudo pacman -S » y est au mieux inutile, au pire dangereux.
        try:
            with open("/etc/os-release") as f:
                if "ID=steamos" in f.read():
                    return (f"missing on this SteamOS install ({arch}) — SteamOS is read-only, "
                            "please report it on the BoneCast GitHub issues")
        except OSError:
            pass
        if _sh.which("pacman"):
            return f"sudo pacman -S {arch}"
        if _sh.which("rpm-ostree"):
            return f"rpm-ostree install {fedora}"
        if _sh.which("dnf"):
            return f"sudo dnf install {fedora}"
        if _sh.which("zypper"):
            return f"sudo zypper install {fedora}"
        if _sh.which("apt"):
            return f"sudo apt install {debian}"
        return f"install: {arch}"

    @classmethod
    async def start_stream(cls, record_only=False, platform="twitch"):
        # Le test « un live tourne déjà ? » précède 1 à 2 s d'attentes (API
        # YouTube/Twitch, sondes d'encodeur) avant que ffmpeg n'existe : deux
        # lancements rapprochés (Twitch puis YouTube, ou double appui) passaient
        # tous les deux → deux ffmpeg, dont un orphelin. Le verrou fait attendre
        # le second, qui voit alors le live en cours et répond « busy ».
        cls._resume = None                        # l'utilisateur reprend la main
        cls._cam_full = None                      # reprise auto : garde l'affichage en cours
        return await cls._start_stream_locked(record_only, platform)

    # #29: the RTMP output goes through FFmpeg's fifo muxer. Written directly,
    # every slow network write held the whole pipeline: the game pipe just
    # waited, but the webcam dropped its frames and came out in bursts
    # (about 1 fps on a live, 15 when recording to a file). Measured on a
    # test bench: about 2 to 3 times more webcam frames reach the server. A
    # network cut still stops FFmpeg, so the live watchdog keeps working.
    _RTMP_QUEUE = 600                     # packets, about 5 s of video + audio

    @classmethod
    async def _start_stream_locked(cls, record_only=False, platform="twitch"):
        if cls._start_stream_lock is None:
            cls._start_stream_lock = Lock()
        async with cls._start_stream_lock:
            return await cls._start_stream_unlocked(record_only, platform)

    @classmethod
    async def _start_stream_unlocked(cls, record_only=False, platform="twitch"):
        from asyncio import create_subprocess_exec, sleep
        from subprocess import PIPE
        import shutil as _sh
        # stand-alone : ffmpeg est requis (encodage + push RTMP) — présent sur
        # Bazzite, pas garanti ailleurs.
        if not _sh.which("ffmpeg"):
            return {"ok": False, "error": "no_ffmpeg",
                    "hint": cls._pkg_hint("ffmpeg", "ffmpeg", "ffmpeg")}
        platform = platform if platform in ("youtube", "custom") else "twitch"
        want = "record" if record_only else platform
        # UN seul live à la fois : c'est le même ffmpeg, la même capture et le
        # même micro. Lancer YouTube pendant un live Twitch (ou l'inverse) est
        # refusé, jamais un second encodage en parallèle.
        if cls._stream_proc is not None and cls._stream_proc.returncode is None:
            if cls._stream_platform == want:
                return {"ok": True, "already": True}
            return {"ok": False, "error": "busy", "platform": cls._stream_platform}
        cfg = cls._load_cfg()
        key = None
        ingest = None
        yt_broadcast = False
        if not record_only and platform == "twitch":
            # Connecté en OAuth → rafraîchit la clé (elle peut tourner) avant de passer live.
            if (cfg.get("oauth") or {}).get("access_token"):
                try:
                    await cls.fetch_stream_key()
                except Exception:
                    pass
                cfg = cls._load_cfg()
            key = cfg.get("key")
            if not key:
                return {"ok": False, "error": "no_key"}
            ingest = cfg.get("ingest") or cls._TWITCH_INGEST
        elif not record_only and platform == "custom":
            cu = cfg.get("custom") or {}
            ingest = cu.get("url")
            key = cu.get("key") or ""
            if not ingest or not cls._valid_rtmp_url(ingest):
                return {"ok": False, "error": "no_custom"}
        elif not record_only:
            yt = cfg.get("youtube") or {}
            if (yt.get("oauth") or {}).get("access_token"):
                # Connecté : flux réutilisable + un live créé à chaque passage
                # à l'antenne (titre, visibilité, démarrage automatique).
                try:
                    key, ingest = await cls._yt_ensure_stream()
                    if not await cls._yt_reuse_broadcast():
                        await cls._yt_create_broadcast()
                        yt_broadcast = True
                except Exception as e:
                    logger.warning(f"[youtube] préparation du live: {e!r}")
                    return {"ok": False, "error": "yt_api", "hint": str(e)}
            else:
                key = yt.get("key")
                ingest = yt.get("ingest") or cls._YT_INGEST
            if not key:
                return {"ok": False, "error": "no_yt_key"}
        # #11 : Twitch et YouTube en RTMPS dès que ffmpeg le permet.
        if ingest and platform in ("twitch", "youtube"):
            if await cls._rtmps_available():
                ingest = cls._secure_ingest(ingest)
            else:
                logger.warning("[stream] ce ffmpeg ne gère pas RTMPS : connexion NON chiffrée")
        elif ingest and ingest.lower().startswith("rtmp://"):
            logger.warning("[stream] serveur personnalisé en rtmp:// : la clé "
                           "circule en clair (rtmps:// si le service le propose)")
        gst_hint = await cls._gst_python_hint()
        if gst_hint:
            return {"ok": False, "error": "no_gst", "hint": gst_hint}
        st = cls._shared_stream(cfg)              # #21 : communs aux plateformes
        discord_on = bool(st.get("discord_audio"))
        # Si Steamcord est présent, sépare la voix Discord du son du jeu : elle
        # n'entre dans le live que si la case est cochée.
        mon = await cls._default_monitor(st.get("game_device"))
        # #37 : même séparation pour la voix qui lit le chat, hors du live par défaut.
        split = None
        sc = cls._steamcord_present()
        if sc or (cls._tts_cfg(cfg)["on"] and not record_only):
            # Sortie choisie mais débranchée : _default_monitor a pris celle par
            # défaut ; ici, on prend alors tout ce qui n'est pas Discord.
            chosen = st.get("game_device") or ""
            try:
                split = await cls._audio_bridge_start(chosen if mon == f"{chosen}.monitor" else "", sc)
            except Exception as e:
                logger.warning(f"[audio] bridge start: {e!r}")
                await cls._audio_bridge_stop()
        disc_mon = None
        if split:
            mon, disc_mon = split["game"], split["discord"] if sc else None
        w, h = cls._RES_PRESETS.get(st["resolution"], (1280, 720))
        fps = int(st["fps"]); vb = int(st["bitrate"]); ab = int(st["audio_bitrate"])
        # Taille et cadence de la CAPTURE = celles du stream (avant : 1280x720@30
        # fixe, BoneCast #1). Voir _capture_size pour « source ».
        cap_w, cap_h = await cls._capture_size(w, h)
        # Crop to 16:9: the feeder crops frames taller than 16:9, and an output
        # taller than 16:9 (800p, or "source" on a 16:10 screen) becomes 16:9 too
        # (1280x800 -> 1280x720), so ffmpeg reads and encodes the cropped size.
        crop_16_9 = bool(st.get("crop_16_9"))
        if crop_16_9:
            cap_w, cap_h = cls._crop_16_9_size((cap_w, cap_h))
            w, h = cls._crop_16_9_size((w, h))
        cap_fps = fps if fps in (30, 60) else 30
        gop = max(1, int(st.get("keyframe", 2)) * fps)   # keyframe toutes les N s (Twitch = 2 s)
        # Résout l'encodeur : auto = meilleur matériel dispo, sinon respecte le choix
        # mais retombe en logiciel si le matériel demandé n'est pas là.
        enc = st.get("encoder", "auto")
        if enc == "auto":
            if await cls._nvenc_available():
                enc = "nvenc"
            elif await cls._vaapi_available():
                enc = "vaapi"
            else:
                enc = "software"
        elif enc == "nvenc" and not await cls._nvenc_available():
            enc = "software"
        elif enc == "vaapi" and not await cls._vaapi_available():
            enc = "software"
        # fallback logiciel : vérifier que le ffmpeg présent a bien libx264
        # (le ffmpeg-free de Fedora ne l'a pas → erreur claire, pas un crash).
        if enc == "software" and not await cls._x264_available():
            await cls._audio_bridge_stop()
            return {"ok": False, "error": "no_x264",
                    "hint": "this ffmpeg has no libx264 (Fedora's ffmpeg-free?) — "
                            "install the full ffmpeg (Fedora: enable RPM Fusion, then "
                            "sudo dnf swap ffmpeg-free ffmpeg --allowerasing)"}
        # Entrées : vidéo (tuyau du feeder) + son du jeu (idx 1) + micro + Discord.
        # thread_queue_size + genpts = tampons plus larges + PTS régénérés →
        # évite les « backward in time »/underruns qui font tomber le RTMP.
        # Vidéo : images brutes du feeder par un tuyau (stdin de ffmpeg).
        # Horodatées à la RÉCEPTION : gamescope n'envoie une image que quand
        # l'écran change, et des horodatages « au compteur » comprimeraient le
        # temps (vidéo en avance sur le son) ; le filtre fps= comble ensuite.
        # -progress : ffmpeg écrit son état (images, vitesse, doublons) sur
        # stdout ; _watch_progress en tire une ligne toutes les 10 s (#5/#10).
        tq = await cls._input_queue()
        # Webcam (#3) cherchée AVANT de construire la commande : BoneCast #17,
        # mesuré le 30/11, avec la webcam l'image du jeu horodatée à la lecture
        # tombait à ~2 images/s. Avec webcam, elle est donc horodatée par son
        # rang (le métronome du feeder tient alors la cadence exacte, --steady)
        # et la webcam est ouverte AVANT le son : ouverte après, son délai
        # d'ouverture (~0,3 s) décalait le son par rapport à l'image.
        # #29 : c'est cam_relay.py qui lit la caméra, pour la retrouver si elle
        # se débranche.
        wc = cls._webcam_cfg(cfg)
        cam = cin = cam_mode = cam_size = cam_rfd = cam_wfd = None
        size = wc["size"]
        cls._cam_full_w = None
        cls._avatar_pct = cls._avatar_src = None
        av_imgs = cls._avatar_images() if wc["source"] == "avatar" else {}
        av_argv = None
        if wc["on"] and wc["source"] == "avatar":
            # #18 : l'avatar prend la place de la caméra (même entrée de ffmpeg).
            av = _load_overlay_module("avatar_feed")
            av_px = av.png_size(av_imgs.get("idle", "")) if cls._avatar_ready() else None
            if av_px:
                wc = {**wc, "full": False}
                cam_size = av.box(av_px, (cap_w, cap_h), size)
                cls._avatar_pct = cam_size[0] * 100 / cap_w
                cam_rfd, cam_wfd = os.pipe()
                cin = [*tq, "-use_wallclock_as_timestamps", "1",
                       "-probesize", "2048", "-analyzeduration", "0",
                       "-f", "rawvideo", "-pix_fmt", "rgba",
                       "-video_size", f"{cam_size[0]}x{cam_size[1]}",
                       "-framerate", "30", "-i", f"pipe:{cam_rfd}"]
                av_argv = [str(av.__file__), "--size", f"{cam_size[0]}x{cam_size[1]}",
                           "--state", cls._avatar_state_path()]
                for k, f in av_imgs.items():
                    av_argv += ["--" + k.replace("_", "-"), f]
            else:
                logger.warning("[avatar] images manquantes : live sans avatar")
        elif wc["on"]:
            cam = cls._find_webcam()
            # #24 : le plein écran demande une caméra lue en 720p ; sans lui, on
            # garde la petite image, plus légère.
            # #38 : une caméra zoomée est lue plus grande pour rester nette
            # (720p au plus : le décodage d'une plus grande coûte du processeur).
            want_w = min(1280, cap_w) if wc["full"] \
                else min(1280, cap_w * size // 100 * wc["zoom"] // 100)
            cam_mode = await cls._webcam_probe(cam["dev"], want_w) if cam else None
            if cam_mode:
                cam_size = (cls._webcam_out_size(cam_mode, min(1280, cam_mode[1][0]), 100)
                            if wc["full"] else cls._webcam_out_size(cam_mode, cap_w, size))
                cam_rfd, cam_wfd = os.pipe()
                cin = [*tq, "-use_wallclock_as_timestamps", "1",
                       "-probesize", "2048", "-analyzeduration", "0",
                       "-f", "rawvideo", "-pix_fmt", "yuyv422",
                       "-video_size", f"{cam_size[0]}x{cam_size[1]}",
                       "-framerate", "30", "-i", f"pipe:{cam_rfd}"]
            else:
                # Pas de caméra : le live part quand même, sans incrustation.
                logger.warning("[webcam] aucune caméra utilisable : live sans webcam")
        # The microphone is only part of the live when its setting is on at
        # the start (#16): even muted, its extra audio input made the stream
        # choppy on a Steam Deck, and removing it fixed it. It can still be
        # muted and unmuted during the live; turning it on mid-live needs a
        # new live. Resolved before choosing the timestamps, so the feeder and
        # FFmpeg agree on frame-count timing whenever another input is present.
        s = await cls._default_source(st.get("mic_device")) if st.get("mic") else None
        mic_src = s if s and not s.startswith("@") else None
        # #28 : alertes = une entrée de plus, horodatée par son rang comme le jeu.
        al = cls._alerts_cfg(cfg)
        alerts_on = bool(al["on"] and al["url"] and not record_only)
        steady = bool(cin or mic_src or (discord_on and disc_mon) or alerts_on)
        args = ["ffmpeg", "-hide_banner", "-loglevel", "warning", "-nostats",
                "-progress", "pipe:1", "-fflags", "+genpts",
                *tq, *([] if steady else ["-use_wallclock_as_timestamps", "1"]),
                "-f", "rawvideo", "-pix_fmt", "yuyv422", "-video_size", f"{cap_w}x{cap_h}",
                "-framerate", str(cap_fps), "-i", "pipe:0",
                *(cin or []),
                *tq, *cls._PULSE_IN, "-i", mon]
        audio_idx = [2 if cin else 1]         # entrées audio à mixer (son du jeu d'abord)
        nxt = audio_idx[0] + 1
        # Micro (#8, #16) : branché seulement si le réglage est activé au
        # lancement ; il se coupe et se rétablit ensuite en direct.
        mic_idx = None
        mic_on = bool(st.get("mic"))
        if mic_src:
            args += [*tq, *cls._PULSE_IN, "-i", mic_src]
            audio_idx.append(nxt); mic_idx = nxt; nxt += 1
        if discord_on and disc_mon:
            args += [*tq, *cls._PULSE_IN, "-i", disc_mon]
            audio_idx.append(nxt); nxt += 1
        # #28 : images de la page d'alertes (PNG avec transparence), lues sur un
        # 2e tuyau. Dernière entrée : les numéros des autres ne changent pas.
        al_rfd = al_wfd = al_idx = None
        al_fps = min(30, int(cap_fps))
        if alerts_on:
            al_rfd, al_wfd = os.pipe()
            al_idx = nxt; nxt += 1
            # Datées par leur rang (#29) : ffmpeg en lit autant qu'il lui en faut
            # et n'attend jamais cette couche (voir FrameFeeder). Pas de file
            # d'entrée agrandie : une alerte attendrait derrière la file.
            # Pas d'analyse de l'entrée : sinon ffmpeg lit plusieurs secondes
            # d'alertes avant de démarrer et bloque la capture pendant ce temps.
            args += ["-probesize", "2048", "-analyzeduration", "0", "-reinit_filter", "0",
                     "-f", "image2pipe", "-c:v", "png",
                     "-framerate", str(al_fps), "-i", f"pipe:{al_rfd}"]
        cam_graph = None
        cam_out = []
        cls._cam_zmq_port = None
        cls._cam_preview_size = None
        if cin:
            cls._cam_zmq_port = cls._free_port()
            # Aperçu : toujours produit quand la webcam est active (petit,
            # en mémoire) pour pouvoir l'afficher ou le retirer en direct.
            mw, mh = cam_size
            pw = 480
            ph = max(2, int(round(pw * mh / max(1, mw) / 2)) * 2)
            cls._cam_preview_size = (pw, ph)
            pdir = Path(cls._cam_preview_dir())
            pdir.mkdir(parents=True, exist_ok=True)
            # L'image laissée par le live précédent DOIT partir : sans -y,
            # ffmpeg refuse d'écraser un fichier existant et arrête tout
            # (« already exists. Exiting. ») — le live/l'enregistrement
            # s'arrêtait au bout d'une seconde (mesuré le 22/11).
            cls._clear_cam_frame()
            cam_out = ["-map", "[pv]", "-c:v", "rawvideo", "-pix_fmt", "bgra",
                       "-f", "image2", "-update", "1", "-atomic_writing", "1",
                       str(pdir / "frame.raw")]
            if wc["full"]:
                cls._cam_full_w = (max(2, int(cap_w * size / 100) & ~1),
                                   cls._webcam_full_width(cam_size, cap_w, cap_h))
                if cls._cam_full is None:
                    cls._cam_full = wc["full_start"]
            cam_graph = cls._webcam_overlay(1, cap_w, cap_h,
                                            wc["pos"], size, cls._cam_zmq_port,
                                            (pw, ph), (cls._cam_full_w or (0, None))[1],
                                            bool(cls._cam_full), avatar=bool(av_argv))
            what = (f"avatar {len(av_imgs)} images {cam_size[0]}x{cam_size[1]}" if av_argv else
                    f"{cam['name']} ({cam['dev']}) {cam_mode[0]} {cam_mode[1][0]}x{cam_mode[1][1]}")
            logger.info(f"[webcam] {what} coin={wc['pos']} {size}%")
        # Vidéo : encodeur matériel (NVENC/VAAPI) si dispo/choisi, sinon logiciel x264.
        VF = "\0vf"                            # emplacement du graphe, remplacé plus bas
        if enc == "nvenc":
            # NVENC prend le yuv420p en mémoire système (upload interne, pas de hwupload).
            vf = ([f"scale={w}:{h}"] if w else []) + [f"fps={fps}"]
            args += [VF,
                     "-c:v", "h264_nvenc", "-preset", "p5", "-tune", "ll",
                     "-rc", "cbr", "-pix_fmt", "yuv420p",
                     "-b:v", f"{vb}k", "-maxrate", f"{vb}k", "-bufsize", f"{vb * 2}k",
                     "-g", str(gop)]
        elif enc == "vaapi":
            vf = [f"fps={fps}", "format=nv12", "hwupload"]
            if w:
                vf.append(f"scale_vaapi=w={w}:h={h}")
            args += ["-vaapi_device", "/dev/dri/renderD128", VF,
                     "-c:v", "h264_vaapi", "-rc_mode", "CBR",
                     "-b:v", f"{vb}k", "-maxrate", f"{vb}k", "-g", str(gop)]
        else:
            vf = ([f"scale={w}:{h}"] if w else []) + [f"fps={fps}"]
            args += [VF,
                     "-c:v", "libx264",
                     "-preset", cls._X264_PRESETS.get(st.get("effort"), "veryfast"),
                     "-tune", "zerolatency",
                     "-pix_fmt", "yuv420p",
                     "-g", str(gop), "-keyint_min", str(gop),
                     "-b:v", f"{vb}k", "-maxrate", f"{vb}k", "-bufsize", f"{vb * 2}k"]
        # Audio : son du jeu seul, ou mixé (micro et/ou Discord) via amix.
        # aresample=async=1 recale l'audio sur une horloge continue (comble/coupe
        # les trous des monitors PulseAudio) → PTS monotones = Twitch ne coupe plus.
        # Un seul graphe : vidéo (chaîne de l'encodeur, précédée de
        # l'incrustation webcam si elle est active) + audio.
        vi = args.index(VF)
        # Micro coupé au départ : silence imposé par ffmpeg pendant les
        # premières secondes, le temps que _discover_mic_so coupe le flux côté
        # PulseAudio (sinon on entendrait le micro pendant ~1 s).
        pre = ""
        labels = [f"[{i}:a]" for i in audio_idx]
        mic_chain = []
        if cls._DENOISE.get(st.get("mic_denoise")):          # #19
            mic_chain.append(cls._DENOISE[st["mic_denoise"]])
        if not mic_on:
            mic_chain.append(f"volume=volume='if(lt(t-startt,{cls._MIC_GUARD_S}),0,1)'"
                             f":eval=frame")
        if mic_idx is not None and mic_chain:
            pre = f"[{mic_idx}:a]{','.join(mic_chain)}[micg];"
            labels[audio_idx.index(mic_idx)] = "[micg]"
        if len(audio_idx) == 1:
            agraph = f"[{audio_idx[0]}:a]aresample=async=1:first_pts=0[aout]"
        else:
            mix = pre + "".join(labels)
            agraph = (f"{mix}amix=inputs={len(audio_idx)}:duration=longest:dropout_transition=0[mx];"
                      f"[mx]aresample=async=1:first_pts=0[aout]")
        if al_idx is not None:
            # Couche des alertes posée sur le jeu (et la webcam), avant la mise
            # à l'échelle de l'encodeur. eof_action=pass : si la page s'arrête,
            # le live continue sans elle.
            base = cam_graph or "[0:v]setpts=PTS-STARTPTS"
            # Pas de mise à l'échelle : la page arrive déjà à la taille de
            # l'image, et au repos ce n'est qu'un PNG de 2×2 (presque gratuit).
            # format=yuv420 : mélange dans le format de l'encodeur (mesuré :
            # format=auto doublait le coût sur une image yuyv422).
            # scale … eval=frame : la page passe de 2×2 à la taille de l'image
            # et retour ; sans lui, ffmpeg 9.0 garde sa 1re taille (2×2) et
            # l'alerte n'apparaît jamais (mesuré sur la BC-250).
            vgraph = (f"[{al_idx}:v]setpts=PTS-STARTPTS,scale=w=iw:h=ih:eval=frame,"
                      f"format=yuva420p[bcal];"
                      f"{base}[bcpre];[bcpre][bcal]overlay@bcalert=0:0:eof_action=pass"
                      f":format=yuv420,{','.join(vf)}[vout]")
        else:
            vgraph = (f"{cam_graph},{','.join(vf)}[vout]" if cam_graph
                      else f"[0:v]{','.join(vf)}[vout]")
        # Deux graphes séparés (BoneCast #5/#10, mesuré le 30/11) : dans un
        # graphe commun, le mélange audio retenait la lecture des images
        # (13 images/s au lieu de 60 avec le son du jeu + le micro).
        args[vi:vi + 1] = ["-filter_complex", vgraph, "-filter_complex", agraph]
        args += ["-map", "[vout]", "-map", "[aout]"]
        args += ["-c:a", "aac", "-b:a", f"{ab}k", "-ar", "44100",
                 "-max_muxing_queue_size", "1024"]
        # Sorties : RTMP seul, mkv seul (enregistrement), ou les deux via tee.
        # mkv = conteneur qui survit à un crash (contrairement au mp4).
        rec = record_only or bool(st.get("record"))
        cls._record_path = cls._new_record_path() if rec else None
        cls._record_only = record_only
        if record_only:
            args += ["-f", "matroska", cls._record_path]
        elif rec:
            # Une coupure RTMP doit arrêter ffmpeg : le watchdog peut alors
            # reprendre le live ou prévenir l'utilisateur. onfail=ignore
            # laissait l'enregistrement tourner avec un faux statut « LIVE ».
            args += ["-flags", "+global_header", "-f", "tee",
                     f"[f=flv:onfail=abort:use_fifo=1:fifo_options=queue_size="
                     f"{cls._RTMP_QUEUE}]{cls._rtmp_target(ingest, key)}"
                     f"|[f=matroska]{cls._record_path}"]
        else:
            args += ["-f", "fifo", "-fifo_format", "flv",
                     "-queue_size", str(cls._RTMP_QUEUE), cls._rtmp_target(ingest, key)]
        args += cam_out                        # 2e sortie : images d'aperçu de la webcam
        logger.info(f"[stream] encodeur={enc} {w or 'source'}x{h or ''}@{fps} "
                    f"{vb}kbps mic={bool(mic_src)}{'' if mic_on or not mic_src else '(coupé)'} discord={bool(discord_on and disc_mon)} "
                    f"timing={'steady' if steady else 'wallclock'} "
                    f"alertes={'oui' if alerts_on else 'non'} "
                    f"record={cls._record_path or '-'} record_only={record_only}")
        stream_env = await cls._stream_env(None if record_only else ingest)
        rfd, wfd = os.pipe()
        try:
            # ffmpeg d'abord (il lit le bout de lecture), puis le feeder qui
            # écrit dans l'autre bout ; le parent ferme ses deux copies ensuite,
            # sinon ffmpeg ne verrait jamais la fin du flux.
            if cin:
                if av_argv:
                    cls._avatar_src = mic_src
                    cls._mic_muted = not mic_on
                    cls._write_avatar_state(wc)
                await cls._start_cam_relay(
                    cam_wfd, av_argv or cls._cam_relay_argv(cam, cam_mode, cam_size, wc["zoom"]))
                os.close(cam_wfd); cam_wfd = None
            cls._stream_proc = await create_subprocess_exec(
                *args, stdin=rfd, stdout=PIPE, stderr=PIPE, env=stream_env,
                pass_fds=tuple(f for f in (al_rfd, cam_rfd) if f is not None))
            if cam_rfd is not None:
                os.close(cam_rfd); cam_rfd = None
            if al_rfd is not None:
                os.close(al_rfd); al_rfd = None
                await cls._stop_alerts()
                cls._alert_feed = _load_alert_feed().AlertFeed(
                    al["url"], (cap_w, cap_h), al_fps, logger)
                cls._alert_feed.start(al_wfd)          # le fil d'écriture ferme ce bout
                al_wfd = None
            await cls._start_camera_feeder(wfd, (cap_w, cap_h), cap_fps, steady=steady,
                                           crop_16_9=crop_16_9)
            os.close(rfd); os.close(wfd)
            rfd = wfd = None
            create_task(cls._watch_progress(cls._stream_proc.stdout))
            create_task(stream_watcher(cls._stream_proc.stderr, True, prefix="[stream]",
                                      secrets=(key,) if key else ()))
            create_task(cls._watch_stream_exit(cls._stream_proc))
            # Micro : prépare le mute à la volée (découvre le source-output ffmpeg).
            cls._reset_mic_state()
            cls._mix_vol = {kind: st.get(key, 100) for key, kind in cls._MIX_KEYS.items()}
            create_task(cls._discover_mix_sos(cls._stream_proc.pid, {
                "game": mon, "discord": disc_mon if (discord_on and disc_mon) else None}))
            if mic_src:
                cls._mic_active = True
                cls._mic_muted = not mic_on
                cls._write_avatar_state(wc)
                create_task(cls._discover_mic_so(mic_src, cls._stream_proc.pid))
            cls._stream_platform = want
            cls._stream_started = time()
            cls._stream_enc = enc
            cls._stream_target = {"bitrate": vb, "audio_bitrate": ab, "fps": fps}
            cls._stream_audio_mon = mon
            if cls._cam_lost:
                create_task(cls._webcam_sync())
            else:
                await cls._apply_cam_preview(wc)
            logger.info(f"[stream] démarré : {want}")
            cls._pad_refresh()                   # #30, #24 : raccourcis manette
            cls._livebar_refresh()               # #7 : pastille « en direct »
            if not record_only:
                create_task(cls._overlay_follow_live(want))
                create_task(cls._tts_sync())     # #37 : voix qui lit le chat
            return {"ok": True}
        except Exception as e:
            logger.warning(f"[stream] start failed: {e!r}")
            for fdx in (rfd, wfd, al_rfd, al_wfd, cam_rfd, cam_wfd):
                if fdx is not None:
                    try:
                        os.close(fdx)
                    except OSError:
                        pass
            if cls._stream_proc is not None and cls._stream_proc.returncode is None:
                cls._stream_proc.kill()
            cls._stream_proc = None
            await cls._stop_alerts()
            await cls._stop_cam_relay()
            await cls._stop_camera_feeder()
            await cls._audio_bridge_stop()       # retire la séparation jeu / Discord
            cls._reset_mic_state()
            if yt_broadcast:
                await cls._yt_end_broadcast()    # pas de live YouTube fantôme
            return {"ok": False, "error": str(e)}

    @classmethod
    async def _watch_stream_exit(cls, proc):
        """ffmpeg s'arrête SANS stop_stream (réseau coupé, clé refusée…) : on
        range comme un arrêt normal, sinon capture, pont audio et live YouTube
        resteraient ouverts. Était appelé depuis le premier commit sans avoir
        jamais été écrit : le démarrage levait une erreur APRÈS avoir lancé
        ffmpeg, et le QAM affichait un échec alors que le live tournait."""
        try:
            await proc.wait()
        except Exception:
            return
        if cls._stream_proc is not proc:
            return                               # arrêt demandé : stop_stream s'en charge
        logger.warning(f"[stream] ffmpeg s'est arrêté seul (code {proc.returncode})")
        plat = cls._stream_platform
        win = cls._resume_window()
        now = time()
        until = None
        if win and plat in ("twitch", "youtube", "custom"):
            prev = cls._resume_until_prev
            if prev and now < prev and now - cls._stream_started < 20:
                until = prev                     # la reprise vient de retomber : même fenêtre
            elif now - cls._stream_started >= 10:
                until = now + win                # coupure d'un live qui tournait
            # < 10 s sans reprise en cours = clé refusée, mauvais réglage… :
            # relancer en boucle ne ferait que répéter l'erreur.
        if until is None:
            await cls.stop_stream()
            cls._queue_stream_alert(plat, proc.returncode)
            return
        await cls._teardown_stream()
        cls._resume = {"platform": plat, "until": until}
        cls._livebar_refresh()                   # pastille rouge pendant la coupure
        cls._resume_until_prev = until
        logger.info(f"[stream] reprise auto : {plat}, jusqu'à {int(until - now)} s")
        create_task(cls._auto_resume(cls._resume))

    _resume_until_prev = 0.0

    @classmethod
    def _queue_stream_alert(cls, platform, exit_code=None):
        if platform in ("twitch", "youtube", "custom"):
            cls._stream_alert_seq += 1
            cls._pending_stream_alert = {"platform": platform,
                                         "exit_code": exit_code,
                                         "at": int(time()),
                                         "id": cls._stream_alert_seq}
            logger.warning(f"[stream] alerte : live {platform} terminé sans demande")

    @classmethod
    async def get_stream_alert(cls):
        """L'alerte reste disponible jusqu'à confirmation par le frontend."""
        return cls._pending_stream_alert or {}

    @classmethod
    async def ack_stream_alert(cls, alert_id):
        if cls._pending_stream_alert and cls._pending_stream_alert["id"] == alert_id:
            cls._pending_stream_alert = None
        return {"ok": True}

    @classmethod
    def _resume_window(cls):
        v = cls._load_cfg().get("resume_window", 15)
        return v if v in cls._RESUME_CHOICES else 15

    @classmethod
    async def get_resume_window(cls):
        return {"seconds": cls._resume_window()}

    @classmethod
    async def set_resume_window(cls, seconds=15):
        try:
            seconds = int(seconds)
        except (TypeError, ValueError):
            return {"ok": False}
        if seconds not in cls._RESUME_CHOICES:
            return {"ok": False}
        cfg = cls._load_cfg()
        cfg["resume_window"] = seconds
        cls._save_cfg(cfg)
        return {"ok": True, "seconds": seconds}

    @classmethod
    async def _ingest_reachable(cls, platform):
        """Le serveur RTMP répond ? Évite de relancer capture + ffmpeg toutes les
        3 s pendant que le wifi redémarre (chaque relance = un client gamescope)."""
        from asyncio import open_connection, wait_for
        from urllib.parse import urlparse
        cfg = cls._load_cfg()
        if platform == "youtube":
            yt = cfg.get("youtube") or {}
            url = yt.get("api_ingest") or yt.get("ingest") or cls._YT_INGEST
        elif platform == "custom":
            url = (cfg.get("custom") or {}).get("url") or ""
        else:
            url = cfg.get("ingest") or cls._TWITCH_INGEST
        if cls._rtmps_ok and platform in ("twitch", "youtube"):
            url = cls._secure_ingest(url)        # même serveur que le live (443)
        u = urlparse(url)
        port = u.port or (443 if u.scheme == "rtmps" else 1935)
        try:
            _r, w = await wait_for(open_connection(u.hostname, port), timeout=3)
            w.close()
            return True
        except Exception:
            return False

    @classmethod
    async def _auto_resume(cls, ticket):
        from asyncio import sleep
        plat = ticket["platform"]
        while cls._resume is ticket and time() < ticket["until"]:
            if await cls._ingest_reachable(plat):
                if cls._resume is not ticket:
                    return
                r = await cls._start_stream_locked(False, plat)
                if cls._resume is not ticket:
                    return                       # Arrêter / Démarrer pendant la relance
                if r.get("ok"):
                    cls._resume = None
                    logger.info(f"[stream] live repris : {plat}")
                    return
                logger.warning(f"[stream] reprise ratée : {r.get('error')}")
            await sleep(3)
        if cls._resume is ticket:
            cls._resume = None
            cls._resume_until_prev = 0.0
            logger.warning("[stream] fenêtre de reprise écoulée → live terminé")
            if cls._overlay_auto:                # #9 : le live est bien fini
                cls._overlay_auto = False
                await cls.stop_overlay()
            if plat == "youtube":
                await cls._yt_end_broadcast()
            cls._queue_stream_alert(plat)

    @classmethod
    async def _discover_mic_so(cls, mic_src, pid):
        """Trouve le source-output que ffmpeg crée pour capter le micro (matché par
        PID ffmpeg + source micro), afin de pouvoir le muter à la volée SANS toucher
        la capture Discord du même micro (Discord a son propre source-output)."""
        from json import loads
        from asyncio import sleep
        src_idx = await cls._source_index(mic_src)
        if src_idx is None:
            logger.warning(f"[mic] source {mic_src} introuvable → mute live indispo")
            await cls._mic_unmutable()
            return
        for _ in range(20):                    # ffmpeg met ~1 s à se connecter à Pulse
            if cls._stream_proc is None or cls._stream_proc.returncode is not None:
                return
            try:
                sos = loads(await cls._pactl("list", "source-outputs",
                                             want_json=True) or "[]")
                for so in sos:
                    props = so.get("properties", {}) or {}
                    if str(props.get("application.process.id")) == str(pid) \
                       and so.get("source") == src_idx:
                        cls._mic_so_idx = so.get("index")
                        # applique l'état voulu si l'user a cliqué avant la découverte
                        await cls._pactl("set-source-output-mute",
                                         str(cls._mic_so_idx),
                                         "1" if cls._mic_muted else "0")
                        logger.info(f"[mic] source-output ffmpeg={cls._mic_so_idx} "
                                    f"(muted={cls._mic_muted})")
                        cls._mix_so["mic"] = cls._mic_so_idx
                        await cls._apply_mix_volume("mic")
                        return
            except Exception as e:
                logger.warning(f"[mic] discover: {e!r}")
            await sleep(0.4)
        logger.warning("[mic] source-output ffmpeg non trouvé → mute live indispo")
        await cls._mic_unmutable()

    _MIC_GUARD_S = 12      # > durée max de _discover_mic_so (20 × 0,4 s + pactl)

    _mix_so = {}           # #19 : kind ("game", "mic", "discord") -> source-output ffmpeg
    _mix_vol = {}          # kind -> volume voulu en % pour le live en cours

    @classmethod
    async def _apply_mix_volume(cls, kind):
        idx = cls._mix_so.get(kind)
        if idx is None:
            return False
        vol = max(0, min(150, int(cls._mix_vol.get(kind, 100))))
        await cls._pactl("set-source-output-volume", str(idx), f"{vol}%")
        return True

    @classmethod
    async def _discover_mix_sos(cls, pid, sources):
        """#19 : source-outputs ffmpeg du son du jeu et de Discord (même
        méthode que le micro), pour régler leur volume en direct via
        PulseAudio sans toucher au son que l'utilisateur entend."""
        from json import loads
        from asyncio import sleep
        want = {}
        for kind, name in sources.items():
            if name:
                idx = await cls._source_index(name)
                if idx is not None:
                    want[kind] = idx
        for _ in range(20):
            if not want or cls._stream_proc is None or cls._stream_proc.returncode is not None:
                return
            try:
                for so in loads(await cls._pactl("list", "source-outputs", want_json=True) or "[]"):
                    props = so.get("properties", {}) or {}
                    if str(props.get("application.process.id")) != str(pid):
                        continue
                    for kind, src_idx in list(want.items()):
                        if so.get("source") == src_idx:
                            cls._mix_so[kind] = so.get("index")
                            await cls._apply_mix_volume(kind)
                            del want[kind]
            except Exception as e:
                logger.warning(f"[mix] discover: {e!r}")
            await sleep(0.4)
        if want:
            logger.warning(f"[mix] source-output ffmpeg non trouvé : {sorted(want)}")

    @classmethod
    async def _mic_unmutable(cls):
        """Le micro n'a pas pu être coupé côté PulseAudio. S'il devait l'être,
        on arrête le live AVANT la fin du silence imposé par ffmpeg : jamais de
        micro diffusé contre le réglage de l'utilisateur."""
        cls._mic_active = False
        if cls._mic_muted and cls._stream_proc is not None \
                and cls._stream_proc.returncode is None:
            logger.error("[mic] micro impossible à couper → live arrêté par sécurité")
            plat = cls._stream_platform
            await cls.stop_stream()
            cls._queue_stream_alert(plat)

    @classmethod
    async def _watch_progress(cls, stream, every=10.0, health_every=2.0):
        """Lit -progress de ffmpeg. Toutes les `every` s, résume l'état dans le
        journal : images encodées par seconde, vitesse (1.00x = temps réel),
        images doublées faute d'image neuve, images perdues. BoneCast #5/#10 :
        dit si un live saccadé vient de ffmpeg (vitesse < 1x) ou de ce qu'il
        reçoit (beaucoup de doublons).

        BoneCast #16 (idée et code de dreemur-e) : toutes les `health_every` s, met aussi à jour
        `_stream_health` (débit réel, images/s, vitesse, images perdues et
        doublées, charge CPU de ffmpeg) pour le panneau de santé du menu rapide."""
        if stream is None:
            return
        proc = cls._stream_proc
        pid = proc.pid if proc is not None else None
        cur, last, last_h = {}, None, None
        cls._stream_health = None
        hz = float(os.sysconf("SC_CLK_TCK")) if hasattr(os, "sysconf") else 100.0
        while True:
            line = await stream.readline()
            if not line:
                break
            k, _, v = line.decode(errors="ignore").strip().partition("=")
            if k != "progress":
                cur[k] = v
                continue
            now = time()

            def num(key):
                try:
                    return float(cur.get(key, "").rstrip("x"))
                except ValueError:
                    return None
            snap = {"t": now, "frame": num("frame"), "dup": num("dup_frames"),
                    "drop": num("drop_frames"), "speed": num("speed"),
                    "size": num("total_size"), "cpu": cls._proc_cpu_ticks(pid)}
            # Panneau de santé : instantané court (≈ 2 s).
            if last_h is None:
                last_h = snap
            elif now - last_h["t"] >= health_every or v == "end":
                hdt = max(0.001, now - last_h["t"])

                def hrate(key):
                    a, b = snap[key], last_h[key]
                    return None if a is None or b is None else (a - b) / hdt
                kb = hrate("size")
                cpu_t = hrate("cpu")
                cls._stream_health = {
                    "fps": hrate("frame"),
                    "kbps": None if kb is None else kb * 8 / 1000.0,
                    "dup": hrate("dup"), "drop": hrate("drop"),
                    "dups": snap["dup"], "drops": snap["drop"],
                    "speed": snap["speed"],
                    "cpu": None if cpu_t is None else cpu_t / hz * 100.0,   # % d'UN cœur
                    "at": now}
                last_h = snap
            # Journal : résumé toutes les `every` s (comme avant).
            if last is None:
                last = snap
            elif now - last["t"] >= every or v == "end":
                dt = max(0.001, now - last["t"])

                def rate(key):
                    a, b = snap[key], last[key]
                    return None if a is None or b is None else (a - b) / dt
                fps, dup, drop = rate("frame"), rate("dup"), rate("drop")
                fmt = lambda x: "?" if x is None else f"{x:.1f}"
                logger.info(f"[stream] ffmpeg : {fmt(fps)} images/s encodées, "
                            f"vitesse {fmt(snap['speed'])}x, doublées {fmt(dup)}/s, "
                            f"perdues {fmt(drop)}/s")
                last = snap
            cur = {}

    @staticmethod
    def _proc_cpu_ticks(pid):
        """Temps CPU (utilisateur + système, en ticks) du processus, ou None."""
        if not pid:
            return None
        try:
            with open(f"/proc/{pid}/stat") as f:
                rest = f.read().rsplit(")", 1)[1].split()
            return float(rest[11]) + float(rest[12])      # champs 14 et 15 : utime, stime
        except Exception:
            return None

    @staticmethod
    def _gpu_busy():
        """Charge du GPU AMD en % (sysfs amdgpu), ou None si non exposée."""
        import glob
        for path in sorted(glob.glob("/sys/class/drm/card*/device/gpu_busy_percent")):
            try:
                with open(path) as f:
                    return float(f.read().strip())
            except Exception:
                continue
        return None

    @classmethod
    async def _audio_level_db(cls, source):
        """Crête (dBFS) du son de `source` sur ~0,25 s, ou None (parec absent,
        source illisible). Mesure indicative, pas un vumètre précis."""
        from asyncio import create_subprocess_exec, wait_for, IncompleteReadError
        from subprocess import PIPE, DEVNULL
        try:
            p = await create_subprocess_exec(
                "parec", "-d", source, "--raw", "--format=s16le", "--rate=8000",
                "--channels=1", "--latency-msec=50",
                stdout=PIPE, stderr=DEVNULL, env=bcenv.user_env())
        except Exception:
            return None
        data = b""
        try:
            data = await wait_for(p.stdout.readexactly(4000), 1.5)
        except IncompleteReadError as e:
            data = e.partial
        except Exception:
            data = b""
        finally:
            try:
                p.kill()
            except ProcessLookupError:
                pass
            try:
                await p.wait()
            except Exception:
                pass
        return cls._peak_db(data)

    @classmethod
    async def _audio_health(cls, pid):
        """Le son du jeu (et le micro) arrivent-ils bien dans ffmpeg ?
        game / mic.attached : True = source-output ffmpeg présent et non coupé ;
        None = pas (encore) trouvé. level_db : crête récente du son du jeu."""
        from json import loads
        try:
            sos = loads(await cls._pactl("list", "source-outputs", want_json=True) or "[]")
        except Exception:
            sos = []
        mine = {so.get("index"): so for so in sos
                if str((so.get("properties") or {}).get("application.process.id")) == str(pid)}

        def attached(idx):
            if idx is None:
                return None
            so = mine.get(idx)
            return so is not None and not so.get("corked", False)
        res = {"game": attached(cls._mix_so.get("game")), "level_db": None, "mic": None}
        if cls._mic_active:
            res["mic"] = {"muted": bool(cls._mic_muted), "attached": attached(cls._mic_so_idx),
                          "device": None, "level_db": None}

        async def game_level():
            if res["game"] and cls._stream_audio_mon:
                res["level_db"] = await cls._audio_level_db(cls._stream_audio_mon)

        async def mic_level():
            # #33 : le micro RÉELLEMENT lu par ffmpeg (il peut avoir été débranché
            # et remplacé), et ce qu'il entend.
            so = mine.get(cls._mic_so_idx) if cls._mic_active else None
            if so is None:
                return
            name = await cls._source_name(so.get("source"))
            if name:
                res["mic"]["device"] = dict(await cls._audio_devices("sources")).get(name, name)
                if not cls._mic_muted:
                    res["mic"]["level_db"] = await cls._audio_level_db(name)
        from asyncio import gather
        await gather(game_level(), mic_level())
        return res

    @classmethod
    async def _source_name(cls, index):
        for line in (await cls._pactl("list", "short", "sources")).splitlines():
            f = line.split("\t")
            if len(f) > 1 and f[0] == str(index):
                return f[1]
        return None

    @classmethod
    async def get_stream_health(cls):
        """BoneCast #16 (dreemur-e) : état du live pour le panneau de santé du menu rapide
        (débit réel, images/s, images perdues, charge de l'encodeur, son)."""
        p = cls._stream_proc
        if p is None or p.returncode is not None:
            return {"live": False}
        h = cls._stream_health or {}
        tgt = cls._stream_target or {}
        enc = cls._stream_enc
        now = time()
        return {
            "live": True, "platform": cls._stream_platform,
            "record_only": bool(cls._record_only), "brb": bool(cls._brb_on),
            "uptime": int(now - cls._stream_started),
            "has_data": bool(h),
            "stale": bool(h) and now - h.get("at", now) > 6,   # ffmpeg n'écrit plus rien
            "fps": h.get("fps"), "fps_target": tgt.get("fps"),
            "kbps": h.get("kbps"), "kbps_target": tgt.get("bitrate"),
            "speed": h.get("speed"),
            "drops": h.get("drops"), "drop_rate": h.get("drop"),
            "dups": h.get("dups"), "dup_rate": h.get("dup"),
            "enc": enc, "cpu": h.get("cpu"), "cpu_cores": os.cpu_count() or 1,
            "gpu": cls._gpu_busy() if enc in ("vaapi", "nvenc") else None,
            "audio": await cls._audio_health(p.pid),
        }

    _stream_health = None
    _stream_enc = None             # BoneCast #16 : encodeur réellement utilisé (vaapi / nvenc / software)
    _stream_target = {}            # réglages visés (débit, images/s) pour le panneau de santé
    _stream_audio_mon = None       # source Pulse (moniteur) dont ffmpeg tire le son du jeu
    _overlay_auto = False

    @classmethod
    def _live_platform(cls):
        """Plateforme du live en cours (« custom » = RTMP) ; None hors live et
        pendant un simple enregistrement."""
        p = cls._stream_proc
        if p is not None and p.returncode is None and not cls._record_only \
                and cls._stream_platform in ("twitch", "youtube", "custom"):
            return cls._stream_platform
        return None

    @classmethod
    def _live_chats(cls, platform):
        """#32 : chats que ce live peut ouvrir, dans l'ordre. Celui du live
        d'abord, puis l'autre : un live RTMP (restream.io…) ou YouTube peut
        servir aussi à suivre le chat Twitch."""
        cfg = cls._load_cfg()
        order = ("youtube", "twitch") if platform == "youtube" else ("twitch", "youtube")
        return [p for p in order
                if (cls._overlay_holder(cfg, p).get("overlay") or {}).get("withLive")]

    @classmethod
    async def _overlay_apply_with_live(cls, platform, on):
        """#13 : option activée = c'est le live qui pilote le chat. Hors live,
        il se ferme tout de suite ; pendant un live, il s'ouvre."""
        if not on:
            if cls._overlay_platform in (platform, None):
                cls._overlay_auto = False
            return
        live = cls._live_platform()
        if live:
            await cls._overlay_follow_live(live)
        elif cls._overlay_proc is not None and cls._overlay_platform == platform:
            await cls.stop_overlay()
            logger.info("[overlay] « seulement pendant le live » : fermé hors live")

    @classmethod
    async def _overlay_follow_live(cls, platform):
        """#9/#13 : option « seulement pendant le live » = le chat s'ouvre au
        démarrage du live et se ferme à l'arrêt, même s'il était déjà ouvert.
        #32 : pour tous les lives, RTMP compris."""
        if platform not in ("twitch", "youtube", "custom"):
            return
        was_live = cls._live_platform() is not None
        try:
            for chat in cls._live_chats(platform):
                r = await cls.start_overlay(chat)
                if r.get("error") == "overlay_stopped":
                    return                     # fermé pendant l'ouverture : ne pas ouvrir l'autre
                if not r.get("ok"):
                    continue                   # pas de chaîne réglée, l'autre chat est ouvert…
                if was_live and cls._live_platform() is None:
                    # Live arrêté pendant l'ouverture : l'arrêt n'a rien trouvé à fermer.
                    await cls.stop_overlay()
                    logger.info("[overlay] live déjà terminé : chat refermé")
                    return
                cls._overlay_auto = True
                logger.info(f"[overlay] {chat} piloté par le live ({platform})")
                return
        except Exception as e:
            logger.warning(f"[overlay] suivre le live : {e!r}")

    # ── Lecture du chat à voix haute (BoneCast #37) ──────────────────────────
    # La voix sort sur la sortie normale : sans la séparation du son, elle serait
    # captée avec le jeu. Pas de séparation et option « dans le live » décochée =
    # on ne lit pas, plutôt que de la faire entendre aux spectateurs.
    @classmethod
    def _tts_cfg(cls, cfg=None):
        cfg = cls._load_cfg() if cfg is None else cfg
        v = {**cls._TTS_DEFAULTS, **(cfg.get("tts") or {})}
        for k in ("on", "stream", "names"):
            v[k] = bool(v[k])
        for k, (lo, hi) in cls._TTS_LIMITS.items():
            try:
                v[k] = max(lo, min(hi, int(v[k])))
            except (TypeError, ValueError):
                v[k] = cls._TTS_DEFAULTS[k]
        if v["voice"] not in cls._UI_LOCALES:
            v["voice"] = "auto"
        if v["natural"] not in cls._natural().VOICES:
            v["natural"] = ""
        return v

    @staticmethod
    def _natural():
        """natural_voice.py : catalogue, téléchargement et suppression des voix naturelles."""
        return _load_overlay_module("natural_voice")

    @classmethod
    def _tts_lang(cls, cfg, v):
        if v["voice"] != "auto":
            return v["voice"]
        return cfg.get("ui_locale") if cfg.get("ui_locale") in cls._UI_LOCALES else "en"

    @staticmethod
    def _tts_ready():
        return bool((shutil.which("espeak-ng") or shutil.which("espeak")) and shutil.which("pacat"))

    @classmethod
    def _tts_blocked(cls, v):
        """Live en cours dont le son ne peut pas laisser la voix de côté."""
        return cls._live_platform() is not None and not v["stream"] and cls._ba_watch is None

    @classmethod
    def _tts_public(cls, cfg=None):
        cfg = cls._load_cfg() if cfg is None else cfg
        v = cls._tts_cfg(cfg)
        return {**v, "voices": cls._natural().catalog(cls._tts_lang(cfg, v)), "dl": cls._tts_dl,
                "live": cls._live_platform() is not None, "ready": cls._tts_ready(), "blocked": v["on"] and cls._tts_blocked(v),
                "reading": cls._tts_proc is not None and cls._tts_proc.returncode is None}

    @classmethod
    def _tts_write(cls, cfg=None):
        """Réglages relus par chat_tts.py avant chaque message."""
        cfg = cls._load_cfg() if cfg is None else cfg
        v = cls._tts_cfg(cfg)
        v["voice"] = cls._tts_lang(cfg, v)
        if v["natural"] and cls._natural().VOICES[v["natural"]][0] != v["voice"]:
            v["natural"] = ""                  # choisie pour une autre langue
        d = cls._overlay_state_dir()
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, "tts.json")
        with open(path + ".tmp", "w") as f:
            dump(v, f)
        os.replace(path + ".tmp", path)
        return path

    @classmethod
    def _tts_sources(cls, cfg):
        """Chat du live en cours ; les deux pour un live RTMP (restream.io…)."""
        live, args = cls._live_platform(), []
        tw = (cfg.get("channel") or (cfg.get("oauth") or {}).get("login") or "").strip()
        yt = cls._yt_chat_source(cfg)
        if tw and live in ("twitch", "custom"):
            args += ["--twitch", tw]
        if yt and live in ("youtube", "custom"):
            args += ["--youtube", yt]
        return args

    @classmethod
    async def _tts_spawn(cls, *args):
        from asyncio import create_subprocess_exec
        from subprocess import PIPE, STDOUT
        base = Path(DECKY_PLUGIN_DIR)
        script = base / "twitch_overlay" / "chat_tts.py"
        if not script.exists():
            script = base / "defaults" / "twitch_overlay" / "chat_tts.py"
        proc = await create_subprocess_exec(
            "/usr/bin/python3", str(script), "--config", cls._tts_write(), *args,
            env=bcenv.user_env(), stdout=PIPE, stderr=STDOUT)
        create_task(stream_watcher(proc.stdout, prefix=""))
        return proc

    @classmethod
    async def _tts_stop(cls, attr="_tts_proc"):
        from asyncio import wait_for
        proc = getattr(cls, attr)
        setattr(cls, attr, None)
        if proc is None or proc.returncode is not None:
            return
        try:
            proc.terminate()
            await wait_for(proc.wait(), 2)
        except Exception:
            try:
                proc.kill()
            except ProcessLookupError:
                pass

    @classmethod
    async def _tts_sync(cls):
        """Lance ou arrête la voix selon le live et les réglages."""
        if cls._tts_lock is None:
            cls._tts_lock = Lock()
        async with cls._tts_lock:
            try:
                cfg = cls._load_cfg()
                v = cls._tts_cfg(cfg)
                src = cls._tts_sources(cfg) if v["on"] and cls._tts_ready() else []
                if src and cls._tts_blocked(v):
                    logger.warning("[tts] son non séparé : pas de lecture pendant ce live")
                    src = []
                running = cls._tts_proc is not None and cls._tts_proc.returncode is None
                if src and not running:
                    cls._tts_proc = await cls._tts_spawn(*src)
                    logger.info("[tts] lecture du chat démarrée")
                elif not src and cls._tts_proc is not None:
                    await cls._tts_stop()
            except Exception as e:
                logger.warning(f"[tts] {e!r}")

    @classmethod
    async def set_tts(cls, settings=None):
        cfg = cls._load_cfg()
        v = cls._tts_cfg(cfg)
        if isinstance(settings, dict):
            v.update({k: settings[k] for k in cls._TTS_DEFAULTS if settings.get(k) is not None})
        cfg["tts"] = v
        v = cfg["tts"] = cls._tts_cfg(cfg)
        cls._save_cfg(cfg)
        cls._tts_write(cfg)
        # « Dans le live » changé en plein live : les liens suivent tout de suite.
        if cls._ba_watch is not None and isinstance(settings, dict) and "stream" in settings:
            try:
                await cls._audio_bridge_sync(cls._ba_args[0])
            except Exception as e:
                logger.warning(f"[tts] séparation : {e!r}")
        await cls._tts_sync()
        return {"ok": True, "tts": cls._tts_public(cfg)}

    @classmethod
    async def get_tts(cls):
        return cls._tts_public()

    @classmethod
    async def _tts_voice_cmd(cls, action, voice):
        from asyncio import create_subprocess_exec
        from subprocess import PIPE, STDOUT
        return await create_subprocess_exec(
            "/usr/bin/python3", cls._natural().__file__, action, voice,
            env=bcenv.user_env(), stdout=PIPE, stderr=STDOUT)

    @classmethod
    async def download_tts_voice(cls, voice=""):
        """Télécharge le moteur et une voix naturelle, à la demande seulement. Jamais
        pendant un live : l'envoi du live a besoin de la connexion."""
        if voice not in cls._natural().VOICES or cls._tts_dl is not None:
            return {"ok": False, "error": "busy"}
        if cls._live_platform() is not None:
            return {"ok": False, "error": "live"}
        cls._tts_dl, last = {"id": voice, "pct": 0}, ""
        try:
            proc = await cls._tts_voice_cmd("install", voice)
            while line := await proc.stdout.readline():
                last = line.decode(errors="ignore").strip()
                if last.startswith("P "):
                    cls._tts_dl["pct"] = int(last[2:])
            ok = await proc.wait() == 0
        except Exception as e:
            ok, last = False, repr(e)
        finally:
            cls._tts_dl = None
        if not ok:
            logger.warning(f"[tts] voix {voice} : {last[:200]}")
            return {"ok": False, "error": "download"}
        logger.info(f"[tts] voix {voice} installée")
        return await cls.set_tts({"natural": voice})

    @classmethod
    async def remove_tts_voice(cls, voice=""):
        if voice not in cls._natural().VOICES or cls._tts_dl is not None:
            return {"ok": False, "error": "busy"}
        await (await cls._tts_voice_cmd("remove", voice)).wait()
        return await cls.set_tts({"natural": ""})

    @classmethod
    async def test_tts(cls, text=""):
        """Dit une phrase avec les réglages actuels (bouton « Essayer la voix »)."""
        if not cls._tts_ready():
            return {"ok": False, "error": "no_engine"}
        if cls._tts_blocked(cls._tts_cfg()):
            return {"ok": False, "error": "blocked"}
        text = str(text or "").strip()[:160]
        if not text:
            return {"ok": False, "error": "empty"}
        await cls._tts_stop("_tts_say")
        cls._tts_say = await cls._tts_spawn(f"--say={text}")
        return {"ok": True}

    # ── Pastille « en direct » au-dessus du jeu (BoneCast #7) ────────────────
    # gamescope ne montre qu'une fenêtre overlay à la fois : la pastille est
    # peinte par celle que BoneCast a déjà ouverte (chat, aperçu webcam, lives
    # regardés) et n'a la sienne que s'il n'y en a aucune. Seul le streamer la
    # voit, et seulement pendant un live (pas un simple enregistrement).
    @classmethod
    def _livebar_path(cls):
        return os.path.join(cls._cam_preview_dir(), "livebar.json")

    @classmethod
    def _livebar_cfg(cls, cfg=None):
        cfg = cls._load_cfg() if cfg is None else cfg
        b = {**cls._LIVEBAR_DEFAULTS, **(cfg.get("livebar") or {})}
        for k in ("on", "status", "timer"):
            b[k] = bool(b[k])
        if b["pos"] not in cls._LIVEBAR_POS:
            b["pos"] = "tc"
        try:
            b["opacity"] = max(0.1, min(1.0, float(b["opacity"])))
        except (TypeError, ValueError):
            b["opacity"] = cls._LIVEBAR_DEFAULTS["opacity"]
        return b

    @classmethod
    async def set_livebar(cls, settings=None):
        cfg = cls._load_cfg()
        b = cls._livebar_cfg(cfg)
        if isinstance(settings, dict):
            b.update({k: settings[k] for k in cls._LIVEBAR_DEFAULTS if settings.get(k) is not None})
        cfg["livebar"] = b
        cls._save_cfg(cfg)
        b = cls._livebar_cfg(cfg)
        cls._livebar_refresh()
        return {"ok": True, "livebar": b}

    @classmethod
    def _livebar_wanted(cls, b):
        return b["on"] and (b["status"] or b["timer"]) \
            and (cls._live_platform() is not None or cls._resume is not None)

    @classmethod
    def _livebar_refresh(cls):
        """Lance le suivi s'il le faut ; un suivi déjà lancé se réveille."""
        from asyncio import Event
        if cls._livebar_wake is not None:
            cls._livebar_wake.set()
        if (cls._livebar_task is None or cls._livebar_task.done()) \
                and cls._livebar_wanted(cls._livebar_cfg()):
            cls._livebar_wake = Event()
            cls._livebar_task = create_task(cls._livebar_loop())

    _livebar_wake = None

    @classmethod
    def _write_livebar(cls, st):
        p = cls._livebar_path()
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                dump(st, f)
            os.replace(p + ".tmp", p)
        except OSError as e:
            logger.warning(f"[livebar] {e!r}")

    @classmethod
    async def _livebar_loop(cls, every=2.0):
        from asyncio import wait_for
        level = _load_overlay_module("live_bar").health_level
        audio, audio_at, since, failed = {}, 0.0, None, False
        try:
            while cls._livebar_wanted(b := cls._livebar_cfg()):
                cls._livebar_wake.clear()
                now = time()
                if cls._live_platform() is None:
                    health = {"has_data": True, "stale": True}     # reconnexion = rouge
                else:
                    since = cls._stream_started
                    if b["status"] and now - audio_at >= 10:
                        audio_at = now                             # plus coûteux : moins souvent
                        audio = await cls._audio_health(cls._stream_proc.pid) \
                            if cls._stream_proc is not None else {}
                    h = cls._stream_health or {}
                    health = {**h, "has_data": bool(h), "audio": audio,
                              "stale": bool(h) and now - h.get("at", now) > 6,
                              "drop_rate": h.get("drop"), "cpu_cores": os.cpu_count() or 1,
                              "gpu": cls._gpu_busy() if cls._stream_enc in ("vaapi", "nvenc") else None}
                cls._write_livebar({"visible": True, "at": time(), "started": since,
                                    "level": level(health), "pos": b["pos"], "opacity": b["opacity"],
                                    "status": b["status"], "timer": b["timer"]})
                await cls._livebar_window()
                try:
                    await wait_for(cls._livebar_wake.wait(), every)
                except Exception:
                    pass
        except Exception as e:
            failed = True
            logger.warning(f"[livebar] {e!r}")
        finally:
            cls._write_livebar({"visible": False})
            await cls._stop_livebar_window()
        # Un live relancé pendant la fermeture : on repart.
        if not failed and cls._livebar_wanted(cls._livebar_cfg()):
            cls._livebar_task = create_task(cls._livebar_loop())

    @classmethod
    async def _livebar_window(cls):
        """Ouvre la fenêtre de la pastille, ou la ferme si une autre la peint.
        Celle de Steamcord (voix, POV) garde la place : la pastille attend."""
        others = (cls._overlay_proc, cls._watch_proc, cls._cam_preview_proc)
        if any(p is not None and p.returncode is None for p in others) \
                or cls._steamcord_overlay_running():
            await cls._stop_livebar_window()
            return
        p = cls._livebar_proc
        if p is not None and p.returncode is None:
            return
        from asyncio import create_subprocess_exec
        from subprocess import PIPE, DEVNULL
        script = Path(DECKY_PLUGIN_DIR) / "watch_overlay.py"
        if not script.exists():
            script = Path(DECKY_PLUGIN_DIR) / "defaults" / "watch_overlay.py"
        env = dict(bcenv.user_env())
        env.update(bcenv.steam_display_env())
        env.setdefault("DISPLAY", ":0")
        env["BONECAST_LIVE_BAR"] = cls._livebar_path()
        cls._livebar_proc = await create_subprocess_exec(
            sys_python(), str(script), "--live-bar", "--state-dir", cls._cam_preview_dir(),
            env=env, stdin=DEVNULL, stdout=PIPE, stderr=PIPE)
        create_task(stream_watcher(cls._livebar_proc.stdout, prefix="[livebar]"))
        create_task(stream_watcher(cls._livebar_proc.stderr, True, prefix="[livebar]"))

    @classmethod
    async def _stop_livebar_window(cls):
        from asyncio import wait_for
        p = cls._livebar_proc
        cls._livebar_proc = None
        if p is not None and p.returncode is None:
            try:
                p.terminate()
                await wait_for(p.wait(), timeout=3)
            except Exception:
                try:
                    p.kill()
                except ProcessLookupError:
                    pass

    @classmethod
    async def set_ui_locale(cls, locale="en"):
        """Langue du QAM, reprise par les textes de l'overlay du chat (#14)."""
        locale = locale if locale in cls._UI_LOCALES else "en"
        cfg = cls._load_cfg()
        if cfg.get("ui_locale") != locale:
            cfg["ui_locale"] = locale
            cls._save_cfg(cfg)
            for plat in ("twitch", "youtube"):
                try:
                    cls._write_overlay_state(cfg, plat)
                except Exception:
                    pass
        return {"ok": True, "locale": locale}

    @classmethod
    async def set_mic_mute(cls, muted):
        """Coupe/rétablit le micro SUR LE STREAM à la volée (n'affecte pas Discord)."""
        cls._mic_muted = bool(muted)
        if cls._mic_so_idx is not None:
            await cls._pactl("set-source-output-mute", str(cls._mic_so_idx),
                             "1" if cls._mic_muted else "0")
        cls._write_avatar_state()
        logger.info(f"[mic] mute={cls._mic_muted} (so={cls._mic_so_idx})")
        return {"ok": True, "muted": cls._mic_muted}

    @classmethod
    def _reset_mic_state(cls):
        cls._mic_active = False
        cls._mic_so_idx = None
        cls._mic_muted = False
        cls._mix_so = {}

    # ── Enregistrement local ───────────────────────────────────────────────────
    @staticmethod
    def _videos_dir():
        """Dossier Vidéos de l'user (XDG, localisé « Vidéos » en FR) + /BoneCast."""
        home = os.path.expanduser("~")
        base = os.path.join(home, "Videos")
        try:
            with open(os.path.join(home, ".config", "user-dirs.dirs")) as f:
                for line in f:
                    if line.startswith("XDG_VIDEOS_DIR="):
                        raw = line.split("=", 1)[1].strip().strip('"')
                        base = raw.replace("$HOME", home)
                        break
        except Exception:
            pass
        path = os.path.join(base, "BoneCast")
        os.makedirs(path, exist_ok=True)
        return path

    # Carte SD, disque externe (#1 : « out of space ») : tout système de fichiers
    # monté sous /run/media, /media ou /mnt où l'utilisateur peut écrire. Les
    # enregistrements vont dans <disque>/BoneCast. Stocké en config globale (pas
    # par plateforme : c'est le même fichier quel que soit le live).
    _MEDIA_ROOTS = ("/run/media/", "/media/", "/mnt/")

    @classmethod
    def _external_drives(cls):
        seen, out = set(), []
        try:
            with open("/proc/self/mounts") as f:
                lines = f.read().splitlines()
        except OSError:
            return out
        for line in lines:
            parts = line.split()
            if len(parts) < 3:
                continue
            target = parts[1].replace("\\040", " ")
            if parts[2] in ("autofs", "tmpfs", "proc", "sysfs", "squashfs"):
                continue
            if not target.startswith(cls._MEDIA_ROOTS) or target in seen:
                continue
            seen.add(target)
            if os.path.isdir(target) and os.access(target, os.W_OK):
                out.append(target)
        return out

    @staticmethod
    def _free_gb(path):
        import shutil as _sh
        try:
            return round(_sh.disk_usage(path).free / 1e9, 1)
        except OSError:
            return None

    @classmethod
    def _record_dir(cls):
        """Dossier choisi s'il est encore là (carte SD retirée → stockage interne)."""
        drive = (cls._load_cfg().get("record_drive") or "").strip()
        if drive and drive in cls._external_drives():
            path = os.path.join(drive, "BoneCast")
            try:
                os.makedirs(path, exist_ok=True)
                return path
            except OSError as e:
                logger.warning(f"[record] {path} inutilisable ({e!r}) → stockage interne")
        elif drive:
            logger.info(f"[record] {drive} absent → stockage interne")
        return cls._videos_dir()

    @classmethod
    async def get_record_locations(cls):
        drive = (cls._load_cfg().get("record_drive") or "").strip()
        drives = cls._external_drives()
        home = cls._videos_dir()
        opts = [{"id": "", "path": home, "internal": True, "free_gb": cls._free_gb(home)}]
        for d in drives:
            opts.append({"id": d, "path": os.path.join(d, "BoneCast"),
                         "name": os.path.basename(d.rstrip("/")) or d,
                         "internal": False, "free_gb": cls._free_gb(d)})
        return {"selected": drive if drive in drives else "", "options": opts,
                "missing": drive if drive and drive not in drives else ""}

    @classmethod
    async def set_record_drive(cls, drive: str = ""):
        drive = (drive or "").strip()
        if drive and drive not in cls._external_drives():
            return {"ok": False, "error": "not_available"}
        cfg = cls._load_cfg()
        if drive:
            cfg["record_drive"] = drive
        else:
            cfg.pop("record_drive", None)
        cls._save_cfg(cfg)
        return {"ok": True}

    @classmethod
    def _new_record_path(cls):
        from datetime import datetime
        name = datetime.now().strftime("bonecast-%Y%m%d-%H%M%S.mkv")
        return os.path.join(cls._record_dir(), name)

    # ── BRB : pause à l'antenne sans couper le live ────────────────────────────
    # Le feeder remplace lui-même les images du jeu par une image de pause (fond
    # sombre, deux barres) sur SIGUSR1, et reprend sur SIGUSR2 : le tuyau vers
    # ffmpeg ne s'interrompt jamais, donc le live ne décroche pas.
    @classmethod
    async def brb_start(cls):
        """Écran pause à l'antenne : le feeder remplace les images du jeu par
        l'image de pause (SIGUSR1) ; le live continue sans coupure."""
        import signal as _sig
        if cls._stream_proc is None or cls._stream_proc.returncode is not None:
            return {"ok": False, "error": "not_streaming"}
        if cls._brb_on:
            return {"ok": True, "already": True}
        feeder = cls._camera_feeder
        if feeder is None or feeder.returncode is not None:
            return {"ok": False, "error": "no_feeder"}
        try:
            feeder.send_signal(_sig.SIGUSR1)
        except Exception as e:
            logger.warning(f"[brb] start failed: {e!r}")
            return {"ok": False, "error": str(e)}
        cls._brb_on = True
        # micro coupé pendant la pause (rétabli au retour s'il était ouvert)
        cls._brb_restore_mic = cls._mic_active and not cls._mic_muted
        if cls._brb_restore_mic:
            await cls.set_mic_mute(True)
        # webcam masquée pendant la pause : on n'est plus devant l'écran
        await cls._webcam_show(False)
        logger.info("[brb] pause à l'antenne")
        return {"ok": True}

    @classmethod
    async def brb_stop(cls):
        import signal as _sig
        was = cls._brb_on
        cls._brb_on = False
        feeder = cls._camera_feeder
        if was and feeder is not None and feeder.returncode is None:
            try:
                feeder.send_signal(_sig.SIGUSR2)
            except Exception:
                pass
        if cls._brb_restore_mic:
            cls._brb_restore_mic = False
            await cls.set_mic_mute(False)
        if was and cls._webcam_visible():
            await cls._webcam_show(True)
        if was:
            logger.info("[brb] retour à l'antenne")
        return {"ok": True}

    @classmethod
    async def stop_stream(cls):
        # Arrêter pendant une reconnexion = on abandonne la reprise auto.
        resuming = cls._resume
        cls._resume = None
        cls._resume_until_prev = 0.0
        was = cls._stream_platform or (resuming or {}).get("platform")
        rec = await cls._teardown_stream()
        cls._livebar_refresh()                   # live fini : la pastille se ferme
        if cls._overlay_auto:
            cls._overlay_auto = False
            await cls.stop_overlay()
        if was == "youtube" and (cls._yt_cfg().get("oauth") or {}).get("access_token"):
            # « Arrêter » par erreur : le live YouTube reste ouvert le temps de
            # la fenêtre de reprise ; Démarrer le reprend, sinon il se termine.
            win = cls._resume_window()
            if win:
                cls._yt_schedule_end(win)
            else:
                await cls._yt_end_broadcast()
        logger.info(f"[stream] live arrêté{' — enregistré: ' + rec if rec else ''}")
        return {"ok": True, "record_path": rec}

    @classmethod
    async def _teardown_stream(cls):
        """Range capture, ffmpeg, pont audio et micro ; laisse le live YouTube."""
        import signal as _sig
        from asyncio import wait_for
        proc = cls._stream_proc
        cls._stream_proc = None
        cls._stream_platform = None
        await cls._stop_cam_preview()
        cls._cam_preview_size = None
        cls._avatar_pct = cls._avatar_src = None
        cls._clear_cam_frame()
        # La capture s'arrête AVANT ffmpeg : sinon ffmpeg ferme le tuyau, et le
        # feeder se retrouve à quitter au milieu d'une image (gamescope SIGSEGV,
        # voir _stop_camera_feeder). ffmpeg lit alors la fin du tuyau et termine
        # le fichier normalement.
        await cls._stop_camera_feeder()
        if proc is not None and proc.returncode is None:
            try:
                # SIGINT = ffmpeg ferme la session RTMP proprement (FCUnpublish) →
                # Twitch coupe le live vite. Fallback SIGTERM puis SIGKILL.
                proc.send_signal(_sig.SIGINT)
                try:
                    await wait_for(proc.wait(), timeout=5)
                except Exception:
                    proc.terminate()
                    try:
                        await wait_for(proc.wait(), timeout=1)
                    except Exception:
                        proc.kill()
                        await proc.wait()
            except Exception:
                pass
        # BRB éventuel : tuer le writer lavfi sans relancer le feeder (le live
        # est fini) ; brb_stop ne relance le feeder que si le stream tourne.
        # (La capture est déjà arrêtée proprement AVANT ffmpeg, plus haut.)
        await cls.brb_stop()
        await cls._stop_cam_relay()
        await cls._stop_camera_feeder()
        await cls._stop_alerts()                 # #28 : ferme la page d'alertes
        await cls._tts_sync()                    # #37 : la voix se tait avec le live
        cls._pad_refresh()                       # #30 : plus de lecture manette
        await cls._audio_bridge_stop()           # retire la séparation jeu / Discord
        cls._reset_mic_state()
        rec = cls._record_path
        cls._record_path = None
        cls._record_only = False
        return rec

    @classmethod
    async def get_stream_status(cls):
        p = cls._stream_proc
        live = p is not None and p.returncode is None
        if not live:
            cls._reset_mic_state()
        brb = cls._brb_on
        return {"streaming": live, "platform": cls._stream_platform if live else None,
                "mic": live and cls._mic_active,
                "mic_muted": cls._mic_muted, "brb": live and brb,
                "record_path": cls._record_path if live else None,
                "record_only": live and cls._record_only,
                "resuming": None if live or not cls._resume else cls._resume["platform"],
                "resume_left": 0 if live or not cls._resume
                else max(0, int(cls._resume["until"] - time())),
                "last_clip": cls._last_clip, "last_cam": cls._last_cam,
                "cam_full_ready": live and bool(cls._cam_full_w) and cls._webcam_in_live(),
                "cam_full": live and bool(cls._cam_full and cls._cam_full_w)}

    # ── Auto-update (release-based, comme le reste de la suite) ───────────────
    # NB : il y avait ICI un `@classmethod` orphelin, resté d'un en-tête « Cycle
    # de vie » dont la méthode a bougé, qui décorait _autoupdate_check DEUX fois.
    # Le Python embarqué actuel l'accepte, mais l'enchaînement de classmethod est
    # supprimé depuis Python 3.13 : le jour où Decky change de Python, la vérif
    # de mise à jour lèverait « 'classmethod' object is not callable » au
    # démarrage. Un seul décorateur.
    @classmethod
    async def _autoupdate_check(cls):
        """Vérif silencieuse au boot : si activé et qu'une release plus récente
        existe, télécharge + décompresse par-dessus le plugin puis recharge."""
        if updater is None:
            return
        try:
            if not updater.is_autoupdate_enabled():
                return
            info = await _recheck(updater)
            if not info.get("update_available"):
                return
            logger.info(f"[updater] {info['latest']} dispo (installé "
                        f"{info['current']}) — application")
            # apply() renvoie un dict : {"ok": False, "error": …} est TOUJOURS
            # vrai, donc un échec passait pour un succès et le loader
            # redémarrait quand même — en boucle, puisque la version installée
            # n'avait pas bougé. On lit le champ, pas la vérité du dict.
            # On applique NOUS-MÊMES. Le dossier du plugin appartient à root,
            # mais tous les fichiers dedans nous appartiennent (sauf plugin.json)
            # — mesuré le 13/09 : écraser un fichier existant passe, créer une
            # entrée non. L'updater sait désormais faire le tri AVANT d'écrire.
            #
            # ⛔ Ne PAS déléguer à `utilities/install_plugin` : c'est la route du
            # Store Decky, qui déclare l'install à plugins.deckbrew.xyz. Nos
            # plugins n'y sont pas → 404 → la suite ne s'exécute pas : fichiers
            # écrits, plugin jamais rechargé, et une modale figée en travers de
            # l'interface Steam. Mesuré ici le 13/09.
            res = await updater.apply(info["url"])
            if res.get("ok"):
                from asyncio import sleep as _sleep
                await _sleep(2)
                if updater.restart_loader():
                    logger.info("[updater] mise à jour installée — rechargement")
                    return
                # Le redémarrage du loader est REFUSÉ à tout plugin non root :
                # polkit demande une authentification que personne ne peut
                # donner ici (mesuré le 22/09). Le journal disait pourtant
                # « rechargement » — d'où des machines qui restaient sur
                # l'ancienne version sans que rien ne le signale.
                logger.info(
                    f"[updater] {info['latest']} écrite sur le disque ; rechargement "
                    "refusé (plugin non root) — active au prochain démarrage de Steam"
                )
                cls._pending_update = {"version": info["latest"], "reload": True}
                return
            # Échec : le dire à l'utilisateur au lieu de le laisser sur une
            # version périmée sans le savoir. Le frontend s'en charge, lui seul
            # sait notifier.
            logger.error(f"[updater] mise à jour impossible : "
                         f"{res.get('error', 'raison inconnue')}")
            cls._pending_update = {"version": info["latest"],
                                   "error": res.get("error", "")}
        except Exception as e:
            logger.warning(f"[updater] auto-check: {e!r}")

    # Avis d'échec déposé par _autoupdate_check, retiré par le frontend qui notifie.
    _pending_update = None

    @classmethod
    async def take_pending_update(cls):
        """Rend l'avis de mise à jour impossible au frontend, une seule fois.

        Vidé à la lecture : la notification ne doit partir qu'UNE fois, pas à
        chaque ouverture du QAM.
        """
        pending, cls._pending_update = cls._pending_update, None
        return pending or {}

    @classmethod
    async def check_update(cls):
        if not updater:
            return {"update_available": False, "error": "updater indisponible"}
        return await updater.check()

    @classmethod
    async def save_logs(cls):
        """Steamcord #156: the latest logs in Downloads, without anything private."""
        import asyncio
        import re
        from subprocess import run
        import decky  # type: ignore

        def private(value, key=""):
            """Accounts, channels, addresses and keys of the settings."""
            if isinstance(value, dict):
                return [v for k, item in value.items() for v in private(item, str(k).lower())]
            if isinstance(value, list):
                return [v for item in value for v in private(item, key)]
            return [value] if isinstance(value, str) and re.search(
                r"login|channel|title|token|key|secret|url|user|account|email", key) else []

        def work():
            r = run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=5)
            folder = r.stdout.strip()
            if r.returncode or not folder or folder == os.path.expanduser("~"):
                folder = os.path.expanduser("~/Downloads")
            return _load_overlay_module("log_export").save(
                "BoneCast", version, decky.DECKY_PLUGIN_LOG_DIR, folder, private(cls._load_cfg()))
        try:
            version = await cls.get_version()
            path = await asyncio.to_thread(work)
        except Exception as e:
            logger.warning(f"[logs] not saved: {e!r}")
            return {"ok": False}
        return {"ok": True, "path": path}

    @classmethod
    async def get_version(cls):
        return updater.get_current_version() if updater else "0.0.0"

    @classmethod
    async def apply_update(cls, url):
        if not updater:
            return {"ok": False, "error": "updater unavailable"}
        res = await updater.apply(url)
        # Écrire ne suffit pas, il faut RECHARGER : c'est le frontend qui s'en
        # charge, en demandant au loader de réimporter CE plugin. On ne redémarre
        # plus plugin_loader d'ici — le backend n'en a pas le droit (voir
        # restart_loader) et ça relancerait tous les plugins pour rien.
        return res

    @classmethod
    async def get_autoupdate(cls):
        return updater.is_autoupdate_enabled() if updater else False

    @classmethod
    async def set_autoupdate(cls, enabled):
        return updater.set_autoupdate_enabled(enabled) if updater else False

    @classmethod
    async def _main(cls):
        logger.info("BoneCast backend chargé")
        create_task(_exit_with_decky_loader(logger.warning))
        create_task(cls._autoupdate_check())
        # Live YouTube encore ouvert d'avant (redémarrage, crash, mise à jour du
        # plugin) : Démarrer le reprend pendant la fenêtre, sinon on le termine.
        try:
            y = cls._yt_cfg()
            if y.get("broadcast_id"):
                end_at = y.get("broadcast_end_at") or (time() + cls._resume_window())
                cls._yt_schedule_end(max(0, end_at - time()))
        except Exception as e:
            logger.warning(f"[youtube] live resté ouvert: {e!r}")

    @staticmethod
    def _wait_pid_sync(pid, timeout):
        """Attente SYNCHRONE de la fin d'un processus (voir l'ordre de _unload :
        aucune suspension asyncio possible pendant un déchargement)."""
        import time as _t
        end = _t.monotonic() + timeout
        while _t.monotonic() < end:
            try:
                with open(f"/proc/{pid}/stat") as f:
                    if f.read().split(") ", 1)[1].startswith("Z"):
                        return True              # terminé, pas encore ramassé
            except (OSError, IndexError):
                return True
            _t.sleep(0.05)
        return False

    @classmethod
    async def _unload(cls):
        try:                                     # #30 : fermer les nœuds manette
            cls._cancel_chord()
            if cls._pad_watcher is not None:
                cls._pad_watcher.close()
                cls._pad_watcher = None
        except Exception:
            pass
        # Capture d'abord, et PROPREMENT : SIGTERM laisse le feeder se
        # détacher de gamescope. Le tuer en pleine image (ancien ordre : ffmpeg
        # puis feeder en SIGKILL) fait planter gamescope et relance la session
        # de jeu — constaté le 22/11 sur un rechargement du plugin pendant un
        # enregistrement (SIGSEGV dans destroy_buffer de gamescope).
        try:
            fd = cls._camera_feeder
            if fd and fd.returncode is None:
                fd.terminate()
                if not cls._wait_pid_sync(fd.pid, 3):
                    fd.kill()
        except Exception:
            pass
        try:
            if cls._stream_proc and cls._stream_proc.returncode is None:
                cls._stream_proc.terminate()     # ffmpeg referme le fichier mkv
                if not cls._wait_pid_sync(cls._stream_proc.pid, 1.5):
                    cls._stream_proc.kill()
        except Exception:
            pass
        try:
            if cls._cam_relay and cls._cam_relay.returncode is None:
                cls._cam_relay.terminate()
        except Exception:
            pass
        try:
            if cls._cam_preview_proc and cls._cam_preview_proc.returncode is None:
                cls._cam_preview_proc.terminate()
        except Exception:
            pass
        try:
            if cls._livebar_proc and cls._livebar_proc.returncode is None:
                cls._livebar_proc.terminate()
        except Exception:
            pass
        for p in (cls._tts_proc, cls._tts_say):
            try:
                if p and p.returncode is None:
                    p.terminate()
            except Exception:
                pass
        try:
            if cls._overlay_proc and cls._overlay_proc.returncode is None:
                cls._overlay_proc.terminate()
        except Exception:
            pass
        try:
            if cls._watch_proc and cls._watch_proc.returncode is None:
                cls._watch_proc.terminate()
        except Exception:
            pass
        # ⚠️ Ordre voulu : tout ce qui est synchrone AVANT la moindre attente.
        # Pendant un déchargement, Decky ne redonne pas la main après une
        # suspension réelle — mesuré sur Steamcord le 22/09 : la suite ne
        # s'exécute jamais et le loader SIGKILL 5 s plus tard. `_reset_mic_state`
        # passait donc à la trappe dès que le pont audio traînait.
        cls._reset_mic_state()
        logger.info("BoneCast backend déchargé")
        try:
            await cls._audio_bridge_stop()       # défait le pont audio Discord
        except Exception:
            pass
