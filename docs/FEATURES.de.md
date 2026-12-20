# BoneCast: Funktionen

[← Zurück zur README](README.de.md) · Die [englische Fassung](FEATURES.md) ist am aktuellsten.

**Große Ansicht** — Öffne BoneCast über das Steam-Hauptmenü oder wähle **Große Ansicht öffnen** im Schnellzugriff. Die Seitenleiste bietet dieselben Funktionen wie das Panel.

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
- **⏸️ BRB-Modus** — ein Tastendruck ersetzt das Spielbild durch einen sauberen Pausenbildschirm und schaltet dein Mikro stumm; ein weiterer bringt dich zurück. Der Stream bricht nie ab. **Dein eigener Pausenbildschirm** *(0.5.0)*: Lege im Desktop-Modus ein Bild namens `brb.png` in den Ordner `BoneCast/scenes/brb` in deinem Home-Ordner. Auch animiert *(0.5.1)*: `brb.mp4`, `brb.webm` oder `brb.gif` in Schleife.
- **⏺️ Lokale Aufnahme** — speichere deine Session als MKV in `~/Videos/BoneCast/`, parallel zum Livestream oder **ganz ohne zu streamen** (kein Stream-Key im Spiel). Speichere auf dem internen Speicher, einer SD-Karte oder einem externen Laufwerk *(0.5.1)*.
- **Live-Mikro-Stummschaltung** — schalte dein Mikrofon **im Stream** mit einem Tastendruck stumm, ohne die Übertragung zu stoppen (und ohne deinen Discord-Call stummzuschalten).
- **Stream-Einstellungen pro Konto** — Auflösung, fps, Video-/Audio-Bitrate, Keyframe-Intervall und ein **automatisch erkannter Encoder** (NVENC ▸ VAAPI ▸ Software-x264). Es werden nur Encoder angeboten, die auf deiner Hardware wirklich funktionieren.
- **Discord-Audio-Brücke** *(wenn [Steamcord](https://github.com/Necrosiak/Steamcord) installiert ist)*: Ein optionaler Schalter mischt deine **Discord-Stimme** in den Stream, sodass deine Gruppe von den Zuschauern gehört wird — während du sie weiterhin normal hörst.
- **Chat vorlesen** *(neu in 0.14.0)*: Eine Stimme liest dir den Chat während des Livestreams vor, und nur du hörst sie. Eine eigene Option spielt sie auch im Stream ab. Beides ist standardmäßig aus. Eine Nachricht nach der anderen, mit wählbarer Pause; Spam, Links, Befehle, Emotes und Bots werden übersprungen. Für zehn Sprachen lässt sich eine natürliche Stimme laden (etwa 30 MB).

<a id="voice"></a>

## Die Chat-Stimme einrichten

Alles ist aus, bis du es einschaltest, und ohne deine Zustimmung wird nichts geladen.

1. Öffne in BoneCast **Stream → Chat** und suche die Karte **Chat vorlesen**.
2. Schalte **Chat laut vorlesen** ein. Die Stimme spricht nur während eines Livestreams, und nur du hörst sie.
3. Wähle die **Sprache der Stimme** und dann die **Stimme**: **Leicht (Roboter)** funktioniert sofort; eine natürliche wie *Thorsten (natürlich)* klingt menschlicher.
4. Für eine natürliche Stimme drücke **Diese Stimme laden**, wenn du nicht live bist (etwa 30 MB). Dort kannst du sie auch löschen.
5. Drücke **Stimme testen** und stelle Lautstärke, Tempo und Pause ein.
6. Sollen deine Zuschauer sie auch hören, schalte **Stimme auch im Stream abspielen** ein. Das ist eine eigene Option.

In einem echten Twitch-Livestream auf Französisch mit laufendem Spiel getestet: Alles hat perfekt funktioniert. Der YouTube-Chat wurde noch nicht getestet.

## Wie es funktioniert

Twitch hat keine Video-Push-API, Livegehen bedeutet also immer einen **RTMP-Push** unter der Haube. BoneCast übernimmt das für dich:

1. Der **OAuth-Device-Flow** meldet dich bei Twitch an und holt Stream-Key, Titel und Kategorie über die Helix-API — du fasst den Key nie an.
2. Das Spielbild wird aus **gamescope** aufgenommen und über eine Pipe direkt an **ffmpeg** übergeben (keine virtuelle Kamera, nichts zu installieren), das es kodiert (Hardware wenn verfügbar, sonst Software-`libx264`) und schiebt es zu `rtmp://…/<dein-key>`.
3. Das **Chat-Overlay** ist eine transparente WebKit-Oberfläche auf der gamescope-External-Overlay-Ebene, die Twitch-IRC anonym liest und Emotes rendert.

Alles wird aus dem QAM gesteuert und überlebt Neustarts.
