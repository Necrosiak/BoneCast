"""#7: the webcam preview is drawn by the chat window when the chat is open."""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "defaults" / "twitch_overlay"))
from test_webcam import Plugin  # noqa: E402

with patch.dict(sys.modules, {"cairo": sys.modules.get("cairo") or Mock()}):
    import cam_view  # noqa: E402


class Proc:
    def __init__(self):
        self.returncode, self.gone = None, asyncio.Event()

    async def wait(self):
        await self.gone.wait()
        self.returncode = 0


class WindowChoiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.cfg = {"webcam": {"on": True, "preview": True}}
        self.start, self.stop = AsyncMock(), AsyncMock()
        for p in (patch.object(Plugin, "_load_cfg", side_effect=lambda: self.cfg),
                  patch.object(Plugin, "_cam_preview_dir", return_value=tmp.name),
                  patch.object(Plugin, "_start_cam_preview", self.start),
                  patch.object(Plugin, "_stop_cam_preview", self.stop),
                  patch.multiple(Plugin, _stream_proc=Mock(returncode=None), _overlay_proc=None,
                                 _cam_preview_size=(480, 270), _cam_lost=False)):
            p.start()
            self.addCleanup(p.stop)

    def visible(self):
        return json.loads((self.dir / "state.json").read_text())["visible"]

    async def apply(self):
        self.start.reset_mock()
        self.stop.reset_mock()
        await Plugin._apply_cam_preview(Plugin._webcam_cfg())

    async def test_own_window_without_the_chat(self):
        await self.apply()
        self.start.assert_awaited_once()
        self.assertTrue(self.visible())

    async def test_the_chat_takes_it_then_gives_it_back(self):
        chat = Plugin._overlay_proc = Proc()
        task = asyncio.create_task(Plugin._chat_takes_cam_preview(chat))
        await asyncio.sleep(0.01)
        self.start.assert_not_awaited()
        self.stop.assert_awaited_once()                 # no second window
        self.assertTrue(self.visible())                 # the chat draws it
        chat.gone.set()                                 # closed or crashed
        await task
        self.start.assert_awaited_once()

    async def test_hidden_in_the_chat_too(self):
        Plugin._overlay_proc = Proc()
        for change in ({"preview": False}, {"on": False}):
            self.cfg["webcam"] = {"on": True, "preview": True, **change}
            await self.apply()
            self.assertFalse(self.visible(), change)
        self.cfg["webcam"] = {"on": True, "preview": True}
        Plugin._cam_lost = True
        await self.apply()
        self.assertFalse(self.visible())
        self.start.assert_not_awaited()

    async def test_nothing_without_a_live(self):
        Plugin._stream_proc = None
        await self.apply()
        self.start.assert_not_awaited()
        self.assertFalse((self.dir / "state.json").exists())


class AttachedTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.w = Mock()
        self.w.get_allocated_width.return_value = 1280
        self.w.get_allocated_height.return_value = 800
        self.v = cam_view.Attached(tmp.name, self.w)

    def state(self, **kw):
        (self.dir / "state.json").write_text(json.dumps(
            {"w": 4, "h": 2, "pos": "br", "size": 25, "visible": True, "opacity": 0.8, **kw}))

    def test_idle_without_a_live(self):
        self.state()                                    # left by the previous live
        self.assertEqual(self.v.step(), cam_view.IDLE_MS)
        self.w.queue_draw.assert_not_called()
        self.v.on_draw(None, cr := Mock())
        self.assertEqual(cr.mock_calls, [])             # the chat is untouched

    def test_only_the_corner_is_redrawn(self):
        self.state()
        frame = self.dir / "frame.raw"
        frame.write_bytes(bytes(32))
        surf = Mock()
        surf.get_width.return_value, surf.get_height.return_value = 4, 2
        with patch.object(cam_view.cairo, "ImageSurface") as make:
            make.create_for_data.return_value = surf
            self.assertEqual(self.v.step(), cam_view.FAST_MS)
            self.w.queue_draw.assert_called_once()      # appears
            self.v.step()                               # same picture: nothing
            self.w.queue_draw_area.assert_not_called()
            st = os.stat(frame)
            os.utime(frame, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
            self.v.step()
            self.w.queue_draw_area.assert_called_once_with(940, 620, 320, 160)
            self.w.queue_draw.assert_called_once()

    def test_a_stuck_or_finished_live_hides_it(self):
        self.state()
        frame = self.dir / "frame.raw"
        frame.write_bytes(bytes(32))
        self.v.step()
        self.assertTrue(self.v.shown)
        os.utime(frame, (1, 1))
        self.assertEqual(self.v.step(), cam_view.IDLE_MS)
        self.assertFalse(self.v.shown)

    def test_a_drawing_error_restores_the_context(self):
        self.v.shown = True
        cr = Mock()
        with patch.object(self.v, "paint", side_effect=ValueError), self.assertRaises(ValueError):
            self.v.on_draw(None, cr)
        cr.restore.assert_called_once()


if __name__ == "__main__":
    unittest.main()
