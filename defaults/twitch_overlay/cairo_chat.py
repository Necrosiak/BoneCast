#!/usr/bin/env python3
"""Rendu GTK/Cairo de l'overlay du chat, sans WebKit (BoneCast #5).

SteamOS n'embarque aucun WebKitGTK : chat.html ne peut pas s'y afficher. Ce
module refait le même overlay avec ce que SteamOS fournit déjà (GTK 3, Pango,
GdkPixbuf, pycairo), comme watch_overlay.py :
  • chat Twitch anonyme en lecture seule, par l'IRC TLS de Twitch ;
  • emotes Twitch, 7TV, BTTV et FFZ, badges ;
  • cartes d'événements (subs, cadeaux, raids, bits, follows, Super Chat…) ;
  • chat YouTube via yt_chat.py ;
  • réglages relus à chaud dans overlay_state.json (opacité, taille, position,
    badges, emotes tierces), nouveaux followers dans follows.json.

L'overlay est un affichage pur (entrées transmises au jeu) : pas de panneau
d'options ni de déplacement à la souris, tout se règle depuis le QAM.
"""
import collections
import json
import os
import random
import sys
import re
import socket
import ssl
import threading
import time
import urllib.request

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GLib, Pango, PangoCairo, GdkPixbuf  # noqa: E402
import cairo  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from chat_parse import UA  # noqa: E402
MAX_ENTRIES = 180
from chat_parse import (EV_COLORS, YT_COLORS, DEFAULTS, parse_tags, twitch_event,  # noqa: E402
                        text_parts, hex_rgb, _get_json, display_scale, tr, box_rect)

# ── Images (emotes, badges), chargées hors du thread GTK ─────────────────────
class Images:
    def __init__(self, on_ready):
        self.cache = {}                       # url -> Pixbuf | None (échec) | "…" (en cours)
        self.q = collections.deque()
        self.ev = threading.Event()
        self.on_ready = on_ready
        for _ in range(3):
            threading.Thread(target=self._worker, daemon=True).start()

    def get(self, url):
        v = self.cache.get(url)
        if v is None and url not in self.cache:
            self.cache[url] = "…"
            self.q.append(url)
            self.ev.set()
            return None
        return v if isinstance(v, GdkPixbuf.Pixbuf) else None

    def _worker(self):
        while True:
            try:
                url = self.q.popleft()
            except IndexError:
                self.ev.clear()
                self.ev.wait(5)
                continue
            pix = None
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=10) as r:
                    data = r.read(2 * 1024 * 1024)
                loader = GdkPixbuf.PixbufLoader()
                loader.write(data)
                loader.close()
                anim = loader.get_animation()
                pix = anim.get_static_image() if anim else loader.get_pixbuf()
            except Exception:
                pix = None
            GLib.idle_add(self._done, url, pix)

    def _done(self, url, pix):
        self.cache[url] = pix
        self.on_ready()
        return False


# ── IRC Twitch : TLS, anonyme, lecture seule ────────────────────────────────
class TwitchIrc(threading.Thread):
    def __init__(self, channel, on_line, on_state):
        super().__init__(daemon=True)
        self.channel = channel.lower()
        self.on_line, self.on_state = on_line, on_state

    def run(self):
        while True:
            try:
                raw = socket.create_connection(("irc.chat.twitch.tv", 6697), timeout=30)
                sock = ssl.create_default_context().wrap_socket(raw, server_hostname="irc.chat.twitch.tv")
                nick = f"justinfan{random.randint(10000, 99999)}"
                for cmd in ("CAP REQ :twitch.tv/tags twitch.tv/commands", "PASS SCHMOOPIIE",
                            f"NICK {nick}", f"JOIN #{self.channel}"):
                    sock.sendall((cmd + "\r\n").encode())
                sock.settimeout(90)
                buf = b""
                last_ping = time.monotonic()
                while True:
                    if time.monotonic() - last_ping > 60:
                        sock.sendall(b"PING :tmi.twitch.tv\r\n")
                        last_ping = time.monotonic()
                    chunk = sock.recv(65536)
                    if not chunk:
                        raise ConnectionError("closed")
                    buf += chunk
                    while b"\r\n" in buf:
                        line, buf = buf.split(b"\r\n", 1)
                        text = line.decode("utf-8", "replace")
                        if text.startswith("PING"):
                            sock.sendall(b"PONG :tmi.twitch.tv\r\n")
                            continue
                        GLib.idle_add(self.on_line, text)
            except Exception as e:
                GLib.idle_add(self.on_state, False, str(e)[:80])
                time.sleep(3)


