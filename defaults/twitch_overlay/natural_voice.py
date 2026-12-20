#!/usr/bin/env python3
"""Optional natural voices for the chat read aloud (BoneCast #37).

Nothing here ships with the plugin: the person asks for a voice, and the engine
(sherpa-onnx) and the voice (Piper) come from sherpa-onnx's own releases, checked
against the checksums below. espeak-ng still turns the text into phonemes.

    natural_voice.py install fr-siwis     prints "P <percent>" lines, then "OK"
    natural_voice.py remove fr-siwis
"""
import array
import ctypes as C
import glob
import hashlib
import os
import platform
import re
import shutil
import sys
import tarfile
import tempfile
import unicodedata
import urllib.request

DIR = os.path.expanduser("~/.local/share/bonecast/voices")
URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
# The structures below follow the C API of this exact version.
ENGINE = ("engine-2.0.4", "v2.0.4/sherpa-onnx-v2.0.4-linux-x64-shared-lib.tar.bz2", 10803890,
          "aa6c181dc00285bb56ad0c9d7dcce77e536d44e265f96cb87da29cc8761ab242")
# package: (file, size, sha256)
PACKAGES = {
    "fr_FR-siwis": ("tts-models/vits-piper-fr_FR-siwis-medium-int8.tar.bz2", 20914888,
        "3909cff9b3cfd4820c66aa13bf554315c82e34899c161f0b446ece372bc4b5ec"),
    "fr_FR-upmc": ("tts-models/vits-piper-fr_FR-upmc-medium-int8.tar.bz2", 22588190,
        "ec4930dd3778e19e6ea2bc0d16c5a50a82f428ba7ee43dceab1df7efbaf9f1d3"),
    "en_US-ljspeech": ("tts-models/vits-piper-en_US-ljspeech-medium-int8.tar.bz2", 21090429,
        "24dc3bd77dd48c291e52c297878d3437c9492f245d823d7f6a06c4bbb67f4b6b"),
    "de_DE-thorsten": ("tts-models/vits-piper-de_DE-thorsten-medium-int8.tar.bz2", 20949833,
        "07e240b7b9c1fc9211d5a69512f8cbe11b3286c2ed79c15c076ac6ed427fdf13"),
    "es_ES-davefx": ("tts-models/vits-piper-es_ES-davefx-medium-int8.tar.bz2", 21171632,
        "8bb8ac1cefb727caec9bd9c6c3185c673c8b42c53bd29bb25d5a7715dac37125"),
    "it_IT-paola": ("tts-models/vits-piper-it_IT-paola-medium-int8.tar.bz2", 21143212,
        "2b975ed305391c056944a4dde67ee754dd824099503a860295bb4c1d724662d8"),
    "pt_BR-faber": ("tts-models/vits-piper-pt_BR-faber-medium-int8.tar.bz2", 21336772,
        "dbc8b1d7d729fd417ea78a350ed35696c928770ac93513d3f507bd4e88eee3fd"),
    "nl_NL-pim": ("tts-models/vits-piper-nl_NL-pim-medium-int8.tar.bz2", 21127183,
        "10433635e34020dced7067b84880c2c7b91c1b9b861e9be8b1a832ead891880e"),
    "pl_PL-gosia": ("tts-models/vits-piper-pl_PL-gosia-medium-int8.tar.bz2", 21109262,
        "72acac4c4b031725c41a61b3af0314a3d30e1ec2cd83ee410ea5f9e6d2d9d4fb"),
    "ru_RU-denis": ("tts-models/vits-piper-ru_RU-denis-medium-int8.tar.bz2", 21058905,
        "d710e29eb7854c42461d16d65d3cef753cc559639ca75806edc75ba71f23af66"),
    "zh_CN-chaowen": ("tts-models/vits-piper-zh_CN-chaowen-medium-int8.tar.bz2", 14011298,
        "f5f7c8628427fbb259ea4b7ec1a9a822a0c04e3f267071f0abfa0610371d9e0c"),
}
# id: (language, shown name, package, speaker). The first of a language is the default.
VOICES = {
    "fr-siwis": ("fr", "Siwis", "fr_FR-siwis", 0),
    "fr-jessica": ("fr", "Jessica", "fr_FR-upmc", 0),
    "fr-pierre": ("fr", "Pierre", "fr_FR-upmc", 1),
    "en-ljspeech": ("en", "LJ", "en_US-ljspeech", 0),
    "de-thorsten": ("de", "Thorsten", "de_DE-thorsten", 0),
    "es-davefx": ("es", "Dave", "es_ES-davefx", 0),
    "it-paola": ("it", "Paola", "it_IT-paola", 0),
    "pt-faber": ("pt", "Faber", "pt_BR-faber", 0),
    "nl-pim": ("nl", "Pim", "nl_NL-pim", 0),
    "pl-gosia": ("pl", "Gosia", "pl_PL-gosia", 0),
    "ru-denis": ("ru", "Denis", "ru_RU-denis", 0),
    "zh-chaowen": ("zh-CN", "Chaowen", "zh_CN-chaowen", 0),
}
ESPEAK = {"en": b"en-us", "pt": b"pt-br"}      # the library knows French as "fr", not "fr-fr"
MIN_FREE_MB = 700                               # below that, the game needs the memory more


