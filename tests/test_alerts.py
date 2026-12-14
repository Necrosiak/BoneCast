"""Alertes d'un service incrustées dans le live (BoneCast #28)."""
import asyncio
import importlib.util
import logging
import os
import struct
import sys
import time
import types
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(ROOT)))
spec = importlib.util.spec_from_file_location("bonecast_main_alerts", ROOT / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Plugin = module.Plugin
af = module._load_alert_feed()
SECRET = "https://streamelements.com/overlay/abc/SECRET-TOKEN"


class AlertHelpersTests(unittest.TestCase):
    def test_only_https_links_are_accepted(self):
        self.assertEqual(af.safe_alert_url("  " + SECRET + " "), SECRET)
        for bad in ("", None, "http://streamlabs.com/alert-box/v3/x", "javascript:alert(1)",
                    "file:///etc/passwd", "https://", "https://x/" + "a" * 3000):
            self.assertIsNone(af.safe_alert_url(bad), bad)

    def test_host_never_includes_the_token(self):
        self.assertEqual(af.url_host(SECRET), "streamelements.com")

    def test_transparent_png_has_the_requested_size_and_no_colour(self):
        data = af.transparent_png(64, 40)
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", data[16:24]), (64, 40))
        self.assertEqual(data[25], 6)                 # RGBA
        idat = data[33 + 8:-12 - 4]
        self.assertFalse(any(zlib.decompress(idat)))

    def test_transparency_check(self):
        self.assertTrue(af.png_is_transparent(af.transparent_png(40, 30)))
        self.assertTrue(af.png_is_transparent(af.tiny_png()))
        raw = b"".join(b"\x00" + b"\x00\x00\x00\x00" * 39 + b"\xff\x00\x00\x80" for _ in range(30))
        png = af.transparent_png(40, 30)
        idat = zlib.compress(raw)
        chunk = struct.pack(">I", len(idat)) + b"IDAT" + idat + struct.pack(">I", zlib.crc32(b"IDAT" + idat))
        visible = png[:33] + chunk + png[-12:]
        self.assertFalse(af.png_is_transparent(visible))
        self.assertFalse(af.png_is_transparent(b"not a png"))

    def test_view_keeps_the_live_aspect_ratio(self):
        self.assertEqual(af.view_size(1280, 720), (1920, 1080))
        self.assertEqual(af.view_size(1280, 800), (1920, 1200))
        self.assertEqual(af.view_size(3840, 2160), (3840, 2160))

    def test_idle_picture_fills_one_read_of_ffmpeg(self):
        # #29 : ffmpeg lit par blocs de 4096 octets ; plus petite, l'image
        # attendait que le bloc se remplisse et bloquait tout le live.
        png = af.tiny_png()
        self.assertEqual(len(png), af.READ_BLOCK)
        pos, tags = 8, []
        while pos < len(png):
            n = struct.unpack(">I", png[pos:pos + 4])[0]
            tag, body = png[pos + 4:pos + 8], png[pos + 8:pos + 8 + n]
            crc = struct.unpack(">I", png[pos + 8 + n:pos + 12 + n])[0]
            self.assertEqual(crc, zlib.crc32(tag + body) & 0xFFFFFFFF)
            tags.append(tag)
            pos += 12 + n
        self.assertEqual(tags, [b"IHDR", b"IDAT", b"tEXt", b"IEND"])
        big = b"x" * 5000
        self.assertEqual(af.pad_png(big), big)

    def test_feeder_follows_the_reader_without_a_rate(self):
        r, w = os.pipe()
        feeder = af.FrameFeeder(w, b"F" * 4096)
        feeder.start()
        got = b"".join(os.read(r, 4096) for _ in range(200))   # lu d'une traite
        self.assertEqual(got, b"F" * len(got))
        feeder.frame = b"G" * 4096
        late = b"".join(os.read(r, 4096) for _ in range(4))
        self.assertIn(b"G", late)                  # au plus quelques images en file
        feeder.stop()
        while os.read(r, 4096):                    # fin de flux = tube fermé
            pass
        os.close(r)

    def test_feeder_stops_even_if_nobody_reads(self):
        r, w = os.pipe()
        feeder = af.FrameFeeder(w, b"F" * 100000)
        feeder.start()
        time.sleep(0.1)
        t0 = time.monotonic()
        feeder.stop()
        self.assertLess(time.monotonic() - t0, 1)
        self.assertFalse(feeder._t.is_alive())
        os.close(r)


class AlertFeedWithoutSteamTests(unittest.IsolatedAsyncioTestCase):
    async def test_unreachable_steam_keeps_a_transparent_layer(self):
        r, w = os.pipe()
        feed = af.AlertFeed(SECRET, (32, 18), 10, logging.getLogger("bonecast-test"))
        with patch.object(af, "CDP", "http://127.0.0.1:9"), \
                self.assertLogs("bonecast-test", level="WARNING") as logs:
            feed.start(w)
            await asyncio.sleep(0.4)
            got = b"".join(os.read(r, 4096) for _ in range(3))
            await feed.stop()
        os.close(r)
        self.assertTrue(got.startswith(af.tiny_png() * 2))
        self.assertNotIn("SECRET-TOKEN", "\n".join(logs.output))


class UserGestureTests(unittest.IsolatedAsyncioTestCase):
    async def test_page_is_marked_as_touched_so_alert_videos_play(self):
        sent = []

        class Page:
            async def send(self, method, params=None, timeout=10):
                sent.append((method, params))
                return {}

        await af.grant_user_gesture(Page())
        self.assertEqual(sent, [("Runtime.evaluate", {"expression": "0", "userGesture": True})])

    async def test_a_dead_page_does_not_break_the_feed(self):
        class Page:
            async def send(self, method, params=None, timeout=10):
                raise ConnectionError("cdp closed")

        await af.grant_user_gesture(Page())


class AlertSettingsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.cfg = {}
        self.patches = [
            patch.object(Plugin, "_load_cfg", side_effect=lambda: self.cfg),
            patch.object(Plugin, "_save_cfg", side_effect=lambda c: None),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    async def test_saving_a_link_turns_alerts_on_without_exposing_it(self):
        r = await Plugin.set_alerts({"url": SECRET})
        self.assertTrue(r["ok"])
        self.assertEqual(self.cfg["alerts"], {"on": True, "url": SECRET})
        public = (await Plugin.get_config())["alerts"]
        self.assertEqual(public, {"on": True, "url_set": True,
                                  "host": "streamelements.com", "active": False})
        self.assertNotIn("SECRET-TOKEN", repr(await Plugin.get_config()))

    async def test_bad_link_is_refused_and_clearing_turns_alerts_off(self):
        self.assertEqual((await Plugin.set_alerts({"url": "http://x"}))["error"], "invalid_url")
        await Plugin.set_alerts({"url": SECRET})
        await Plugin.set_alerts({"on": False})
        self.assertFalse(self.cfg["alerts"]["on"])
        await Plugin.set_alerts({"url": ""})
        self.assertEqual(self.cfg["alerts"], {"on": False, "url": ""})
        self.assertFalse((await Plugin.set_alerts({"on": True}))["alerts"]["on"])


if __name__ == "__main__":
    unittest.main()


class AlertFfmpegCommandTests(unittest.IsolatedAsyncioTestCase):
    """La commande ffmpeg d'un live avec alertes (sans lancer quoi que ce soit)."""

    async def run_start(self, alerts_on, mic=None):
        cfg = {"custom": {"url": "rtmp://127.0.0.1/live", "key": "k"},
               "stream": {"encoder": "software", "webcam": False},
               "alerts": {"on": alerts_on, "url": SECRET}}
        seen = {}

        async def fake_exec(*args, **kw):
            seen["args"], seen["kw"] = list(args), kw
            raise OSError("stop here")

        P = Plugin
        mocks = [
            patch.object(P, "_load_cfg", side_effect=lambda: cfg),
            patch.object(P, "_save_cfg", side_effect=lambda c: None),
            patch("shutil.which", return_value="/usr/bin/ffmpeg"),
            patch.object(P, "_rtmps_available", return_value=False, new_callable=AsyncMockFactory),
            patch.object(P, "_gst_python_hint", return_value=None, new_callable=AsyncMockFactory),
            patch.object(P, "_steamcord_present", return_value=False),
            patch.object(P, "_default_monitor", return_value="game.monitor", new_callable=AsyncMockFactory),
            patch.object(P, "_capture_size", return_value=(1280, 800), new_callable=AsyncMockFactory),
            patch.object(P, "_x264_available", return_value=True, new_callable=AsyncMockFactory),
            patch.object(P, "_input_queue", return_value=["-thread_queue_size", "512"], new_callable=AsyncMockFactory),
            patch.object(P, "_default_source", return_value=mic, new_callable=AsyncMockFactory),
            patch.object(P, "_start_camera_feeder", new_callable=AsyncMockFactory),
            patch.object(P, "_stop_camera_feeder", new_callable=AsyncMockFactory),
            patch.object(P, "_audio_bridge_stop", new_callable=AsyncMockFactory),
            patch("asyncio.create_subprocess_exec", fake_exec),
        ]
        for m in mocks:
            m.start()
        try:
            r = await P._start_stream_unlocked(False, "custom")
        finally:
            for m in mocks:
                m.stop()
        return r, seen

    async def test_alerts_add_a_png_input_and_an_overlay(self):
        r, seen = await self.run_start(True)
        self.assertFalse(r["ok"])                       # arrêté avant ffmpeg, exprès
        args = seen["args"]
        pipe = next(a for a in args if a.startswith("pipe:") and a not in ("pipe:0", "pipe:1"))
        fd = int(pipe[5:])
        self.assertEqual(seen["kw"]["pass_fds"], (fd,))
        i = args.index(pipe)
        self.assertEqual(args[i - 1], "-i")
        opts = args[:i]
        for opt in ("-analyzeduration", "image2pipe", "png"):
            self.assertIn(opt, opts)
        # #29 : la couche d'alertes n'est pas datée à l'arrivée ni mise en file.
        last = opts[max(j for j, a in enumerate(opts[:-1]) if a == "-i") + 1:]
        self.assertNotIn("-use_wallclock_as_timestamps", last)
        self.assertNotIn("-thread_queue_size", last)
        graph = args[args.index("-filter_complex") + 1]
        self.assertIn("scale=w=iw:h=ih:eval=frame", graph)
        self.assertIn("overlay@bcalert=0:0:eof_action=pass:format=yuv420", graph)
        self.assertNotIn("SECRET-TOKEN", " ".join(args))
        self.assertNotIn("-use_wallclock_as_timestamps", args[:args.index("pipe:0")])
        self.assertIsNone(Plugin._alert_feed)            # rangé après l'échec
        with self.assertRaises(OSError):                 # les deux bouts sont fermés
            os.fstat(fd)

    async def test_without_alerts_the_command_is_unchanged(self):
        _, seen = await self.run_start(False)
        self.assertNotIn("image2pipe", seen["args"])
        self.assertEqual(seen["kw"].get("pass_fds"), ())
        graph = seen["args"][seen["args"].index("-filter_complex") + 1]
        self.assertNotIn("bcalert", graph)


def AsyncMockFactory(*a, **kw):
    from unittest.mock import AsyncMock
    return AsyncMock(*a, **kw)
