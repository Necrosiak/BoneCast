"""Webcam overlay in a corner of the stream (BoneCast #3)."""
import importlib.util
import logging
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(ROOT)))
spec = importlib.util.spec_from_file_location("bonecast_main_webcam", ROOT / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Plugin = module.Plugin

LISTING = """\
[video4linux2,v4l2 @ 0x1] Raw       :     yuyv422 :           YUYV 4:2:2 : 640x480 176x144 320x240 1280x720 1920x1080
[video4linux2,v4l2 @ 0x1] Compressed:       mjpeg :          Motion-JPEG : 640x480 176x144 320x240 424x240 1280x720 1920x1080
"""


class WebcamTests(unittest.TestCase):
    def test_mode_prefers_mjpeg_and_smallest_wide_enough(self):
        # 16:9 first: 424x240 rather than 320x240, 1280x720 rather than 640x480
        self.assertEqual(Plugin._webcam_mode(LISTING, 320), ("mjpeg", (424, 240)))
        self.assertEqual(Plugin._webcam_mode(LISTING, 480), ("mjpeg", (1280, 720)))
        self.assertEqual(Plugin._webcam_mode(LISTING, 5000), ("mjpeg", (1920, 1080)))
        raw_only = LISTING.splitlines()[0]
        self.assertEqual(Plugin._webcam_mode(raw_only, 400), ("yuyv422", (1280, 720)))
        four_three = "Compressed: mjpeg : Motion-JPEG : 640x480 320x240"
        self.assertEqual(Plugin._webcam_mode(four_three, 300), ("mjpeg", (320, 240)))
        self.assertIsNone(Plugin._webcam_mode("nothing here", 320))

    def test_overlay_corners(self):
        g = Plugin._webcam_overlay(3, 1280, 720, "br", 25)
        self.assertIn("[3:v]setpts=PTS-STARTPTS,scale=320:-2", g)
        self.assertIn("x=W-w-18:y=H-h-18", g)
        self.assertIn("x=18:y=18", Plugin._webcam_overlay(3, 1280, 720, "tl", 25))
        self.assertIn("x=W-w-18:y=18", Plugin._webcam_overlay(3, 1280, 720, "tr", 25))
        self.assertIn("x=18:y=H-h-18", Plugin._webcam_overlay(3, 1280, 720, "bl", 25))
        self.assertIn("x=18:y=(H-h)/2", Plugin._webcam_overlay(3, 1280, 720, "ml", 25))
        self.assertIn("x=W-w-18:y=(H-h)/2", Plugin._webcam_overlay(3, 1280, 720, "mr", 25))
        # unknown values fall back to bottom right, 25 %
        self.assertIn("scale=320:-2", Plugin._webcam_overlay(2, 1280, 720, "zz", 99))
        self.assertIn("x=W-w-18:y=H-h-18", Plugin._webcam_overlay(2, 1280, 720, "zz", 99))

    def test_overlay_listens_for_the_brb_command(self):
        g = Plugin._webcam_overlay(3, 1280, 720, "br", 25, 47811)
        self.assertIn(r"zmq=bind_address=tcp\\://127.0.0.1\\:47811", g)
        self.assertIn("overlay@bccam=", g)
        self.assertNotIn("zmq", Plugin._webcam_overlay(3, 1280, 720, "br", 25))

    def test_defaults_keep_webcam_off(self):
        self.assertFalse(Plugin._WEBCAM_DEFAULTS["on"])
        self.assertEqual(Plugin._WEBCAM_DEFAULTS["pos"], "br")
        self.assertNotIn("webcam", Plugin._STREAM_DEFAULTS)


class WebcamSettingsTests(unittest.IsolatedAsyncioTestCase):
    """One webcam setting for every platform, validated on save."""

    def setUp(self):
        self.cfg = {}
        self.p = [patch.object(Plugin, "_load_cfg", side_effect=lambda: self.cfg),
                  patch.object(Plugin, "_save_cfg", side_effect=lambda c: None)]
        for x in self.p:
            x.start()
        Plugin._stream_proc = None
        Plugin._cam_preview_size = None

    def tearDown(self):
        for x in self.p:
            x.stop()

    async def test_saved_globally_and_sanitized(self):
        r = await Plugin.set_webcam_settings({"on": True, "pos": "tl", "size": 33, "opacity": 0.4})
        self.assertTrue(r["ok"])
        self.assertEqual(self.cfg["webcam"]["pos"], "tl")
        self.assertEqual((await Plugin.get_config())["webcam"]["size"], 33)
        r = await Plugin.set_webcam_settings({"pos": "middle", "size": 99, "opacity": 7})
        self.assertEqual(r["settings"]["pos"], "br")
        self.assertEqual(r["settings"]["size"], 25)
        self.assertEqual(r["settings"]["opacity"], 1.0)

    async def test_stale_preview_frame_is_removed(self):
        import tempfile, os
        with tempfile.TemporaryDirectory() as d, \
                patch.object(Plugin, "_cam_preview_dir", return_value=d):
            open(os.path.join(d, "frame.raw"), "wb").write(b"old")
            Plugin._clear_cam_frame()
            self.assertFalse(os.path.exists(os.path.join(d, "frame.raw")))
            Plugin._clear_cam_frame()  # absent : pas d'erreur

    async def test_toggle_is_live_when_camera_is_in_the_stream(self):
        class P:  returncode = None
        Plugin._stream_proc = P(); Plugin._cam_zmq_port = 5555; Plugin._brb_on = False
        self.cfg["webcam"] = {"on": True}
        try:
            with patch.object(Plugin, "_webcam_show", return_value=True) as show:
                r = await Plugin.set_webcam_settings({"on": False})
                show.assert_awaited_once_with(False)
                self.assertTrue(r["live"])
                show.reset_mock()
                await Plugin.set_webcam_settings({"opacity": 0.5})
                show.assert_not_awaited()
                Plugin._brb_on = True  # pendant la pause, la caméra reste masquée
                await Plugin.set_webcam_settings({"on": True})
                show.assert_not_awaited()
        finally:
            Plugin._stream_proc = None; Plugin._cam_zmq_port = None; Plugin._brb_on = False


relay = module._load_overlay_module("cam_relay")


class WebcamRelayTests(unittest.TestCase):
    """#29: the camera is read by a relay that survives a USB drop."""

    def test_asks_the_camera_for_30_fps(self):
        # without -framerate the camera kept a 3-8 fps default
        args = relay.capture_args("/dev/video9", "mjpeg", (1280, 720), (480, 270))
        self.assertEqual(args[args.index("-framerate") + 1], "30")
        self.assertLess(args.index("-framerate"), args.index("-i"))
        self.assertEqual(args[args.index("-video_size") + 1], "1280x720")

    def test_output_size_is_even_and_keeps_proportions(self):
        self.assertEqual(Plugin._webcam_out_size(("mjpeg", (1280, 720)), 1920, 25), (480, 270))
        self.assertEqual(Plugin._webcam_out_size(("mjpeg", (640, 480)), 1280, 15), (192, 144))
        for size in Plugin._WEBCAM_SIZES:
            w, h = Plugin._webcam_out_size(("mjpeg", (1280, 720)), 1366, size)
            self.assertEqual((w % 2, h % 2), (0, 0))

    def test_same_camera_preferred_under_its_new_name(self):
        import os, tempfile
        with tempfile.TemporaryDirectory() as d:
            for n, name, idx in (("video0", "OBS Virtual Camera", 0), ("video1", "Other", 0),
                                 ("video2", "Web Camera", 1), ("video3", "Web Camera", 0)):
                os.mkdir(f"{d}/{n}")
                Path(f"{d}/{n}/name").write_text(name)
                Path(f"{d}/{n}/index").write_text(str(idx))
            with patch.object(relay.os.path, "exists", return_value=True), \
                    patch.object(relay.os, "access", return_value=True):
                self.assertEqual(relay.find_webcam("Web Camera", d)["dev"], "/dev/video3")
                self.assertEqual(relay.find_webcam("Gone", d)["dev"], "/dev/video1")
                self.assertEqual(relay.find_webcam("", d)["dev"], "/dev/video1")

    @unittest.skipUnless(sys.platform == "linux", "select on pipes")
    def test_frames_keep_coming_when_the_camera_drops_and_returns(self):
        import os, threading, time
        size = (4, 2)                                    # 16 bytes a frame
        child = "import sys,time\nfor _ in range(10): sys.stdout.buffer.write(b'%s'*16); sys.stdout.flush(); time.sleep(.02)"
        colors = iter("ABCDEFGH")
        said = []
        with patch.object(relay, "capture_args",
                          side_effect=lambda *a: [sys.executable, "-c", child % next(colors)]), \
                patch.object(relay, "find_webcam", return_value={"dev": "/dev/video1", "name": "Cam"}), \
                patch.object(relay, "probe", return_value=("mjpeg", (4, 2))), \
                patch.object(relay, "RETRY_S", 0.2), \
                patch.object(relay.Relay, "stop", lambda *a: None):
            r = relay.Relay(size, {"dev": "/dev/video0", "name": "Cam"}, ("mjpeg", (4, 2)), said.append)
            rfd, wfd = os.pipe()
            t = threading.Thread(target=r.run, args=(wfd,), daemon=True)
            t.start()
            got, worst, last, end = b"", 0.0, None, time.monotonic() + 8
            while not (b"B" in got) and time.monotonic() < end:
                got += os.read(rfd, 16)
                now = time.monotonic()
                worst = max(worst, now - (last or now))
                last = now
            os.close(rfd)
            t.join(2)
            os.close(wfd)
        self.assertIn(b"A" * 16, got)
        self.assertIn(b"B" * 16, got)
        self.assertEqual(said[:2], ["@ready", "@lost"])
        self.assertTrue(said[2].startswith("@back Cam"), said)
        self.assertLess(worst, 0.3)                      # the live never waits


class WebcamZoomTests(unittest.TestCase):
    """#38: the camera can be zoomed in; its box on the stream keeps its size."""

    def test_no_zoom_by_default(self):
        args = relay.capture_args("/dev/video9", "mjpeg", (1280, 720), (480, 270))
        vf = args[args.index("-vf") + 1]
        self.assertTrue(vf.startswith("scale=480:270"), vf)
        self.assertEqual(Plugin._WEBCAM_DEFAULTS["zoom"], 100)

    def test_zoom_crops_the_center_before_scaling(self):
        args = relay.capture_args("/dev/video9", "mjpeg", (1280, 720), (480, 270), 200)
        vf = args[args.index("-vf") + 1]
        self.assertTrue(vf.startswith("crop=trunc(iw*100/200/2)*2:trunc(ih*100/200/2)*2,scale=480:270"), vf)
        self.assertIn("pad=480:270", vf)                # output size unchanged

    def test_strong_zooms(self):
        for z in (250, 300):
            self.assertEqual(relay.clean_zoom(z), z)
            self.assertTrue(relay.zoom_filter(z).startswith(f"crop=trunc(iw*100/{z}/2)*2:"))
            self.assertEqual(Plugin._webcam_cfg({"webcam": {"zoom": z}})["zoom"], z)

    def test_bad_zoom_values_fall_back_to_none(self):
        for bad in (0, 400, "abc", None, 99):
            self.assertEqual(relay.clean_zoom(bad), 100)
        self.assertEqual(relay.zoom_filter(150)[:5], "crop=")
        self.assertEqual(Plugin._webcam_cfg({"webcam": {"zoom": 999}})["zoom"], 100)
        self.assertEqual(Plugin._webcam_cfg({"webcam": {"zoom": 150}})["zoom"], 150)

    def test_relay_gets_the_zoom(self):
        argv = Plugin._cam_relay_argv({"dev": "/dev/video0", "name": "Cam"}, ("mjpeg", (1280, 720)),
                                      (480, 270), 125)
        self.assertEqual(argv[argv.index("--zoom") + 1], "125")
        self.assertIn("--zoom-file", argv)

    def test_zoom_file_is_read_safely(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "zoom"
            self.assertEqual(relay.read_zoom(str(f)), 100)        # missing
            f.write_text("150")
            self.assertEqual(relay.read_zoom(str(f)), 150)
            f.write_text("rm -rf")
            self.assertEqual(relay.read_zoom(str(f)), 100)

    def test_changing_zoom_live_reopens_without_hiding_the_camera(self):
        import tempfile
        said = []
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "zoom"
            f.write_text("200")
            r = relay.Relay((4, 2), {"dev": "/dev/video0", "name": "Cam"}, ("mjpeg", (4, 2)),
                            said.append, zoom=100, zoom_file=str(f))

            class P:
                killed = False
                def poll(self): return None
                def kill(self): P.killed = True
            r.proc = P()
            r.rezoom()
            self.assertEqual(r.zoom, 200)
            self.assertTrue(r.reopen and P.killed)
            P.killed = False
            r.rezoom()                                   # same zoom: nothing to do
            self.assertFalse(P.killed)
        self.assertEqual(said, [])

    @unittest.skipUnless(sys.platform == "linux", "select on pipes")
    def test_reopen_does_not_say_lost(self):
        import os, threading, time
        child = "import sys,time\nfor _ in range(%d): sys.stdout.buffer.write(b'A'*16); sys.stdout.flush(); time.sleep(.02)"
        runs = iter((200, 200))
        said, zooms = [], []

        def args(dev, fmt, size, out, zoom):
            zooms.append(zoom)
            return [sys.executable, "-c", child % next(runs, 5)]
        with patch.object(relay, "capture_args", side_effect=args), \
                patch.object(relay, "find_webcam", return_value={"dev": "/dev/video0", "name": "Cam"}), \
                patch.object(relay, "probe", return_value=("mjpeg", (4, 2))), \
                patch.object(relay, "RETRY_S", 0.2), \
                patch.object(relay.Relay, "stop", lambda *a: None):
            r = relay.Relay((4, 2), {"dev": "/dev/video0", "name": "Cam"}, ("mjpeg", (4, 2)), said.append)
            rfd, wfd = os.pipe()
            t = threading.Thread(target=r.run, args=(wfd,), daemon=True)
            t.start()
            end = time.monotonic() + 5
            while r.proc is None and time.monotonic() < end:
                time.sleep(.01)
            time.sleep(.2)
            r.reopen = True
            r.zoom = 150
            r.proc.kill()
            while len(zooms) < 2 and time.monotonic() < end:
                os.read(rfd, 16)
            for _ in range(20):                          # frames of the new zoom
                os.read(rfd, 16)
            lost_after_reopen = "@lost" in said
            os.close(rfd)
            t.join(2)
            os.close(wfd)
        self.assertEqual(zooms[:2], [100, 150])
        self.assertEqual(said[0], "@ready")
        self.assertFalse(lost_after_reopen, said)


class WebcamRezoomTests(unittest.TestCase):
    def test_live_zoom_reaches_the_relay(self):
        import tempfile, signal as sig
        sent = []

        class P:
            returncode = None
            def send_signal(self, s): sent.append(s)
        with tempfile.TemporaryDirectory() as d, \
                patch.object(Plugin, "_cam_preview_dir", return_value=d):
            Plugin._cam_relay, Plugin._avatar_pct = P(), None
            try:
                self.assertTrue(Plugin._cam_rezoom(150))
                self.assertEqual((Path(d) / "zoom").read_text(), "150")
                self.assertEqual(sent, [sig.SIGUSR1])
                Plugin._avatar_pct = 25                   # avatar: nothing to zoom
                self.assertFalse(Plugin._cam_rezoom(200))
                Plugin._cam_relay, Plugin._avatar_pct = None, None
                self.assertFalse(Plugin._cam_rezoom(200))  # no live
            finally:
                Plugin._cam_relay = Plugin._avatar_pct = None
        self.assertEqual(sent, [sig.SIGUSR1])


class WebcamLostTests(unittest.IsolatedAsyncioTestCase):
    async def test_a_lost_camera_stays_hidden(self):
        class P:  returncode = None
        sent = []

        async def zmq(port, text):
            sent.append(text)
            return "0 Success"
        Plugin._stream_proc = P(); Plugin._cam_zmq_port = 5555; Plugin._cam_lost = True
        try:
            with patch.object(Plugin, "_zmq_request", side_effect=zmq):
                await Plugin._webcam_show(True)
                Plugin._cam_lost = False
                await Plugin._webcam_show(True)
        finally:
            Plugin._stream_proc = None; Plugin._cam_zmq_port = None; Plugin._cam_lost = False
        self.assertEqual(sent, ["overlay@bccam enable 0", "overlay@bccam enable 1"])


class WebcamFullscreenTests(unittest.IsolatedAsyncioTestCase):
    """#24: switch the live between the game and the camera in fullscreen."""

    def setUp(self):
        class P:  returncode = None
        self.sent, self.reply = [], "0 Success"
        self.cfg = {"webcam": {"on": True, "full": True, "full_buttons": [44]}}

        async def zmq(port, text):
            self.sent.append(text)
            return self.reply
        for x in (patch.object(Plugin, "_load_cfg", side_effect=lambda: self.cfg),
                  patch.object(Plugin, "_save_cfg", side_effect=lambda c: None),
                  patch.object(Plugin, "_zmq_request", side_effect=zmq),
                  patch.object(Plugin, "_pad_refresh"),
                  patch.multiple(Plugin, _stream_proc=P(), _cam_zmq_port=5555, _cam_lost=False,
                                 _brb_on=False, _cam_full=False, _cam_full_w=(480, 1920),
                                 _cam_preview_size=None, _last_cam=None)):
            x.start()
            self.addCleanup(x.stop)

    async def test_switches_there_and_back(self):
        self.assertEqual(await Plugin.set_webcam_full(), {"ok": True, "full": True})
        self.assertTrue((await Plugin.get_stream_status())["cam_full"])
        self.assertEqual(await Plugin.set_webcam_full(), {"ok": True, "full": False})
        self.assertEqual([c for c in self.sent if "scale" in c],
                         ["scale@bcsize w 1920", "scale@bcsize w 480"])
        self.assertNotIn("overlay@bccam enable 0", self.sent)

    async def test_refused_command_keeps_the_real_state(self):
        self.reply = "22 Invalid argument"
        self.assertFalse((await Plugin.set_webcam_full(True))["ok"])
        self.assertFalse(Plugin._cam_full)

    async def test_not_available_without_the_option(self):
        Plugin._cam_full_w = None
        self.assertEqual((await Plugin.set_webcam_full(True))["error"], "not_ready")
        self.assertEqual(self.sent, [])

    async def test_fullscreen_never_uncovers_the_game_by_itself(self):
        await Plugin.set_webcam_full(True)
        self.sent.clear()
        Plugin._cam_lost = True
        await Plugin._webcam_sync()
        await Plugin.set_webcam_settings({"on": False})
        self.assertEqual(set(self.sent), {"overlay@bccam enable 1"})
        self.sent.clear()
        await Plugin.set_webcam_full(False)      # hidden before it shrinks
        self.assertEqual(self.sent, ["overlay@bccam enable 0", "scale@bcsize w 480"])

    async def test_pause_screen_wins(self):
        Plugin._brb_on = True
        await Plugin.set_webcam_full(True)
        self.assertNotIn("overlay@bccam enable 1", self.sent)

    async def test_the_two_shortcuts_must_differ(self):
        self.cfg["clip_shortcut"] = {"enabled": True, "buttons": [44, 45]}
        r = await Plugin.set_webcam_settings({"full_buttons": [45, 44]})
        self.assertEqual(r["error"], "taken")
        self.assertEqual((await Plugin.set_clip_shortcut({"buttons": [44]}))["error"], "taken")
        self.assertEqual((await Plugin.set_webcam_settings({"full_buttons": [34]}))["error"], "unsupported")
        self.assertTrue((await Plugin.set_webcam_settings({"full_buttons": [45]}))["ok"])

    def test_the_camera_covers_the_whole_picture(self):
        for cam in ((1280, 720), (1280, 960), (424, 240), (1280, 544)):
            for cap in ((1920, 1080), (1280, 800), (1280, 720)):
                w = Plugin._webcam_full_width(cam, *cap)
                self.assertEqual(w % 2, 0)
                self.assertGreaterEqual(w, cap[0])
                self.assertGreaterEqual(round(w * cam[1] / cam[0] / 2) * 2, cap[1])
        self.assertEqual(Plugin._webcam_full_width((1280, 720), 1920, 1080), 1920)

    def test_graph_starts_in_the_requested_layout(self):
        g = Plugin._webcam_overlay(1, 1920, 1080, "br", 25, 5555, (480, 270), 1920)
        self.assertIn("scale@bcsize=w=480:h=-2", g)
        self.assertIn("if(gte(w,W),(W-w)/2,W-w-26)", g)
        g = Plugin._webcam_overlay(1, 1920, 1080, "br", 25, 5555, (480, 270), 1920, True)
        self.assertIn("scale@bcsize=w=1920:h=-2", g)


if __name__ == "__main__":
    unittest.main()
