"""Crop to 16:9: a frame taller than 16:9 loses equal top and bottom rows
(1280x800 -> 1280x720); a 16:9 or wider frame is left alone."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_brb_scenes import load  # noqa: E402


class Crop169Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.gc = load()
        except Exception as e:
            raise unittest.SkipTest(f"gst_camera not importable here: {e!r}")

    def test_deck_16_10_loses_40_rows_top_and_bottom(self):
        self.assertEqual(self.gc.crop_16_9_margins(1280, 800), (40, 40))

    def test_1920x1200_loses_60_rows_top_and_bottom(self):
        self.assertEqual(self.gc.crop_16_9_margins(1920, 1200), (60, 60))

    def test_4_3_is_cropped_top_and_bottom_only(self):
        top, bottom = self.gc.crop_16_9_margins(1024, 768)
        self.assertEqual(top + bottom, 768 - 576)
        self.assertEqual(top, bottom)

    def test_16_9_is_left_alone(self):
        self.assertEqual(self.gc.crop_16_9_margins(1280, 720), (0, 0))
        self.assertEqual(self.gc.crop_16_9_margins(1920, 1080), (0, 0))

    def test_wider_than_16_9_is_left_alone(self):
        self.assertEqual(self.gc.crop_16_9_margins(2560, 1080), (0, 0))

    def test_almost_16_9_screens_are_left_alone(self):
        for size in ((1360, 768), (1366, 768), (1600, 900), (3840, 2160)):
            self.assertEqual(self.gc.crop_16_9_margins(*size), (0, 0), size)

    def test_kept_height_is_even_and_crop_is_centered(self):
        top, bottom = self.gc.crop_16_9_margins(1280, 801)
        self.assertEqual((801 - top - bottom) % 2, 0)
        self.assertLessEqual(abs(top - bottom), 1)

    def test_off_by_default(self):
        self.assertFalse(self.gc.CROP_16_9)


class Crop169OutputSizeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import importlib.util
        import logging
        import types
        root = Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(root / "defaults"))
        sys.modules.setdefault("decky", types.SimpleNamespace(
            logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(root)))
        spec = importlib.util.spec_from_file_location("bonecast_main_crop", root / "main.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        cls.Plugin = module.Plugin

    def test_default_is_off(self):
        self.assertIs(self.Plugin._STREAM_DEFAULTS["crop_16_9"], False)

    def test_800p_output_becomes_720p(self):
        self.assertEqual(self.Plugin._crop_16_9_size((1280, 800)), (1280, 720))

    def test_16_9_and_wider_outputs_keep_their_size(self):
        for size in ((1280, 720), (1920, 1080), (2560, 1080)):
            self.assertEqual(self.Plugin._crop_16_9_size(size), size)

    def test_source_placeholder_is_untouched(self):
        self.assertEqual(self.Plugin._crop_16_9_size((0, 0)), (0, 0))

    def test_output_matches_the_feeder_crop(self):
        gc = load()
        for size in ((1280, 800), (1920, 1200), (1728, 1080), (1024, 768), (1280, 801),
                     (1360, 768), (1920, 1080), (1280, 728), (3440, 1440)):
            top, bottom = gc.crop_16_9_margins(*size)
            self.assertEqual(self.Plugin._crop_16_9_size(size),
                             (size[0], size[1] - top - bottom), size)


if __name__ == "__main__":
    unittest.main()
