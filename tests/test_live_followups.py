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


class OverlayAnyLiveTests(unittest.TestCase):
    """#32: "Only while live" works for any live, including custom RTMP."""

    def setUp(self):
        Plugin._overlay_auto = False
        Plugin._record_only = False
        Plugin._stream_proc = FakeProc()

    def tearDown(self):
        Plugin._overlay_auto = False
        Plugin._record_only = False
        Plugin._stream_proc = None
        Plugin._stream_platform = None
        Plugin._overlay_proc = None
        Plugin._overlay_platform = None

    def follow(self, live, twitch, youtube, results=None, during=None):
        calls, stop = [], mock.AsyncMock()
        Plugin._stream_platform = live

        async def start(chat):
            calls.append(chat)
            if during:
                during()
            return (results or {}).get(chat, {"ok": True})

        cfg = {"overlay": {"withLive": twitch}, "youtube": {"overlay": {"withLive": youtube}}}
        with mock.patch.object(Plugin, "start_overlay", start), \
             mock.patch.object(Plugin, "stop_overlay", stop), \
             mock.patch.object(Plugin, "_load_cfg", return_value=cfg):
            asyncio.run(Plugin._overlay_follow_live(live))
        return calls, stop

    def test_rtmp_live_opens_the_twitch_chat(self):
        self.assertEqual(self.follow("custom", True, False)[0], ["twitch"])
        self.assertTrue(Plugin._overlay_auto)

    def test_rtmp_live_opens_the_youtube_chat_if_only_that_one_is_on(self):
        self.assertEqual(self.follow("custom", False, True)[0], ["youtube"])

    def test_the_chat_of_the_live_comes_first(self):
        self.assertEqual(self.follow("youtube", True, True)[0], ["youtube"])
        self.assertEqual(self.follow("twitch", True, True)[0], ["twitch"])

    def test_the_other_chat_opens_when_the_first_has_no_channel(self):
        no = {"ok": False, "error": "no_channel"}
        self.assertEqual(self.follow("custom", True, True, {"twitch": no})[0], ["twitch", "youtube"])
        self.assertTrue(Plugin._overlay_auto)

    def test_a_chat_closed_while_opening_does_not_open_the_other(self):
        closed = {"ok": False, "error": "overlay_stopped"}
        self.assertEqual(self.follow("custom", True, True, {"twitch": closed})[0], ["twitch"])
        self.assertFalse(Plugin._overlay_auto)

    def test_nothing_opens_with_the_option_off(self):
        self.assertEqual(self.follow("custom", False, False)[0], [])
        self.assertFalse(Plugin._overlay_auto)

    def test_a_live_that_ends_while_the_chat_opens_closes_it(self):
        def ends():
            Plugin._stream_proc = None
        _, stop = self.follow("custom", True, False, during=ends)
        stop.assert_awaited_once()
        self.assertFalse(Plugin._overlay_auto)

    def test_a_recording_is_not_a_live(self):
        Plugin._stream_platform = "custom"
        Plugin._record_only = True
        self.assertIsNone(Plugin._live_platform())

    def test_turning_the_option_on_during_an_rtmp_live_opens_the_chat(self):
        Plugin._stream_platform = "custom"
        follow = mock.AsyncMock()
        with mock.patch.object(Plugin, "_overlay_follow_live", follow):
            asyncio.run(Plugin._overlay_apply_with_live("twitch", True))
        follow.assert_awaited_once_with("custom")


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


