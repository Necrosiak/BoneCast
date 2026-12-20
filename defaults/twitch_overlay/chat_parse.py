"""Décodage du chat Twitch pour le rendu Cairo (BoneCast #5).

Aucune dépendance graphique : testable en CI. Mêmes règles que chat.html.
"""
import json
import os
import re
import urllib.request

UA = "Mozilla/5.0 BoneCast"

EV_COLORS = {"follow": "#00c8af", "sub": "#9146ff", "gift": "#9146ff", "raid": "#ff7a45",
             "bits": "#ffca28", "superchat": "#ffca28", "sticker": "#ffca28", "member": "#2ba640"}
TW_SUBS = {"sub": "sub", "resub": "sub", "subgift": "gift", "submysterygift": "gift",
           "giftpaidupgrade": "sub", "primepaidupgrade": "sub", "anongiftpaidupgrade": "sub",
           "standardpayforward": "gift", "communitypayforward": "gift", "raid": "raid"}
YT_COLORS = {"owner": "#ffd600", "moderator": "#5e84f1", "member": "#2ba640", "verified": "#aaaaaa"}
DEFAULTS = {"outline": 0, "opacity": 62, "fontSize": 13, "width": 360, "height": 460, "pos": "tr",
            "badges": True, "thirdParty": True, "border": True, "lang": "en"}
POSITIONS = ("tl", "tr", "bl", "br", "left", "right")   # left/right = barre pleine hauteur (#14)

try:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "overlay_i18n.json"),
              encoding="utf-8") as _f:
        I18N = json.load(_f)
except Exception:
    I18N = {}


def tr(lang, key, **kw):
    """Texte de l'overlay dans la langue du QAM (#14), anglais à défaut."""
    table = I18N.get(lang) or I18N.get("en") or {}
    text = table.get(key) or (I18N.get("en") or {}).get(key) or key
    try:
        return text.format(**kw)
    except (KeyError, IndexError, ValueError):
        return text


def box_rect(pos, aw, ah, width, height, margin=24):
    """Boîte du chat (x, y, l, h). left/right = barre sur toute la hauteur."""
    pos = pos if pos in POSITIONS else "tr"
    bw = max(200, min(int(width), aw - 2 * margin))
    if pos in ("left", "right"):
        bh = max(160, ah - 2 * margin)
        return (margin if pos == "left" else aw - margin - bw), margin, bw, bh
    bh = max(160, min(int(height), ah - 2 * margin))
    bx = margin if pos[1] == "l" else aw - margin - bw
    by = margin if pos[0] == "t" else ah - margin - bh
    return bx, by, bw, bh


def parse_tags(line):
    tags = {}
    if line.startswith("@"):
        for kv in line[1:line.index(" ")].split(";"):
            k, _, v = kv.partition("=")
            if k:
                tags[k] = v
    return tags


def unesc_tag(v):
    return re.sub(r"\\(s|:|\\|r|n)",
                  lambda m: {"s": " ", ":": ";", "\\": "\\", "r": "", "n": ""}[m.group(1)], v or "")


def twitch_event(tags, rest):
    un = re.match(r"^:[^ ]+ USERNOTICE #[^ ]+(?: :([\s\S]*))?$", rest)
    if un:
        kind = TW_SUBS.get(tags.get("msg-id"))
        if not kind:
            return None
        # Un cadeau à la communauté est suivi d'un subgift par destinataire :
        # la carte récapitulative suffit.
        if tags.get("msg-id") == "subgift" and tags.get("msg-param-community-gift-id"):
            return None
        return {"kind": kind, "head": unesc_tag(tags.get("system-msg")),
                "text": un.group(1) or "", "emotes": tags.get("emotes")}
    pm = re.match(r"^:([^!]+)![^ ]+ PRIVMSG #[^ ]+ :([\s\S]*)$", rest)
    try:
        bits = int(tags.get("bits") or 0)
    except ValueError:
        bits = 0
    if pm and bits > 0:
        name = tags.get("display-name") or pm.group(1)
        return {"kind": "bits", "head": f"{name} — {bits} bits", "text": pm.group(2),
                "emotes": tags.get("emotes")}
    return None


