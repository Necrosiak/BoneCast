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

    def test_an_open_overlay_is_taken_over_by_the_live(self):
        # #13: with the option on, the live controls the chat, even if it was open.
        self.run_follow(True, {"ok": True, "already": True})
        self.assertTrue(Plugin._overlay_auto)

    def test_turning_the_option_on_outside_a_live_closes_the_chat(self):
        Plugin._stream_proc = None
        Plugin._overlay_proc = FakeProc()
        Plugin._overlay_platform = "twitch"
        stop = mock.AsyncMock()
        with mock.patch.object(Plugin, "stop_overlay", stop):
            asyncio.run(Plugin._overlay_apply_with_live("twitch", True))
        stop.assert_awaited_once()
        Plugin._overlay_proc = None
        Plugin._overlay_platform = None


class RtmpsTests(unittest.TestCase):
    def test_known_services_are_encrypted(self):
        sec = Plugin._secure_ingest
        self.assertEqual(sec("rtmp://ingest.global-contribute.live-video.net/app"),
                         "rtmps://ingest.global-contribute.live-video.net:443/app")
        self.assertEqual(sec("rtmp://fra05.contribute.live-video.net/app"),
                         "rtmps://fra05.contribute.live-video.net:443/app")
        self.assertEqual(sec("rtmp://a.rtmp.youtube.com/live2"),
                         "rtmps://a.rtmps.youtube.com:443/live2")
        self.assertEqual(sec("rtmp://b.rtmp.youtube.com/live2?backup=1"),
                         "rtmps://b.rtmps.youtube.com:443/live2?backup=1")

    def test_other_addresses_are_untouched(self):
        sec = Plugin._secure_ingest
        for url in ("rtmp://my.server/live", "rtmps://a.rtmps.youtube.com:443/live2",
                    "rtmp://evil.contribute.live-video.net.example.com/app",
                    "rtmp://a.rtmp.youtube.com:1936/live2", ""):
            self.assertEqual(sec(url), url)

    def test_detection_reads_the_output_protocols(self):
        Plugin._rtmps_ok = None
        out = b"Supported file protocols:\nInput:\n  rtmps\nOutput:\n  file\n  rtmp\n"
        proc = mock.Mock(communicate=mock.AsyncMock(return_value=(out, b"")))
        with mock.patch.object(module, "create_subprocess_exec", mock.AsyncMock(return_value=proc), create=True), \
             mock.patch("asyncio.create_subprocess_exec", mock.AsyncMock(return_value=proc)):
            self.assertFalse(asyncio.run(Plugin._rtmps_available()))
        Plugin._rtmps_ok = None


class FfmpegInputTests(unittest.TestCase):
    def tearDown(self):
        Plugin._input_queue_ok = None

    def probe(self, code):
        Plugin._input_queue_ok = None
        proc = mock.Mock(wait=mock.AsyncMock(return_value=code))
        with mock.patch("asyncio.create_subprocess_exec", mock.AsyncMock(return_value=proc)):
            return asyncio.run(Plugin._input_queue())

    def test_queue_option_kept_when_accepted(self):
        self.assertEqual(self.probe(0), ["-thread_queue_size", "512"])

    def test_queue_option_dropped_on_ffmpeg_9_1(self):
        self.assertEqual(self.probe(1), [])

    def test_pulse_inputs_use_20ms_fragments(self):
        self.assertEqual(Plugin._PULSE_IN, ["-fragment_size", "3840", "-f", "pulse"])


class ScaleTests(unittest.TestCase):
    def test_scale(self):
        self.assertEqual(chat_parse.display_scale(1280, 800), 1.0)
        self.assertEqual(chat_parse.display_scale(800, 600), 1.0)
        self.assertAlmostEqual(chat_parse.display_scale(3840, 2160), 2.7)
        self.assertEqual(chat_parse.display_scale(None, 0), 1.0)


if __name__ == "__main__":
    unittest.main()
