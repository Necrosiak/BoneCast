#!/usr/bin/env python3
"""Reads the chat aloud during a live (BoneCast #37).

Runs on its own, with or without the chat overlay: it reads the chat, filters it,
has espeak-ng (or a natural voice, natural_voice.py) turn each message into sound,
and plays it on the default output.
The stream is named STREAM so that audio_split.py can keep it out of the live.

Queue holds the anti-spam rules and has no dependency, so the tests can run it.
"""
import argparse
import json
import os
import queue
import random
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import threading
import time
import unicodedata
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
STREAM = "bonecast_tts"
RATE = 22050                       # what espeak-ng produces, 16-bit mono
VOICES = {"en": "en-us", "fr": "fr-fr", "de": "de", "es": "es", "it": "it", "pt": "pt-br",
          "nl": "nl", "pl": "pl", "ru": "ru", "zh-CN": "cmn", "zh-TW": "cmn", "ja": "ja", "ko": "ko"}
BOTS = {"nightbot", "streamelements", "streamlabs", "moobot", "fossabot", "wizebot",
        "sery_bot", "soundalerts", "kofistreambot", "botrixoficial"}
MAX_CHARS = 160                    # a longer message is cut
MAX_WAITING = 3                    # more than that: the oldest are skipped
MAX_AGE_S = 20                     # an old message no longer matches what is on screen
USER_EVERY_S = 10                  # one person cannot hold the voice
SAME_TEXT_S = 60                   # a copy-pasted message is read once
URL = re.compile(r"(?:https?://|www\.)\S+"
                 r"|\b[\w-]+(?:\.[\w-]+)*\.(?:com|net|org|gg|tv|io|fr|de|be|ly|me)\b\S*", re.I)


def speakable(text):
    """What a voice can say: no link, no emoji, no endless repetition."""
    text = URL.sub(" ", text)
    # Brackets too: espeak-ng reads [[...]] as phonetic codes.
    text = "".join(" " if c in "[]{}<>|\\^~*_#`" or unicodedata.category(c)[0] in "CZ"
                   or unicodedata.category(c) in ("So", "Sk") else c for c in text)
    text = re.sub(r"([^\d])\1{2,}", r"\1\1", text)                    # "aaaaaa", not 1000000
    text = re.sub(r" +", " ", text)
    text = re.sub(r"(?<!\S)(\S+)(?: \1(?!\S))+", r"\1", text)         # "go go go"
    text = text.strip()
    if len(text) > MAX_CHARS:
        cut = text[:MAX_CHARS]
        text = cut.rsplit(" ", 1)[0] if " " in cut else cut
    return text if any(c.isalnum() for c in text) else ""


def speakable_name(name):
    return re.sub(r"\d{3,}$", "", speakable(name))[:25].strip()


def matches(item, login=None, msg_id=None):
    if msg_id:
        return item["id"] == msg_id
    return login is None or item["login"] == login.lower()


class Queue:
    """Chat messages waiting for the voice."""

    def __init__(self):
        self.items, self.users, self.texts = deque(), {}, {}

    def add(self, login, name, text, now, msg_id=""):
        login = login.lower()
        if login in BOTS or text.lstrip().startswith("!"):
            return False
        text = speakable(text)
        key = text.casefold()
        self.users = {u: t for u, t in self.users.items() if now - t < USER_EVERY_S}
        self.texts = {k: t for k, t in self.texts.items() if now - t < SAME_TEXT_S}
        if not text or login in self.users or key in self.texts:
            return False
        self.users[login] = self.texts[key] = now
        self.items.append({"login": login, "name": speakable_name(name), "text": text,
                           "id": msg_id, "at": now})
        while len(self.items) > MAX_WAITING:
            self.items.popleft()
        return True

    def next(self, now):
        while self.items:
            item = self.items.popleft()
            if now - item["at"] <= MAX_AGE_S:
                return item
        return None

    def remove(self, login=None, msg_id=None):
        """Message deleted, person timed out, or chat cleared (no argument)."""
        self.items = deque(i for i in self.items if not matches(i, login, msg_id))


