"""Panneau de santé du live (BoneCast #16, idée et code de dreemur-e)."""
import asyncio
import importlib.util
import logging
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(ROOT)))
spec = importlib.util.spec_from_file_location("bonecast_main_health", ROOT / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Plugin = module.Plugin


def progress(frame, size, dup=0, drop=0, speed="1.00x"):
    return (f"frame={frame}\ndup_frames={dup}\ndrop_frames={drop}\n"
            f"total_size={size}\nspeed={speed}\nprogress=continue\n").encode()


class StreamHealthTests(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        Plugin._stream_proc = None
        Plugin._stream_health = None

    async def test_not_live(self):
        Plugin._stream_proc = None
        self.assertEqual(await Plugin.get_stream_health(), {"live": False})

    async def test_progress_gives_bitrate_and_frame_rate(self):
        reader = asyncio.StreamReader()
        clock = iter([100.0, 102.0, 104.0, 104.0, 104.0])
        with patch.object(module, "time", side_effect=lambda: next(clock, 104.0)), \
                patch.object(Plugin, "_stream_proc", MagicMock(pid=None, returncode=None)):
            reader.feed_data(progress(0, 0))
            reader.feed_data(progress(120, 1_500_000, dup=2))   # 2 s : 60 im/s, 6000 kb/s
            reader.feed_eof()
            await Plugin._watch_progress(reader)
        h = Plugin._stream_health
        self.assertAlmostEqual(h["fps"], 60.0)
        self.assertAlmostEqual(h["kbps"], 6000.0)
        self.assertEqual(h["dups"], 2)

    async def test_health_while_live(self):
        Plugin._stream_proc = MagicMock(pid=4242, returncode=None)
        Plugin._stream_started = module.time() - 65
        Plugin._stream_enc = "vaapi"
        Plugin._stream_target = {"bitrate": 6000, "audio_bitrate": 160, "fps": 60}
        Plugin._stream_health = {"fps": 59.9, "kbps": 5900.0, "drop": 0.0, "drops": 0,
                                 "dup": 0.0, "dups": 3, "speed": 1.0, "cpu": 40.0,
                                 "at": module.time()}
        with patch.object(Plugin, "_audio_health", AsyncMock(return_value={"game": True})), \
                patch.object(Plugin, "_gpu_busy", return_value=55.0):
            h = await Plugin.get_stream_health()
        self.assertTrue(h["live"])
        self.assertFalse(h["stale"])
        self.assertEqual((h["fps_target"], h["kbps_target"], h["gpu"]), (60, 6000, 55.0))
        self.assertGreaterEqual(h["uptime"], 65)

    def test_cpu_ticks_of_missing_process(self):
        self.assertIsNone(Plugin._proc_cpu_ticks(None))
        self.assertIsNone(Plugin._proc_cpu_ticks(2 ** 22 + 7))


if __name__ == "__main__":
    unittest.main()