class LibrtmpTlsTests(unittest.TestCase):
    """Fedora's FFmpeg uses librtmp, whose TLS 1.3 handshake always fails."""
    def setUp(self):
        Plugin._librtmp = None
        self.addCleanup(setattr, Plugin, "_librtmp", None)

    def env(self, ingest, conf=b""):
        proc = mock.Mock(communicate=mock.AsyncMock(return_value=(conf, b"")))
        self.run_ = mock.AsyncMock(return_value=proc)
        with mock.patch("asyncio.create_subprocess_exec", self.run_):
            return asyncio.run(Plugin._stream_env(ingest)).get("GNUTLS_SYSTEM_PRIORITY_FILE")

    def test_librtmp_is_limited_to_tls12_with_a_file_that_is_shipped(self):
        path = self.env("rtmps://server:443/app", b"  --enable-librtmp\n")
        with open(path, encoding="utf-8") as f:
            self.assertIn("disabled-version = tls1.3", f.read())

    def test_other_ffmpeg_builds_keep_tls13(self):
        self.assertIsNone(self.env("rtmps://server:443/app", b"  --enable-openssl\n"))

    def test_plain_rtmp_and_recordings_are_left_alone(self):
        for ingest in ("rtmp://server/app", None):
            self.assertIsNone(self.env(ingest, b"--enable-librtmp"))
            self.run_.assert_not_called()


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

    def test_timed_out_probe_is_killed_and_reaped(self):
        Plugin._input_queue_ok = None
        proc = types.SimpleNamespace(returncode=None, kill=mock.Mock(),
                                     wait=mock.AsyncMock(return_value=0))

        async def timeout(awaitable, timeout):
            await awaitable
            raise TimeoutError()

        with mock.patch("asyncio.create_subprocess_exec", mock.AsyncMock(return_value=proc)), \
             mock.patch("asyncio.wait_for", timeout):
            self.assertEqual(asyncio.run(Plugin._input_queue()), [])
        proc.kill.assert_called_once()
        self.assertEqual(proc.wait.await_count, 2)

    def test_cancelled_probe_is_reaped_without_swallowing_cancellation(self):
        Plugin._input_queue_ok = None
        proc = types.SimpleNamespace(returncode=None, kill=mock.Mock(),
                                     wait=mock.AsyncMock(return_value=0))

        async def cancel(awaitable, timeout):
            await awaitable
            raise asyncio.CancelledError()

        with mock.patch("asyncio.create_subprocess_exec", mock.AsyncMock(return_value=proc)), \
             mock.patch("asyncio.wait_for", cancel):
            with self.assertRaises(asyncio.CancelledError):
                asyncio.run(Plugin._input_queue())
        proc.kill.assert_called_once()
        self.assertEqual(proc.wait.await_count, 2)
        self.assertIsNone(Plugin._input_queue_ok)


class StreamTimingTests(unittest.TestCase):
    def test_microphone_is_only_in_the_live_when_turned_on(self):
        from contextlib import ExitStack
        for source, discord, mic in ((None, False, True), ("@DEFAULT_SOURCE@", False, True),
                                     ("test-mic", False, True), ("test-mic", False, False),
                                     (None, True, False)):
            with self.subTest(source=source, discord=discord, mic=mic), ExitStack() as stack:
                for name, result in {
                    "_gst_python_hint": None, "_default_monitor": "test.monitor",
                    "_default_source": source, "_capture_size": (1280, 720),
                    "_x264_available": True, "_input_queue": [],
                }.items():
                    stack.enter_context(mock.patch.object(Plugin, name, mock.AsyncMock(return_value=result)))
                stack.enter_context(mock.patch.object(Plugin, "_load_cfg", return_value={}))
                stack.enter_context(mock.patch("shutil.which", return_value="/usr/bin/ffmpeg"))
                settings = {**Plugin._STREAM_DEFAULTS, "encoder": "software", "mic": mic, "discord_audio": discord}
                stack.enter_context(mock.patch.object(Plugin, "_shared_stream", return_value=settings))
                stack.enter_context(mock.patch.object(Plugin, "_steamcord_present", return_value=discord))
                stack.enter_context(mock.patch.object(Plugin, "_audio_bridge_start", mock.AsyncMock(
                    return_value={"game": "game.monitor", "discord": "discord.monitor"})))
                stack.enter_context(mock.patch("asyncio.sleep", mock.AsyncMock()))
                stack.enter_context(mock.patch.object(Plugin, "_new_record_path", return_value="/tmp/not-created.mkv"))
                stack.enter_context(mock.patch.object(Plugin, "_stream_proc", None))
                stack.enter_context(mock.patch.object(Plugin, "_cam_preview_size", None))
                proc = types.SimpleNamespace(returncode=None, pid=12345,
                                             stdout=FakeStream([]), stderr=FakeStream([]))
                spawn = stack.enter_context(mock.patch("asyncio.create_subprocess_exec", mock.AsyncMock(return_value=proc)))
                feeder = stack.enter_context(mock.patch.object(Plugin, "_start_camera_feeder", mock.AsyncMock()))
                stack.enter_context(mock.patch.object(module, "create_task", side_effect=lambda coro: coro.close()))
                result = asyncio.run(Plugin._start_stream_unlocked(record_only=True))
                self.assertTrue(result["ok"], result)
                args = spawn.await_args.args
                # #16 : micro désactivé au lancement = aucune entrée micro.
                expected_steady = (source == "test-mic" and mic) or discord
                self.assertEqual("test-mic" in args, source == "test-mic" and mic)
                self.assertEqual("-use_wallclock_as_timestamps" in args, not expected_steady)
                self.assertEqual(feeder.await_args.kwargs["steady"], expected_steady)


