# BoneCast 🦴📡

**0.8.7** — Dropdown selection/cancel events stay inside their popup in both QAM and expanded view. The Steam-menu integration now follows Friends & Chat (Store as fallback), preserving saved positions. Intermittent low-FPS startup [#26](https://github.com/Necrosiak/BoneCast/issues/26) remains under investigation.


<!-- expanded-navigation -->
**Expanded view** — Open BoneCast from the Steam main menu or choose **Open expanded view** in its Quick Access panel. The sidebar gives you access to the same features as the panel.


- **Clickable update notices** — open an update notice from Steam's notification center to see details in a controller-friendly dialog; failed updates link to the matching release.

**Twitch and YouTube in Steam Gaming Mode** — a [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) plugin for Steam Deck / Steam Machine / Bazzite / SteamOS.

🌍 **Languages:** **English** · [Français](docs/README.fr.md) · [Deutsch](docs/README.de.md) · [Español](docs/README.es.md) · [Italiano](docs/README.it.md) · [Português](docs/README.pt.md) · [Nederlands](docs/README.nl.md) · [Polski](docs/README.pl.md) · [Русский](docs/README.ru.md)

> Part of the Necrosiak plugin suite, alongside
> [SkullKey](https://github.com/Necrosiak/SkullKey),
> [Steamcord](https://github.com/Necrosiak/Steamcord) and BC250-Toolkit.
> The plugin UI follows your SteamOS language automatically and supports 13 languages, including Simplified Chinese, Traditional Chinese, Japanese, and Korean.

---

## What it does

BoneCast puts everything you need to stream to **Twitch** right in the Steam **Quick Access Menu** — no desktop, no keyboard, gamepad-friendly from login to going live.

- **One Twitch login** *(device code — gamepad friendly)*: you enter a short code on `twitch.tv/activate`, and BoneCast fetches your **stream key automatically**. No manual copy-paste, ever.
- **▶️ YouTube** *(new in 0.4.0)* — go live on YouTube with your stream key, with its **own stream settings** (resolution, bitrate, encoder, mic, Discord audio, recording), BRB and live mic mute, plus a **YouTube chat overlay** over the game, no account needed. Only one live and one chat overlay at a time: Twitch and YouTube never run together. **New in 0.5.0:** log in with your YouTube account (a code on `google.com/device`) and BoneCast creates the live for you, with your title, visibility and your own chat from the QAM, no stream key needed. Choose the stream latency (normal, low or ultra-low) *(0.5.1)*.
- **📡 Custom RTMP** *(new in 0.6.0)* — stream to any service that gives you a server URL and a stream key (TikTok LIVE, Kick, Facebook…), with its own stream settings. The key is never shown again once saved.
- **📷 Webcam overlay** *(new in 0.7.0)* — your camera in the corner of your choice (and the size), on the stream and the recording. Hidden automatically while the BRB screen is on. A preview shows you your camera over the game, with adjustable opacity; only you see it. Optionally, a button and a controller shortcut switch the live between your game and your camera in fullscreen.
- **🎭 PNG avatar** *(new in 0.12.0)* — no camera? Show an avatar instead, made of 2 to 4 PNG images that follow your voice.
- **🟢 Live bar** *(new in 0.12.0)* — optional small pill over the game with the state and the duration of your live. Only you see it.
- **Go live from the QAM** — one button starts and stops the RTMP stream. A **● LIVE** badge shows while you're broadcasting.
- **🩺 Stream health** *(new in 0.9.3)* — while live, the QAM shows the real bitrate, frames per second, dropped frames, encoder load and whether the game sound and your mic reach the stream, with a green, orange or red light.
- **Lost-stream alert** — if the encoder or RTMP connection fails and automatic reconnection cannot restore the broadcast, Steam notifies you even with the QAM closed. Intentional stops and successful reconnections stay quiet.
- **Editable stream title** — set it from the plugin, changeable **even while live**.
- **Automatic game category** — read from the running Steam game (works for non-Steam shortcuts too) and updated on the fly. Falls back to *Just Chatting* when a game has no matching Twitch category.
- **Transparent chat overlay** — read-only Twitch chat drawn **over the game** in Gaming Mode (gamescope external-overlay plane), with native + **BTTV / 7TV / FFZ** emotes. Position, size and opacity are adjusted live from the QAM, and it stays visible even with Big Picture focused. Subs, raids and bits (Twitch), Super Chats and new members (YouTube) show as highlighted cards *(0.5.0)*.
- **📺 Watch Twitch over your game** — up to **four live streams** drawn over the game in Gaming Mode. Your **followed channels that are live** are listed with thumbnails and viewer counts: tap one and it plays. Layout, size, opacity and frame rate are set from the QAM; you pick **whose sound** you hear, with its own volume, always on your default audio output. *(Channels you follow need one Twitch reconnect after updating, to grant the new permission.)*
- **🎬 Instant clips** — while live, one button clips the last 15, 30, 45 or 60 seconds (your choice) through the Twitch API; the clip lands on your dashboard about 15 seconds later. Or set a controller shortcut (hold it half a second), which also works in game.
- **🔔 Stream alerts** *(new in 0.9.0)* — paste the browser-source link of your alert service (StreamElements, Streamlabs…) and its alerts, with their animations and sounds, appear on your stream like in OBS. Your viewers see them; your screen stays clean. The page runs in a hidden Steam browser view, so it works on SteamOS too.
- **💬 Talk in your own chat** — send messages to your Twitch chat straight from the QAM, no keyboard-over-desktop gymnastics.
- **⏸️ BRB mode** — one tap swaps the game feed for a clean pause screen and mutes your mic; one tap brings you back. The stream never drops. **Your own pause screen** *(0.5.0)*: from Desktop Mode, put an image named `brb.png` in the `BoneCast/scenes/brb` folder of your home folder (the old `BoneCast-BRB` folder is moved there automatically). Animated too *(0.5.1)*: `brb.mp4`, `brb.webm` or `brb.gif`, looping.
- **⏺️ Local recording** — save your session as an MKV in `~/Videos/BoneCast/`, either alongside the live stream or **without streaming at all** (no stream key involved). Save it to the internal storage, an SD card or an external drive *(0.5.1)*.
- **Live mic mute** — cut your microphone **on the stream** with one tap, without stopping the broadcast (and without muting your Discord call).
- **Stream settings per account** — resolution, fps, video/audio bitrate, keyframe interval, and an **auto-detected encoder** (NVENC ▸ VAAPI ▸ software x264). Only encoders that actually work on your hardware are offered.
- **Discord audio bridge** *(when [Steamcord](https://github.com/Necrosiak/Steamcord) is installed)*: an optional toggle mixes your **Discord voice** into the stream, so your party is heard by viewers — while you still hear them normally.

---

## How it works

Twitch has no video-push API, so going live always means an **RTMP push** under the hood. BoneCast handles it for you:

1. **OAuth device flow** logs you into Twitch and pulls your stream key, title and category through the Helix API — you never touch the key.
2. The game frame is captured from **gamescope** and handed straight to **ffmpeg** through a pipe (no virtual camera device, nothing to install), which encodes it (hardware when available, software `libx264` otherwise) and pushes it to `rtmp://…/<your-key>`.
3. The **chat overlay** is a transparent WebKit surface promoted to the gamescope external-overlay plane, reading Twitch IRC anonymously and rendering emotes.

Everything is driven from the QAM and survives reboots.

---

## 📸 Screenshots

<p align="center">
  <img src="docs/img/bonecast-golive.jpg" width="60%" alt="Go live panel"/>
</p>

## Install

1. Install [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader).
2. Enable **Developer Mode** in Decky's general settings, then Decky settings → **Developer** → *Install plugin from URL*:
   `https://github.com/Necrosiak/BoneCast/releases/latest/download/BoneCast.zip`
   (or grab `BoneCast.zip` from the [Releases](https://github.com/Necrosiak/BoneCast/releases) page and install from ZIP).
   > ⚠️ Decky Loader 3.3 and newer shows a *Third-Party Plugin Installation* warning here, because the plugin is not from the Decky Store. That is expected: wait 5 seconds and confirm. It only appears once, and updates install by themselves afterwards.
3. Open the **Quick Access Menu → BoneCast**, log in to Twitch, and go live.

BoneCast **auto-updates** itself from GitHub Releases (toggleable in the plugin's *Updates* section).

> **A note on automatic updates.** Decky owns the plugin's top-level directory,
> so the built-in updater can rewrite existing files but cannot create new ones.
> A release that adds a file at the top level therefore has to be installed the
> normal way — *Install plugin from URL*, above — rather than through the
> automatic update. The release notes say so whenever that is the case.

---

## 🐧 Compatibility

BoneCast targets **every Linux distro** that can run Steam in Gaming Mode /
Big Picture: one build, runtime detection of everything external (ffmpeg,
libx264, GStreamer), and the exact install command for your
package manager shown in the QAM when something is missing.
Per-distro package notes: [docs/OS-NOTES.md](docs/OS-NOTES.md).

## 🐛 Issues & ideas — don't hesitate!

Found a bug, something misbehaving on your distro, or missing a feature?
**Please open an [issue](https://github.com/Necrosiak/BoneCast/issues)** —
every report directly shapes what gets built next. Include if you can:

- your distro & version (Bazzite 42, CachyOS, Ubuntu 24.04…) and your GPU (for the encoder probes)
- the plugin version and what you were doing (going live, overlay, OAuth…)
- what you expected vs what happened
- logs: `~/homebrew/logs/BoneCast/`

Feature requests and "it works!" reports on unusual setups are just as valuable.

## Credits

Created and maintained by **Necrosiak**. Part of the Necrosiak plugin suite for Steam Gaming Mode. Thanks to [dreemur-e](https://github.com/dreemur-e) for testing on the Steam Deck OLED, the YouTube ideas and the capture watchdog that ended the frozen picture ([#1](https://github.com/Necrosiak/BoneCast/issues/1)).

Also thanks to [dreemur-e](https://github.com/dreemur-e) for the microphone, title and stutter reports ([#2](https://github.com/Necrosiak/BoneCast/issues/2), fixed in v0.5.9; [#16](https://github.com/Necrosiak/BoneCast/issues/16), v0.8.11 to v0.9.1; the code of the game-switch fix and the stream health panel, v0.9.3) and the TikTok idea that became custom RTMP ([#4](https://github.com/Necrosiak/BoneCast/issues/4), v0.6.0); to [numeraltrace](https://github.com/numeraltrace) for the webcam request ([#3](https://github.com/Necrosiak/BoneCast/issues/3), v0.7.0; [#7](https://github.com/Necrosiak/BoneCast/issues/7), v0.12.0: the live bar over the game; [#35](https://github.com/Necrosiak/BoneCast/issues/35), v0.12.1: the version shown in updates), the chat overlay during any live ([#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.9.9) and the layout of the new menu (v0.9.10) and the slider report (v0.9.11; [#23](https://github.com/Necrosiak/BoneCast/issues/23), [#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.10.0), the 4K, microphone, overlay, security, scene-folder, mixer and tab reports and the Steam Machine testing ([#6](https://github.com/Necrosiak/BoneCast/issues/6), [#8](https://github.com/Necrosiak/BoneCast/issues/8), [#9](https://github.com/Necrosiak/BoneCast/issues/9), [#11](https://github.com/Necrosiak/BoneCast/issues/11), [#12](https://github.com/Necrosiak/BoneCast/issues/12), [#13](https://github.com/Necrosiak/BoneCast/issues/13), [#14](https://github.com/Necrosiak/BoneCast/issues/14), [#15](https://github.com/Necrosiak/BoneCast/issues/15), [#19](https://github.com/Necrosiak/BoneCast/issues/19), [#20](https://github.com/Necrosiak/BoneCast/issues/20), [#21](https://github.com/Necrosiak/BoneCast/issues/21), [#25](https://github.com/Necrosiak/BoneCast/issues/25), [#26](https://github.com/Necrosiak/BoneCast/issues/26), v0.8.2 to v0.8.11) and the webcam stutter tests ([#17](https://github.com/Necrosiak/BoneCast/issues/17), v0.8.10); [objectivecause](https://github.com/objectivecause) for testing the chat overlay on SteamOS with a Legion Go S and the stutter and webcam reports and the noise-reduction idea ([#5](https://github.com/Necrosiak/BoneCast/issues/5), [#17](https://github.com/Necrosiak/BoneCast/issues/17), [#19](https://github.com/Necrosiak/BoneCast/issues/19), v0.7.1 to v0.8.10; [#22](https://github.com/Necrosiak/BoneCast/issues/22), v0.10.0); and [lprencipe](https://github.com/lprencipe) for the ROG Xbox Ally X logs ([#10](https://github.com/Necrosiak/BoneCast/issues/10), v0.8.3; [#24](https://github.com/Necrosiak/BoneCast/issues/24), v0.10.0, v0.11.0: the fullscreen webcam idea).

Thanks to [th3tricster](https://github.com/th3tricster) for the clip length, controller clip shortcut and stream alerts ideas ([#30](https://github.com/Necrosiak/BoneCast/issues/30), v0.8.13, v0.9.2, v0.9.5, v0.11.0; [#28](https://github.com/Necrosiak/BoneCast/issues/28), v0.9.0, v0.9.4; [#29](https://github.com/Necrosiak/BoneCast/issues/29), v0.9.6, v0.9.7, v0.9.8, v0.10.0; [#33](https://github.com/Necrosiak/BoneCast/issues/33), v0.10.0). Thanks to [thedavidweng](https://github.com/thedavidweng) for the Simplified Chinese, Traditional Chinese, Japanese and Korean translations ([#31](https://github.com/Necrosiak/BoneCast/pull/31), v0.9.4; [#34](https://github.com/Necrosiak/BoneCast/pull/34), v0.12.0: the 16:9 crop). Thanks to [nightnightaim](https://github.com/nightnightaim) for the PNG avatar idea ([#18](https://github.com/Necrosiak/BoneCast/issues/18), v0.12.0).

## AI disclaimer

AI (Claude by Anthropic and Codex by OpenAI) was used in the making of this project — for reverse engineering, development and documentation. It was **not** used for any art or creative writing. Everything released publicly is reviewed by a human, and the results are my responsibility. If that is not something you are comfortable with, now you know.

## Support development

If this project is useful to you, you can support its ongoing development on [Ko-fi](https://ko-fi.com/nekyron).

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/nekyron)
