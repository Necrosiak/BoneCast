"""Verify that both chat overlays receive the panel's selected language."""
import importlib.util
import json
import logging
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(ROOT)))
spec = importlib.util.spec_from_file_location("bonecast_main_locale", ROOT / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Plugin = module.Plugin


class UiLocaleTests(unittest.IsolatedAsyncioTestCase):
    async def test_panel_locale_reaches_both_overlays(self):
        cfg = {}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(Plugin, "_load_cfg", return_value=cfg),
            patch.object(Plugin, "_save_cfg"),
            patch.object(Plugin, "_overlay_state_dir", side_effect=lambda name: str(Path(tmp) / name)),
        ):
            for locale, expected in (("zh-CN", "zh-CN"), ("zh-TW", "zh-TW"),
                                     ("ja", "ja"), ("ko", "ko"), ("unknown", "en")):
                with self.subTest(locale=locale):
                    self.assertEqual((await Plugin.set_ui_locale(locale))["locale"], expected)
                    for platform in ("twitch", "youtube"):
                        state = json.loads((Path(tmp) / platform / "overlay_state.json").read_text())
                        self.assertEqual(state["lang"], expected)
