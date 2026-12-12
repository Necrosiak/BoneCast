"""#17: with the webcam, ffmpeg reads the game pipe in bursts. In --steady mode
each tick must send the frame captured at that tick's time, not the latest
frame at write time, or a burst sends the same frame several times."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_brb_scenes import load  # noqa: E402


class SteadyFrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.gc = load()
        except Exception as e:
            raise unittest.SkipTest(f"gst_camera not importable here: {e!r}")

    def test_burst_after_a_blocked_write_sends_distinct_frames(self):
        ring = []
        for i in range(10):                    # game captured at ~38 fps
            self.gc.keep_recent(ring, 10.0 + i * 0.026, f"f{i}", gap=0.025)
        # writes blocked ~100 ms, then three ticks are written at once
        ticks = [10.0 + k / 30 for k in range(1, 6)]
        sent = [self.gc.frame_at(ring, t, "black") for t in ticks]
        self.assertEqual(len(set(sent)), len(sent))
        self.assertEqual(sent[0], "f1")        # captured at 10.026 <= 10.033

    def test_catches_up_after_a_long_ffmpeg_pause(self):
        # #29: a 1.2-14 s pause at the start of a live used to leave the game
        # behind the webcam for good (the catch-up stopped at 1 s).
        self.assertTrue(self.gc.catch_up(-0.5, True))
        self.assertTrue(self.gc.catch_up(-2.7, True))
        self.assertTrue(self.gc.catch_up(-14.0, True))
        self.assertFalse(self.gc.catch_up(-self.gc.STEADY_CATCHUP_MAX - 1, True))

    def test_no_burst_without_steady_timing(self):
        self.assertFalse(self.gc.catch_up(-0.5, False))

    def test_old_frames_are_dropped_but_one_is_always_kept(self):
        ring = []
        self.gc.keep_recent(ring, 0.0, "a")
        self.gc.keep_recent(ring, 5.0, "b")
        self.assertEqual([f for _, f in ring], ["b"])

    def test_tick_older_than_the_reserve_uses_the_oldest_frame(self):
        ring = []
        self.gc.keep_recent(ring, 2.0, "x")
        self.gc.keep_recent(ring, 2.1, "y")
        self.assertEqual(self.gc.frame_at(ring, 1.0, "black"), "x")
        self.assertEqual(self.gc.frame_at(ring, 3.0, "black"), "y")

    def test_target_keeps_the_startup_lag_and_smooths_bursts(self):
        # ffmpeg reads 0.5 s behind the schedule (the sound is aligned on that),
        # in bursts: blocked 100 ms, then 3 frames at once.
        target = self.gc.SteadyTarget(60)
        ring, sent, targets = [], [], []
        cap = 0.0
        now = 0.0
        for k in range(150):
            due = k / 30
            if k % 3 == 0:
                now = due + 0.5 + 0.1             # end of a blocked write
            else:
                now += 0.001                       # burst: written at once
            while cap <= now:                      # game captured at 45 fps
                self.gc.keep_recent(ring, cap, f"c{round(cap * 45)}")
                cap += 1 / 45
            t = target(now, due)
            targets.append(t)
            sent.append(self.gc.frame_at(ring, t, "black"))
            self.assertLessEqual(t, now + 1e-9)    # never ahead of the capture
        last = sent[60:]
        self.assertEqual(len(set(last)), len(last))           # no duplicates
        offsets = [t - k / 30 for k, t in enumerate(targets)][60:]
        self.assertLess(max(offsets) - min(offsets), 1e-6)    # regular spacing
        self.assertGreater(min(offsets), 0.45)                # sound stays aligned
        self.assertLessEqual(len(ring), 0.4 * 60 + 2)         # memory bound

    def test_captures_too_close_to_the_last_kept_one_are_skipped(self):
        ring = []
        for t, f in ((1.0, "a"), (1.01, "b"), (1.03, "c")):
            self.gc.keep_recent(ring, t, f, gap=0.025)
        self.assertEqual(ring, [(1.0, "a"), (1.03, "c")])

    def test_capture_time_follows_gstreamer_timestamps_not_arrival(self):
        self.gc._PTS0.clear()
        a = self.gc.capture_time(1_000_000_000, now=50.0)
        b = self.gc.capture_time(1_022_000_000, now=50.044)   # arrived late, in a pair
        self.assertAlmostEqual(b - a, 0.022, places=6)
        self.assertEqual(self.gc.capture_time(None, now=7.0), 7.0)
        self.assertEqual(self.gc.capture_time(2 ** 64 - 1, now=8.0), 8.0)
        self.assertEqual(self.gc.capture_time(9_000_000_000, now=60.0), 60.0)   # jump: resync

    def test_empty_reserve_falls_back(self):
        self.assertEqual(self.gc.frame_at([], 1.0, "black"), "black")


if __name__ == "__main__":
    unittest.main()