class RtmpFifoTests(unittest.TestCase):
    """#29: the RTMP output goes through the fifo muxer, so a slow network
    write no longer holds the webcam input."""

    def _args(self, record):
        from contextlib import ExitStack
        with ExitStack() as stack:
            for name, result in {
                "_gst_python_hint": None, "_default_monitor": "test.monitor",
                "_default_source": None, "_capture_size": (1280, 720),
                "_x264_available": True, "_input_queue": [],
            }.items():
                stack.enter_context(mock.patch.object(Plugin, name, mock.AsyncMock(return_value=result)))
            cfg = {"custom": {"url": "rtmp://example.test/live", "key": "k"}}
            stack.enter_context(mock.patch.object(Plugin, "_load_cfg", return_value=cfg))
            stack.enter_context(mock.patch("shutil.which", return_value="/usr/bin/ffmpeg"))
            settings = {**Plugin._STREAM_DEFAULTS, "encoder": "software", "mic": False,
                        "discord_audio": False, "record": record}
            stack.enter_context(mock.patch.object(Plugin, "_shared_stream", return_value=settings))
            stack.enter_context(mock.patch.object(Plugin, "_steamcord_present", return_value=False))
            stack.enter_context(mock.patch("asyncio.sleep", mock.AsyncMock()))
            stack.enter_context(mock.patch.object(Plugin, "_new_record_path", return_value="/tmp/not-created.mkv"))
            stack.enter_context(mock.patch.object(Plugin, "_stream_proc", None))
            stack.enter_context(mock.patch.object(Plugin, "_cam_preview_size", None))
            stack.enter_context(mock.patch.object(Plugin, "_pad_refresh"))
            proc = types.SimpleNamespace(returncode=None, pid=12345,
                                         stdout=FakeStream([]), stderr=FakeStream([]))
            spawn = stack.enter_context(mock.patch("asyncio.create_subprocess_exec", mock.AsyncMock(return_value=proc)))
            stack.enter_context(mock.patch.object(Plugin, "_start_camera_feeder", mock.AsyncMock()))
            stack.enter_context(mock.patch.object(module, "create_task", side_effect=lambda coro: coro.close()))
            result = asyncio.run(Plugin._start_stream_unlocked(platform="custom"))
            self.assertTrue(result["ok"], result)
            return list(spawn.await_args.args)

    def test_live_output_goes_through_a_fifo(self):
        args = self._args(record=False)
        i = args.index("fifo")
        self.assertEqual(args[i - 1], "-f")
        self.assertEqual(args[args.index("-fifo_format") + 1], "flv")
        self.assertEqual(args[args.index("-queue_size") + 1], str(Plugin._RTMP_QUEUE))
        self.assertTrue(args[args.index("-queue_size") + 2].startswith("rtmp://example.test/live"))
        self.assertNotIn("flv", args[:i])

    def test_live_and_recording_keeps_a_fifo_on_the_rtmp_side(self):
        args = self._args(record=True)
        tee = args[args.index("tee") + 1]
        rtmp, mkv = tee.split("|")
        self.assertIn("use_fifo=1", rtmp)
        self.assertIn(f"fifo_options=queue_size={Plugin._RTMP_QUEUE}", rtmp)
        self.assertIn("onfail=abort", rtmp)
        self.assertTrue(mkv.startswith("[f=matroska]"))