def supported():
    return sys.platform == "linux" and platform.machine() == "x86_64"


def installed(voice):
    return all(os.path.isfile(os.path.join(DIR, d, "ok")) for d in (ENGINE[0], VOICES[voice][2]))


def catalog(lang):
    """Voices offered for a language: [{id, name, mb, installed}]."""
    if not supported():
        return []
    out = []
    for vid, (vl, name, pkg, _sid) in VOICES.items():
        if vl == lang:
            size = sum(s for d, s in ((pkg, PACKAGES[pkg][1]), (ENGINE[0], ENGINE[2]))
                       if not os.path.isfile(os.path.join(DIR, d, "ok")))
            out.append({"id": vid, "name": name, "mb": -(-size // 1048576), "installed": installed(vid)})
    return out


def unpack(archive, dest):
    """Only plain files we use, by their bare name: no path from the archive is followed.
    The voices carry a copy of espeak-ng's data that we do not need."""
    with tarfile.open(archive, "r:bz2") as tar:
        for m in tar:
            name = os.path.basename(m.name)
            if m.isfile() and "espeak-ng-data" not in m.name and \
                    (name in ("tokens.txt", "lexicon.txt", "MODEL_CARD") or name.endswith((".onnx", ".fst", ".so"))):
                with tar.extractfile(m) as src, open(os.path.join(dest, name), "wb") as out:
                    shutil.copyfileobj(src, out)


def install(voice, progress=lambda pct: None):
    pkg = VOICES[voice][2]
    todo = [(d, f, s, h) for d, f, s, h in (ENGINE, (pkg, *PACKAGES[pkg]))
            if not os.path.isfile(os.path.join(DIR, d, "ok"))]
    total, done = sum(t[2] for t in todo), 0
    os.makedirs(DIR, exist_ok=True)
    for name, file, size, sha in todo:
        with tempfile.TemporaryDirectory(prefix=".tmp-", dir=DIR) as tmp:
            archive, digest, got = os.path.join(tmp, "archive"), hashlib.sha256(), 0
            with urllib.request.urlopen(URL + file, timeout=30) as r, open(archive, "wb") as f:
                while chunk := r.read(1 << 18):
                    got += len(chunk)
                    if got > size:
                        break
                    digest.update(chunk)
                    f.write(chunk)
                    progress((done + got) * 100 // total)
            if got != size or digest.hexdigest() != sha:
                raise ValueError(f"{name}: the download does not match its checksum")
            out = os.path.join(tmp, "out")
            os.mkdir(out)
            unpack(archive, out)
            open(os.path.join(out, "ok"), "w").close()
            shutil.rmtree(os.path.join(DIR, name), ignore_errors=True)
            os.rename(out, os.path.join(DIR, name))
        done += size


def remove(voice):
    """The voice, and the engine once no voice is left."""
    shutil.rmtree(os.path.join(DIR, VOICES[voice][2]), ignore_errors=True)
    if not any(os.path.isdir(os.path.join(DIR, p)) for p in PACKAGES):
        shutil.rmtree(os.path.join(DIR, ENGINE[0]), ignore_errors=True)


def free_mb():
    with open("/proc/meminfo") as f:
        return next(int(line.split()[1]) // 1024 for line in f if line.startswith("MemAvailable"))


def clauses(text):
    """[(words, mark)]: the mark carries the intonation. "3.5" and "10:30" stay whole."""
    parts = re.split(r"\s*([.,;:!?…]+)(?=\s|$)", text)
    return [(w.strip(), "".join(parts[i * 2 + 1:i * 2 + 2])[-1:].replace("…", "."))
            for i, w in enumerate(parts[::2]) if w.strip()]


# ── sherpa-onnx's C API ──
_S, _I, _F = C.c_char_p, C.c_int32, C.c_float
_PI = C.POINTER(_I)


def _struct(name, *types):
    fields = [t if isinstance(t, tuple) else (f"_{i}", t) for i, t in enumerate(types)]
    return type(name, (C.Structure,), {"_fields_": fields})


_Vits = _struct("Vits", ("model", _S), ("lexicon", _S), ("tokens", _S), _S,
                ("noise", _F), ("noise_w", _F), ("length", _F), _S)
_Model = _struct("Model", ("vits", _Vits), ("threads", _I), _I, ("provider", _S),
                 _struct("Matcha", *[_S] * 5, _F, _F, _S), _struct("Kokoro", *[_S] * 4, _F, _S, _S, _S),
                 _struct("Kitten", *[_S] * 4, _F, _S), _struct("Zipvoice", *[_S] * 6, *[_F] * 4),
                 _struct("Pocket", *[_S] * 7, _I), _struct("Supertonic", *[_S] * 7))
_Config = _struct("Config", ("model", _Model), ("rules", _S), ("sentences", _I), _S, ("silence", _F))
_Gen = _struct("Gen", ("silence", _F), ("speed", _F), ("speaker", _I), C.POINTER(_F), _I, _I, _S, _I, _S,
               ("codes", _PI), ("lengths", _PI), ("count", _I), C.c_void_p, _PI, _I)
_Audio = _struct("Audio", ("samples", C.POINTER(_F)), ("n", _I), ("rate", _I))


class Voice:
    """A loaded voice. One thread only: the game keeps the other cores."""

    def __init__(self, voice):
        self.lang, _name, pkg, self.speaker = VOICES[voice]
        lib, here = os.path.join(DIR, ENGINE[0]), os.path.join(DIR, pkg)

        def path(name):
            p = os.path.join(here, name)
            return p.encode() if os.path.isfile(p) else b""
        if self.lang != "zh-CN":                             # Chinese comes with its own dictionary
            self.espeak = C.CDLL("libespeak-ng.so.1")
            self.espeak.espeak_TextToPhonemes.restype = _S
            self.espeak.espeak_TextToPhonemes.argtypes = [C.POINTER(C.c_void_p), _I, _I]
            if self.espeak.espeak_Initialize(1, 0, None, 0) <= 0 or \
                    self.espeak.espeak_SetVoiceByName(ESPEAK.get(self.lang, self.lang.encode())):
                raise RuntimeError("espeak-ng does not know this language")
            with open(os.path.join(here, "tokens.txt"), encoding="utf-8") as f:
                self.known = {line.rstrip("\n").rsplit(" ", 1)[0] or " " for line in f}
        C.CDLL(os.path.join(lib, "libonnxruntime.so"), C.RTLD_GLOBAL)
        api = self.api = C.CDLL(os.path.join(lib, "libsherpa-onnx-c-api.so"))
        api.SherpaOnnxCreateOfflineTts.restype = C.c_void_p
        api.SherpaOnnxCreateOfflineTts.argtypes = [C.POINTER(_Config)]
        api.SherpaOnnxOfflineTtsGenerateWithConfig.restype = C.POINTER(_Audio)
        api.SherpaOnnxOfflineTtsGenerateWithConfig.argtypes = [C.c_void_p, _S, C.POINTER(_Gen), C.c_void_p, C.c_void_p]
        api.SherpaOnnxDestroyOfflineTtsGeneratedAudio.argtypes = [C.POINTER(_Audio)]
        cfg = _Config()
        vits = cfg.model.vits
        vits.model = glob.glob(os.path.join(here, "*.onnx"))[0].encode()
        vits.lexicon, vits.tokens = path("lexicon.txt"), path("tokens.txt")
        vits.noise, vits.noise_w, vits.length = 0.667, 0.8, 1.0
        cfg.model.threads, cfg.model.provider = 1, b"cpu"
        cfg.rules = ",".join(sorted(glob.glob(os.path.join(here, "*.fst")))).encode()
        cfg.sentences, cfg.silence = 1, 0.2
        self.tts = api.SherpaOnnxCreateOfflineTts(C.byref(cfg))
        if not self.tts:
            raise RuntimeError("the voice could not be loaded")

    def can_say(self, text):
        """The Chinese dictionary would drop Latin words without a word."""
        return self.lang != "zh-CN" or not re.search("[A-Za-z]", text)

    def phonemes(self, text):
        """One list of code points per sentence."""
        out, cur = [], ""
        for words, mark in clauses(text):
            buf = C.create_string_buffer(words.encode("utf-8"))
            at = C.c_void_p(C.addressof(buf))
            while at.value:
                cur += (self.espeak.espeak_TextToPhonemes(C.byref(at), 1, 2) or b"").decode("utf-8", "replace")
            cur = cur.rstrip() + mark + " "
            if mark in (".", "!", "?"):
                out.append(cur)
                cur = ""
        out.append(cur)
        res = []
        for s in out:
            s = unicodedata.normalize("NFD", re.sub(r"\([a-z-]+\)", "", s)).strip()   # "(en)": language change
            s = [ord(c) for c in s if c in self.known]
            if any(chr(c).isalpha() for c in s):
                res.append(s)
        return res

    def synth(self, text, speed=1.0, volume=1.0):
        """(16-bit mono samples, rate)"""
        gen = _Gen(silence=0.2, speed=speed, speaker=self.speaker)
        if self.lang != "zh-CN":
            sentences = self.phonemes(text)
            if not sentences:
                return b"", 22050
            flat = [c for s in sentences for c in s]
            codes, lengths = (_I * len(flat))(*flat), (_I * len(sentences))(*map(len, sentences))
            gen.codes, gen.lengths, gen.count = C.cast(codes, _PI), C.cast(lengths, _PI), len(sentences)
        audio = self.api.SherpaOnnxOfflineTtsGenerateWithConfig(self.tts, text.encode("utf-8"), C.byref(gen), None, None)
        if not audio:
            raise RuntimeError("the voice returned nothing")
        try:
            a = audio.contents
            k = 32767 * volume
            return array.array("h", [max(-32767, min(32767, int(x * k))) for x in a.samples[:a.n]]).tobytes(), a.rate
        finally:
            self.api.SherpaOnnxDestroyOfflineTtsGeneratedAudio(audio)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("install", "remove") or sys.argv[2] not in VOICES:
        sys.exit(__doc__)
    if sys.argv[1] == "remove":
        return remove(sys.argv[2])
    last = [-1]

    def progress(pct):
        if pct != last[0]:
            last[0] = pct
            print(f"P {pct}", flush=True)
    install(sys.argv[2], progress)
    print("OK", flush=True)


if __name__ == "__main__":
    main()
