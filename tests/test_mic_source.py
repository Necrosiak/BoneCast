"""The "add microphone" option must capture a real microphone, not a virtual source."""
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
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=logging.getLogger("bonecast-test"), DECKY_PLUGIN_DIR=str(ROOT)))
spec = importlib.util.spec_from_file_location("bonecast_main_mic_test", ROOT / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Plugin = module.Plugin

WAVE = "alsa_input.usb-Elgato_Systems_Elgato_Wave_3-00.mono-fallback"


class MicSourceTests(unittest.TestCase):
    def test_real_default_is_kept(self):
        self.assertEqual(Plugin._pick_mic(WAVE, ["steamcord_silence_mic", WAVE]), WAVE)

    def test_steamcord_silent_mic_falls_back_to_the_real_microphone(self):
        names = ["steamcord_silence_mic", "alsa_output.pci-0000_01_00.1.hdmi-stereo.monitor", WAVE]
        self.assertEqual(Plugin._pick_mic("steamcord_silence_mic", names), WAVE)

    def test_monitor_default_falls_back_to_the_real_microphone(self):
        self.assertEqual(Plugin._pick_mic("alsa_output.x.monitor", ["alsa_output.x.monitor", WAVE]), WAVE)

    def test_no_real_microphone_gives_none(self):
        self.assertIsNone(Plugin._pick_mic("steamcord_silence_mic",
                                           ["steamcord_silence_mic", "alsa_output.x.monitor"]))


USB = "alsa_input.usb-Webcam.analog-stereo"
SOURCES = f"""Source #51
\tState: IDLE
\tName: alsa_output.hdmi.monitor
\tDescription: Monitor of Stéréo numérique
\tProperties:
\t\tdevice.description = "x"
Source #60
\tName: {WAVE}
\tDescription: Micro d'Élodie: USB
Source #61
\tName: {USB}
\tDescription: (null)
Source #62
\tName: steamcord_silence_mic
\tDescription: Steamcord-Silence-Mic
"""


class DeviceChoiceTests(unittest.TestCase):
    """#33: choose the microphone, and test it."""

    def run_with(self, coro, default=WAVE, **patches):
        async def pactl(*args, want_json=False):
            return SOURCES if args == ("list", "sources") else ""
        with mock.patch.object(Plugin, "_pactl", side_effect=pactl) as p, \
                mock.patch.object(Plugin, "_pactl_default", mock.AsyncMock(return_value=default)):
            return asyncio.run(coro()), p

    def test_devices_keep_accents_and_hide_virtual_sources(self):
        res, _ = self.run_with(Plugin.get_audio_devices)
        self.assertEqual(res["mics"], [{"id": WAVE, "name": "Micro d'Élodie: USB"}, {"id": USB, "name": USB}])
        self.assertEqual(res["auto_mic"], "Micro d'Élodie: USB")

    def test_chosen_microphone_is_used_and_falls_back_when_unplugged(self):
        self.assertEqual(self.run_with(lambda: Plugin._default_source(USB))[0], USB)
        self.assertEqual(self.run_with(lambda: Plugin._default_source("alsa_input.gone"))[0], WAVE)

    def test_changing_the_microphone_during_a_live_moves_the_capture(self):
        cfg = {"stream": {**Plugin._STREAM_DEFAULTS, "mic": True}}
        with mock.patch.object(Plugin, "_load_cfg", return_value=cfg), \
                mock.patch.object(Plugin, "_save_cfg"), mock.patch.object(Plugin, "_mic_so_idx", 77):
            _, p = self.run_with(lambda: Plugin.set_stream_settings({"mic_device": USB}))
            self.assertIn(mock.call("move-source-output", "77", USB), p.call_args_list)
            _, p = self.run_with(lambda: Plugin.set_stream_settings({"mic_device": USB, "fps": 60}))
            self.assertNotIn("move-source-output", [c.args[0] for c in p.call_args_list])

    def test_the_test_is_refused_during_a_live_and_without_microphone(self):
        with mock.patch.object(Plugin, "_stream_proc", types.SimpleNamespace(returncode=None)):
            self.assertEqual(asyncio.run(Plugin.mic_test_record())["error"], "live")
        with mock.patch.object(Plugin, "_load_cfg", return_value={}), \
                mock.patch.object(Plugin, "_default_source", mock.AsyncMock(return_value="")):
            self.assertEqual(asyncio.run(Plugin.mic_test_record())["error"], "no_mic")
        self.assertFalse(Plugin._mic_test_busy)

    def test_verdicts(self):
        self.assertEqual([Plugin._mic_verdict(v) for v in (None, -90, -40, -12, 0)],
                         ["none", "none", "low", "ok", "high"])
        self.assertEqual(Plugin._peak_db(b""), None)
        self.assertEqual(round(Plugin._peak_db(b"\x00\x40\x00\x00")), -6)


if __name__ == "__main__":
    unittest.main()