def twitch_line(line, emotes=()):
    """("say", login, name, text, id), ("drop", login, id), ("room", id) or None."""
    from chat_parse import parse_tags, text_parts
    tags = parse_tags(line)
    rest = line[line.index(" ") + 1:] if line.startswith("@") else line
    m = re.match(r"^:([^!]+)![^ ]+ PRIVMSG #[^ ]+ :([\s\S]*)$", rest)
    if m:
        text = re.sub(r"^\x01ACTION |\x01$", "", m.group(2))
        if not text.startswith("!"):
            # Only the words: text_parts sets Twitch's own emotes apart.
            text = "".join(p[1] if p[0] == "t" else " " for p in
                           text_parts(text, tags.get("emotes"), {}, False))
            text = " ".join(w for w in text.split() if w not in emotes)
        return "say", m.group(1), tags.get("display-name") or m.group(1), text, tags.get("id", "")
    # The command is the second word: its name inside a message does not count.
    m = re.match(r"^:\S+ (CLEARMSG|CLEARCHAT|ROOMSTATE) #\S+(?: :(.+))?$", rest)
    if not m:
        return None
    if m.group(1) == "CLEARMSG":
        return "drop", None, tags.get("target-msg-id") or "?"
    if m.group(1) == "CLEARCHAT":
        return "drop", m.group(2), None
    return ("room", tags["room-id"]) if tags.get("room-id") else None


def pcm(wav):
    """espeak-ng writes a WAV with a made-up length on a pipe: keep the samples."""
    at = wav.find(b"data")
    return wav[at + 8:] if wav[:4] == b"RIFF" and at > 0 else b""


def engine():
    return shutil.which("espeak-ng") or shutil.which("espeak")


def synth(text, cfg):
    cmd = [engine(), "-v", VOICES.get(cfg.get("voice"), "en-us"), "-b", "1",
           "-s", str(int(165 * int(cfg.get("speed", 100)) / 100)),
           "-a", str(int(cfg.get("volume", 80))), "--stdin", "--stdout"]
    return pcm(subprocess.run(cmd, input=text.encode("utf-8"), stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=15).stdout)


class Natural:
    """The downloaded voice, when one is chosen. It works in its own thread, at the
    lowest priority Linux has: a game always goes first. Any problem, or a machine
    too busy to answer in time, and espeak-ng reads the message instead."""
    WAIT_S, LOAD_S = 8, 20                          # the first message also loads the voice

    def __init__(self):
        self.jobs, self.busy, self.failed = queue.Queue(), threading.Event(), set()
        self.thread = self.loaded = None

    def synth(self, text, cfg):
        import natural_voice as nv
        vid = cfg.get("natural")
        if vid not in nv.VOICES or vid in self.failed or self.busy.is_set() or not nv.installed(vid):
            return None
        if self.thread is None:
            self.thread = threading.Thread(target=self.work, args=(nv,), daemon=True)
            self.thread.start()
        answer = queue.Queue()
        self.busy.set()
        self.jobs.put((vid, text, dict(cfg), answer))
        try:
            return answer.get(timeout=self.WAIT_S if self.loaded == vid else self.LOAD_S)
        except queue.Empty:
            print("[tts] natural voice too slow, espeak-ng takes this one", flush=True)
            return None

    def work(self, nv):
        try:
            os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))     # this thread only
        except OSError:
            pass
        voice = None
        while True:
            vid, text, cfg, answer = self.jobs.get()
            data = None
            try:
                if self.loaded != vid:
                    if nv.free_mb() < nv.MIN_FREE_MB:
                        raise MemoryError("not enough free memory")
                    voice, self.loaded = nv.Voice(vid), vid
                if voice.can_say(text):
                    pcm16, rate = voice.synth(text, int(cfg.get("speed", 100)) / 100, int(cfg.get("volume", 80)) / 100)
                    data = pcm16 if rate == RATE else None
            except Exception as e:
                self.failed.add(vid)
                print(f"[tts] natural voice off: {type(e).__name__}: {str(e)[:80]}", flush=True)
            self.busy.clear()
            answer.put(data)


