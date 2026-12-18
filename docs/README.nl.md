# BoneCast 🦴📡

<!-- expanded-navigation -->
**Uitgebreide weergave** — Open BoneCast via het Steam-hoofdmenu of kies **Uitgebreide weergave openen** in het sneltoegangspaneel. De zijbalk biedt dezelfde functies als het paneel.


**Nieuw in v0.5.4:** updatemeldingen zijn te openen vanuit Steam. Een dialoogvenster voor controllers toont details en bij fouten een link naar de release.

**Twitch en YouTube in de Steam-spelmodus** — een [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader)-plug-in voor Steam Deck / Bazzite / SteamOS.

🌍 **Talen:** [English](../README.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Português](README.pt.md) · **Nederlands** · [Polski](README.pl.md) · [Русский](README.ru.md)

> Onderdeel van de Necrosiak-pluginsuite, naast
> [SkullKey](https://github.com/Necrosiak/SkullKey),
> [Steamcord](https://github.com/Necrosiak/Steamcord) en BC250-Toolkit.
> De plugin-interface is vertaald in 13 talen (waaronder vereenvoudigd en traditioneel Chinees, Japans en Koreaans) en volgt automatisch de SteamOS-taal.

---

## Wat het doet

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
- **⏸️ BRB-modus** — één tik vervangt het spelbeeld door een strak pauzescherm en dempt je microfoon; nog een tik brengt je terug. De stream valt nooit weg. **Je eigen pauzescherm** *(0.5.0)*: zet in de bureaubladmodus een afbeelding met de naam `brb.png` in de map `BoneCast-BRB` in je thuismap. Ook geanimeerd *(0.5.1)*: `brb.mp4`, `brb.webm` of `brb.gif`, herhalend.
- **⏺️ Lokale opname** — sla je sessie op als MKV in `~/Video's/BoneCast/`, naast de livestream of **zonder überhaupt te streamen** (geen streamsleutel nodig). Sla op in de interne opslag, op een SD-kaart of op een externe schijf *(0.5.1)*.
- **Live microfoon dempen** — schakel je microfoon **op de stream** uit met één tik, zonder de uitzending te stoppen (en zonder je Discord-gesprek te dempen).
- **Streaminstellingen per account** — resolutie, fps, video-/audiobitrate, keyframe-interval en een **automatisch gedetecteerde encoder** (NVENC ▸ VAAPI ▸ software-x264). Alleen encoders die echt werken op jouw hardware worden aangeboden.
- **Discord-audiobrug** *(wanneer [Steamcord](https://github.com/Necrosiak/Steamcord) is geïnstalleerd)*: een optionele schakelaar mengt je **Discord-stem** in de stream, zodat je groep hoorbaar is voor de kijkers — terwijl jij hen gewoon blijft horen.

---

## Hoe het werkt

Twitch heeft geen video-push-API, dus live gaan betekent altijd een **RTMP-push** onder de motorkap. BoneCast regelt het voor je:

1. De **OAuth-apparaatcodeflow** logt je in bij Twitch en haalt je streamsleutel, titel en categorie op via de Helix-API — je raakt de sleutel nooit aan.
2. Het spelbeeld wordt vanuit **gamescope** vastgelegd en via een pipe rechtstreeks aan **ffmpeg** doorgegeven (geen virtuele camera, niets te installeren), dat het codeert (hardware indien beschikbaar, anders software-`libx264`) en stuurt het naar `rtmp://…/<jouw-sleutel>`.
3. De **chat-overlay** is een transparant WebKit-oppervlak op de gamescope external-overlay-laag, dat Twitch-IRC anoniem leest en emotes weergeeft.

Alles wordt bediend vanuit het QAM en overleeft herstarts.

---

## 📸 Schermafbeeldingen

<p align="center">
  <img src="img/bonecast-golive.jpg" width="60%" alt="Go-live-paneel"/>
</p>

## Installatie

1. Installeer [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader).
2. Schakel de **ontwikkelaarsmodus** in via Decky's algemene instellingen, daarna Decky-instellingen → **Ontwikkelaar** → *Plug-in installeren via URL*:
   `https://github.com/Necrosiak/BoneCast/releases/latest/download/BoneCast.zip`
   (of pak `BoneCast.zip` van de [Releases](https://github.com/Necrosiak/BoneCast/releases)-pagina en installeer vanuit de ZIP).
   > ⚠️ Vanaf Decky Loader 3.3 verschijnt hier een waarschuwing *Third-Party Plugin Installation*, omdat de plugin niet uit de Decky Store komt. Dat is normaal: wacht 5 seconden en bevestig. Hij verschijnt maar één keer, updates installeren zich daarna vanzelf.
3. Open het **Quick Access Menu → BoneCast**, log in bij Twitch en ga live.

BoneCast **werkt zichzelf automatisch bij** via GitHub Releases (uit te schakelen in het onderdeel *Updates* van de plug-in).

---

## 🐧 Compatibiliteit

BoneCast richt zich op **elke Linux-distributie** die Steam in de spelmodus /
Big Picture kan draaien: één build, runtime-detectie van alles wat extern is
(ffmpeg, libx264, GStreamer), en het exacte installatiecommando
voor jouw pakketbeheerder in het QAM wanneer er iets ontbreekt.
Pakketnotities per distributie: [OS-NOTES.md](OS-NOTES.md).

## 🐛 Bugs & ideeën — aarzel niet!

Een bug gevonden, gedraagt iets zich vreemd op jouw distributie, of mis je een
functie? **Open een [issue](https://github.com/Necrosiak/BoneCast/issues)** —
elk rapport bepaalt rechtstreeks wat er hierna wordt gebouwd. Vermeld indien
mogelijk:

- je distributie & versie (Bazzite 42, CachyOS, Ubuntu 24.04…) en je GPU (voor de encoder-detectie)
- de pluginversie en wat je aan het doen was (live gaan, overlay, OAuth…)
- wat je verwachtte versus wat er gebeurde
- logs: `~/homebrew/logs/BoneCast/`

Functieverzoeken en „het werkt!"-meldingen op ongebruikelijke opstellingen
zijn net zo waardevol.

## Credits

Gemaakt en onderhouden door **Necrosiak**. Onderdeel van de Necrosiak-pluginsuite voor de Steam-spelmodus. Dank aan [dreemur-e](https://github.com/dreemur-e) voor het testen op de Steam Deck OLED, de YouTube-ideeën en de capture-watchdog die het bevroren beeld oploste ([#1](https://github.com/Necrosiak/BoneCast/issues/1)).

Ook dank aan [dreemur-e](https://github.com/dreemur-e) voor de meldingen over de microfoon, de titel en haperingen ([#2](https://github.com/Necrosiak/BoneCast/issues/2), opgelost in v0.5.9; [#16](https://github.com/Necrosiak/BoneCast/issues/16), v0.8.11–v0.9.1; de code van de oplossing bij het wisselen van game en van het statuspaneel, v0.9.3) en het TikTok-idee dat eigen RTMP werd ([#4](https://github.com/Necrosiak/BoneCast/issues/4), v0.6.0); aan [numeraltrace](https://github.com/numeraltrace) voor het webcamverzoek ([#3](https://github.com/Necrosiak/BoneCast/issues/3), v0.7.0; [#7](https://github.com/Necrosiak/BoneCast/issues/7), v0.12.0: de livebalk boven de game; [#35](https://github.com/Necrosiak/BoneCast/issues/35), v0.12.1: het versienummer bij updates) en de chat-overlay tijdens elke livestream ([#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.9.9) en de indeling van het nieuwe menu (v0.9.10) en de melding over de schuifregelaars (v0.9.11; [#23](https://github.com/Necrosiak/BoneCast/issues/23), [#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.10.0); en aan [objectivecause](https://github.com/objectivecause) voor het testen van de chat-overlay op SteamOS met een Legion Go S ([#5](https://github.com/Necrosiak/BoneCast/issues/5), v0.7.1 en v0.7.2; [#22](https://github.com/Necrosiak/BoneCast/issues/22), v0.10.0).

Dank aan [th3tricster](https://github.com/th3tricster) voor de ideeën van de cliplengte, de controller-sneltoets voor clips en de stream-alerts ([#30](https://github.com/Necrosiak/BoneCast/issues/30), v0.8.13, v0.9.2, v0.9.5, v0.11.0; [#28](https://github.com/Necrosiak/BoneCast/issues/28), v0.9.0, v0.9.4; [#29](https://github.com/Necrosiak/BoneCast/issues/29), v0.9.6, v0.9.7, v0.9.8, v0.10.0; [#33](https://github.com/Necrosiak/BoneCast/issues/33), v0.10.0). Dank aan [thedavidweng](https://github.com/thedavidweng) voor de vertalingen in vereenvoudigd en traditioneel Chinees, Japans en Koreaans ([#31](https://github.com/Necrosiak/BoneCast/pull/31), v0.9.4; [#34](https://github.com/Necrosiak/BoneCast/pull/34), v0.12.0: de uitsnede naar 16:9). Dank aan [lprencipe](https://github.com/lprencipe) voor de logs van de ROG Xbox Ally X en het 900p-idee ([#10](https://github.com/Necrosiak/BoneCast/issues/10), v0.8.3; [#24](https://github.com/Necrosiak/BoneCast/issues/24), v0.10.0, v0.11.0: het idee van de webcam op volledig scherm). Dank aan [nightnightaim](https://github.com/nightnightaim) voor het idee van de PNG-avatar ([#18](https://github.com/Necrosiak/BoneCast/issues/18), v0.12.0).

## AI-vermelding

Bij het maken van dit project is AI (Claude van Anthropic en Codex van OpenAI) gebruikt — voor reverse engineering, ontwikkeling en documentatie. **Niet** voor beeld of creatief schrijven. Alles wat wordt gepubliceerd is door een mens nagekeken, en het resultaat blijft mijn verantwoordelijkheid. Als je daar moeite mee hebt, weet je het nu.

## Steun de ontwikkeling

Als dit project nuttig voor je is, kun je de verdere ontwikkeling steunen via [Ko-fi](https://ko-fi.com/nekyron).

[![Steun mij op Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/nekyron)
