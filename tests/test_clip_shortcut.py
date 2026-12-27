"""Raccourci manette du clip (BoneCast #30)."""
import asyncio
import importlib.util
import logging
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(ROOT)))
spec = importlib.util.spec_from_file_location("bonecast_main_shortcut", ROOT / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Plugin = module.Plugin
pad_watch = module._load_overlay_module("pad_watch")


class FakeWatcher:
    instances = []

    def __init__(self, loop, on_change, log=None):
        self.on_change = on_change
        self.closed = False
        self.rescans = 0
        FakeWatcher.instances.append(self)

    def rescan(self):
        self.rescans += 1

    def close(self):
        self.closed = True


class ClipShortcutTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        FakeWatcher.instances = []
        self.cfg = {"oauth": {"user_id": "42"}}
        self.clip = AsyncMock(return_value={"ok": True})
        live = MagicMock(returncode=None)
        self.patches = [
            patch.object(Plugin, "_load_cfg", side_effect=lambda: self.cfg),
            patch.object(Plugin, "_save_cfg", side_effect=lambda c: None),
            patch.object(Plugin, "create_clip", self.clip),
            patch.object(pad_watch, "HidControllerWatcher", FakeWatcher),
            patch.object(Plugin, "_stream_proc", live),
            patch.object(Plugin, "_stream_platform", "twitch"),
            patch.object(Plugin, "_record_only", False),
            patch.object(Plugin, "_CLIP_HOLD_S", 0.05),
            patch.object(Plugin, "_pad_last_fire", 0.0),
            patch.object(Plugin, "_last_clip", None),
        ]
        for p in self.patches:
            p.start()

    async def asyncTearDown(self):
        Plugin._stream_proc = None
        Plugin._pad_refresh()
        for p in self.patches:
            p.stop()

    async def _set(self, buttons):
        return await Plugin.set_clip_shortcut({"buttons": buttons})

    async def test_hold_creates_one_clip(self):
        self.assertTrue((await self._set([45, 33]))["ok"])
        w = FakeWatcher.instances[-1]
        w.on_change(frozenset({33, 45}))
        await asyncio.sleep(0.1)
        await asyncio.sleep(0)
        self.clip.assert_awaited_once()
        self.assertEqual(Plugin._last_clip["ok"], True)
        self.assertEqual((await Plugin.get_stream_status())["last_clip"]["id"], 1)

    async def test_short_press_and_partial_chord_do_nothing(self):
        await self._set([45, 33])
        w = FakeWatcher.instances[-1]
        w.on_change(frozenset({45}))              # un seul des deux boutons
        await asyncio.sleep(0.1)
        w.on_change(frozenset({33, 45}))
        w.on_change(frozenset())                  # relâché avant 0,05 s
        await asyncio.sleep(0.1)
        self.clip.assert_not_awaited()

    async def test_second_clip_waits_for_cooldown(self):
        await self._set([32])
        w = FakeWatcher.instances[-1]
        for _ in range(2):
            w.on_change(frozenset({32}))
            await asyncio.sleep(0.1)
            w.on_change(frozenset())
        await asyncio.sleep(0)
        self.assertEqual(self.clip.await_count, 1)

    async def test_controller_is_only_read_during_a_twitch_live(self):
        Plugin._stream_platform = "youtube"
        await self._set([32])
        self.assertEqual(FakeWatcher.instances, [])
        Plugin._stream_platform = "twitch"
        Plugin._record_only = True
        Plugin._pad_refresh()
        self.assertEqual(FakeWatcher.instances, [])
        Plugin._record_only = False
        Plugin._pad_refresh()
        w = FakeWatcher.instances[-1]
        Plugin._stream_proc = None                # fin du live
        Plugin._pad_refresh()
        self.assertTrue(w.closed)

    async def test_fullscreen_camera_shortcut_works_next_to_the_clip(self):
        # #24 : L4 + R4 = clip, L4 seul = webcam plein écran, aussi hors Twitch
        self.cfg["webcam"] = {"on": True, "full": True, "full_buttons": [44]}
        full = AsyncMock(return_value={"ok": True, "full": True})
        with patch.object(Plugin, "_cam_full_w", (480, 1920)), \
                patch.object(Plugin, "set_webcam_full", full):
            await self._set([44, 45])
            w = FakeWatcher.instances[-1]
            w.on_change(frozenset({44}))
            await asyncio.sleep(0.02)
            w.on_change(frozenset({44, 45}))     # le plus long gagne
            await asyncio.sleep(0.1)
            self.clip.assert_awaited_once()
            full.assert_not_awaited()
            w.on_change(frozenset())
            w.on_change(frozenset({44}))
            await asyncio.sleep(0.1)
            full.assert_awaited_once()
            self.assertEqual(Plugin._last_cam["id"], 1)
            Plugin._stream_platform = "youtube"
            Plugin._pad_refresh()
            self.assertEqual(set(Plugin._pad_chords), {"cam"})
        Plugin._last_cam = None

    async def test_clearing_and_invalid_settings(self):
        await self._set([32])
        self.assertTrue((await self._set([]))["ok"])
        self.assertFalse((await Plugin.get_config())["clip_shortcut"]["enabled"])
        self.assertTrue(FakeWatcher.instances[-1].closed)
        for bad in (None, "x", {"buttons": "32"}, {"buttons": [1, 2, 3, 20, 21]}):
            r = await Plugin.set_clip_shortcut(bad)
            self.assertFalse(r["ok"])
        self.assertEqual((await self._set([34]))["error"], "unsupported")   # Guide

    async def _capture(self, *changes):
        task = asyncio.create_task(Plugin.capture_pad_chord())
        await asyncio.sleep(0.01)
        w = FakeWatcher.instances[-1]
        for delay, held in changes:
            await asyncio.sleep(delay)
            w.on_change(frozenset(held))
        return task, w

    async def test_setting_a_shortcut_reads_the_controller_directly(self):
        # #30 : L4/R4 d'une 8BitDo, que Steam ne transmet pas au menu
        with patch.object(Plugin, "_CHORD_GRACE_S", 0.05):
            task, w = await self._capture((0, {0}), (0.08, {0, 44}), (0, {44}),
                                          (0, {44, 45}), (0, {45}), (0, set()))
            r = await asyncio.wait_for(task, 1)
        self.assertEqual(r, {"ok": True, "buttons": [44, 45]})   # sans le A du clic
        self.assertTrue(w.closed)

    async def test_setting_a_shortcut_can_stop_without_a_button(self):
        task, w = await self._capture()
        await Plugin.cancel_pad_chord()
        self.assertEqual((await asyncio.wait_for(task, 1))["buttons"], [])
        self.assertTrue(w.closed)
        with patch.object(Plugin, "_CHORD_TIMEOUT_S", 0.02):
            task, w = await self._capture()
            self.assertEqual((await asyncio.wait_for(task, 1))["buttons"], [])
        self.assertTrue(w.closed)
        first, w1 = await self._capture()          # un nouveau réglage remplace l'ancien
        second, w2 = await self._capture()
        self.assertEqual((await asyncio.wait_for(first, 1))["buttons"], [])
        self.assertTrue(w1.closed)
        self.assertFalse(w2.closed)
        await Plugin.cancel_pad_chord()
        await second

    async def test_default_corners_do_not_move_saved_ones(self):
        c = await Plugin.get_config()
        self.assertEqual((c["overlay"]["pos"], c["webcam"]["pos"]), ("tl", "mr"))   # #7
        self.cfg.update(overlay={"pos": "tr"}, webcam={"on": True, "pos": "br"})
        c = await Plugin.get_config()
        self.assertEqual((c["overlay"]["pos"], c["webcam"]["pos"]), ("tr", "br"))

    def test_supported_buttons_match_frontend(self):
        ts = (ROOT / "src" / "clipShortcut.ts").read_text()
        ids = ts.split("SUPPORTED = new Set([", 1)[1].split("]", 1)[0]
        self.assertEqual({int(x) for x in ids.split(",")}, set(pad_watch.HID_SUPPORTED_BUTTONS))


class PadButtonsTests(unittest.TestCase):
    """Lecture réelle des événements evdev et des rapports Valve (#30)."""

    def _watcher(self, node="input/event99", steam_pad=False):
        import os
        seen = []
        loop = MagicMock()
        w = pad_watch.HidControllerWatcher(loop, lambda held: seen.append(set(held)))
        r, wr = os.pipe()
        os.set_blocking(r, False)
        w._fds[r] = node
        w._masks[r] = frozenset()
        if steam_pad:
            w._trig.add(r)
        for fd in (r, wr):
            self.addCleanup(os.close, fd)
        return w, r, wr, seen

    def _events(self, wr, *evs):
        import os
        os.write(wr, b"".join(pad_watch._EVENT.pack(0, 0, t, c, v) for t, c, v in evs))

    def test_shoulders_triggers_and_start_select_buttons(self):
        w, r, wr, seen = self._watcher()
        EV_KEY = 0x01
        self._events(wr, (EV_KEY, 0x136, 1), (EV_KEY, 0x137, 1), (EV_KEY, 0x138, 1),
                     (EV_KEY, 0x139, 1), (EV_KEY, 0x13A, 1), (EV_KEY, 0x13B, 1))
        w._readable(r)
        self.assertEqual(seen[-1], {30, 31, 28, 29, 35, 36})

    def test_a_and_x_on_an_xbox_style_pad(self):
        # #30 : X d'une manette Xbox, 8BitDo ou virtuelle de Steam = BTN_X (0x133)
        w, r, wr, seen = self._watcher()
        self._events(wr, (0x01, 0x130, 1), (0x01, 0x133, 1))
        w._readable(r)
        self.assertEqual(seen[-1], {0, 2})

    def test_x_and_y_depend_on_the_controller(self):
        for vendor, product, x, y in (
                (0x28DE, 0x11FF, 0x133, 0x134), (0x045E, 0x028E, 0x133, 0x134),
                (0x2DC8, 0x301B, 0x133, 0x134), (0x054C, 0x0CE6, 0x134, 0x133),
                (0x057E, 0x2009, 0x134, 0x133)):
            table = pad_watch.evdev_table(vendor, product)
            self.assertEqual((table[x], table[y]), (2, 3), hex(vendor))

    def test_rescan_picks_the_table_of_the_controller(self):
        import os
        from unittest.mock import patch
        r, wr = os.pipe()
        os.set_blocking(r, False)
        self.addCleanup(os.close, wr)
        seen = []
        w = pad_watch.HidControllerWatcher(MagicMock(), lambda held: seen.append(set(held)))
        with patch.object(pad_watch, "list_hid_controllers", return_value=[]), \
                patch.object(pad_watch, "list_evdev_gamepads", return_value=["input/event9"]), \
                patch.object(pad_watch.os, "open", return_value=r), \
                patch.object(pad_watch, "_ident", return_value=(5, 0x2DC8, 0x301B)):
            w.rescan()
        self._events(wr, (0x01, 0x132, 1), (0x01, 0x135, 1))   # palettes L4 et R4
        w._readable(r)
        self.assertEqual(seen[-1], {44, 45})
        w.close()

    def test_analog_triggers_only_on_steam_virtual_pad(self):
        EV_ABS = 0x03
        w, r, wr, seen = self._watcher(steam_pad=True)
        self._events(wr, (EV_ABS, 0x02, 255), (EV_ABS, 0x05, 210))
        w._readable(r)
        self.assertEqual(seen[-1], {28, 29})
        self._events(wr, (EV_ABS, 0x02, 180), (EV_ABS, 0x05, 100))   # hystérésis
        w._readable(r)
        self.assertEqual(seen[-1], {28})
        other, r2, wr2, seen2 = self._watcher()
        self._events(wr2, (EV_ABS, 0x02, 255))   # un stick sur une autre manette
        other._readable(r2)
        self.assertFalse(any(seen2))

    def test_steam_controller_and_deck_bits(self):
        tri = pad_watch._steam_buttons(pad_watch.HID_TRITON_TO_STEAM,
                                       0x00080000 | 0x00000200 | 0x08000000 | 0x00800000 | 0x40 | 0x4000)
        self.assertEqual(tri, {30, 31, 28, 29, 35, 36})
        deck = pad_watch._steam_buttons(pad_watch.HID_DECK_TO_STEAM, 0x0F | 0x1000 | 0x4000)
        self.assertEqual(deck, {30, 31, 28, 29, 35, 36})


if __name__ == "__main__":
    unittest.main()
