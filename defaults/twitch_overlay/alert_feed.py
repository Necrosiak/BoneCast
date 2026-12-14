"""BoneCast #28 : alertes d'un service (Alert Box) incrustées dans le live.

La page d'alertes du streamer (StreamElements, Streamlabs…) est ouverte dans
une vue de navigateur de Steam CACHÉE (SteamClient.BrowserView) : SteamOS ne
fournit aucun moteur web aux plugins, mais Steam en a un sur tous les
appareils. Ses images sortent par le protocole de débogage de Steam
(Page.startScreencast, PNG avec transparence) et partent vers ffmpeg, qui les
pose sur l'image du live. Le joueur ne voit rien à l'écran ; aucune capture
PipeWire n'est utilisée.

Coût : la page ne produit des images que lorsqu'elle change (une alerte qui
s'anime). ffmpeg a pourtant besoin d'une image d'alertes pour chaque instant du
live, sinon il attend et bloque tout le reste : FrameFeeder lui donne la
dernière image chaque fois qu'il en demande une. Dès que la page redevient entièrement transparente
(fin de l'alerte), cette image est remplacée par un PNG de 2×2 pixels : au
repos, ffmpeg ne décode et ne mélange presque plus rien (mesuré : +2 % de
temps CPU pour ffmpeg, contre +50 % avec une image plein écran).

Le son des alertes est joué par Steam sur la sortie normale : il est donc
dans le son du jeu capté par le live (et le joueur l'entend aussi).
"""
import asyncio
import base64
import fcntl
import json
import os
import select
import struct
import threading
import zlib
from urllib.parse import urlparse

CDP = "http://127.0.0.1:8080"
VIEW_KEY = "__bcAlertView"


def transparent_png(w, h):
    """PNG RGBA entièrement transparent : l'image envoyée tant qu'aucune alerte
    n'a été dessinée (et si la page ne répond pas)."""
    w, h = max(1, int(w)), max(1, int(h))
    raw = (b"\x00" + b"\x00" * 4 * w) * h

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ffmpeg lit ce tube par blocs de 4096 octets (image2pipe) : une image plus
# petite n'est vue qu'une fois le bloc plein (#29 : 60 images de 68 octets).
READ_BLOCK = 4096
TINY = None


def pad_png(png, size=READ_BLOCK):
    """Complète un PNG jusqu'à `size` octets avec un bloc de texte, ignoré au décodage."""
    need = size - len(png) - 12
    if need < 2:
        return png
    body = b"tEXt" + b"p\x00" + b" " * (need - 2)
    chunk = struct.pack(">I", need) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    return png[:-12] + chunk + png[-12:]           # avant IEND


def tiny_png():
    global TINY
    if TINY is None:
        TINY = pad_png(transparent_png(2, 2))
    return TINY


def png_is_transparent(data):
    """True si le PNG (RGBA 8 bits, non entrelacé) est entièrement vide.
    Autre format ou PNG illisible : False (on garde l'image telle quelle)."""
    try:
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            return False
        w, h, depth, ctype, _c, _f, interlace = struct.unpack(">IIBBBBB", data[16:29])
        if depth != 8 or ctype != 6 or interlace:
            return False
        idat, pos = [], 8
        while pos + 8 <= len(data):
            n = struct.unpack(">I", data[pos:pos + 4])[0]
            tag = data[pos + 4:pos + 8]
            if tag == b"IDAT":
                idat.append(data[pos + 8:pos + 8 + n])
            elif tag == b"IEND":
                break
            pos += 12 + n
        raw = zlib.decompress(b"".join(idat))
        stride = 1 + 4 * w
        if len(raw) < stride * h:
            return False
        zero = bytes(stride - 1)
        # L'octet de filtre de chaque ligne est ignoré : sur une ligne vide,
        # les données restent nulles quel que soit le filtre.
        return all(raw[i + 1:i + stride] == zero for i in range(0, stride * h, stride))
    except (struct.error, zlib.error, ValueError):
        return False


def safe_alert_url(url):
    """Adresse https seulement ; None sinon. Elle contient le jeton du service :
    elle ne doit jamais apparaître dans les logs (voir url_host)."""
    url = (url or "").strip()
    try:
        u = urlparse(url)
    except ValueError:
        return None
    if u.scheme != "https" or not u.hostname or len(url) > 2048:
        return None
    return url


def url_host(url):
    try:
        return urlparse(url).hostname or "?"
    except ValueError:
        return "?"


def view_size(cap_w, cap_h, width=1920):
    """Taille de la page : 1920 de large (les Alert Box sont conçues pour du
    1080p), hauteur au format de l'image du live pour ne rien déformer."""
    cap_w, cap_h = max(2, int(cap_w)), max(2, int(cap_h))
    width = max(width, cap_w)                  # jamais plus petite que le live
    return width, max(2, round(width * cap_h / cap_w))


