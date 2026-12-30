"""#40: gamescope 3.17.2 draws the overlays in its capture, so BoneCast asks for the game alone."""
import os
import struct
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "defaults" / "twitch_overlay"))
import game_capture as gc  # noqa: E402
from test_brb_scenes import load  # noqa: E402


class Request(unittest.TestCase):
    def test_the_request_names_the_application(self):
        for app in (0, 769, 413091, 4294967295):
            raw = gc.format_request(app)
            self.assertEqual(len(raw) % 8, 0)
            found = gc.read_format(raw)
            self.assertEqual(struct.unpack("<q", found[gc.F_FOCUS_APPID])[0], app)
            self.assertEqual(struct.unpack("<I", found[gc.F_FORMAT])[0], gc.BGRX)
            self.assertEqual(struct.unpack("<II", found[gc.F_SIZE]), (1280, 720))

    def test_only_where_the_overlays_would_show(self):
        line = "[gamescope] [Info]  console: gamescope version {} (gcc 16.2.1)"
        with mock.patch.dict(os.environ):
            os.environ.pop("BONECAST_GAME_ONLY", None)
            for version, expected in (("3.17.0-ogc1+", False), ("3.17.1", False), ("3.17.2", True),
                                      ("3.17.4-2", True), ("3.18", True), ("4.0.0", True), ("3.16.28", False)):
                self.assertIs(gc.overlays_in_capture(line.format(version)), expected, version)
            self.assertFalse(gc.overlays_in_capture("command not found"))
            os.environ["BONECAST_GAME_ONLY"] = "1"
            self.assertTrue(gc.overlays_in_capture(line.format("3.16.0")))
            os.environ["BONECAST_GAME_ONLY"] = "0"
            self.assertFalse(gc.overlays_in_capture(line.format("3.17.4")))
            del os.environ["BONECAST_GAME_ONLY"]
            with mock.patch.object(gc.subprocess, "run", side_effect=OSError):
                self.assertFalse(gc.overlays_in_capture())


class Feeder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.g = load()
        except Exception as e:
            raise unittest.SkipTest(f"gst_camera not importable here: {e!r}")

    def strategies(self, on):
        with mock.patch.dict(self.g.GAME, on=on), mock.patch.object(self.g, "find_x_display", return_value=":0"):
            return [s[0] for s in self.g.pick_strategies("57")]

    def test_game_alone_first_then_the_old_ways(self):
        self.assertEqual(self.strategies(True), ["game", "pipewire", "pipewire", "ximagesrc"])
        self.assertEqual(self.strategies(False), ["pipewire", "pipewire", "ximagesrc"])

    def test_pictures_go_to_the_pipeline_and_never_pile_up(self):
        g, sent, props = self.g, [], {"current-level-bytes": 0}
        src = types.SimpleNamespace(set_property=props.__setitem__, get_property=props.get,
                                    emit=lambda _name, buffer: sent.append(buffer))
        made = {}

        class Capture:
            def __init__(self, target, app, on_frame, *rest):
                made.update(target=target, app=app, on_frame=on_frame, shown=[])

            def show(self, app):
                made["shown"].append(app)

        fake = types.SimpleNamespace(Buffer=types.SimpleNamespace(new_wrapped=lambda data: data),
                                     Caps=types.SimpleNamespace(from_string=str))
        with mock.patch.object(g, "Gst", fake), mock.patch.object(g.game_capture, "GameCapture", Capture), \
                mock.patch.dict(g.NODE_SERIAL, {"57": 1234}), mock.patch.dict(g.GAME, on=True, app=42), \
                mock.patch.dict(g.CUR):
            g.open_game_capture(types.SimpleNamespace(get_by_name=lambda _n: src), "57", None)
            self.assertEqual((made["target"], made["app"], made["shown"]), (1234, 42, [42]))
            made["on_frame"](b"abcdefgh" * 2, 2, 2, 8)
            self.assertIn("width=2,height=2", props["caps"])
            made["on_frame"](b"abcdefgh----" * 2, 2, 2, 12)      # padded lines
            self.assertEqual(sent, [b"abcdefgh" * 2] * 2)
            props["current-level-bytes"] = 32
            made["on_frame"](b"abcdefgh" * 2, 2, 2, 8)
            self.assertEqual(len(sent), 2)


if __name__ == "__main__":
    unittest.main()
