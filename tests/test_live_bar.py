"""Live bar over the game (BoneCast #7)."""
import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_webcam import Plugin, module  # noqa: E402

bar = module._load_overlay_module("live_bar")
GOOD = {"has_data": True, "speed": 1.0, "drop_rate": 0, "audio": {"game": True}}


class BarTests(unittest.TestCase):
    def test_same_levels_as_the_menu(self):
        for patch_, want in (({}, "ok"), ({"has_data": False}, "warn"), ({"stale": True}, "bad"),
                             ({"speed": 0.95}, "warn"), ({"speed": 0.8}, "bad"),
                             ({"drop_rate": 0.5}, "warn"), ({"drop_rate": 2}, "bad"),
                             ({"audio": {"game": False}}, "warn"),
                             ({"audio": {"mic": {"attached": False, "muted": False}}}, "warn"),
                             ({"audio": {"mic": {"attached": False, "muted": True}}}, "ok"),
                             ({"cpu": 380, "cpu_cores": 4}, "warn"), ({"gpu": 99}, "warn")):
            self.assertEqual(bar.health_level({**GOOD, **patch_}), want, patch_)

    def test_clock(self):
        self.assertEqual([bar.clock(v) for v in (-3, 5, 65, 3725)], ["00:00", "00:05", "01:05", "1:02:05"])

    def test_each_item_can_be_hidden_and_a_dead_backend_hides_the_bar(self):
        st = {"visible": True, "at": 100, "started": 40, "level": "ok", "status": True, "timer": True}
        self.assertEqual(bar.content(st, 101), {"level": "ok", "text": "01:01"})
        self.assertEqual(bar.content({**st, "timer": False}, 101), {"level": "ok", "text": ""})
        self.assertEqual(bar.content({**st, "status": False}, 101), {"level": None, "text": "01:01"})
        self.assertIsNone(bar.content({**st, "status": False, "timer": False}, 101))
        self.assertIsNone(bar.content({**st, "visible": False}, 101))
        self.assertIsNone(bar.content(st, 100 + bar.STALE_S + 1))


class LoopTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        class P:
            returncode, pid = None, 1
        self.P = P
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = {"livebar": {"on": True}}
        self.open, self.close = AsyncMock(), AsyncMock()
        self.p = [patch.object(Plugin, "_load_cfg", side_effect=lambda: self.cfg),
                  patch.object(Plugin, "_save_cfg", side_effect=lambda c: None),
                  patch.object(Plugin, "_cam_preview_dir", return_value=self.tmp.name),
                  patch.object(Plugin, "_audio_health", AsyncMock(return_value={})),
                  patch.object(Plugin, "_livebar_window", self.open),
                  patch.object(Plugin, "_stop_livebar_window", self.close)]
        for x in self.p:
            x.start()
        Plugin._stream_proc, Plugin._stream_platform = P(), "twitch"
        Plugin._record_only = False

    async def asyncTearDown(self):
        Plugin._stream_proc = Plugin._stream_platform = Plugin._resume = None
        Plugin._record_only = False
        Plugin._livebar_refresh()
        await asyncio.sleep(0.05)
        for x in self.p:
            x.stop()
        Plugin._livebar_task = Plugin._livebar_wake = None
        self.tmp.cleanup()

    def state(self):
        return json.loads(Path(self.tmp.name, "livebar.json").read_text())

    async def test_off_by_default_and_never_for_a_recording(self):
        self.assertFalse(Plugin._livebar_cfg({})["on"])
        Plugin._record_only = True
        Plugin._livebar_refresh()
        self.assertIsNone(Plugin._livebar_task)

    async def test_follows_the_live(self):
        Plugin._livebar_refresh()
        await asyncio.sleep(0.05)
        self.assertTrue(self.state()["visible"])
        self.open.assert_awaited()
        Plugin._stream_proc, Plugin._resume = None, {"platform": "twitch", "until": 0}
        Plugin._livebar_refresh()                     # connection lost: red, not gone
        await asyncio.sleep(0.05)
        self.assertEqual((self.state()["visible"], self.state()["level"]), (True, "bad"))
        Plugin._resume = None
        Plugin._livebar_refresh()
        await asyncio.sleep(0.05)
        self.assertFalse(self.state()["visible"])
        self.close.assert_awaited()

    async def test_settings_apply_during_the_live(self):
        self.cfg = {}
        Plugin._livebar_refresh()
        self.assertIsNone(Plugin._livebar_task)
        r = await Plugin.set_livebar({"on": True, "pos": "middle", "opacity": 9, "timer": False})
        self.assertEqual((r["livebar"]["pos"], r["livebar"]["opacity"]), ("tc", 1.0))
        await asyncio.sleep(0.05)
        self.assertFalse(self.state()["timer"])
        await Plugin.set_livebar({"on": False})
        await asyncio.sleep(0.05)
        self.assertFalse(self.state()["visible"])


class WindowTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_second_window_next_to_the_chat(self):
        class P:
            returncode = None
        Plugin._overlay_proc = P()
        try:
            with patch("asyncio.create_subprocess_exec") as start, \
                    patch.object(Plugin, "_stop_livebar_window", AsyncMock()) as stop:
                await Plugin._livebar_window()
                start.assert_not_called()
                stop.assert_awaited_once()
        finally:
            Plugin._overlay_proc = None


if __name__ == "__main__":
    unittest.main()
