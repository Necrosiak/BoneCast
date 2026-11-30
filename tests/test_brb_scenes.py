"""#15: the pause screen lives in ~/BoneCast/scenes/brb; the old folder is moved there."""
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))


def load():
    gi = types.ModuleType("gi")
    gi.require_version = lambda *a: None
    repo = types.ModuleType("gi.repository")
    repo.Gst = types.SimpleNamespace(init=lambda *a: None)
    repo.GLib = types.SimpleNamespace()
    with mock.patch.dict(sys.modules, {"gi": gi, "gi.repository": repo}):
        import importlib
        return importlib.import_module("gst_camera")


class BrbSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.gc = load()
        except Exception as e:  # gst_camera needs its runtime to import
            raise unittest.SkipTest(f"gst_camera not importable here: {e!r}")

    def test_paths(self):
        self.assertTrue(self.gc.BRB_DIR.endswith(os.path.join("BoneCast", "scenes", "brb")))

    def test_old_folder_is_moved_without_overwriting(self):
        with tempfile.TemporaryDirectory() as d:
            old, new = os.path.join(d, "BoneCast-BRB"), os.path.join(d, "BoneCast", "scenes", "brb")
            os.makedirs(old)
            for n in ("brb.png", "brb.mp4", "README.txt"):
                Path(old, n).write_text(n)
            os.makedirs(new)
            Path(new, "brb.mp4").write_text("newer")
            self.gc.migrate_old_brb_dir(old, new)
            self.assertEqual(Path(new, "brb.png").read_text(), "brb.png")
            self.assertEqual(Path(new, "brb.mp4").read_text(), "newer")   # not overwritten
            self.assertTrue(Path(old, "brb.mp4").exists())                # kept, not lost
            self.assertTrue(os.path.isdir(old))

    def test_emptied_old_folder_is_removed(self):
        with tempfile.TemporaryDirectory() as d:
            old, new = os.path.join(d, "BoneCast-BRB"), os.path.join(d, "BoneCast", "scenes", "brb")
            os.makedirs(old)
            Path(old, "brb.gif").write_text("x")
            Path(old, "README.txt").write_text("ours")
            self.gc.migrate_old_brb_dir(old, new)
            self.assertFalse(os.path.exists(old))
            self.assertTrue(Path(new, "brb.gif").exists())


if __name__ == "__main__":
    unittest.main()