class FrameFeeder:
    """Donne à ffmpeg la dernière image des alertes chaque fois qu'il en lit une.

    #29 : pas de cadence ici. Ces images étaient envoyées 30 fois par seconde et
    datées à leur arrivée ; la couche partait après la webcam et gardait ce
    retard, donc ffmpeg attendait les alertes, bloquait le jeu et jetait les
    images de la webcam (mesuré : 1 image/s au lieu de 15 à l'aperçu). Datées
    par leur rang et disponibles dès que ffmpeg les demande, elles ne le font
    jamais attendre. Le tube est réduit au minimum pour qu'une alerte n'attende
    pas derrière des images déjà en file. Tourne dans un thread : la boucle
    asyncio du plugin peut être occupée sans que le live attende."""

    def __init__(self, fd, first_frame):
        self.fd = fd
        self.frame = first_frame
        self.sent = 0
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, name="bonecast-alerts", daemon=True)

    def start(self):
        self._t.start()

    def _run(self):
        try:
            os.set_blocking(self.fd, False)        # stop() n'attend pas une lecture
            try:
                fcntl.fcntl(self.fd, getattr(fcntl, "F_SETPIPE_SZ", 1031), READ_BLOCK)
            except OSError:
                pass
            while not self._stop.is_set():
                left = memoryview(self.frame)
                while left and not self._stop.is_set():
                    if select.select([], [self.fd], [], 0.2)[1]:
                        try:
                            left = left[os.write(self.fd, left):]
                        except BlockingIOError:
                            pass
                self.sent += 1
        except OSError:
            pass                                   # ffmpeg arrêté : tube fermé
        finally:
            try:
                os.close(self.fd)
            except OSError:
                pass

    def stop(self):
        self._stop.set()
        if self._t.is_alive():
            self._t.join(timeout=2)


class _Cdp:
    """Client minimal du protocole de débogage de Steam (aiohttp)."""

    def __init__(self, session, ws):
        self.s, self.ws, self._id, self._pend = session, ws, 0, {}
        self.events = asyncio.Queue()
        self._reader = asyncio.ensure_future(self._read())

    @classmethod
    async def open(cls, session, ws_url):
        return cls(session, await session.ws_connect(ws_url, max_msg_size=0))

    async def _read(self):
        try:
            async for msg in self.ws:
                d = json.loads(msg.data)
                fut = self._pend.pop(d.get("id"), None)
                if fut is not None:
                    if not fut.done():
                        fut.set_result(d)
                elif d.get("method"):
                    self.events.put_nowait(d)
        finally:
            for fut in self._pend.values():
                if not fut.done():
                    fut.set_exception(ConnectionError("cdp closed"))
            self.events.put_nowait(None)

    async def send(self, method, params=None, timeout=10):
        self._id += 1
        fut = asyncio.get_event_loop().create_future()
        self._pend[self._id] = fut
        await self.ws.send_str(json.dumps({"id": self._id, "method": method,
                                           "params": params or {}}))
        return await asyncio.wait_for(fut, timeout)

    async def eval(self, expr):
        r = await self.send("Runtime.evaluate", {"expression": expr, "awaitPromise": True,
                                                 "returnByValue": True})
        return ((r.get("result") or {}).get("result") or {}).get("value")

    async def close(self):
        self._reader.cancel()
        await self.ws.close()


async def grant_user_gesture(page):
    """Fait compter la page comme touchée par l'utilisateur (lecture vidéo permise)."""
    try:
        await page.send("Runtime.evaluate", {"expression": "0", "userGesture": True},
                        timeout=5)
    except Exception:
        pass