# ── Fenêtre ─────────────────────────────────────────────────────────────────
class CairoChat:
    def __init__(self, init, state_dir, set_overlay_atom):
        self.cfg = dict(DEFAULTS)
        self.cfg.update({k: v for k, v in init.items() if k in DEFAULTS and v is not None})
        self.channel = init.get("channel") or ""
        self.platform = init.get("platform") or "twitch"
        self.state_path = os.path.join(state_dir, "overlay_state.json")
        self.follows_path = os.path.join(state_dir, "follows.json")
        self.set_overlay_atom = set_overlay_atom
        self.entries = collections.deque(maxlen=MAX_ENTRIES)
        self.layouts = {}                     # (id entrée, largeur, taille) -> lignes
        self.seq = 0
        self.live = False
        self.room_id = None
        self.emotes, self.badges = {}, {}
        self.images = Images(self._images_ready)
        self.pango = PangoCairo.FontMap.get_default().create_context()
        self._last_state = ""
        self._known_follows = None

    # Modèle
    def add(self, kind, parts, ev=None):
        self.seq += 1
        self.entries.append({"id": self.seq, "kind": kind, "parts": parts, "ev": ev})
        self.area.queue_draw()

    def t(self, key, **kw):
        return tr(self.cfg.get("lang") or "en", key, **kw)

    def sys(self, text):
        self.add("sys", [("t", text, None, False)])

    def _images_ready(self):
        self.layouts.clear()
        self.area.queue_draw()

    # Twitch
    def on_irc_state(self, live, detail=""):
        self.live = live
        if not live:
            print(f"[overlay] irc reconnexion : {detail}", flush=True)
        self.area.queue_draw()
        return False

    def on_irc_line(self, line):
        if not line:
            return False
        tags = parse_tags(line)
        rest = line[line.index(" ") + 1:] if line.startswith("@") else line
        if " ROOMSTATE " in rest or " JOIN " in rest:
            if not self.live:
                self.live = True
                self.area.queue_draw()
            if self.room_id is None and tags.get("room-id"):
                self.room_id = tags["room-id"]
                threading.Thread(target=self._load_extras, args=(self.room_id,), daemon=True).start()
        ev = twitch_event(tags, rest)
        if ev:
            body = text_parts(ev["text"], ev["emotes"], self.emotes, self.cfg["thirdParty"]) if ev["text"] else []
            self.add("ev", body, {"kind": ev["kind"], "head": ev["head"]})
            return False
        m = re.match(r"^:([^!]+)![^ ]+ PRIVMSG #[^ ]+ :([\s\S]*)$", rest)
        if m:
            text = re.sub(r"^\x01ACTION |\x01$", "", m.group(2)).replace("\x01", "")
            parts = []
            if self.cfg["badges"]:
                for bv in (tags.get("badges") or "").split(","):
                    if bv in self.badges:
                        parts.append(("i", self.badges[bv], "", 1.05))
            name = tags.get("display-name") or m.group(1)
            parts.append(("t", name, hex_rgb(tags.get("color")), True))
            parts.append(("t", ": ", (1, 1, 1, 0.6), False))
            parts += text_parts(text, tags.get("emotes"), self.emotes, self.cfg["thirdParty"])
            self.add("msg", parts)
        return False

    def _load_extras(self, room_id):
        badges = {}
        for url in ("https://badges.twitch.tv/v1/badges/global/display",
                    f"https://badges.twitch.tv/v1/badges/channels/{room_id}/display"):
            for bset, d in ((_get_json(url) or {}).get("badge_sets") or {}).items():
                for ver, v in (d.get("versions") or {}).items():
                    if v.get("image_url_1x"):
                        badges[f"{bset}/{ver}"] = v["image_url_1x"]
        GLib.idle_add(self._set, "badges", badges)
        if self.cfg["thirdParty"]:
            self._load_emotes(room_id)

    def _load_emotes(self, room_id):
        em = {}

        def add(name, url):
            if name and url and name not in em:
                em[name] = url
        # 7TV en GIF : son WebP n'est pas lisible partout (pas de module WebP garanti).
        for e in (_get_json("https://7tv.io/v3/emote-sets/global") or {}).get("emotes") or []:
            add(e.get("name"), f"https://cdn.7tv.app/emote/{e.get('id')}/1x.gif")
        u7 = _get_json(f"https://7tv.io/v3/users/twitch/{room_id}") or {}
        for e in (u7.get("emote_set") or {}).get("emotes") or []:
            add(e.get("name"), f"https://cdn.7tv.app/emote/{e.get('id')}/1x.gif")
        for e in _get_json("https://api.betterttv.net/3/cached/emotes/global") or []:
            add(e.get("code"), f"https://cdn.betterttv.net/emote/{e.get('id')}/1x")
        cb = _get_json(f"https://api.betterttv.net/3/cached/users/twitch/{room_id}") or {}
        for e in (cb.get("channelEmotes") or []) + (cb.get("sharedEmotes") or []):
            add(e.get("code"), f"https://cdn.betterttv.net/emote/{e.get('id')}/1x")
        for url in ("https://api.frankerfacez.com/v1/set/global",
                    f"https://api.frankerfacez.com/v1/room/{self.channel}"):
            for s in ((_get_json(url) or {}).get("sets") or {}).values():
                for e in s.get("emoticons") or []:
                    u = (e.get("urls") or {}).get("1") or (e.get("urls") or {}).get("2")
                    if u:
                        add(e.get("name"), u if u.startswith("http") else "https:" + u)
        GLib.idle_add(self._set, "emotes", em)
        GLib.idle_add(self.sys, self.t("emotes", n=len(em)))

    def _set(self, attr, value):
        setattr(self, attr, value)
        return False

    # YouTube (appelé depuis le thread de yt_chat)
    def yt_messages(self, msgs):
        GLib.idle_add(self._yt_push, msgs)

    def yt_status(self, state, detail):
        print(f"[overlay] youtube {state} {detail}", flush=True)
        GLib.idle_add(self._yt_status, state)

    def _yt_status(self, state):
        self.live = state == "live"
        self.sys({"live": self.t("yt_live"), "waiting": self.t("yt_waiting")}
                 .get(state, self.t("yt_reconnect")))
        return False

    def _yt_push(self, msgs):
        self.live = True
        for m in msgs or []:
            body = []
            for r in m.get("runs") or []:
                if r.get("img"):
                    body.append(("i", r["img"], r.get("alt") or "", 1.6))
                elif r.get("t"):
                    body.append(("t", r["t"], None, False))
            if m.get("event"):
                head = (m.get("name") or "") + (" — " + m["head"] if m.get("head") else "")
                self.add("ev", body, {"kind": m["event"], "head": head})
            else:
                parts = [("t", m.get("name") or "", hex_rgb(YT_COLORS.get(m.get("badge")), (0.78, 0.78, 0.78)), True),
                         ("t", ": ", (1, 1, 1, 0.6), False)] + body
                self.add("msg", parts)
        return False

    # Fichiers d'état pilotés par le QAM
    def poll_files(self):
        try:
            with open(self.state_path, encoding="utf-8") as f:
                txt = f.read()
            if txt and txt != self._last_state:
                self._last_state = txt
                s = json.loads(txt)
                reload_emotes = (s.get("thirdParty") is True and not self.cfg["thirdParty"])
                for k in DEFAULTS:
                    if s.get(k) is not None:
                        self.cfg[k] = s[k]
                self.layouts.clear()
                self.area.queue_draw()
                if reload_emotes and self.room_id:
                    threading.Thread(target=self._load_emotes, args=(self.room_id,), daemon=True).start()
        except Exception:
            pass
        if self.platform != "youtube":
            try:
                with open(self.follows_path, encoding="utf-8") as f:
                    evs = (json.load(f) or {}).get("events") or []
                if self._known_follows is None:
                    self._known_follows = {e.get("id") for e in evs}
                else:
                    for e in evs:
                        if e.get("id") not in self._known_follows:
                            self._known_follows.add(e.get("id"))
                            self.add("ev", [], {"kind": "follow",
                                                "head": self.t("follow", name=e.get("name") or "")})
            except Exception:
                pass
        return True

    # Mise en page
    def _font(self, size, bold=False, italic=False):
        fd = Pango.FontDescription.from_string("Motiva Sans, Segoe UI, Noto Sans, Sans")
        fd.set_absolute_size(size * Pango.SCALE)
        if bold:
            fd.set_weight(Pango.Weight.BOLD)
        if italic:
            fd.set_style(Pango.Style.ITALIC)
        return fd

    def _measure(self, text, fd):
        lay = Pango.Layout.new(self.pango)
        lay.set_font_description(fd)
        lay.set_text(text, -1)
        w, h = lay.get_pixel_size()
        return lay, w, h

    def _lines(self, entry, width, fs):
        """Découpe une entrée en lignes : [(hauteur, [(x, type, données)])]."""
        key = (entry["id"], width, fs, entry["kind"])
        if key in self.layouts:
            return self.layouts[key]
        size = 11 if entry["kind"] == "sys" else fs
        italic = entry["kind"] == "sys"
        base_h = size * 1.4
        lines, cur, x, lh = [], [], 0, base_h

        def flush():
            nonlocal cur, x, lh
            lines.append((lh, cur))
            cur, x, lh = [], 0, base_h

        for part in entry["parts"]:
            if part[0] == "i":
                _, url, alt, factor = part
                pix = self.images.get(url)
                if pix is None:
                    part = ("t", alt + " " if alt else "", None, False)
                    if not part[1]:
                        continue
                else:
                    th = max(8, round(size * factor))
                    tw = max(1, round(pix.get_width() * th / pix.get_height()))
                    if x and x + tw > width:
                        flush()
                    cur.append((x, "i", (pix, tw, th)))
                    x += tw + 2
                    lh = max(lh, th + 2)
                    continue
            _, text, color, bold = part
            fd = self._font(size, bold, italic)
            for tok in re.findall(r"\S+\s*|\s+", text):
                lay, tw, th = self._measure(tok, fd)
                if x and x + tw > width and tok.strip():
                    flush()
                    tok = tok.lstrip()
                    if not tok:
                        continue
                    lay, tw, th = self._measure(tok, fd)
                if tw > width:
                    # Mot plus large que la boîte : Pango le coupe par caractère.
                    lay.set_width(int(width * Pango.SCALE))
                    lay.set_wrap(Pango.WrapMode.CHAR)
                    tw, th = lay.get_pixel_size()
                    if x:
                        flush()
                cur.append((x, "t", (lay, color)))
                x += tw
                lh = max(lh, th + size * 0.4)
        if cur or not lines:
            flush()
        self.layouts[key] = lines
        if len(self.layouts) > 4 * MAX_ENTRIES:
            self.layouts.clear()
        return lines

    # Dessin
    @staticmethod
    def _rounded(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -1.5708, 0)
        cr.arc(x + w - r, y + h - r, r, 0, 1.5708)
        cr.arc(x + r, y + h - r, r, 1.5708, 3.1416)
        cr.arc(x + r, y + r, r, 3.1416, 4.7124)
        cr.close_path()

    def on_draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        aw, ah = self.area.get_allocated_width(), self.area.get_allocated_height()
        # #6 : tout le dessin à l'échelle de l'écran (TV 4K = ×2,7).
        scale = display_scale(aw, ah)
        cr.scale(scale, scale)
        aw, ah = aw / scale, ah / scale
        c = self.cfg
        bx, by, bw, bh = box_rect(c["pos"], aw, ah, c["width"], c["height"])
        op = max(0.0, min(0.95, float(c["opacity"]) / 100))
        fs = max(10, min(22, int(c["fontSize"])))

        # Boîte : verre sombre translucide, coins arrondis.
        self._rounded(cr, bx, by, bw, bh, 12)
        cr.set_source_rgba(18 / 255, 18 / 255, 24 / 255, op)
        if c.get("border", True):                 # #14 : bordure au choix
            cr.fill_preserve()
            cr.set_source_rgba(1, 1, 1, 0.08)
            cr.set_line_width(1)
            cr.stroke()
        else:
            cr.fill()

        # En-tête : nom de la chaîne + pastille « en ligne ».
        hh = 28
        cr.save()
        self._rounded(cr, bx, by, bw, bh, 12)
        cr.clip()
        cr.rectangle(bx, by, bw, hh)
        cr.set_source_rgba(0, 0, 0, min(0.25, op * 0.4))   # suit l'opacité (0 % = rien)
        cr.fill()
        cr.restore()
        title = "YouTube" if self.platform == "youtube" else (self.channel or "chat")
        lay, tw, th = self._measure("💬 " + title, self._font(12, True))
        cr.move_to(bx + 10, by + (hh - th) / 2)
        cr.set_source_rgba(1, 1, 1, 0.9)
        PangoCairo.show_layout(cr, lay)
        cr.arc(bx + 10 + tw + 9, by + hh / 2, 4, 0, 6.2832)
        cr.set_source_rgba(*((0.93, 0.26, 0.27) if self.live else (0.53, 0.53, 0.53)), 1)
        cr.fill()

        # Journal, du bas vers le haut.
        lx, lw = bx + 10, bw - 20
        top, y = by + hh + 6, by + bh - 6
        cr.save()
        cr.rectangle(bx, top, bw, bh - hh - 6)
        cr.clip()
        for entry in reversed(self.entries):
            if y < top:
                break
            if entry["kind"] == "ev":
                y = self._draw_event(cr, entry, lx, lw, y, fs)
            else:
                lines = self._lines(entry, lw, fs)
                y -= sum(h for h, _ in lines) + 3
                self._draw_lines(cr, lines, lx, y, 0.55 if entry["kind"] == "sys" else 1.0)
        cr.restore()
        return True

    def _draw_lines(self, cr, lines, x0, y, alpha):
        outline = max(0, min(4, int(self.cfg.get("outline") or 0)))
        for lh, items in lines:
            for x, kind, data in items:
                if kind == "i":
                    pix, tw, th = data
                    cr.save()
                    cr.translate(x0 + x, y + (lh - th) / 2)
                    cr.scale(tw / pix.get_width(), th / pix.get_height())
                    Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0)
                    cr.paint_with_alpha(alpha)
                    cr.restore()
                else:
                    lay, color = data
                    _, th = lay.get_pixel_size()
                    ty = y + (lh - th) / 2
                    if outline:                           # #23 : contour au choix
                        cr.move_to(x0 + x, ty)
                        PangoCairo.layout_path(cr, lay)
                        cr.set_source_rgba(0, 0, 0, 0.95 * alpha)
                        cr.set_line_width(2 * outline)    # la moitié est sous la lettre
                        cr.set_line_join(cairo.LINE_JOIN_ROUND)
                        cr.stroke()
                    else:
                        cr.move_to(x0 + x, ty + 1)        # ombre portée
                        cr.set_source_rgba(0, 0, 0, 0.6 * alpha)
                        PangoCairo.show_layout(cr, lay)
                    cr.move_to(x0 + x, ty)
                    rgba = color if color else (1, 1, 1)
                    cr.set_source_rgba(*rgba[:3], (rgba[3] if len(rgba) > 3 else 1) * alpha)
                    PangoCairo.show_layout(cr, lay)
            y += lh
        return y

    def _draw_event(self, cr, entry, lx, lw, y, fs):
        ev = entry["ev"]
        col = hex_rgb(EV_COLORS.get(ev["kind"], "#9146ff"))
        head = {"id": ("h", entry["id"]), "kind": "msg", "parts": [("t", ev["head"], col, True)]}
        hl = self._lines(head, lw - 14, fs)
        bl = self._lines(entry, lw - 14, fs) if entry["parts"] else []
        h = sum(x for x, _ in hl) + sum(x for x, _ in bl) + 8
        y -= h + 5
        self._rounded(cr, lx, y, lw, h, 6)
        cr.set_source_rgba(*col, 0.22)
        cr.fill()
        cr.rectangle(lx, y, 3, h)
        cr.set_source_rgba(*col, 1)
        cr.fill()
        yy = self._draw_lines(cr, hl, lx + 10, y + 4, 1.0)
        if bl:
            self._draw_lines(cr, bl, lx + 10, yy, 1.0)
        return y

    # Lancement
    def run(self, title, yt_source=""):
        win = Gtk.Window()
        win.set_decorated(False)
        win.set_skip_taskbar_hint(True)
        win.set_skip_pager_hint(True)
        win.set_app_paintable(True)
        win.set_title(title)
        win.set_accept_focus(False)
        win.set_focus_on_map(False)
        win.set_can_focus(False)
        win.set_keep_above(True)
        win.set_type_hint(Gdk.WindowTypeHint.NOTIFICATION)
        sw, sh = 1920, 1080
        try:
            disp = Gdk.Display.get_default()
            geo = (disp.get_primary_monitor() or disp.get_monitor(0)).get_geometry()
            if geo.width > 0 and geo.height > 0:
                sw, sh = geo.width, geo.height
        except Exception as e:
            print("[overlay] géométrie moniteur KO, 1920x1080:", e, flush=True)
        win.set_default_size(sw, sh)
        win.set_size_request(sw, sh)
        win.move(0, 0)
        win.fullscreen()
        vis = win.get_screen().get_rgba_visual()
        if vis:
            win.set_visual(vis)
        self.area = Gtk.DrawingArea()
        self.area.connect("draw", self.on_draw)
        try:
            import live_bar                      # #7 : pastille « en direct »
            live_bar.attach(self.area)
        except Exception as e:
            print("[livebar]", repr(e), flush=True)
        win.add(self.area)

        def on_map(_w):
            gw = win.get_window()
            ok = self.set_overlay_atom(gw.get_xid())
            try:
                gw.input_shape_combine_region(cairo.Region(), 0, 0)
                passthrough = True
            except Exception as e:
                passthrough = False
                print("[overlay] input passthrough KO:", e, flush=True)
            print("[overlay] mapped xid=%s atom=%s passthrough=%s channel=%s renderer=cairo"
                  % (hex(gw.get_xid()), ok, passthrough, self.channel), flush=True)
        win.connect("map", on_map)
        win.connect("destroy", Gtk.main_quit)

        self.poll_files()
        GLib.timeout_add(1200, self.poll_files)
        if self.platform == "youtube":
            import yt_chat
            self.sys(self.t("connecting_yt", src=yt_source or "?"))
            yt_chat.YtChat(yt_source, self.yt_messages, self.yt_status).start()
        else:
            self.sys(self.t("connecting", ch=self.channel))
            TwitchIrc(self.channel, self.on_irc_line, self.on_irc_state).start()
        win.show_all()
        Gtk.main()
