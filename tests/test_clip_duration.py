"""Durée des clips Twitch réglable (BoneCast #30)."""
import importlib.util
import logging
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(ROOT)))
spec = importlib.util.spec_from_file_location("bonecast_main_clip", ROOT / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Plugin = module.Plugin


class ClipDurationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.cfg = {"oauth": {"user_id": "42"}}
        self.api = AsyncMock(return_value=(202, {"data": [{"id": "abc", "edit_url": "u"}]}))
        self.patches = [
            patch.object(Plugin, "_load_cfg", side_effect=lambda: self.cfg),
            patch.object(Plugin, "_save_cfg", side_effect=lambda c: None),
            patch.object(Plugin, "_api", self.api),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    async def test_default_clip_keeps_twitch_default_of_30_seconds(self):
        r = await Plugin.create_clip()
        self.assertTrue(r["ok"])
        self.assertEqual(self.api.call_args.kwargs["params"],
                         {"broadcaster_id": "42", "duration": "30"})

    async def test_chosen_duration_is_sent_to_twitch(self):
        self.assertEqual(await Plugin.set_clip_duration(60), {"ok": True, "clip_duration": 60})
        await Plugin.create_clip()
        self.assertEqual(self.api.call_args.kwargs["params"]["duration"], "60")
        self.assertEqual((await Plugin.get_config())["clip_duration"], 60)

    async def test_invalid_durations_are_refused_and_ignored(self):
        for bad in (0, 10, 90, "abc", None):
            self.assertFalse((await Plugin.set_clip_duration(bad))["ok"])
        self.cfg["clip_duration"] = 999            # config abîmée à la main
        await Plugin.create_clip()
        self.assertEqual(self.api.call_args.kwargs["params"]["duration"], "30")


if __name__ == "__main__":
    unittest.main()
