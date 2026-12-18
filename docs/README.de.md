# BoneCast 🦴📡

<!-- expanded-navigation -->
**Große Ansicht** — Öffne BoneCast über das Steam-Hauptmenü oder wähle **Große Ansicht öffnen** im Schnellzugriff. Die Seitenleiste bietet dieselben Funktionen wie das Panel.


**Neu in v0.5.4:** Update-Benachrichtigungen lassen sich in Steam öffnen. Ein Controller-freundlicher Dialog zeigt Details und bei Fehlern einen Link zum Release.

**Twitch und YouTube im Steam-Spielmodus** — ein [Decky-Loader](https://github.com/SteamDeckHomebrew/decky-loader)-Plugin für Steam Deck / Bazzite / SteamOS.

🌍 **Sprachen:** [English](../README.md) · [Français](README.fr.md) · **Deutsch** · [Español](README.es.md) · [Italiano](README.it.md) · [Português](README.pt.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md)

> Teil der Necrosiak-Plugin-Suite, neben
> [SkullKey](https://github.com/Necrosiak/SkullKey),
> [Steamcord](https://github.com/Necrosiak/Steamcord) und BC250-Toolkit.
> Die Plugin-Oberfläche ist in 13 Sprachen übersetzt (darunter vereinfachtes und traditionelles Chinesisch, Japanisch und Koreanisch) und folgt automatisch der SteamOS-Sprache.

---

## Was es kann

BoneCast bringt alles, was du zum Streamen auf **Twitch** brauchst, direkt ins **Quick Access Menu** von Steam — kein Desktop, keine Tastatur, komplett gamepad-tauglich vom Login bis zum Livegang.

- **Ein einziger Twitch-Login** *(Gerätecode — gamepad-freundlich)*: Du gibst einen kurzen Code auf `twitch.tv/activate` ein, und BoneCast holt deinen **Stream-Key automatisch**. Nie wieder manuelles Kopieren.
- **▶️ YouTube** *(neu in 0.4.0)* — geh mit deinem Streamschlüssel auf YouTube live, mit **eigenen Stream-Einstellungen** (Auflösung, Bitrate, Encoder, Mikro, Discord-Audio, Aufnahme), Pausenbild und Mikro-Stummschaltung im Livestream, dazu ein **YouTube-Chat-Overlay** über dem Spiel, ganz ohne Konto. Immer nur ein Livestream und ein Chat-Overlay: Twitch und YouTube laufen nie gleichzeitig. **Neu in 0.5.0:** Melde dich mit deinem YouTube-Konto an (ein Code auf `google.com/device`), und BoneCast erstellt den Livestream für dich, mit Titel, Sichtbarkeit und deinem eigenen Chat im QAM, ganz ohne Streamschlüssel. Wähle die Stream-Latenz (normal, niedrig oder ultraniedrig) *(0.5.1)*.
- **Live gehen direkt aus dem QAM** — ein Button startet und stoppt den RTMP-Stream. Ein **● LIVE**-Badge zeigt an, dass du sendest.
- **🩺 Stream-Zustand** *(neu in 0.9.3)* — während des Livestreams zeigt das QAM die echte Bitrate, Bilder pro Sekunde, verlorene Bilder, die Encoder-Last und ob der Spielton und dein Mikro im Stream ankommen, mit grüner, oranger oder roter Anzeige.
- **Bearbeitbarer Stream-Titel** — im Plugin gesetzt, änderbar **sogar während des Livestreams**.
- **Automatische Spielkategorie** — vom laufenden Steam-Spiel gelesen (funktioniert auch für Non-Steam-Verknüpfungen) und laufend aktualisiert. Fallback auf *Just Chatting*, wenn ein Spiel keine passende Twitch-Kategorie hat.
- **Transparentes Chat-Overlay** — der Twitch-Chat (nur lesend) wird im Spielmodus **über dem Spiel** gezeichnet (gamescope-External-Overlay-Ebene), mit nativen + **BTTV / 7TV / FFZ**-Emotes. Position, Größe und Deckkraft lassen sich live aus dem QAM einstellen, und es bleibt sogar sichtbar, wenn Big Picture den Fokus hat. Subs, Raids und Bits (Twitch), Super Chats und neue Mitglieder (YouTube) erscheinen als hervorgehobene Karten *(0.5.0)*.
- **📺 Twitch über deinem Spiel ansehen** — bis zu **vier Livestreams** im Spielmodus über dem Spiel. Deine **gefolgten Kanäle, die live sind**, erscheinen mit Vorschaubild und Zuschauerzahl: antippen und der Stream läuft. Anordnung, Größe, Deckkraft und Bildrate stellst du im QAM ein; du wählst, **wessen Ton** du hörst, mit eigener Lautstärke, immer auf deiner Standard-Audioausgabe. *(Für gefolgte Kanäle ist nach dem Update einmal eine neue Twitch-Anmeldung nötig, um die neue Berechtigung zu erteilen.)*
- **🎬 Sofort-Clips** — im Livestream clippt ein Button die letzten 15, 30, 45 oder 60 Sekunden (wählbar) über die Twitch-API; der Clip landet etwa 15 Sekunden später auf deinem Dashboard. Oder lege ein Controller-Kürzel fest (eine halbe Sekunde halten), das auch im Spiel funktioniert.
- **🔔 Stream-Alerts** *(neu in 0.9.0)* — füge den Browserquellen-Link deines Alert-Dienstes ein (StreamElements, Streamlabs…), und seine Alerts erscheinen mit Animationen und Sounds in deinem Stream wie in OBS. Deine Zuschauer sehen sie, dein Bildschirm bleibt frei. Die Seite läuft in einer versteckten Steam-Browseransicht und funktioniert daher auch unter SteamOS.
- **💬 Schreib in deinem eigenen Chat** — sende Nachrichten in deinen Twitch-Chat direkt aus dem QAM, ohne Tastatur-über-Desktop-Verrenkungen.
- **⏸️ BRB-Modus** — ein Tastendruck ersetzt das Spielbild durch einen sauberen Pausenbildschirm und schaltet dein Mikro stumm; ein weiterer bringt dich zurück. Der Stream bricht nie ab. **Dein eigener Pausenbildschirm** *(0.5.0)*: Lege im Desktop-Modus ein Bild namens `brb.png` in den Ordner `BoneCast-BRB` in deinem Home-Ordner. Auch animiert *(0.5.1)*: `brb.mp4`, `brb.webm` oder `brb.gif` in Schleife.
- **⏺️ Lokale Aufnahme** — speichere deine Session als MKV in `~/Videos/BoneCast/`, parallel zum Livestream oder **ganz ohne zu streamen** (kein Stream-Key im Spiel). Speichere auf dem internen Speicher, einer SD-Karte oder einem externen Laufwerk *(0.5.1)*.
- **Live-Mikro-Stummschaltung** — schalte dein Mikrofon **im Stream** mit einem Tastendruck stumm, ohne die Übertragung zu stoppen (und ohne deinen Discord-Call stummzuschalten).
- **Stream-Einstellungen pro Konto** — Auflösung, fps, Video-/Audio-Bitrate, Keyframe-Intervall und ein **automatisch erkannter Encoder** (NVENC ▸ VAAPI ▸ Software-x264). Es werden nur Encoder angeboten, die auf deiner Hardware wirklich funktionieren.
- **Discord-Audio-Brücke** *(wenn [Steamcord](https://github.com/Necrosiak/Steamcord) installiert ist)*: Ein optionaler Schalter mischt deine **Discord-Stimme** in den Stream, sodass deine Gruppe von den Zuschauern gehört wird — während du sie weiterhin normal hörst.

---

## Wie es funktioniert

Twitch hat keine Video-Push-API, Livegehen bedeutet also immer einen **RTMP-Push** unter der Haube. BoneCast übernimmt das für dich:

1. Der **OAuth-Device-Flow** meldet dich bei Twitch an und holt Stream-Key, Titel und Kategorie über die Helix-API — du fasst den Key nie an.
2. Das Spielbild wird aus **gamescope** aufgenommen und über eine Pipe direkt an **ffmpeg** übergeben (keine virtuelle Kamera, nichts zu installieren), das es kodiert (Hardware wenn verfügbar, sonst Software-`libx264`) und schiebt es zu `rtmp://…/<dein-key>`.
3. Das **Chat-Overlay** ist eine transparente WebKit-Oberfläche auf der gamescope-External-Overlay-Ebene, die Twitch-IRC anonym liest und Emotes rendert.

Alles wird aus dem QAM gesteuert und überlebt Neustarts.

---

## 📸 Screenshots

<p align="center">
  <img src="img/bonecast-golive.jpg" width="60%" alt="Go-live-Panel"/>
</p>

## Installation

1. Installiere [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader).
2. Aktiviere den **Entwicklermodus** in Deckys allgemeinen Einstellungen, dann Decky-Einstellungen → **Entwickler** → *Plugin von URL installieren*:
   `https://github.com/Necrosiak/BoneCast/releases/latest/download/BoneCast.zip`
   (oder hol dir `BoneCast.zip` von der [Releases](https://github.com/Necrosiak/BoneCast/releases)-Seite und installiere aus dem ZIP).
   > ⚠️ Ab Decky Loader 3.3 erscheint hier eine Warnung *Third-Party Plugin Installation*, weil das Plugin nicht aus dem Decky Store stammt. Das ist normal: 5 Sekunden warten und bestätigen. Sie erscheint nur einmal, Updates installieren sich danach von selbst.
3. Öffne das **Quick Access Menu → BoneCast**, melde dich bei Twitch an und geh live.

BoneCast **aktualisiert sich automatisch** über GitHub Releases (abschaltbar im Bereich *Updates* des Plugins).

---

## 🐧 Kompatibilität

BoneCast zielt auf **jede Linux-Distribution**, die Steam im Spielmodus /
Big Picture ausführen kann: ein Build, Laufzeiterkennung von allem Externen
(ffmpeg, libx264, GStreamer), und der exakte Installationsbefehl
für deinen Paketmanager wird im QAM angezeigt, wenn etwas fehlt.
Paket-Hinweise pro Distribution: [OS-NOTES.md](OS-NOTES.md).

## 🐛 Bugs & Ideen — nur her damit!

Einen Bug gefunden, etwas verhält sich auf deiner Distribution seltsam, oder
ein Feature fehlt? **Bitte eröffne ein
[Issue](https://github.com/Necrosiak/BoneCast/issues)** — jeder Bericht formt
direkt, was als Nächstes gebaut wird. Wenn möglich, gib an:

- deine Distribution & Version (Bazzite 42, CachyOS, Ubuntu 24.04…) und deine GPU (für die Encoder-Erkennung)
- die Plugin-Version und was du gerade gemacht hast (Livegang, Overlay, OAuth…)
- was du erwartet hast vs. was passiert ist
- Logs: `~/homebrew/logs/BoneCast/`

Feature-Wünsche und „es funktioniert!“-Berichte auf ungewöhnlichen Setups sind
genauso wertvoll.

## Credits

Erstellt und gepflegt von **Necrosiak**. Teil der Necrosiak-Plugin-Suite für den Steam-Spielmodus. Danke an [dreemur-e](https://github.com/dreemur-e) für die Tests auf dem Steam Deck OLED, die YouTube-Ideen und den Capture-Watchdog, der das eingefrorene Bild behoben hat ([#1](https://github.com/Necrosiak/BoneCast/issues/1)).

Danke auch an [dreemur-e](https://github.com/dreemur-e) für die Meldungen zu Mikrofon, Titel und Rucklern ([#2](https://github.com/Necrosiak/BoneCast/issues/2), behoben in v0.5.9; [#16](https://github.com/Necrosiak/BoneCast/issues/16), v0.8.11–v0.9.1; den Code der Korrektur beim Spielwechsel und der Stream-Zustandsanzeige, v0.9.3) und die TikTok-Idee, aus der eigenes RTMP wurde ([#4](https://github.com/Necrosiak/BoneCast/issues/4), v0.6.0); an [numeraltrace](https://github.com/numeraltrace) für den Webcam-Wunsch ([#3](https://github.com/Necrosiak/BoneCast/issues/3), v0.7.0; [#7](https://github.com/Necrosiak/BoneCast/issues/7), v0.12.0: die Live-Leiste über dem Spiel; [#35](https://github.com/Necrosiak/BoneCast/issues/35), v0.12.1: die Versionsnummer bei Updates) und das Chat-Overlay bei jedem Livestream ([#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.9.9) sowie den Aufbau des neuen Menüs (v0.9.10) und die Meldung zu den Schiebereglern (v0.9.11; [#23](https://github.com/Necrosiak/BoneCast/issues/23), [#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.10.0); und an [objectivecause](https://github.com/objectivecause) für die Tests des Chat-Overlays unter SteamOS auf einem Legion Go S ([#5](https://github.com/Necrosiak/BoneCast/issues/5), v0.7.1 und v0.7.2; [#22](https://github.com/Necrosiak/BoneCast/issues/22), v0.10.0).

Danke an [th3tricster](https://github.com/th3tricster) für die Ideen der Cliplänge, des Controller-Clip-Kürzels und der Stream-Alerts ([#30](https://github.com/Necrosiak/BoneCast/issues/30), v0.8.13, v0.9.2, v0.9.5, v0.11.0; [#28](https://github.com/Necrosiak/BoneCast/issues/28), v0.9.0, v0.9.4; [#29](https://github.com/Necrosiak/BoneCast/issues/29), v0.9.6, v0.9.7, v0.9.8, v0.10.0; [#33](https://github.com/Necrosiak/BoneCast/issues/33), v0.10.0). Danke an [thedavidweng](https://github.com/thedavidweng) für die Übersetzungen ins vereinfachte und traditionelle Chinesisch, Japanische und Koreanische ([#31](https://github.com/Necrosiak/BoneCast/pull/31), v0.9.4; [#34](https://github.com/Necrosiak/BoneCast/pull/34), v0.12.0: der 16:9-Zuschnitt). Danke an [lprencipe](https://github.com/lprencipe) für die Protokolle vom ROG Xbox Ally X und die 900p-Idee ([#10](https://github.com/Necrosiak/BoneCast/issues/10), v0.8.3; [#24](https://github.com/Necrosiak/BoneCast/issues/24), v0.10.0, v0.11.0: die Idee der Webcam im Vollbild). Danke an [nightnightaim](https://github.com/nightnightaim) für die Idee des PNG-Avatars ([#18](https://github.com/Necrosiak/BoneCast/issues/18), v0.12.0).

## KI-Hinweis

Bei der Entwicklung dieses Projekts wurde KI (Claude von Anthropic und Codex von OpenAI) eingesetzt — für Reverse Engineering, Entwicklung und Dokumentation. **Nicht** für Grafik oder kreatives Schreiben. Alles Veröffentlichte wird von einem Menschen geprüft, und ich stehe für das Ergebnis gerade. Wer damit nicht einverstanden ist, weiß nun Bescheid.

## Entwicklung unterstützen

Wenn dir dieses Projekt hilft, kannst du seine weitere Entwicklung auf [Ko-fi](https://ko-fi.com/nekyron) unterstützen.

[![Unterstütze mich auf Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/nekyron)