def text_parts(text, emotes_tag, emote_map, third_party):
    """Texte → parts : emotes natives (positions en codepoints), puis emotes
    tierces par mot, le reste en texte."""
    marks = [None] * len(text)
    for part in (emotes_tag or "").split("/"):
        eid, _, ranges = part.partition(":")
        if not re.fullmatch(r"[\w-]+", eid):      # #11 : id d'emote inattendu
            continue
        for r in ranges.split(",") if ranges else []:
            a, _, b = r.partition("-")
            if a.isdigit() and b.isdigit() and int(a) < len(text):
                a, b = int(a), min(int(b), len(text) - 1)
                marks[a] = (eid, b)
                for k in range(a + 1, b + 1):
                    marks[k] = "skip"
    parts, i = [], 0
    while i < len(text):
        mk = marks[i]
        if mk and mk != "skip":
            parts.append(("i", f"https://static-cdn.jtvnw.net/emoticons/v2/{mk[0]}/default/dark/1.0",
                          text[i:mk[1] + 1], 1.6))
            i = mk[1] + 1
            continue
        j = i
        while j < len(text) and text[j] != " " and not (marks[j] and marks[j] != "skip"):
            j += 1
        word = text[i:j]
        if word:
            if third_party and str(emote_map.get(word, "")).startswith("https://"):
                parts.append(("i", emote_map[word], word, 1.6))
            else:
                parts.append(("t", word, None, False))
        k = j
        while k < len(text) and text[k] == " ":
            k += 1
        if k > j:
            parts.append(("t", " " * (k - j), None, False))
        i = k
    return parts


def hex_rgb(c, fallback=(0.72, 0.64, 1.0)):
    if isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c):
        return tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return fallback


def display_scale(width, height):
    """BoneCast #6 : réglages pensés pour le Steam Deck (1280×800). Sur un écran
    plus grand (TV 4K), tout est agrandi d'autant, sans toucher aux réglages
    enregistrés ; même règle que l'overlay vocal de Steamcord (#110)."""
    try:
        return max(1.0, min(6.0, min(float(width) / 1280.0, float(height) / 800.0)))
    except (TypeError, ValueError, ZeroDivisionError):
        return 1.0


def _get_json(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def third_party_emotes(room_id, channel):
    """{name: image} of the 7TV, BTTV and FFZ emotes of a Twitch channel."""
    em = {}

    def add(name, url):
        if name and url and name not in em:
            em[name] = url
    # 7TV en GIF : son WebP n'est pas lisible partout (pas de module WebP garanti).
    for e in (_get_json("https://7tv.io/v3/emote-sets/global") or {}).get("emotes") or []:
        add(e.get("name"), f"https://cdn.7tv.app/emote/{e.get('id')}/1x.gif")
    u7 = _get_json(f"https://7tv.io/v3/users/twitch/{room_id}") or {}
    for e in (u7.get("emote_set") or {}).get("emotes") or []:
        add(e.get("name"), f"https://cdn.7tv.app/emote/{e.get('id')}/1x.gif")
    for e in _get_json("https://api.betterttv.net/3/cached/emotes/global") or []:
        add(e.get("code"), f"https://cdn.betterttv.net/emote/{e.get('id')}/1x")
    cb = _get_json(f"https://api.betterttv.net/3/cached/users/twitch/{room_id}") or {}
    for e in (cb.get("channelEmotes") or []) + (cb.get("sharedEmotes") or []):
        add(e.get("code"), f"https://cdn.betterttv.net/emote/{e.get('id')}/1x")
    for url in ("https://api.frankerfacez.com/v1/set/global",
                f"https://api.frankerfacez.com/v1/room/{channel}"):
        for s in ((_get_json(url) or {}).get("sets") or {}).values():
            for e in s.get("emoticons") or []:
                u = (e.get("urls") or {}).get("1") or (e.get("urls") or {}).get("2")
                if u:
                    add(e.get("name"), u if u.startswith("http") else "https:" + u)
    return em
