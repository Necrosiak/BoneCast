"""#5/#10 ffmpeg progress summary, #8 microphone toggled during a live,
#9 chat overlay that follows the live, #6 overlay scale on large screens."""
import asyncio
import importlib.util
import logging
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))
sys.path.insert(0, str(ROOT / "defaults" / "twitch_overlay"))
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(ROOT)))
spec = importlib.util.spec_from_file_location("bonecast_main_followups", ROOT / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Plugin = module.Plugin
import chat_parse  # noqa: E402


class FakeStream:
    def __init__(self, lines):
        self.lines = [x.encode() + b"\n" for x in lines]

    async def readline(self):
        return self.lines.pop(0) if self.lines else b""


class FakeProc:
    returncode = None


def block(frame, dup, speed, end=False):
    return [f"frame={frame}", f"dup_frames={dup}", "drop_frames=0",
            f"speed={speed}", "progress=" + ("end" if end else "continue")]


class ProgressTests(unittest.TestCase):
    def test_rates_are_computed_between_reports(self):
        clock = iter([100.0, 110.0])
        lines = block(0, 0, " 1.00x") + block(600, 540, " 0.98x", end=True)
        with mock.patch.object(module, "time", lambda: next(clock)):
            asyncio.run(Plugin._watch_progress(FakeStream(lines)))
        h = Plugin._stream_health
        self.assertAlmostEqual(h["fps"], 60.0)
        self.assertAlmostEqual(h["dup"], 54.0)
        self.assertAlmostEqual(h["speed"], 0.98)

    def test_missing_values_do_not_crash(self):
        clock = iter([1.0, 20.0])
        lines = ["progress=continue", "frame=N/A", "speed=N/A", "progress=end"]
        with mock.patch.object(module, "time", lambda: next(clock)):
            asyncio.run(Plugin._watch_progress(FakeStream(lines)))
        self.assertIsNone(Plugin._stream_health["fps"])


class MicTests(unittest.TestCase):
    def tearDown(self):
        Plugin._stream_proc = None
        Plugin._reset_mic_state()

    def test_unmutable_microphone_stops_a_live_that_wanted_it_off(self):
        Plugin._stream_proc = FakeProc()
        Plugin._mic_muted = True
        stop = mock.AsyncMock()
        with mock.patch.object(Plugin, "stop_stream", stop), \
             mock.patch.object(Plugin, "_queue_stream_alert"):
            asyncio.run(Plugin._mic_unmutable())
        stop.assert_awaited_once()

    def test_unmutable_microphone_keeps_a_live_that_wanted_it_on(self):
        Plugin._stream_proc = FakeProc()
        Plugin._mic_muted = False
        stop = mock.AsyncMock()
        with mock.patch.object(Plugin, "stop_stream", stop):
            asyncio.run(Plugin._mic_unmutable())
        stop.assert_not_awaited()

    def test_mic_setting_during_a_live_is_applied_at_once(self):
        Plugin._stream_proc = FakeProc()
        Plugin._mic_active = True
        mute = mock.AsyncMock()
        with mock.patch.object(Plugin, "set_mic_mute", mute), \
             mock.patch.object(Plugin, "_load_cfg", return_value={}), \
             mock.patch.object(Plugin, "_save_cfg"):
            asyncio.run(Plugin.set_stream_settings({"mic": True}))
        mute.assert_awaited_once_with(False)


class OverlayFollowTests(unittest.TestCase):
    def tearDown(self):
        Plugin._overlay_auto = False

    def run_follow(self, with_live, start_result):
        start = mock.AsyncMock(return_value=start_result)
        cfg = {"overlay": {"withLive": with_live}}
        with mock.patch.object(Plugin, "start_overlay", start), \
             mock.patch.object(Plugin, "_load_cfg", return_value=cfg):
            asyncio.run(Plugin._overlay_follow_live("twitch"))
        return start

    def test_off_by_default(self):
        start = self.run_follow(False, {"ok": True})
        start.assert_not_awaited()
        self.assertFalse(Plugin._overlay_auto)

    def test_opened_with_the_live(self):
        self.run_follow(True, {"ok": True})
        self.assertTrue(Plugin._overlay_auto)

    def test_an_overlay_opened_by_hand_is_not_taken_over(self):
        self.run_follow(True, {"ok": True, "already": True})
        self.assertFalse(Plugin._overlay_auto)


class ScaleTests(unittest.TestCase):
    def test_scale(self):
        self.assertEqual(chat_parse.display_scale(1280, 800), 1.0)
        self.assertEqual(chat_parse.display_scale(800, 600), 1.0)
        self.assertAlmostEqual(chat_parse.display_scale(3840, 2160), 2.7)
        self.assertEqual(chat_parse.display_scale(None, 0), 1.0)


if __name__ == "__main__":
    unittest.main()
