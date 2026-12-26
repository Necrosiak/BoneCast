"""The streamer's webcam preview (BoneCast #3), drawn by any overlay window.

A camera takes a single reader: the live's ffmpeg keeps it and writes a small
copy of each picture (BGRA, about 15 per second) to frame.raw. This only reads
that file, so a slow or broken preview can never block the live. Corner, size
and opacity come from state.json, read again when it changes.

gamescope shows a single overlay window at a time. So the preview has its own
window (watch_overlay.py --cam-preview) only when the chat is closed; otherwise
the chat window calls attach() and draws it on top of its content (#7).
"""
import json
import os
import time

import cairo

STALE_S = 3.0           # no new picture for that long: the live is over or stuck
FAST_MS, IDLE_MS = 50, 500


class CamView:
    def __init__(self, state_dir):
        self.dir = state_dir
        self.state = {}
        self.state_mtime = 0
        self.frame_mtime = 0
        self.surf = None
        self.sw = self.sh = 0
        self.frames = 0

    def read_state(self):
        """True when the settings changed."""
        p = os.path.join(self.dir, "state.json")
        try:
            m = os.stat(p).st_mtime_ns
            if m == self.state_mtime:
                return False
            with open(p) as f:
                self.state = json.load(f)
            self.state_mtime = m
            return True
        except (OSError, ValueError):
            return False

    def read_frame(self):
        w, h = int(self.state.get("w", 0)), int(self.state.get("h", 0))
        p = os.path.join(self.dir, "frame.raw")
        if w <= 0 or h <= 0:
            return False
        try:
            m = os.stat(p).st_mtime_ns
            if m == self.frame_mtime:
                return False
            with open(p, "rb") as f:
                data = bytearray(f.read())
        except OSError:
            return False
        if len(data) != w * h * 4:
            return False
        self.frame_mtime = m
        self.frames += 1
        # BGRA little endian = cairo ARGB32 ; the camera has no transparency and
        # the avatar's pixels are already multiplied by theirs.
        self.surf = cairo.ImageSurface.create_for_data(
            data, cairo.FORMAT_ARGB32, w, h, w * 4)
        return True

    def fresh(self):
        """Is the live still writing pictures?"""
        try:
            return time.time() - os.stat(os.path.join(self.dir, "frame.raw")).st_mtime < STALE_S
        except OSError:
            return False

    def rect(self):
        """Same corner and same share of the screen as on the stream."""
        s = self.surf
        if s is None or not self.sw:
            return None
        size = float(self.state.get("size", 25)) / 100
        dw = max(32, int(self.sw * size))
        dh = int(dw * s.get_height() / max(1, s.get_width()))
        m = max(4, int(self.sh * 0.025))
        pos = self.state.get("pos", "br")
        x = m if pos.endswith("l") else self.sw - dw - m
        # #18 : un avatar posé en bas touche le bord, comme sur le stream.
        low = 0 if self.state.get("flush") else m
        y = {"t": m, "m": (self.sh - dh) // 2}.get(pos[:1], self.sh - dh - low)
        return x, y, dw, dh

    def paint(self, cr):
        r = self.rect()
        if r is None or not self.state.get("visible", True):
            return
        x, y, dw, dh = r
        alpha = max(0.1, min(1.0, float(self.state.get("opacity", 0.8))))
        cr.save()
        cr.translate(x, y)
        cr.scale(dw / self.surf.get_width(), dh / self.surf.get_height())
        cr.set_source_surface(self.surf, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_BILINEAR)
        cr.paint_with_alpha(alpha)
        cr.restore()
        if self.state.get("full"):
            # BoneCast #24 : cadre rouge = la webcam est en plein écran à l'antenne.
            b = max(3, int(self.sh * 0.005))
            cr.set_source_rgba(0.93, 0.18, 0.22, 1)
            cr.set_line_width(b)
            cr.rectangle(x + b / 2, y + b / 2, dw - b, dh - b)
            cr.stroke()


class Attached(CamView):
    """The preview inside a window that shows something else."""

    def __init__(self, state_dir, widget):
        super().__init__(state_dir)
        self.widget = widget
        self.shown = False

    def step(self):
        """Reads what is new and asks for a redraw; returns the next delay (ms)."""
        changed = self.read_state()
        show = bool(self.state.get("visible")) and self.fresh()
        new = show and self.read_frame()
        self.sw, self.sh = self.widget.get_allocated_width(), self.widget.get_allocated_height()
        if show != self.shown or (changed and show):
            self.shown = show
            self.widget.queue_draw()                    # it may have moved
        elif new and (r := self.rect()):
            self.widget.queue_draw_area(*r)             # only its corner
        return FAST_MS if show else IDLE_MS             # no live: almost nothing to do

    def on_draw(self, _w, cr):
        if self.shown:
            cr.save()
            try:
                cr.set_operator(cairo.OPERATOR_OVER)
                self.paint(cr)
            finally:
                cr.restore()
        return False


def attach(widget, state_dir=None):
    """Draws the preview over what `widget` draws. Without a folder, the
    backend's BONECAST_CAM_VIEW variable gives it."""
    state_dir = state_dir or os.environ.get("BONECAST_CAM_VIEW")
    if not state_dir:
        return None
    from gi.repository import GLib
    view = Attached(state_dir, widget)
    widget.connect_after("draw", view.on_draw)

    def tick():
        GLib.timeout_add(view.step(), tick)
        return False
    tick()
    return view
