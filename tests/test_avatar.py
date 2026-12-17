"""PNG avatar driven by the microphone (BoneCast #18)."""
import array
import json
import math
import os
import shutil
import struct
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_webcam import Plugin, module  # noqa: E402

feed = module._load_overlay_module("avatar_feed")


def png(w, h, rgba=(255, 0, 0, 128)):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = (b"\0" + bytes(rgba) * w) * h
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def tone(db, n=320):
    a = 10 ** (db / 20) * 32768 * math.sqrt(2)
    return array.array("h", (int(a * math.sin(i / 4)) for i in range(n))).tobytes()


class FeedTests(unittest.TestCase):
    def test_level(self):
        self.assertEqual(feed.level_db(b""), -100.0)
        self.assertEqual(feed.level_db(b"\0" * 640), -100.0)
        self.assertAlmostEqual(feed.level_db(tone(-30)), -30, delta=1)

    def test_talks_above_the_threshold_and_holds_between_syllables(self):
        mic = feed.Mic("/nowhere", print)
        mic.state = {"threshold": -38}
        mic.feed(tone(-50), 10.0)
        self.assertFalse(mic.talking(10.0))
        mic.feed(tone(-20), 10.0)
        self.assertTrue(mic.talking(10.1))
        self.assertFalse(mic.talking(10.5))
        mic.state["muted"] = True                     # the viewers can't hear: mouth shut
        self.assertFalse(mic.talking(10.1))

    def test_missing_images_fall_back(self):
        two, four = ("idle", "talk"), feed.SLOTS
        self.assertEqual([feed.pick(two, t, b) for t in (0, 1) for b in (0, 1)],
                         ["idle", "idle", "talk", "talk"])
        self.assertEqual([feed.pick(four, t, b) for t in (0, 1) for b in (0, 1)],
                         ["idle", "idle_blink", "talk", "talk_blink"])

    def test_size_follows_the_webcam_rule_but_never_fills_the_height(self):
        self.assertEqual(feed.box((1000, 1000), (1280, 720), 25), (320, 320))
        self.assertEqual(feed.box((500, 1500), (1280, 720), 25), (120, 360))
        for size in Plugin._WEBCAM_SIZES:
            w, h = feed.box((333, 777), (1366, 768), size)
            self.assertEqual((w % 2, h % 2), (0, 0))
            self.assertLess(h, 768)

    def test_png_only(self):
        with tempfile.TemporaryDirectory() as d:
            ok, bad = os.path.join(d, "a.png"), os.path.join(d, "b.png")
            Path(ok).write_bytes(png(8, 6))
            Path(bad).write_bytes(b"\xff\xd8\xff" + b"0" * 60)
            self.assertEqual(feed.png_size(ok), (8, 6))
            self.assertIsNone(feed.png_size(bad))
            self.assertIsNone(feed.png_size(d + "/none.png"))

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg")
    def test_decoded_image_keeps_its_transparency(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.png")
            Path(p).write_bytes(png(8, 4))
            data = feed.decode(p, (8, 8))             # taller box: rests on the bottom
        self.assertEqual(data[3], 0)
        self.assertEqual(data[-4:], bytes((255, 0, 0, 128)))

    @unittest.skipUnless(sys.platform == "linux", "pipes")
    def test_steady_rate(self):
        r, w = os.pipe()
        said, t0 = [], time.monotonic()
        mic = feed.Mic("/nowhere", print)
        feed.run(w, {"idle": b"I" * 16, "talk": b"T" * 16}, mic, said.append, ticks=15)
        self.assertAlmostEqual(time.monotonic() - t0, 0.5, delta=0.15)
        self.assertEqual(os.read(r, 999), b"I" * 240)
        self.assertEqual(said, ["@ready"])
        os.close(r); os.close(w)


class PluginTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = {}
        self.p = [patch.object(Plugin, "_load_cfg", side_effect=lambda: self.cfg),
                  patch.object(Plugin, "_save_cfg", side_effect=lambda c: None),
                  patch.object(Plugin, "_avatar_dir", return_value=self.tmp.name + "/avatar"),
                  patch.object(Plugin, "_cam_preview_dir", return_value=self.tmp.name + "/run"),
                  patch.object(Plugin, "_avatar_thumb", return_value="data:x")]
        for x in self.p:
            x.start()
        self.src = self.tmp.name + "/me.png"
        Path(self.src).write_bytes(png(40, 40))

    def tearDown(self):
        for x in self.p:
            x.stop()
        Plugin._avatar_pct = Plugin._avatar_src = None
        Plugin._mic_muted = False
        self.tmp.cleanup()

    async def test_camera_stays_the_default(self):
        w = Plugin._webcam_cfg({})
        self.assertEqual((w["on"], w["source"]), (False, "camera"))
        self.assertEqual(Plugin._webcam_cfg({"webcam": {"source": "x", "avatar_db": "y"}})["source"], "camera")
        self.assertEqual(Plugin._webcam_cfg({"webcam": {"avatar_db": 5}})["avatar_db"], -15)

    async def test_two_images_are_needed_and_copied(self):
        self.assertFalse(Plugin._avatar_ready())
        self.assertFalse((await Plugin.set_avatar_image("idle", self.src))["ready"])
        r = await Plugin.set_avatar_image("talk", self.src)
        self.assertTrue(r["ok"] and r["ready"])
        os.unlink(self.src)                           # the original is no longer needed
        self.assertTrue(Plugin._avatar_ready())
        self.assertFalse((await Plugin.set_avatar_image("talk", ""))["ready"])

    async def test_refused_files(self):
        bad = self.tmp.name + "/b.png"
        Path(bad).write_text("hello")
        self.assertEqual((await Plugin.set_avatar_image("idle", bad))["error"], "not_png")
        self.assertEqual((await Plugin.set_avatar_image("../x", self.src))["error"], "invalid")
        with patch.object(Plugin, "_AVATAR_MAX_BYTES", 10):
            self.assertEqual((await Plugin.set_avatar_image("idle", self.src))["error"], "too_big")

    def state(self):
        return json.loads(Path(self.tmp.name + "/run/avatar.json").read_text())

    async def test_quiet_while_the_microphone_is_off_or_muted(self):
        Plugin._write_avatar_state()                  # no avatar in the live: nothing written
        self.assertFalse(os.path.exists(self.tmp.name + "/run/avatar.json"))
        Plugin._avatar_pct = 25
        Plugin._write_avatar_state()
        self.assertTrue(self.state()["muted"])        # no microphone in the live
        Plugin._avatar_src = "mic"
        await Plugin.set_mic_mute(False)
        self.assertEqual(self.state(), {"source": "mic", "threshold": -38, "muted": False})
        await Plugin.set_mic_mute(True)
        self.assertTrue(self.state()["muted"])

    def test_graph_keeps_transparency_and_sits_on_the_edge(self):
        g = Plugin._webcam_overlay(1, 1280, 720, "br", 25, 5555, (480, 480), avatar=True)
        self.assertIn("format=yuva422p", g)
        self.assertIn("premultiply=inplace=1", g)
        self.assertIn("x=W-w-18:y=H-h:", g)
        self.assertNotIn("yuva", Plugin._webcam_overlay(1, 1280, 720, "br", 25, 5555, (480, 270)))


if __name__ == "__main__":
    unittest.main()
