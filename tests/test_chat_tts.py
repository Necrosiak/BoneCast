"""Chat read aloud: what is read, what is skipped, and who can hear it (#37)."""
import asyncio
import hashlib
import importlib.util
import io
import json
import logging
import os
import sys
import tarfile
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))
sys.path.insert(0, str(ROOT / "defaults" / "twitch_overlay"))
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(ROOT)))
spec = importlib.util.spec_from_file_location("bonecast_main_tts_test", ROOT / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Plugin = module.Plugin
import chat_tts  # noqa: E402
import natural_voice as nv  # noqa: E402


class TextTests(unittest.TestCase):
    def test_spam_is_shortened(self):
        self.assertEqual(chat_tts.speakable("nooooooo go go go"), "noo go")
        self.assertEqual(chat_tts.speakable("1000000 points"), "1000000 points")
        self.assertEqual(chat_tts.speakable("look https://x.example/a?b=1 here"), "look here")
        self.assertEqual(chat_tts.speakable("join discord.gg/abc now"), "join now")
        self.assertEqual(chat_tts.speakable("😂😂😂 !!! ..."), "")
        self.assertLessEqual(len(chat_tts.speakable("abc def " * 80)), 160)

    def test_phonetic_codes_never_reach_the_voice(self):
        self.assertNotIn("[", chat_tts.speakable("[[h@l'oU]] hi"))

    def test_other_scripts_are_kept(self):
        for text in ("こんにちは", "Привет, мир", "déjà vu ?", "안녕하세요"):
            self.assertEqual(chat_tts.speakable(text), text)

    def test_names(self):
        self.assertEqual(chat_tts.speakable_name("cool_player_84213"), "cool player")

    def test_wav_header_is_removed(self):
        self.assertEqual(chat_tts.pcm(b"RIFF\xff\xff\xff\x7fWAVEfmt 0000data\xff\xff\xff\x7fabcd"), b"abcd")
        self.assertEqual(chat_tts.pcm(b""), b"")


class QueueTests(unittest.TestCase):
    def test_a_fast_chat_keeps_only_the_latest(self):
        q = chat_tts.Queue()
        for i in range(500):
            q.add(f"user{i}", "A", f"message {i}", 0)
        self.assertEqual([i["text"] for i in q.items], ["message 497", "message 498", "message 499"])

    def test_one_person_cannot_hold_the_voice(self):
        q = chat_tts.Queue()
        self.assertTrue(q.add("Bob", "Bob", "one", 0))
        self.assertFalse(q.add("bob", "Bob", "two", 5))
        self.assertTrue(q.add("bob", "Bob", "three", 11))

    def test_a_copied_message_is_read_once(self):
        q = chat_tts.Queue()
        self.assertTrue(q.add("a", "a", "Follow me", 0))
        self.assertFalse(q.add("b", "b", "FOLLOW ME", 30))
        self.assertTrue(q.add("c", "c", "follow me", 61))

    def test_commands_and_bots(self):
        q = chat_tts.Queue()
        self.assertFalse(q.add("a", "a", "!drop", 0))
        self.assertFalse(q.add("Nightbot", "Nightbot", "Hello", 0))

    def test_old_messages_are_skipped(self):
        q = chat_tts.Queue()
        q.add("a", "a", "old", 0)
        q.add("b", "b", "new", 15)
        self.assertEqual(q.next(25)["text"], "new")
        self.assertIsNone(q.next(25))

    def test_moderation(self):
        q = chat_tts.Queue()
        q.add("a", "a", "one", 0, "id1")
        q.add("b", "b", "two", 0, "id2")
        q.add("c", "c", "three", 0, "id3")
        q.remove(msg_id="id1")
        q.remove(login="B")
        self.assertEqual([i["login"] for i in q.items], ["c"])
        q.remove()
        self.assertFalse(q.items)

    def test_a_deleted_message_is_cut_while_it_is_spoken(self):
        r = chat_tts.Reader("")
        r.current = {"login": "bob", "id": "m1"}
        r.drop(None, "m2")
        self.assertFalse(r.player.cut.is_set())
        r.drop(None, "m1")
        self.assertTrue(r.player.cut.is_set())


class TwitchTests(unittest.TestCase):
    def test_lines(self):
        line = ("@display-name=Bob;emotes=25:0-4;id=m1 :bob!bob@bob.tmi.twitch.tv "
                "PRIVMSG #chan :Kappa nice catJAM : run")
        self.assertEqual(chat_tts.twitch_line(line, {"catJAM"}), ("say", "bob", "Bob", "nice : run", "m1"))
        self.assertEqual(chat_tts.twitch_line("@target-msg-id=m1 :tmi.twitch.tv CLEARMSG #chan :x"),
                         ("drop", None, "m1"))
        self.assertEqual(chat_tts.twitch_line("@a=b :tmi.twitch.tv CLEARCHAT #chan :bob"), ("drop", "bob", None))
        self.assertEqual(chat_tts.twitch_line(":tmi.twitch.tv CLEARCHAT #chan"), ("drop", None, None))
        self.assertEqual(chat_tts.twitch_line("@room-id=7 :tmi.twitch.tv ROOMSTATE #chan"), ("room", "7"))
        self.assertIsNone(chat_tts.twitch_line(":tmi.twitch.tv 001 justinfan1 :Welcome"))

    def test_a_message_cannot_pose_as_a_moderator(self):
        bob = "@id=m1 :bob!bob@bob.tmi.twitch.tv PRIVMSG #chan :hey CLEARCHAT #chan CLEARMSG #x"
        self.assertEqual(chat_tts.twitch_line(bob)[0], "say")
        resub = "@msg-id=resub :tmi.twitch.tv USERNOTICE #chan :hi CLEARCHAT #chan"
        self.assertIsNone(chat_tts.twitch_line(resub))


class LiveTests(unittest.TestCase):
    """When the voice runs. `bridge`: the live can leave it out."""

    def run_sync(self, tts, live="twitch", bridge=True, ready=True):
        cfg = {"channel": "chan", "youtube": {"channel_id": "UC1"}, "tts": tts}
        spawn = mock.AsyncMock(return_value=types.SimpleNamespace(returncode=None))
        with mock.patch.object(Plugin, "_load_cfg", return_value=cfg), \
                mock.patch.object(Plugin, "_live_platform", return_value=live), \
                mock.patch.object(Plugin, "_tts_ready", return_value=ready), \
                mock.patch.object(Plugin, "_tts_spawn", spawn), \
                mock.patch.object(Plugin, "_tts_proc", None), mock.patch.object(Plugin, "_tts_lock", None), \
                mock.patch.object(Plugin, "_ba_watch", object() if bridge else None):
            asyncio.run(Plugin._tts_sync())
        return spawn.call_args.args if spawn.called else None

    def test_off_by_default(self):
        self.assertIsNone(self.run_sync({}))
        self.assertFalse(Plugin._TTS_DEFAULTS["stream"])

    def test_a_new_install_does_nothing_until_asked(self):
        v = Plugin._tts_cfg({})
        self.assertEqual((v["on"], v["stream"], v["natural"]), (False, False, ""))
        self.assertIsNone(self.run_sync({"stream": True, "natural": "fr-siwis"}))   # only "on" starts it

    def test_reads_the_chat_of_the_live(self):
        self.assertEqual(self.run_sync({"on": True}), ("--twitch", "chan"))
        self.assertEqual(self.run_sync({"on": True}, "youtube"), ("--youtube", "UC1"))
        self.assertEqual(self.run_sync({"on": True}, "custom"), ("--twitch", "chan", "--youtube", "UC1"))
        self.assertIsNone(self.run_sync({"on": True}, None))

    def test_never_heard_by_viewers_without_consent(self):
        self.assertIsNone(self.run_sync({"on": True}, bridge=False))
        self.assertIsNotNone(self.run_sync({"on": True, "stream": True}, bridge=False))

    def test_no_engine(self):
        self.assertIsNone(self.run_sync({"on": True}, ready=False))

    def test_settings_are_bounded(self):
        v = Plugin._tts_cfg({"tts": {"gap": 0, "speed": 999, "volume": "x", "voice": "../x"}})
        self.assertEqual((v["gap"], v["speed"], v["volume"], v["voice"]), (1, 160, 80, "auto"))



class NaturalVoiceTests(unittest.TestCase):
    """Optional voices: downloaded on request, checked, and never in the way."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        for patch in (mock.patch.object(nv, "DIR", self.dir.name), mock.patch.object(nv, "supported", lambda: True)):
            patch.start()
            self.addCleanup(patch.stop)

    def archive(self, *names):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:bz2") as tar:
            for n in names:
                info = tarfile.TarInfo(n)
                info.size = 2
                tar.addfile(info, io.BytesIO(b"hi"))
        return buf.getvalue()

    def install(self, data, sha=None):
        sha = sha or hashlib.sha256(data).hexdigest()
        with mock.patch.object(nv, "ENGINE", ("engine", "e", len(data), sha)), \
                mock.patch.dict(nv.PACKAGES, {"fr_FR-siwis": ("v", len(data), sha)}), \
                mock.patch.object(nv.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(data)):
            nv.install("fr-siwis")
            self.assertTrue(nv.installed("fr-siwis"))
            nv.remove("fr-siwis")
            self.assertEqual(os.listdir(self.dir.name), [])         # the engine goes with the last voice

    def test_install_and_remove(self):
        self.install(self.archive("a/x.onnx", "a/tokens.txt", "a/espeak-ng-data/y.onnx"))

    def test_a_wrong_file_is_refused(self):
        with self.assertRaises(ValueError):
            self.install(self.archive("a/x.onnx"), "0" * 64)
        self.assertEqual(os.listdir(self.dir.name), [])

    def test_an_archive_cannot_write_elsewhere(self):
        out = Path(self.dir.name) / "out"
        out.mkdir()
        tgz = Path(self.dir.name) / "t"
        tgz.write_bytes(self.archive("../../evil.onnx", "/etc/tokens.txt", "a/run.sh"))
        nv.unpack(tgz, out)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["evil.onnx", "tokens.txt"])
        self.assertEqual(sorted(os.listdir(self.dir.name)), ["out", "t"])

    def test_every_voice_has_a_package_and_a_language(self):
        for lang, _name, pkg, _sid in nv.VOICES.values():
            self.assertIn(pkg, nv.PACKAGES)
            self.assertIn(lang, Plugin._UI_LOCALES)
        self.assertEqual([v["name"] for v in nv.catalog("fr")], ["Siwis", "Jessica", "Pierre"])
        self.assertEqual(nv.catalog("ja"), [])

    def test_clauses(self):
        self.assertEqual(nv.clauses("Bob: hi, 3.5 at 10:30 ?! ok…"),
                         [("Bob", ":"), ("hi", ","), ("3.5 at 10:30", "!"), ("ok", ".")])

    def reader(self, voice, free=9999):
        for patch in (mock.patch.object(nv, "installed", lambda v: True), mock.patch.object(nv, "Voice", voice),
                      mock.patch.object(nv, "free_mb", lambda: free),
                      mock.patch.object(chat_tts.os, "sched_setscheduler", lambda *a: None, create=True),
                      mock.patch.object(chat_tts.os, "SCHED_IDLE", 5, create=True),
                      mock.patch.object(chat_tts.os, "sched_param", lambda n: n, create=True),
                      mock.patch.object(chat_tts, "synth", lambda t, c: b"robot")):
            patch.start()
            self.addCleanup(patch.stop)
        return chat_tts.Reader("")

    def test_natural_voice_then_the_light_one_on_trouble(self):
        good = mock.Mock(**{"can_say.return_value": True, "synth.return_value": (b"human", chat_tts.RATE)})
        cfg = {"natural": "fr-siwis"}
        r = self.reader(lambda vid: good)
        self.assertEqual(r.synth("hi", {}), b"robot")                # not chosen
        self.assertEqual(r.synth("hi", cfg), b"human")
        good.synth.side_effect = RuntimeError("broken")
        self.assertEqual(r.synth("hi", cfg), b"robot")
        good.synth.side_effect = None
        self.assertEqual(r.synth("hi", cfg), b"robot")               # not tried again in this live

    def test_not_loaded_when_memory_is_short(self):
        load = mock.Mock()
        self.assertEqual(self.reader(load, free=300).synth("hi", {"natural": "fr-siwis"}), b"robot")
        load.assert_not_called()

    def test_a_busy_machine_does_not_stop_the_chat(self):
        gate = threading.Event()
        slow = mock.Mock(**{"can_say.return_value": True})
        slow.synth.side_effect = lambda *a: (gate.wait(5), (b"late", chat_tts.RATE))[1]
        r = self.reader(lambda vid: slow)
        r.natural.WAIT_S = r.natural.LOAD_S = 0.1
        self.assertEqual(r.synth("one", {"natural": "fr-siwis"}), b"robot")
        self.assertEqual(r.synth("two", {"natural": "fr-siwis"}), b"robot")
        gate.set()

    def test_a_voice_of_another_language_is_not_used(self):
        with mock.patch.object(Plugin, "_overlay_state_dir", return_value=self.dir.name):
            def written(tts):
                return json.loads(Path(Plugin._tts_write({"ui_locale": "fr", "tts": tts})).read_text())["natural"]
            self.assertEqual(written({"natural": "fr-pierre"}), "fr-pierre")
            self.assertEqual(written({"natural": "fr-pierre", "voice": "de"}), "")
            self.assertEqual(written({"natural": "../x"}), "")

    def test_no_download_during_a_live(self):
        spawn = mock.AsyncMock()
        with mock.patch.object(Plugin, "_live_platform", return_value="twitch"), \
                mock.patch.object(Plugin, "_tts_voice_cmd", spawn):
            self.assertEqual(asyncio.run(Plugin.download_tts_voice("fr-siwis"))["error"], "live")
        spawn.assert_not_called()


if __name__ == "__main__":
    unittest.main()
