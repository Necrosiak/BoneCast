# BoneCast: Functies

[← Terug naar de README](README.nl.md) · De [Engelse versie](FEATURES.md) is het meest actueel.

**Uitgebreide weergave** — Open BoneCast via het Steam-hoofdmenu of kies **Uitgebreide weergave openen** in het sneltoegangspaneel. De zijbalk biedt dezelfde functies als het paneel.

BoneCast zet alles wat je nodig hebt om te streamen naar **Twitch** rechtstreeks in het **Quick Access Menu** van Steam — geen desktop, geen toetsenbord, volledig gamepad-vriendelijk van inloggen tot live gaan.

- **Eén Twitch-login** *(apparaatcode — gamepad-vriendelijk)*: je voert een korte code in op `twitch.tv/activate`, en BoneCast haalt je **streamsleutel automatisch** op. Nooit meer handmatig kopiëren en plakken.
- **▶️ YouTube** *(nieuw in 0.4.0)* — ga live op YouTube met je streamsleutel, met **eigen streaminstellingen** (resolutie, bitrate, encoder, microfoon, Discord-audio, opname), pauzescherm en microfoon dempen tijdens de stream, plus een **YouTube-chatoverlay** over het spel, zonder account. Steeds één livestream en één chatoverlay: Twitch en YouTube draaien nooit tegelijk. **Nieuw in 0.5.0:** log in met je YouTube-account (een code op `google.com/device`) en BoneCast maakt de livestream voor je aan, met titel, zichtbaarheid en je eigen chat vanuit het QAM, zonder streamsleutel. Kies de streamvertraging (normaal, laag of ultralaag) *(0.5.1)*.
- **Ga live vanuit het QAM** — één knop start en stopt de RTMP-stream. Een **● LIVE**-badge is zichtbaar terwijl je uitzendt.
- **🩺 Uitzendstatus** *(nieuw in 0.9.3)* — tijdens de uitzending toont het QAM de echte bitrate, beelden per seconde, verloren beelden, de belasting van de encoder en of het spelgeluid en je micro de stream bereiken, met een groen, oranje of rood lampje.
- **Bewerkbare streamtitel** — ingesteld vanuit de plug-in, aanpasbaar **zelfs tijdens de uitzending**.
- **Automatische spelcategorie** — uitgelezen van het draaiende Steam-spel (werkt ook voor niet-Steam-snelkoppelingen) en direct bijgewerkt. Valt terug op *Just Chatting* wanneer een spel geen bijpassende Twitch-categorie heeft.
- **Transparante chat-overlay** — de Twitch-chat (alleen-lezen) getekend **over het spel** in de spelmodus (gamescope external-overlay-laag), met native + **BTTV / 7TV / FFZ**-emotes. Positie, grootte en doorzichtigheid stel je live in vanuit het QAM, en de overlay blijft zelfs zichtbaar wanneer Big Picture de focus heeft. Subs, raids en bits (Twitch), Super Chats en nieuwe leden (YouTube) verschijnen als gemarkeerde kaarten *(0.5.0)*.
- **📺 Kijk Twitch boven je game** — tot **vier livestreams** boven de game in Gamemodus. Je **gevolgde kanalen die live zijn** staan erbij met miniatuur en kijkersaantal: tik erop en hij speelt. Indeling, grootte, dekking en framerate stel je in via het QAM; je kiest **wiens geluid** je hoort, met eigen volume, altijd via je standaard audio-uitvoer. *(Voor gevolgde kanalen moet je na de update één keer opnieuw met Twitch verbinden om de nieuwe toestemming te geven.)*
- **🎬 Directe clips** — tijdens de uitzending clipt één knop de laatste 15, 30, 45 of 60 seconden (naar keuze) via de Twitch-API; de clip verschijnt zo'n 15 seconden later op je dashboard. Of stel een controller-sneltoets in (een halve seconde vasthouden), die ook in een game werkt.
- **🔔 Stream-alerts** *(nieuw in 0.9.0)* — plak de browserbron-link van je alertdienst (StreamElements, Streamlabs…) en de alerts verschijnen met hun animaties en geluiden in je stream, zoals in OBS. Je kijkers zien ze, je scherm blijft schoon. De pagina draait in een verborgen Steam-browserweergave en werkt dus ook op SteamOS.
- **💬 Praat in je eigen chat** — stuur berichten naar je Twitch-chat rechtstreeks vanuit het QAM, zonder toetsenbord-op-desktop-acrobatiek.
- **⏸️ BRB-modus** — één tik vervangt het spelbeeld door een strak pauzescherm en dempt je microfoon; nog een tik brengt je terug. De stream valt nooit weg. **Je eigen pauzescherm** *(0.5.0)*: zet in de bureaubladmodus een afbeelding met de naam `brb.png` in de map `BoneCast/scenes/brb` in je thuismap. Ook geanimeerd *(0.5.1)*: `brb.mp4`, `brb.webm` of `brb.gif`, herhalend.
- **⏺️ Lokale opname** — sla je sessie op als MKV in `~/Video's/BoneCast/`, naast de livestream of **zonder überhaupt te streamen** (geen streamsleutel nodig). Sla op in de interne opslag, op een SD-kaart of op een externe schijf *(0.5.1)*.
- **Live microfoon dempen** — schakel je microfoon **op de stream** uit met één tik, zonder de uitzending te stoppen (en zonder je Discord-gesprek te dempen).
- **Streaminstellingen per account** — resolutie, fps, video-/audiobitrate, keyframe-interval en een **automatisch gedetecteerde encoder** (NVENC ▸ VAAPI ▸ software-x264). Alleen encoders die echt werken op jouw hardware worden aangeboden.
- **Discord-audiobrug** *(wanneer [Steamcord](https://github.com/Necrosiak/Steamcord) is geïnstalleerd)*: een optionele schakelaar mengt je **Discord-stem** in de stream, zodat je groep hoorbaar is voor de kijkers — terwijl jij hen gewoon blijft horen.
- **Chat voorlezen** *(nieuw in 0.14.0)*: een stem leest de chat aan je voor tijdens de livestream en alleen jij hoort haar. Een aparte optie laat haar ook in de stream horen. Beide staan standaard uit. Eén bericht tegelijk, met een pauze naar keuze; spam, links, commando’s, emotes en bots worden overgeslagen. Voor tien talen kun je een optionele natuurlijke stem downloaden (ongeveer 30 MB).

<a id="voice"></a>

## De chatstem instellen

Alles staat uit tot je het aanzet, en zonder jouw toestemming wordt er niets gedownload.

1. Open in BoneCast **Stream → Chat** en zoek de kaart **Chat voorlezen**.
2. Zet **Chat hardop voorlezen** aan. De stem spreekt alleen tijdens een livestream, en alleen jij hoort haar.
3. Kies de **Taal van de stem** en daarna de **Stem**: **Licht (robotachtig)** werkt meteen; een natuurlijke, zoals *Pim (natuurlijk)*, klinkt menselijker.
4. Druk voor een natuurlijke stem op **Deze stem downloaden** als je niet live bent (ongeveer 30 MB). Je kunt haar op dezelfde plek verwijderen.
5. Druk op **Stem proberen** en stel het volume, de snelheid en de pauze tussen berichten in.
6. Zet **Stem ook in de stream laten horen** aan als je kijkers haar ook mogen horen. Dat is een aparte keuze.

Getest in een echte Twitch-livestream, in het Frans, met een spel actief: het werkte perfect. De YouTube-chat is nog niet getest.

## Hoe het werkt

Twitch heeft geen video-push-API, dus live gaan betekent altijd een **RTMP-push** onder de motorkap. BoneCast regelt het voor je:

1. De **OAuth-apparaatcodeflow** logt je in bij Twitch en haalt je streamsleutel, titel en categorie op via de Helix-API — je raakt de sleutel nooit aan.
2. Het spelbeeld wordt vanuit **gamescope** vastgelegd en via een pipe rechtstreeks aan **ffmpeg** doorgegeven (geen virtuele camera, niets te installeren), dat het codeert (hardware indien beschikbaar, anders software-`libx264`) en stuurt het naar `rtmp://…/<jouw-sleutel>`.
3. De **chat-overlay** is een transparant WebKit-oppervlak op de gamescope external-overlay-laag, dat Twitch-IRC anoniem leest en emotes weergeeft.

Alles wordt bediend vanuit het QAM en overleeft herstarts.
