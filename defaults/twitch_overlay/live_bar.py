"""Small "you are live" pill at the top of the screen (BoneCast #7).

Only the streamer sees it: it is drawn over the game, not into the stream.
The backend writes a JSON state file every two seconds; a file that is no
longer updated hides the pill, so it can never outlive the live.

gamescope shows a single overlay window at a time. So the pill has no window of
its own when BoneCast already shows one (chat, webcam preview, Twitch streams):
that window calls attach() and draws the pill on top of its content. When there
is none, the backend opens an empty one (watch_overlay.py --live-bar).
"""
import json
import math
import os
import time

STALE_S = 10.0
COLORS = {"ok": (0.30, 0.78, 0.36), "warn": (1.0, 0.70, 0.0), "bad": (0.96, 0.26, 0.21)}
POSITIONS = ("tl", "tc", "tr", "bl", "bc", "br")


def health_level(h):
    """Same rules as healthLevel() in src/liveStatus.ts (menu and pill agree)."""
    if not h or not h.get("has_data"):
        return "warn"
    if h.get("stale"):
        return "bad"
    speed, drop, cpu, gpu = (h.get(k) for k in ("speed", "drop_rate", "cpu", "gpu"))
    audio = h.get("audio") or {}
    mic = audio.get("mic") or {}
    if (speed is not None and speed < 0.9) or (drop is not None and drop > 1):
        return "bad"
    if (speed is not None and speed < 0.97) or (drop is not None and drop > 0.1) \
            or audio.get("game") is False \
            or (mic.get("attached") is False and not mic.get("muted")) \
            or (cpu is not None and cpu / (h.get("cpu_cores") or 1) > 90) \
            or (gpu is not None and gpu > 97):
        return "warn"
    return "ok"


def clock(seconds):
    s = max(0, int(seconds))
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 \
        else f"{s // 60:02d}:{s % 60:02d}"


def display_scale(w, h):
    """Sizes are meant for a Steam Deck; a bigger screen gets a bigger pill."""
    return max(1.0, min(6.0, min(w / 1280.0, h / 800.0))) if w > 0 and h > 0 else 1.0


def content(st, now):
    """What to draw ({"level", "text"}), or None when the pill is hidden."""
    if not st.get("visible") or now - st.get("at", 0) > STALE_S:
        return None
    level = st.get("level") if st.get("level") in COLORS else "warn"
    text = clock(now - st["started"]) if st.get("timer") and st.get("started") else ""
    icon = bool(st.get("status"))
    return {"level": level if icon else None, "text": text} if icon or text else None


def _pill(cr, x, y, w, h):
    r = h / 2
    cr.new_path()
    cr.arc(x + r, y + r, r, math.pi / 2, math.pi * 1.5)
    cr.arc(x + w - r, y + r, r, -math.pi / 2, math.pi / 2)
    cr.close_path()


def _icon(cr, cx, cy, s, level, a):
    """Broadcast sign. The shape changes with the colour, for people who can't
    tell red from green: two waves = fine, one = minor trouble, "!" = trouble."""
    cr.set_source_rgba(*COLORS[level], a)
    if level == "bad":
        cr.arc(cx, cy, 7.5 * s, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, a)
        cr.rectangle(cx - 1.1 * s, cy - 4.4 * s, 2.2 * s, 5.4 * s)
        cr.fill()
        cr.arc(cx, cy + 3.3 * s, 1.3 * s, 0, 2 * math.pi)
        cr.fill()
        return
    cr.arc(cx, cy, 2.8 * s, 0, 2 * math.pi)
    cr.fill()
    cr.set_line_width(1.7 * s)
    for r in (5.6, 8.8)[:2 if level == "ok" else 1]:
        for mid in (0, math.pi):
            cr.new_sub_path()
            cr.arc(cx, cy, r * s, mid - 0.8, mid + 0.8)
            cr.stroke()


def draw(cr, st, w, h, now):
    """Draws the pill in a w×h area; returns its rectangle, or None."""
    c = content(st, now)
    if c is None:
        return None
    s = display_scale(w, h)
    cr.select_font_face("sans", 0, 1)
    cr.set_font_size(13 * s)
    # Width of the widest digits: the pill doesn't wobble every second.
    tw = cr.text_extents("".join("0" if ch.isdigit() else ch for ch in c["text"]))[4] if c["text"] else 0
    iw, gap, pad, ph = (20 * s if c["level"] else 0), (7 * s if c["level"] and tw else 0), 10 * s, 26 * s
    pw = pad * 2 + iw + gap + tw
    pos = st.get("pos") if st.get("pos") in POSITIONS else "tc"
    m = 8 * s
    x = {"l": m, "c": (w - pw) / 2, "r": w - pw - m}[pos[1]]
    y = m if pos[0] == "t" else h - ph - m
    try:
        op = max(0.1, min(1.0, float(st.get("opacity", 0.7))))
    except (TypeError, ValueError):
        op = 0.7
    _pill(cr, x, y, pw, ph)
    cr.set_source_rgba(0.07, 0.07, 0.09, op)
    cr.fill()
    # The content stays readable on a nearly transparent pill.
    a = max(0.55, op)
    if c["level"]:
        _icon(cr, x + pad + iw / 2, y + ph / 2, s, c["level"], a)
    if c["text"]:
        cr.move_to(x + pad + iw + gap, y + ph / 2 + 4.7 * s)
        cr.text_path(c["text"])
        cr.set_source_rgba(0, 0, 0, a * 0.6)
        cr.set_line_width(2 * s)
        cr.stroke_preserve()
        cr.set_source_rgba(1, 1, 1, a)
        cr.fill()
    return x, y, pw, ph


class LiveBar:
    def __init__(self, path, widget):
        self.path, self.widget = path, widget
        self.st, self.mtime, self.shown = {}, 0, None

    def tick(self):
        try:
            m = os.stat(self.path).st_mtime_ns
            if m != self.mtime:
                with open(self.path, encoding="utf-8") as f:
                    self.st = json.load(f)
                self.mtime = m
        except (OSError, ValueError):
            pass
        c = content(self.st, time.time())
        key = c and (c["level"], c["text"], self.st.get("pos"), self.st.get("opacity"))
        if key != self.shown:
            self.shown = key
            self.widget.queue_draw()
        return True

    def on_draw(self, widget, cr):
        cr.save()
        cr.set_operator(2)                              # OVER
        try:
            draw(cr, self.st, widget.get_allocated_width(), widget.get_allocated_height(), time.time())
        finally:
            cr.restore()
        return False


def attach(widget, path=None):
    """Draws the pill over what `widget` draws. Without a path, the backend's
    BONECAST_LIVE_BAR variable gives it; never breaks its host."""
    path = path or os.environ.get("BONECAST_LIVE_BAR")
    if not path:
        return None
    from gi.repository import GLib
    bar = LiveBar(path, widget)
    widget.connect_after("draw", bar.on_draw)
    GLib.timeout_add(500, bar.tick)
    bar.tick()
    return bar
