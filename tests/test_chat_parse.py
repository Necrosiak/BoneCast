"""#5: decoding of the Twitch chat for the WebKit-free (Cairo) overlay."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "defaults" / "twitch_overlay"))
import chat_parse as cp  # noqa: E402

PRIVMSG = ("@badges=subscriber/12;color=#FF4500;display-name=Viewer;emotes=25:6-10 "
           ":viewer!viewer@viewer.tmi.twitch.tv PRIVMSG #chan :hello Kappa pepeD")


class ChatParseTests(unittest.TestCase):
    def test_tags_and_message(self):
        tags = cp.parse_tags(PRIVMSG)
        self.assertEqual(tags["display-name"], "Viewer")
        self.assertEqual(tags["badges"], "subscriber/12")
        self.assertIsNone(cp.twitch_event(tags, PRIVMSG[PRIVMSG.index(" ") + 1:]))

    def test_native_and_third_party_emotes(self):
        parts = cp.text_parts("hello Kappa pepeD", "25:6-10", {"pepeD": "https://x/pepeD.gif"}, True)
        kinds = [(p[0], p[1] if p[0] == "t" else p[2]) for p in parts]
        self.assertIn(("i", "Kappa"), kinds)
        self.assertIn(("i", "pepeD"), kinds)
        self.assertEqual(parts[0], ("t", "hello", None, False))
        native = next(p for p in parts if p[0] == "i" and p[2] == "Kappa")
        self.assertIn("/emoticons/v2/25/", native[1])

    def test_third_party_emotes_can_be_turned_off(self):
        parts = cp.text_parts("pepeD", "", {"pepeD": "https://x/pepeD.gif"}, False)
        self.assertEqual(parts, [("t", "pepeD", None, False)])

    def test_emote_positions_are_codepoints_and_out_of_range_is_safe(self):
        parts = cp.text_parts("é Kappa", "25:2-6", {}, True)
        self.assertEqual([p[0] for p in parts], ["t", "t", "i"])
        self.assertEqual(cp.text_parts("hi", "25:9-12", {}, True), [("t", "hi", None, False)])

    def test_sub_raid_and_bits_events(self):
        sub = ("@msg-id=resub;system-msg=Viewer\\ssubscribed\\sfor\\s3\\smonths;display-name=Viewer "
               ":tmi.twitch.tv USERNOTICE #chan :great stream")
        tags = cp.parse_tags(sub)
        ev = cp.twitch_event(tags, sub[sub.index(" ") + 1:])
        self.assertEqual((ev["kind"], ev["head"], ev["text"]),
                         ("sub", "Viewer subscribed for 3 months", "great stream"))
        raid = "@msg-id=raid;system-msg=5\\sraiders :tmi.twitch.tv USERNOTICE #chan"
        ev = cp.twitch_event(cp.parse_tags(raid), raid[raid.index(" ") + 1:])
        self.assertEqual(ev["kind"], "raid")
        bits = "@bits=100;display-name=Fan :fan!fan@fan PRIVMSG #chan :cheer100 gg"
        ev = cp.twitch_event(cp.parse_tags(bits), bits[bits.index(" ") + 1:])
        self.assertEqual((ev["kind"], ev["head"]), ("bits", "Fan — 100 bits"))

    def test_community_gift_recipients_are_folded(self):
        line = ("@msg-id=subgift;msg-param-community-gift-id=123;system-msg=x "
                ":tmi.twitch.tv USERNOTICE #chan")
        self.assertIsNone(cp.twitch_event(cp.parse_tags(line), line[line.index(" ") + 1:]))

    def test_unexpected_emote_ids_and_urls_are_ignored(self):
        self.assertEqual(cp.text_parts("Kappa", "a.b?:0-4", {}, True), [("t", "Kappa", None, False)])
        self.assertEqual(cp.text_parts("bad", "", {"bad": "file:///etc/passwd"}, True),
                         [("t", "bad", None, False)])

    def test_overlay_texts_follow_the_language(self):
        self.assertEqual(cp.tr("fr", "connecting", ch="abc"), "Connexion au chat de #abc…")
        self.assertEqual(cp.tr("de", "emotes", n=3), "Emotes geladen: 3")
        self.assertEqual(cp.tr("xx", "yt_live"), "YouTube chat connected")
        self.assertEqual(cp.tr("zh-TW", "connecting", ch="abc"), "正在連線至 #abc 的聊天室…")
        self.assertEqual(cp.tr("ko", "emotes", n=3), "이모티콘 3개를 불러왔습니다")
        self.assertEqual(cp.tr("en", "follow"), "{name} is now following!")

    def test_every_language_has_every_text(self):
        keys = set(cp.I18N["en"])
        self.assertTrue({"zh-CN", "zh-TW", "ja", "ko"}.issubset(cp.I18N))
        for lang, table in cp.I18N.items():
            self.assertEqual(set(table), keys, lang)

    def test_full_height_bars(self):
        self.assertEqual(cp.box_rect("left", 1280, 800, 360, 460), (24, 24, 360, 752))
        self.assertEqual(cp.box_rect("right", 1280, 800, 360, 460), (896, 24, 360, 752))
        self.assertEqual(cp.box_rect("bl", 1280, 800, 360, 460), (24, 316, 360, 460))
        self.assertEqual(cp.box_rect("nope", 1280, 800, 360, 460), (896, 24, 360, 460))

    def test_colors(self):
        self.assertEqual(cp.hex_rgb("#FF0000"), (1.0, 0.0, 0.0))
        self.assertEqual(cp.hex_rgb("", (0.5, 0.5, 0.5)), (0.5, 0.5, 0.5))
        self.assertEqual(cp.hex_rgb("javascript:alert(1)", (0, 0, 0)), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