class AlertFeed:
    """Une page d'alertes pour un live. start() ne bloque pas : la page s'ouvre
    en tâche de fond, le live part tout de suite avec une couche transparente."""

    def __init__(self, url, cap_size, fps, logger):
        self.url, self.log = url, logger
        self.cap_w, self.cap_h = cap_size
        self.fps = max(1, min(30, int(fps)))
        self.feeder = None
        self._task = None
        self.frames = 0

    def start(self, fd):
        self.feeder = FrameFeeder(fd, tiny_png())
        self.feeder.start()
        self._task = asyncio.ensure_future(self._run())

    async def _targets(self, session):
        async with session.get(CDP + "/json") as r:
            return await r.json(content_type=None)

    async def _run(self):
        host = url_host(self.url)
        sc = page = session = None
        try:
            import aiohttp                         # fourni par Decky Loader
            session = aiohttp.ClientSession()
            ts = await self._targets(session)
            shared = next((t for t in ts if "SharedJSContext" in t.get("title", "")), None)
            if not shared:
                self.log.warning("[alertes] Steam ne répond pas au débogage : live sans alertes")
                return
            before = {t.get("id") for t in ts}
            sc = await _Cdp.open(session, shared["webSocketDebuggerUrl"])
            vw, vh = view_size(self.cap_w, self.cap_h)
            ok = await sc.eval(
                "(()=>{try{const o=window.%s;if(o)SteamClient.BrowserView.Destroy(o)}catch(e){}"
                "const v=SteamClient.BrowserView.Create({});window.%s=v;"
                "v.SetVisible(false);v.SetBounds(0,0,%d,%d);v.LoadURL(%s);return true})()"
                % (VIEW_KEY, VIEW_KEY, vw, vh, json.dumps(self.url)))
            if ok is not True:
                self.log.warning("[alertes] la vue de navigateur n'a pas pu être créée")
                return
            target = None
            for _ in range(40):                    # ~10 s pour que la page apparaisse
                await asyncio.sleep(0.25)
                target = next((t for t in await self._targets(session)
                               if t.get("id") not in before and t.get("type") == "page"
                               and t.get("webSocketDebuggerUrl")), None)
                if target:
                    break
            if not target:
                self.log.warning(f"[alertes] page {host} introuvable : live sans alertes")
                return
            page = await _Cdp.open(session, target["webSocketDebuggerUrl"])
            await page.send("Page.enable")
            # #28 : la vue cachée n'a jamais reçu de clic, donc Chromium refuse
            # de lire les vidéos qu'elle lance (NotAllowedError, mesuré le
            # 11/12 sur la BC-250 ; GIF et animations CSS passent). Les
            # animations d'alertes Twitch sont des vidéos : sans ce « geste »,
            # seul le son passait. Un geste suffit pour toute la page, à
            # refaire seulement si elle se recharge.
            await grant_user_gesture(page)
            await page.send("Emulation.setDefaultBackgroundColorOverride",
                            {"color": {"r": 0, "g": 0, "b": 0, "a": 0}})
            await page.send("Page.startScreencast", {
                "format": "png", "maxWidth": self.cap_w, "maxHeight": self.cap_h,
                # Steam dessine à 60 i/s : une image sur deux suffit à 30 i/s.
                "everyNthFrame": max(1, round(60 / self.fps))})
            self.log.info(f"[alertes] page {host} ouverte, {self.fps} i/s, "
                          f"vue {vw}x{vh} → {self.cap_w}x{self.cap_h}")
            last, checked = None, True
            while True:
                try:
                    ev = await asyncio.wait_for(page.events.get(), 0.5)
                except asyncio.TimeoutError:
                    # Page immobile depuis 0,5 s : si elle est vide, on repasse
                    # sur la petite image transparente (repos quasi gratuit).
                    if not checked and last is not None:
                        checked = True
                        if png_is_transparent(last):
                            self.feeder.frame = tiny_png()
                    continue
                if ev is None:
                    self.log.warning("[alertes] page fermée : la dernière image reste")
                    return
                if ev.get("method") == "Page.loadEventFired":
                    asyncio.ensure_future(grant_user_gesture(page))
                    continue
                if ev.get("method") != "Page.screencastFrame":
                    continue
                p = ev.get("params") or {}
                try:
                    last = base64.b64decode(p.get("data") or "")
                    self.feeder.frame = last
                    self.frames += 1
                    checked = False
                finally:
                    asyncio.ensure_future(page.send("Page.screencastFrameAck",
                                                    {"sessionId": p.get("sessionId")}))
        except asyncio.CancelledError:
            raise
        except Exception as e:
            self.log.warning(f"[alertes] {type(e).__name__} : live sans alertes")
        finally:
            for c in (page,):
                if c is not None:
                    try:
                        await c.send("Page.stopScreencast", timeout=2)
                    except Exception:
                        pass
                    await c.close()
            if sc is not None:
                try:
                    await sc.eval("(()=>{try{const v=window.%s;window.%s=null;"
                                  "if(v)SteamClient.BrowserView.Destroy(v)}catch(e){}"
                                  "return true})()" % (VIEW_KEY, VIEW_KEY))
                except Exception:
                    pass
                await sc.close()
            if session is not None:
                await session.close()

    async def stop(self):
        if self._task is not None:
            self._task.cancel()
            try:
                await asyncio.wait_for(asyncio.shield(self._task), 5)
            except BaseException:
                pass
            self._task = None
        if self.feeder is not None:
            self.feeder.stop()
            self.feeder = None
        if self.frames:
            self.log.info(f"[alertes] arrêt ({self.frames} images reçues de la page)")
