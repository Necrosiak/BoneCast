# BoneCast: Features

[← Back to the README](../README.md)

**Expanded view** — Open BoneCast from the Steam main menu or choose **Open expanded view** in its Quick Access panel. The sidebar gives you access to the same features as the panel.

BoneCast puts everything you need to stream to **Twitch** right in the Steam **Quick Access Menu** — no desktop, no keyboard, gamepad-friendly from login to going live.

- **One Twitch login** *(device code — gamepad friendly)*: you enter a short code on `twitch.tv/activate`, and BoneCast fetches your **stream key automatically**. No manual copy-paste, ever.
- **▶️ YouTube** *(new in 0.4.0)* — go live on YouTube with your stream key, with its **own stream settings** (resolution, bitrate, encoder, mic, Discord audio, recording), BRB and live mic mute, plus a **YouTube chat overlay** over the game, no account needed. Only one live and one chat overlay at a time: Twitch and YouTube never run together. **New in 0.5.0:** log in with your YouTube account (a code on `google.com/device`) and BoneCast creates the live for you, with your title, visibility and your own chat from the QAM, no stream key needed. Choose the stream latency (normal, low or ultra-low) *(0.5.1)*.
- **📡 Custom RTMP** *(new in 0.6.0)* — stream to any service that gives you a server URL and a stream key (TikTok LIVE, Kick, Facebook…), with its own stream settings. The key is never shown again once saved.
- **📷 Webcam overlay** *(new in 0.7.0)* — your camera in the corner of your choice (and the size), on the stream and the recording. Hidden automatically while the BRB screen is on. A preview shows you your camera over the game, with adjustable opacity, also while the chat overlay is open; only you see it. Optionally, a button and a controller shortcut switch the live between your game and your camera in fullscreen. *(new in 0.15.0)* A zoom (up to 3×) crops the center of your camera so your face looks bigger, without changing the size of the camera box.
- **🎭 PNG avatar** *(new in 0.12.0)* — no camera? Show an avatar instead, made of 2 to 4 PNG images that follow your voice.
- **🟢 Live bar** *(new in 0.12.0)* — optional small pill over the game with the state and the duration of your live. Only you see it.
- **Go live from the QAM** — one button starts and stops the RTMP stream. A **● LIVE** badge shows while you're broadcasting.
- **🩺 Stream health** *(new in 0.9.3)* — while live, the QAM shows the real bitrate, frames per second, dropped frames, encoder load and whether the game sound and your mic reach the stream, with a green, orange or red light.
- **Lost-stream alert** — if the encoder or RTMP connection fails and automatic reconnection cannot restore the broadcast, Steam notifies you even with the QAM closed. Intentional stops and successful reconnections stay quiet.
- **Editable stream title** — set it from the plugin, changeable **even while live**.
- **Automatic game category** — read from the running Steam game (works for non-Steam shortcuts too) and updated on the fly. Falls back to *Just Chatting* when a game has no matching Twitch category.
- **Transparent chat overlay** — read-only Twitch chat drawn **over the game** in Gaming Mode (gamescope external-overlay plane), with native + **BTTV / 7TV / FFZ** emotes. Position, size and opacity are adjusted live from the QAM, and it stays visible even with Big Picture focused. Subs, raids and bits (Twitch), Super Chats and new members (YouTube) show as highlighted cards *(0.5.0)*.
- **📺 Watch Twitch over your game** — up to **four live streams** drawn over the game in Gaming Mode. Your **followed channels that are live** are listed with thumbnails and viewer counts: tap one and it plays. Layout, size, opacity and frame rate are set from the QAM; you pick **whose sound** you hear, with its own volume, always on your default audio output. *(Channels you follow need one Twitch reconnect after updating, to grant the new permission.)*
- **🎬 Instant clips** — while live, one button clips the last 15, 30, 45 or 60 seconds (your choice) through the Twitch API; the clip lands on your dashboard about 15 seconds later. Or set a controller shortcut (hold it half a second), which also works in game, including with the back buttons of the Steam Deck and of the 8BitDo Ultimate 2C (Bluetooth or cable).
- **🔔 Stream alerts** *(new in 0.9.0)* — paste the browser-source link of your alert service (StreamElements, Streamlabs…) and its alerts, with their animations and sounds, appear on your stream like in OBS. Your viewers see them; your screen stays clean. The page runs in a hidden Steam browser view, so it works on SteamOS too.
- **💬 Talk in your own chat** — send messages to your Twitch chat straight from the QAM, no keyboard-over-desktop gymnastics.
- **⏸️ BRB mode** — one tap swaps the game feed for a clean pause screen and mutes your mic; one tap brings you back. The stream never drops. **Your own pause screen** *(0.5.0)*: from Desktop Mode, put an image named `brb.png` in the `BoneCast/scenes/brb` folder of your home folder (the old `BoneCast-BRB` folder is moved there automatically). Animated too *(0.5.1)*: `brb.mp4`, `brb.webm` or `brb.gif`, looping.
- **⏺️ Local recording** — save your session as an MKV in `~/Videos/BoneCast/`, either alongside the live stream or **without streaming at all** (no stream key involved). Save it to the internal storage, an SD card or an external drive *(0.5.1)*.
- **Live mic mute** — cut your microphone **on the stream** with one tap, without stopping the broadcast (and without muting your Discord call).
- **Stream settings per account** — resolution, fps, video/audio bitrate, keyframe interval, and an **auto-detected encoder** (NVENC ▸ VAAPI ▸ software x264). Only encoders that actually work on your hardware are offered.
- **Discord audio bridge** *(when [Steamcord](https://github.com/Necrosiak/Steamcord) is installed)*: an optional toggle mixes your **Discord voice** into the stream, so your party is heard by viewers — while you still hear them normally.
- **Chat read aloud** *(new in 0.14.0)*: a voice reads the chat to you during a live, and only you hear it. A separate option also plays it in the stream. Both are off by default. One message at a time, with a pause you choose; spam, links, commands, emotes and bots are skipped. An optional natural voice can be downloaded for ten languages (about 30 MB).
- **Clickable update notices** — open an update notice from Steam's notification center to see details in a controller-friendly dialog; failed updates link to the matching release.

<a id="voice"></a>

## Set up the chat voice

Everything is off until you turn it on, and nothing is downloaded unless you ask.

1. In BoneCast, open **Stream → Chat** and find the **Chat read aloud** card.
2. Turn on **Read the chat aloud**. The voice speaks only during a live, and only you hear it.
3. Choose the **Voice language**, then the **Voice**: **Light (robotic)** works at once; a natural one, such as *LJ (natural)*, sounds closer to a person.
4. For a natural voice, press **Download this voice** while you are not live (about 30 MB). You can delete it from the same place.
5. Press **Try the voice**, then adjust the volume, the speed and the pause between messages.
6. To let your viewers hear it too, turn on **Also play the voice in the stream**. It is a separate choice.

Tested in a real Twitch live, in French, with a game running: it worked perfectly. The YouTube chat has not been tested yet.

## How it works

Twitch has no video-push API, so going live always means an **RTMP push** under the hood. BoneCast handles it for you:

1. **OAuth device flow** logs you into Twitch and pulls your stream key, title and category through the Helix API — you never touch the key.
2. The game frame is captured from **gamescope** and handed straight to **ffmpeg** through a pipe (no virtual camera device, nothing to install), which encodes it (hardware when available, software `libx264` otherwise) and pushes it to `rtmp://…/<your-key>`.
3. The **chat overlay** is a transparent WebKit surface promoted to the gamescope external-overlay plane, reading Twitch IRC anonymously and rendering emotes.

Everything is driven from the QAM and survives reboots.

## Automatic updates

Decky owns the plugin's top-level directory, so the built-in updater can rewrite existing files but cannot create new ones there. A release that adds a file at the top level has to be installed the normal way, with *Install plugin from URL*. The release notes say so whenever that is the case.
