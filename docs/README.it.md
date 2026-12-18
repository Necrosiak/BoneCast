# BoneCast 🦴📡

<!-- expanded-navigation -->
**Vista estesa** — Apri BoneCast dal menu principale di Steam oppure scegli **Apri vista estesa** nel pannello di accesso rapido. La barra laterale offre le stesse funzioni del pannello.


**Novità della v0.5.4:** le notifiche di aggiornamento si aprono da Steam. Una finestra utilizzabile con il controller mostra i dettagli e, in caso di errore, il link alla versione.

**Twitch e YouTube nella Modalità Gioco di Steam** — un plugin [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) per Steam Deck / Bazzite / SteamOS.

🌍 **Lingue:** [English](../README.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · **Italiano** · [Português](README.pt.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md)

> Fa parte della suite di plugin Necrosiak, insieme a
> [SkullKey](https://github.com/Necrosiak/SkullKey),
> [Steamcord](https://github.com/Necrosiak/Steamcord) e BC250-Toolkit.
> L'interfaccia del plugin è tradotta in 13 lingue (tra cui cinese semplificato e tradizionale, giapponese e coreano) e segue automaticamente la lingua di SteamOS.

---

## Cosa fa

BoneCast mette tutto il necessario per trasmettere su **Twitch** direttamente nel **Menu di accesso rapido** di Steam — niente desktop, niente tastiera, pensato per il controller dal login fino alla diretta.

- **Un solo accesso a Twitch** *(codice dispositivo — adatto al controller)*: inserisci un codice breve su `twitch.tv/activate` e BoneCast recupera la tua **chiave di trasmissione automaticamente**. Mai più copia-incolla.
- **▶️ YouTube** *(novità della 0.4.0)* — vai in live su YouTube con la tua chiave stream, con **impostazioni proprie** (risoluzione, bitrate, encoder, microfono, audio Discord, registrazione), schermata di pausa e microfono silenziabile in diretta, più un **overlay della chat YouTube** sopra il gioco, senza account. Una sola live e un solo overlay chat alla volta: Twitch e YouTube non girano mai insieme. **Novità della 0.5.0:** accedi con il tuo account YouTube (un codice su `google.com/device`) e BoneCast crea la live per te, con titolo, visibilità e la tua chat dal QAM, senza chiave stream. Scegli la latenza della diretta (normale, bassa o ultra-bassa) *(0.5.1)*.
- **Vai in diretta dal QAM** — un pulsante avvia e ferma il flusso RTMP. Un badge **● IN DIRETTA** compare mentre trasmetti.
- **🩺 Stato della diretta** *(novità della 0.9.3)* — durante la diretta, il QAM mostra il bitrate reale, i fotogrammi al secondo, quelli persi, il carico dell'encoder e se l'audio del gioco e il tuo microfono arrivano alla diretta, con una spia verde, arancione o rossa.
- **Titolo della diretta modificabile** — impostato dal plugin, modificabile **anche in diretta**.
- **Categoria di gioco automatica** — letta dal gioco Steam in esecuzione (funziona anche con i collegamenti non-Steam) e aggiornata al volo. Se un gioco non ha una categoria Twitch corrispondente, si passa a *Just Chatting*.
- **Overlay della chat trasparente** — la chat di Twitch in sola lettura disegnata **sopra il gioco** in Modalità Gioco (piano external-overlay di gamescope), con emote native + **BTTV / 7TV / FFZ**. Posizione, dimensione e opacità si regolano in tempo reale dal QAM, e resta visibile anche con Big Picture in primo piano. Sub, raid e bits (Twitch), Super Chat e nuovi membri (YouTube) appaiono come schede evidenziate *(0.5.0)*.
- **📺 Guarda Twitch sopra il gioco** — fino a **quattro live** disegnate sopra il gioco in Modalità Gioco. I tuoi **canali seguiti in diretta** sono elencati con miniatura e numero di spettatori: toccane uno e parte. Disposizione, dimensione, opacità e frame rate si regolano dal QAM; scegli **quale audio** ascoltare, con il suo volume, sempre sull'uscita audio predefinita. *(I canali seguiti richiedono di ricollegare Twitch una volta dopo l'aggiornamento, per concedere il nuovo permesso.)*
- **🎬 Clip istantanee** — in diretta, un pulsante ritaglia gli ultimi 15, 30, 45 o 60 secondi (a scelta) tramite l'API di Twitch; la clip arriva sulla tua dashboard circa 15 secondi dopo. Oppure imposta una scorciatoia del controller (da tenere mezzo secondo), che funziona anche in gioco.
- **🔔 Avvisi nella diretta** *(novità della 0.9.0)* — incolla il link della fonte browser del tuo servizio di avvisi (StreamElements, Streamlabs…) e i suoi avvisi, con animazioni e suoni, compaiono nella diretta come in OBS. I tuoi spettatori li vedono, il tuo schermo resta pulito. La pagina gira in una vista browser di Steam nascosta, quindi funziona anche su SteamOS.
- **💬 Parla nella tua chat** — invia messaggi nella tua chat di Twitch direttamente dal QAM, senza acrobazie con tastiera e desktop.
- **⏸️ Modalità BRB** — un tocco sostituisce l'immagine del gioco con una schermata di pausa pulita e silenzia il microfono; un altro tocco ti riporta in gioco. La trasmissione non si interrompe mai. **La tua schermata di pausa** *(0.5.0)*: dalla modalità Desktop, metti un’immagine chiamata `brb.png` nella cartella `BoneCast-BRB` della tua cartella home. Anche animata *(0.5.1)*: `brb.mp4`, `brb.webm` o `brb.gif`, in loop.
- **⏺️ Registrazione locale** — salva la tua sessione come MKV in `~/Video/BoneCast/`, in parallelo alla diretta oppure **senza trasmettere affatto** (nessuna chiave di trasmissione coinvolta). Salva nella memoria interna, su una scheda SD o su un disco esterno *(0.5.1)*.
- **Muto del microfono in diretta** — taglia il microfono **sulla trasmissione** con un tocco, senza fermare la diretta (e senza silenziare la tua chiamata Discord).
- **Impostazioni di trasmissione per account** — risoluzione, fps, bitrate video/audio, intervallo dei keyframe e un **encoder rilevato automaticamente** (NVENC ▸ VAAPI ▸ x264 software). Vengono proposti solo gli encoder che funzionano davvero sul tuo hardware.
- **Ponte audio Discord** *(se [Steamcord](https://github.com/Necrosiak/Steamcord) è installato)*: un interruttore opzionale mixa la tua **voce Discord** nella trasmissione, così il tuo gruppo viene sentito dagli spettatori — mentre tu continui a sentirli normalmente.

---

## Come funziona

Twitch non ha un'API di push video, quindi andare in diretta significa sempre un **push RTMP** dietro le quinte. BoneCast se ne occupa per te:

1. Il **flusso OAuth con codice dispositivo** ti connette a Twitch e recupera chiave di trasmissione, titolo e categoria tramite l'API Helix — non tocchi mai la chiave.
2. L'immagine del gioco viene catturata da **gamescope** e passata direttamente a **ffmpeg** tramite una pipe (nessuna videocamera virtuale, niente da installare), che la codifica (hardware quando disponibile, `libx264` software altrimenti) e la invia a `rtmp://…/<la-tua-chiave>`.
3. L'**overlay della chat** è una superficie WebKit trasparente promossa sul piano external-overlay di gamescope, che legge l'IRC di Twitch in forma anonima e mostra le emote.

Tutto si controlla dal QAM e sopravvive ai riavvii.

---

## 📸 Screenshot

<p align="center">
  <img src="img/bonecast-golive.jpg" width="60%" alt="Pannello per andare in diretta"/>
</p>

## Installazione

1. Installa [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader).
2. Attiva la **Modalità sviluppatore** nelle impostazioni generali di Decky, poi impostazioni Decky → **Sviluppatore** → *Installa plugin da URL*:
   `https://github.com/Necrosiak/BoneCast/releases/latest/download/BoneCast.zip`
   (oppure scarica `BoneCast.zip` dalla pagina delle [Releases](https://github.com/Necrosiak/BoneCast/releases) e installalo dallo ZIP).
   > ⚠️ Da Decky Loader 3.3 qui compare un avviso di *installazione di plugin di terze parti*, perché il plugin non proviene dal Decky Store. È normale: attendi 5 secondi e conferma. Compare una sola volta, poi gli aggiornamenti si installano da soli.
3. Apri il **Menu di accesso rapido → BoneCast**, accedi a Twitch e vai in diretta.

BoneCast **si aggiorna automaticamente** dalle Releases di GitHub (disattivabile nella sezione *Aggiornamenti* del plugin).

---

## 🐧 Compatibilità

BoneCast punta a **tutte le distribuzioni Linux** in grado di eseguire Steam in
Modalità Gioco / Big Picture: una sola build, rilevamento a runtime di tutto
ciò che è esterno (ffmpeg, libx264, GStreamer), e il comando di
installazione esatto per il tuo gestore di pacchetti mostrato nel QAM quando
manca qualcosa. Note sui pacchetti per distribuzione: [OS-NOTES.md](OS-NOTES.md).

## 🐛 Bug e idee — non esitare!

Hai trovato un bug, qualcosa si comporta male sulla tua distribuzione o manca
una funzione? **Apri una [issue](https://github.com/Necrosiak/BoneCast/issues)**
— ogni segnalazione orienta direttamente ciò che verrà costruito dopo. Se
puoi, includi:

- la tua distribuzione e versione (Bazzite 42, CachyOS, Ubuntu 24.04…) e la tua GPU (per le sonde dell'encoder)
- la versione del plugin e cosa stavi facendo (andare in diretta, overlay, OAuth…)
- cosa ti aspettavi rispetto a cosa è successo
- i log: `~/homebrew/logs/BoneCast/`

Le richieste di funzionalità e i report «funziona!» su configurazioni insolite
sono altrettanto preziosi.

## Crediti

Creato e mantenuto da **Necrosiak**. Fa parte della suite di plugin Necrosiak per la Modalità Gioco di Steam. Grazie a [dreemur-e](https://github.com/dreemur-e) per i test su Steam Deck OLED, le idee per YouTube e il watchdog della cattura che ha risolto l’immagine bloccata ([#1](https://github.com/Necrosiak/BoneCast/issues/1)).

Grazie anche a [dreemur-e](https://github.com/dreemur-e) per le segnalazioni su microfono, titolo e scatti ([#2](https://github.com/Necrosiak/BoneCast/issues/2), corretti in v0.5.9; [#16](https://github.com/Necrosiak/BoneCast/issues/16), v0.8.11–v0.9.1; il codice della correzione al cambio di gioco e del pannello sullo stato della diretta, v0.9.3) e per l’idea TikTok diventata RTMP personalizzato ([#4](https://github.com/Necrosiak/BoneCast/issues/4), v0.6.0); a [numeraltrace](https://github.com/numeraltrace) per la richiesta della webcam ([#3](https://github.com/Necrosiak/BoneCast/issues/3), v0.7.0; [#7](https://github.com/Necrosiak/BoneCast/issues/7), v0.12.0: la barra live sopra il gioco; [#35](https://github.com/Necrosiak/BoneCast/issues/35), v0.12.1: il numero di versione degli aggiornamenti) e l’overlay della chat durante ogni diretta ([#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.9.9) e la struttura del nuovo menu (v0.9.10) e la segnalazione sui cursori (v0.9.11; [#23](https://github.com/Necrosiak/BoneCast/issues/23), [#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.10.0); e a [objectivecause](https://github.com/objectivecause) per i test dell’overlay della chat su SteamOS con una Legion Go S ([#5](https://github.com/Necrosiak/BoneCast/issues/5), v0.7.1 e v0.7.2; [#22](https://github.com/Necrosiak/BoneCast/issues/22), v0.10.0).

Grazie a [th3tricster](https://github.com/th3tricster) per le idee della durata delle clip, della scorciatoia del controller per le clip e degli avvisi nella diretta ([#30](https://github.com/Necrosiak/BoneCast/issues/30), v0.8.13, v0.9.2, v0.9.5, v0.11.0; [#28](https://github.com/Necrosiak/BoneCast/issues/28), v0.9.0, v0.9.4; [#29](https://github.com/Necrosiak/BoneCast/issues/29), v0.9.6, v0.9.7, v0.9.8, v0.10.0; [#33](https://github.com/Necrosiak/BoneCast/issues/33), v0.10.0). Grazie a [thedavidweng](https://github.com/thedavidweng) per le traduzioni in cinese semplificato e tradizionale, giapponese e coreano ([#31](https://github.com/Necrosiak/BoneCast/pull/31), v0.9.4; [#34](https://github.com/Necrosiak/BoneCast/pull/34), v0.12.0: il ritaglio in 16:9). Grazie a [lprencipe](https://github.com/lprencipe) per i log della ROG Xbox Ally X e l’idea del 900p ([#10](https://github.com/Necrosiak/BoneCast/issues/10), v0.8.3; [#24](https://github.com/Necrosiak/BoneCast/issues/24), v0.10.0, v0.11.0: l’idea della webcam a schermo intero). Grazie a [nightnightaim](https://github.com/nightnightaim) per l’idea dell’avatar PNG ([#18](https://github.com/Necrosiak/BoneCast/issues/18), v0.12.0).

## Nota sull'IA

L'IA (Claude di Anthropic e Codex di OpenAI) è stata usata nella realizzazione di questo progetto: per reverse engineering, sviluppo e documentazione. **Non** per grafica o scrittura creativa. Tutto ciò che viene pubblicato è riletto da un umano, e il risultato resta sotto la mia responsabilità. Se la cosa ti dà fastidio, ora lo sai.

## Sostieni lo sviluppo

Se questo progetto ti è utile, puoi sostenere il suo sviluppo continuo su [Ko-fi](https://ko-fi.com/nekyron).

[![Sostienimi su Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/nekyron)