class OverlayStopDuringStartTests(unittest.TestCase):
    def test_overlay_closed_while_starting_is_not_an_error(self):
        # #29: stop_overlay during the 2.5 s start check ended in an AttributeError.
        async def run():
            proc = types.SimpleNamespace(returncode=None, pid=1, stdout=FakeStream([]), stderr=FakeStream([]))
            async def wait():
                Plugin._overlay_proc = None          # stop_overlay meanwhile
                return 0
            proc.wait = wait
            with mock.patch("asyncio.create_subprocess_exec", mock.AsyncMock(return_value=proc)), \
                 mock.patch.object(module, "create_task", side_effect=lambda coro: coro.close()):
                return await Plugin._start_overlay_unlocked("twitch")
        cfg = {"channel": "someone"}
        with mock.patch.object(Plugin, "_load_cfg", return_value=cfg), \
             mock.patch.object(Plugin, "_overlay_state_dir", return_value="/tmp/not-created"), \
             mock.patch.object(Plugin, "_write_overlay_state"), \
             mock.patch.object(Plugin, "_overlay_python_hint", mock.AsyncMock(return_value=None)), \
             mock.patch.object(Plugin, "_overlay_proc", None), \
             mock.patch.object(Plugin, "_start_follows") as follows:
            r = asyncio.run(run())
        self.assertEqual(r, {"ok": False, "error": "overlay_stopped"}, r)
        follows.assert_not_called()


class MixerTests(unittest.TestCase):
    def tearDown(self):
        Plugin._stream_proc = None
        Plugin._mix_so, Plugin._mix_vol = {}, {}

    def test_live_volume_change_reaches_pulseaudio(self):
        Plugin._stream_proc = FakeProc()
        Plugin._mix_so = {"game": 42}
        pactl = mock.AsyncMock(return_value="")
        with mock.patch.object(Plugin, "_pactl", pactl), \
             mock.patch.object(Plugin, "_load_cfg", return_value={}), \
             mock.patch.object(Plugin, "_save_cfg"):
            asyncio.run(Plugin.set_stream_settings({"vol_game": 60}))
        pactl.assert_any_await("set-source-output-volume", "42", "60%")

    def test_volume_is_clamped(self):
        Plugin._mix_so, Plugin._mix_vol = {"mic": 7}, {"mic": 900}
        pactl = mock.AsyncMock(return_value="")
        with mock.patch.object(Plugin, "_pactl", pactl):
            asyncio.run(Plugin._apply_mix_volume("mic"))
        pactl.assert_awaited_once_with("set-source-output-volume", "7", "150%")

    def test_denoise_presets(self):
        self.assertIn("afftdn", Plugin._DENOISE["light"])
        self.assertIn("afftdn", Plugin._DENOISE["strong"])
        self.assertNotIn("off", Plugin._DENOISE)


class SteamcordOverlayTests(unittest.TestCase):
    def test_only_the_steamcord_overlay_script_counts(self):
        import builtins
        cmdlines = {"10": b"/usr/bin/python3\0/home/d/homebrew/plugins/Steamcord/game_overlay/overlay.py\0--state-dir\0x\0",
                    "11": b"bash\0-c\0pgrep Steamcord game_overlay/overlay.py\0"}
        real_open = builtins.open

        def fake_open(path, *a, **kw):
            pid = str(path).split("/")[2] if str(path).startswith("/proc/") else None
            if pid in cmdlines:
                import io
                return io.BytesIO(cmdlines[pid])
            return real_open(path, *a, **kw)
        with mock.patch("os.listdir", return_value=["11"]), mock.patch("builtins.open", fake_open):
            self.assertFalse(Plugin._steamcord_overlay_running())
        with mock.patch("os.listdir", return_value=["10", "11"]), mock.patch("builtins.open", fake_open):
            self.assertTrue(Plugin._steamcord_overlay_running())


class ScaleTests(unittest.TestCase):
    def test_scale(self):
        self.assertEqual(chat_parse.display_scale(1280, 800), 1.0)
        self.assertEqual(chat_parse.display_scale(800, 600), 1.0)
        self.assertAlmostEqual(chat_parse.display_scale(3840, 2160), 2.7)
        self.assertEqual(chat_parse.display_scale(None, 0), 1.0)


if __name__ == "__main__":
    unittest.main()
