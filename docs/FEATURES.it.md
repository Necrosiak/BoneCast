# BoneCast: Funzioni

[← Torna al README](README.it.md) · La [versione inglese](FEATURES.md) è la più aggiornata.

**Vista estesa** — Apri BoneCast dal menu principale di Steam oppure scegli **Apri vista estesa** nel pannello di accesso rapido. La barra laterale offre le stesse funzioni del pannello.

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
- **⏸️ Modalità BRB** — un tocco sostituisce l'immagine del gioco con una schermata di pausa pulita e silenzia il microfono; un altro tocco ti riporta in gioco. La trasmissione non si interrompe mai. **La tua schermata di pausa** *(0.5.0)*: dalla modalità Desktop, metti un’immagine chiamata `brb.png` nella cartella `BoneCast/scenes/brb` della tua cartella home. Anche animata *(0.5.1)*: `brb.mp4`, `brb.webm` o `brb.gif`, in loop.
- **⏺️ Registrazione locale** — salva la tua sessione come MKV in `~/Video/BoneCast/`, in parallelo alla diretta oppure **senza trasmettere affatto** (nessuna chiave di trasmissione coinvolta). Salva nella memoria interna, su una scheda SD o su un disco esterno *(0.5.1)*.
- **Muto del microfono in diretta** — taglia il microfono **sulla trasmissione** con un tocco, senza fermare la diretta (e senza silenziare la tua chiamata Discord).
- **Impostazioni di trasmissione per account** — risoluzione, fps, bitrate video/audio, intervallo dei keyframe e un **encoder rilevato automaticamente** (NVENC ▸ VAAPI ▸ x264 software). Vengono proposti solo gli encoder che funzionano davvero sul tuo hardware.
- **Ponte audio Discord** *(se [Steamcord](https://github.com/Necrosiak/Steamcord) è installato)*: un interruttore opzionale mixa la tua **voce Discord** nella trasmissione, così il tuo gruppo viene sentito dagli spettatori — mentre tu continui a sentirli normalmente.
- **Lettura della chat** *(novità della 0.14.0)*: una voce ti legge la chat durante la diretta e la senti solo tu. Un’opzione a parte la fa sentire anche nella diretta. Entrambe sono disattivate all’inizio. Un messaggio alla volta, con la pausa che scegli; spam, link, comandi, emote e bot vengono saltati. Per dieci lingue si può scaricare una voce naturale facoltativa (circa 30 MB).

<a id="voice"></a>

## Configurare la voce della chat

Tutto è disattivato finché non lo attivi, e nulla viene scaricato senza il tuo consenso.

1. In BoneCast, apri **Stream → Chat** e cerca la scheda **Lettura della chat**.
2. Attiva **Leggi la chat ad alta voce**. La voce parla solo durante una diretta, e la senti solo tu.
3. Scegli la **Lingua della voce**, poi la **Voce**: **Leggera (robotica)** funziona subito; una naturale, come *Paola (naturale)*, suona più umana.
4. Per una voce naturale, premi **Scarica questa voce** quando non sei in diretta (circa 30 MB). Puoi eliminarla nello stesso punto.
5. Premi **Prova la voce**, poi regola il volume, la velocità e la pausa tra i messaggi.
6. Per farla sentire anche agli spettatori, attiva **Fai sentire la voce anche nella diretta**. È una scelta separata.

Provato in una vera diretta Twitch, in francese, con un gioco avviato: ha funzionato perfettamente. La chat di YouTube non è ancora stata provata.

## Come funziona

Twitch non ha un'API di push video, quindi andare in diretta significa sempre un **push RTMP** dietro le quinte. BoneCast se ne occupa per te:

1. Il **flusso OAuth con codice dispositivo** ti connette a Twitch e recupera chiave di trasmissione, titolo e categoria tramite l'API Helix — non tocchi mai la chiave.
2. L'immagine del gioco viene catturata da **gamescope** e passata direttamente a **ffmpeg** tramite una pipe (nessuna videocamera virtuale, niente da installare), che la codifica (hardware quando disponibile, `libx264` software altrimenti) e la invia a `rtmp://…/<la-tua-chiave>`.
3. L'**overlay della chat** è una superficie WebKit trasparente promossa sul piano external-overlay di gamescope, che legge l'IRC di Twitch in forma anonima e mostra le emote.

Tutto si controlla dal QAM e sopravvive ai riavvii.
