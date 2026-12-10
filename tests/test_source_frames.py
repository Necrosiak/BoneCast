"""#16: during a game switch the Deck capture sent a few frames of the game
tiled side by side. A frame whose real size does not match the format the
source announced is read with the wrong line stride, which gives that pattern.
Such frames are dropped instead of going on air."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_brb_scenes import load  # noqa: E402

FULL = (1280, 800, 1280 * 800 * 4)


class SourceFrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.gc = load()
        except Exception as e:
            raise unittest.SkipTest(f"gst_camera not importable here: {e!r}")

    def test_matching_frame_is_kept(self):
        self.assertIsNone(self.gc.source_frame_problem(FULL, FULL[2], (1280, 800)))
        self.assertIsNone(self.gc.source_frame_problem(FULL, FULL[2], None))

    def test_padded_frame_is_kept(self):
        # a larger buffer (padded lines) still holds the whole picture
        self.assertIsNone(self.gc.source_frame_problem(FULL, FULL[2] + 4096, None))

    def test_smaller_frame_than_announced_is_dropped(self):
        why = self.gc.source_frame_problem(FULL, 640 * 400 * 4, None)
        self.assertIn("1280x800", why)

    def test_frame_with_other_dimensions_is_dropped(self):
        why = self.gc.source_frame_problem(FULL, FULL[2], (640, 400))
        self.assertIn("640x400", why)

    def test_corrupted_frame_is_dropped(self):
        self.assertTrue(self.gc.source_frame_problem(FULL, FULL[2], None, corrupted=True))

    # Game switch (dreemur-e's analysis): gamescope changes BGRx <-> NV12 with
    # no new caps and the same 1280x800 metadata, so the size must be checked
    # even when the metadata is there.
    def test_nv12_frame_while_bgrx_is_announced_is_dropped(self):
        nv12 = 1280 * 800 * 3 // 2
        self.assertTrue(self.gc.source_frame_problem(FULL, nv12, (1280, 800)))

    def test_bgrx_frame_while_nv12_is_announced_is_dropped(self):
        nv12 = (1280, 800, 1280 * 800 * 3 // 2)
        why = self.gc.source_frame_problem(nv12, FULL[2], (1280, 800))
        self.assertIn("format", why)

    def test_padded_frame_with_metadata_is_kept(self):
        padded = 1280 * 4 * 800 + 256 * 800      # lines aligned on a wider stride
        self.assertIsNone(self.gc.source_frame_problem(FULL, padded, (1280, 800)))

    def test_unknown_format_keeps_the_frame(self):
        self.assertIsNone(self.gc.source_frame_problem(None, 12, None))


if __name__ == "__main__":
    unittest.main()