class Player:
    """One playback stream for the whole live. A new stream per message would lose
    its first words in the live: its links take up to a second to be made."""

    def __init__(self):
        self.proc = None
        self.cut = threading.Event()

    def open(self):
        if self.proc is None or self.proc.poll() is not None:
            self.proc = subprocess.Popen(
                ["pacat", "--playback", "--raw", "--format=s16le", f"--rate={RATE}", "--channels=1",
                 "--latency-msec=100", "--client-name=BoneCast", f"--stream-name={STREAM}"],
                stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        return self.proc.stdin

    def play(self, data):
        """Fed at the speed it is heard, so that it can be cut at once."""
        out, step, start = self.open(), RATE // 10 * 2, time.monotonic()
        for i in range(0, len(data), step):
            if self.cut.is_set():
                return
            out.write(data[i:i + step])
            out.flush()
            ahead = i / (RATE * 2) - (time.monotonic() - start) - 0.1
            if ahead > 0:
                self.cut.wait(ahead)
        self.cut.wait(0.3)

    def close(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


class Reader:
    def __init__(self, cfg_path):
        self.cfg_path, self.queue, self.player = cfg_path, Queue(), Player()
        self.natural = Natural()
        self.cond, self.current, self.emotes = threading.Condition(), None, frozenset()

    def cfg(self):
        try:
            with open(self.cfg_path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def synth(self, text, cfg):
        data = self.natural.synth(text, cfg)
        return synth(text, cfg) if data is None else data

    def say(self, login, name, text, msg_id):
        with self.cond:
            if self.queue.add(login, name, text, time.monotonic(), msg_id):
                self.cond.notify()

    def drop(self, login, msg_id):
        with self.cond:
            self.queue.remove(login, msg_id)
            if self.current and matches(self.current, login, msg_id):
                self.player.cut.set()

    # ── Twitch: anonymous and read-only, like the overlay ──
    def twitch(self, channel):
        while True:
            try:
                raw = socket.create_connection(("irc.chat.twitch.tv", 6697), timeout=30)
                with ssl.create_default_context().wrap_socket(raw, server_hostname="irc.chat.twitch.tv") as sock:
                    for cmd in ("CAP REQ :twitch.tv/tags twitch.tv/commands", "PASS SCHMOOPIIE",
                                f"NICK justinfan{random.randint(10000, 99999)}", f"JOIN #{channel}"):
                        sock.sendall((cmd + "\r\n").encode())
                    sock.settimeout(400)                     # Twitch pings every 5 minutes or so
                    for line in sock.makefile("r", encoding="utf-8", errors="replace", newline="\r\n"):
                        line = line.rstrip("\r\n")
                        if line.startswith("PING"):
                            sock.sendall(b"PONG :tmi.twitch.tv\r\n")
                            continue
                        self.twitch_event(twitch_line(line, self.emotes), channel)
            except Exception as e:
                print(f"[tts] twitch: {str(e)[:80]}", flush=True)
            time.sleep(5)

    def twitch_event(self, ev, channel):
        if not ev:
            return
        if ev[0] == "say":
            self.say(*ev[1:])
        elif ev[0] == "drop":
            self.drop(*ev[1:])
        elif not self.emotes:
            def load():
                from chat_parse import third_party_emotes
                self.emotes = frozenset(third_party_emotes(ev[1], channel)) | {""}
                print(f"[tts] chat joined, {len(self.emotes) - 1} emotes", flush=True)
            self.emotes = frozenset(("",))                   # asked once
            threading.Thread(target=load, daemon=True).start()

    # ── YouTube ──
    def youtube(self, source):
        import yt_chat
        joined = {"at": 0.0, "first": False}

        def status(state, _detail):
            if state == "live":
                joined.update(at=time.monotonic(), first=True)
            print(f"[tts] youtube {state}", flush=True)

        def messages(msgs):
            first, joined["first"] = joined["first"], False
            if first and time.monotonic() - joined["at"] < 5:
                return                                       # what was written before we came
            for m in msgs:
                text = "".join(r.get("t") or " " for r in m.get("runs") or [])
                name = (m.get("name") or "").lstrip("@")
                self.say(name, name, text, "")
        yt_chat.YtChat(source, messages, status).start()

    def run(self):
        self.player.open()
        while True:
            with self.cond:
                self.current = item = self.queue.next(time.monotonic())
                if item is None:
                    self.cond.wait(5)
                    continue
                self.player.cut.clear()
            cfg = self.cfg()
            text = item["text"]
            if cfg.get("names", True) and item["name"]:
                text = f"{item['name']}: {text}"
            try:
                self.player.play(self.synth(text, cfg))           # plays nothing if deleted meanwhile
            except Exception as e:
                print(f"[tts] {type(e).__name__}: {str(e)[:80]}", flush=True)
            with self.cond:
                self.current = None
            time.sleep(max(1, min(30, int(cfg.get("gap", 3)))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--twitch", default="")
    ap.add_argument("--youtube", default="")
    ap.add_argument("--say", default="")
    args = ap.parse_args()
    sys.path.insert(0, HERE)
    if not engine() or not shutil.which("pacat"):
        sys.exit("[tts] espeak-ng or pacat is missing")
    reader = Reader(args.config)

    def stop(*_):
        reader.player.close()
        os._exit(0)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    if args.say:
        reader.player.play(reader.synth(args.say, reader.cfg()))
        stop()
    if args.twitch:
        threading.Thread(target=reader.twitch, args=(args.twitch.lstrip("#").lower(),), daemon=True).start()
    if args.youtube:
        reader.youtube(args.youtube)
    parent = os.getppid()

    def orphan():                                            # Decky killed without notice
        while os.getppid() == parent:
            time.sleep(3)
        stop()
    threading.Thread(target=orphan, daemon=True).start()
    reader.run()


if __name__ == "__main__":
    main()
