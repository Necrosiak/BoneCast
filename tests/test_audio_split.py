"""Discord's voice must not reach the live through the game sound."""
import asyncio
import importlib.util
import logging
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))
sys.path.insert(0, str(ROOT / "defaults" / "twitch_overlay"))
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(ROOT)))
spec = importlib.util.spec_from_file_location("bonecast_main_split_test", ROOT / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Plugin = module.Plugin
import audio_split  # noqa: E402

GAME, DISC, REAL = "bonecast_game", "bonecast_discord", "alsa_output.hdmi"


class Graph:
    """Small stand-in for `pw-dump`."""

    def __init__(self):
        self.objs, self.next, self.port = [], 1, {}
        for name in (REAL, GAME, DISC):
            self.node(name, "Audio/Sink", "input", ("FL", "FR"))

    def node(self, name, media, way, channels, **props):
        nid = self.next
        self.next += 1
        self.objs.append({"id": nid, "type": "PipeWire:Interface:Node",
                          "info": {"props": {"node.name": name, "media.class": media, **props}}})
        for ch in channels:
            self.port[name, ch] = self.next
            self.objs.append({"id": self.next, "type": "PipeWire:Interface:Port", "info": {
                "direction": way, "props": {"node.id": nid, "audio.channel": ch}}})
            self.next += 1

    def owner(self, port):
        return next(o["info"]["props"]["node.id"] for o in self.objs if o["id"] == port)

    def link(self, a, ca, b, cb):
        o, i = self.port[a, ca], self.port[b, cb]
        self.objs.append({"id": self.next, "type": "PipeWire:Interface:Link", "info": {
            "output-node-id": self.owner(o), "output-port-id": o,
            "input-node-id": self.owner(i), "input-port-id": i}})
        self.next += 1
        return o, i

    def stream(self, name, to=REAL, channels=("FL", "FR"), **props):
        self.node(name, "Stream/Output/Audio", "output", channels, **props)
        for ch in channels:
            self.link(name, ch, to, ch if ch in ("FL", "FR") else "FL")

    def plan(self, only=""):
        return audio_split.plan(self.objs, GAME, DISC, only)

    def pairs(self, a, b):
        return {(self.port[a, c], self.port[b, c]) for c in ("FL", "FR")}


class PlanTests(unittest.TestCase):
    def test_discord_never_joins_the_game_sound(self):
        g = Graph()
        g.stream("game.exe")
        g.stream("vesktop-audio", **{"application.name": "vesktop"})
        wanted, have = g.plan()
        self.assertEqual(wanted, g.pairs("game.exe", GAME) | g.pairs("vesktop-audio", DISC))
        self.assertEqual(have, set())

    def test_the_chat_voice_joins_the_live_only_when_asked(self):
        g = Graph()
        g.stream("game.exe")
        g.stream("pacat", **{"media.name": "bonecast_tts"})
        args = (g.objs, GAME, DISC)
        self.assertEqual(audio_split.plan(*args)[0], g.pairs("game.exe", GAME))
        self.assertEqual(audio_split.plan(*args, REAL, True, True)[0],
                         g.pairs("game.exe", GAME) | g.pairs("pacat", GAME))

    def test_without_steamcord_discord_stays_with_the_game(self):
        g = Graph()
        g.stream("vesktop-audio", **{"application.name": "vesktop"})
        self.assertEqual(audio_split.plan(g.objs, GAME, DISC, "", False)[0], g.pairs("vesktop-audio", GAME))

    def test_links_already_there_are_reported(self):
        g = Graph()
        g.stream("game.exe")
        mine = {g.link("game.exe", c, GAME, c) for c in ("FL", "FR")}
        wanted, have = g.plan()
        self.assertEqual((wanted, have), (mine, mine))

    def test_a_loopback_of_our_sinks_is_not_counted_twice(self):
        g = Graph()
        g.node("steamcord_game", "Audio/Sink", "output", ("FL", "FR"))
        g.node("loop-in", "Stream/Input/Audio", "input", ("FL", "FR"), **{"node.link-group": "loop-1"})
        g.link("steamcord_game", "FL", "loop-in", "FL")
        g.stream("loop-out", **{"node.link-group": "loop-1"})
        g.stream("other-loop", **{"node.link-group": "loop-2"})
        self.assertEqual(g.plan()[0], g.pairs("other-loop", GAME))

    def test_a_chosen_output_keeps_only_what_plays_on_it(self):
        g = Graph()
        g.node("usb", "Audio/Sink", "input", ("FL", "FR"))
        g.node("steamcord_game", "Audio/Sink", "input", ("FL", "FR"))
        g.stream("music", to="usb")
        g.stream("game.exe")
        g.stream("moved", to="steamcord_game")
        self.assertEqual(g.plan(REAL)[0], g.pairs("game.exe", GAME) | g.pairs("moved", GAME))

    def test_mono_and_surround_channels(self):
        g = Graph()
        g.stream("mono", channels=("MONO",))
        g.stream("five", channels=("FL", "FC", "LFE", "RL"))
        fl, fr, p = g.port[GAME, "FL"], g.port[GAME, "FR"], g.port
        self.assertEqual(g.plan()[0], {(p["mono", "MONO"], fl), (p["mono", "MONO"], fr),
                                       (p["five", "FL"], fl), (p["five", "FC"], fl),
                                       (p["five", "FC"], fr), (p["five", "RL"], fl)})

    def test_without_the_virtual_outputs(self):
        self.assertIsNone(audio_split.plan([], GAME, DISC))


class SyncTests(unittest.TestCase):
    def test_links_are_added_and_removed(self):
        runs = []

        async def run(*args):
            runs.append(args)
            return 0, b"[]"
        split = types.SimpleNamespace(plan=lambda *a: ({(1, 2)}, {(3, 4)}))
        with mock.patch.object(Plugin, "_pw_run", side_effect=run), \
                mock.patch.object(module, "_load_audio_split", return_value=split):
            self.assertTrue(asyncio.run(Plugin._audio_bridge_sync()))
        self.assertEqual(runs[1:], [("pw-link", "1", "2"), ("pw-link", "-d", "3", "4")])

    def test_missing_tools_leave_the_live_usable(self):
        with mock.patch("shutil.which", return_value=None), \
                mock.patch.object(Plugin, "_audio_bridge_cleanup", mock.AsyncMock()):
            self.assertIsNone(asyncio.run(Plugin._audio_bridge_start()))


if __name__ == "__main__":
    unittest.main()
