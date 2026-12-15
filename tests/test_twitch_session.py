"""Twitch session: one refresh at a time, and an expired session is reported."""
import asyncio
import importlib.util
import logging
import sys
import types
import unittest
from pathlib import Path
from time import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(ROOT)))
spec = importlib.util.spec_from_file_location("bonecast_main_session", ROOT / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Plugin = module.Plugin


class TwitchSessionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.cfg = {"key": "k", "oauth": {"access_token": "old", "refresh_token": "r1", "expires_at": 0}}
        self.refreshes = 0
        self.answer = (200, {"access_token": "new", "refresh_token": "r2", "expires_in": 14000})
        Plugin._tw_refresh_lock = None

        async def http(method, url, **kw):
            if url.endswith("/token"):
                self.refreshes += 1
                await asyncio.sleep(0.01)
                if isinstance(self.answer, Exception):
                    raise self.answer
                return self.answer
            if url.endswith("/validate"):
                return 200, {"user_id": "42", "login": "me", "scopes": []}
            return 200, {"data": []}

        for p in (patch.object(Plugin, "_load_cfg", side_effect=lambda: self.cfg),
                  patch.object(Plugin, "_save_cfg", side_effect=lambda c: None),
                  patch.object(Plugin, "_http", side_effect=http)):
            p.start()
            self.addCleanup(p.stop)

    async def test_simultaneous_calls_refresh_only_once(self):
        tokens = await asyncio.wait_for(asyncio.gather(*(Plugin._bearer() for _ in range(4))), 5)
        self.assertEqual(tokens, ["new"] * 4)
        self.assertEqual(self.refreshes, 1)
        self.assertEqual(self.cfg["oauth"]["refresh_token"], "r2")

    async def test_a_refused_refresh_is_reported_and_not_repeated(self):
        self.answer = (400, {"message": "Invalid refresh token"})
        self.assertEqual(await Plugin.twitch_session(), {"expired": True})
        self.assertEqual(await Plugin.twitch_session(), {"expired": True})
        self.assertEqual(self.refreshes, 1)
        self.assertEqual(self.cfg["key"], "k")        # going live still has its key

    async def test_a_network_or_server_problem_is_not_an_expired_session(self):
        self.answer = (503, {})
        self.assertEqual(await Plugin.twitch_session(), {"expired": False})
        self.answer = OSError("offline")
        self.assertEqual(await Plugin.twitch_session(), {"expired": False})

    async def test_logging_in_again_clears_the_flag(self):
        self.cfg["oauth"]["expired"] = True
        await Plugin._store_tokens(self.answer[1])
        self.assertEqual(await Plugin.twitch_session(), {"expired": False})

    async def test_a_valid_or_missing_session_makes_no_request(self):
        self.cfg["oauth"]["expires_at"] = time() + 3600
        self.assertEqual(await Plugin._bearer(), "old")
        self.cfg = {}
        self.assertEqual(await Plugin.twitch_session(), {"expired": False})
        self.assertEqual(self.refreshes, 0)


if __name__ == "__main__":
    unittest.main()
