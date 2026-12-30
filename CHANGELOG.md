# Changelog

## 0.17.0 — 2026-12-30

### Fixes

- **Viewers no longer see your overlays with recent gamescope versions.** Since 3.17.2, gamescope draws the chat overlay, the live bar and the webcam preview into its screen capture, so they went out on the stream. With those versions, BoneCast now asks gamescope for the game alone. The Steam menu opened over a game is not streamed either. With older versions, nothing changes. If it causes a problem, starting Steam with `BONECAST_GAME_ONLY=0` in its environment brings back the previous capture ([#40](https://github.com/Necrosiak/BoneCast/issues/40)).

### New

- **Save logs to Downloads**, in the Config tab: one text file to attach when you report a problem. Links, keys, addresses and the names of your accounts are removed. Please still check it before sharing ([Steamcord #156](https://github.com/Necrosiak/Steamcord/issues/156)).

Validation: Python and JavaScript tests pass, with new ones for both. On a BC-250 with gamescope 3.17.0, the new capture was turned on by hand: a real game at 28 new pictures per second out of 30, game and Steam home switching by themselves, the quick access menu open over the game and absent from the picture, no gamescope crash. Not tested: gamescope 3.17.2 or later, a real live with this capture, SteamOS.

## 0.16.1 — 2026-12-27

### Fixes

- **L4 and R4 of the 8BitDo Ultimate 2C can be set as a shortcut.** Steam doesn't report these back buttons to BoneCast's menu, so "Set shortcut" never saw them, even though BoneCast could already read them during a live. The setting now also reads the controller directly, only while it waits for your buttons. This works over Bluetooth or a cable; with the 2.4 GHz dongle, these buttons don't seem to have a code of their own ([#30](https://github.com/Necrosiak/BoneCast/issues/30)).

### Changes

- **Better default positions.** The chat overlay now starts at the top left and the webcam at the middle right, so the chat, the webcam and the live bar don't overlap. Positions you already saved don't move. If you use the chat overlay but never changed any of its settings, it moves to the top left ([#7](https://github.com/Necrosiak/BoneCast/issues/7)).
- The live bar positions are now called "Top-middle" and "Bottom-middle", like the other position names ([#7](https://github.com/Necrosiak/BoneCast/issues/7)).

Validation: Python and JavaScript tests pass, with new tests for the shortcut and the default positions; the type check and the build pass. On Linux, with Steam running, a virtual controller with the 8BitDo's identifiers had its L4 and R4 buttons read while setting a shortcut. Not tested: a real 8BitDo controller, the menu on a console, a real live.

## 0.16.0 — 2026-12-26

### New

- **Webcam preview, chat and live bar at the same time.** Game Mode shows a single overlay window at a time, so opening the chat hid your webcam preview. The chat window now draws the preview itself, in the same corner, size and opacity. When the chat closes, the preview goes back to its own window. If the chat and the preview are in the same corner, the preview is drawn over the chat: move one of them ([#7](https://github.com/Necrosiak/BoneCast/issues/7)).
- **Stronger camera zoom.** "Camera zoom" also offers 2.5× and 3×. The image gets softer at these levels ([#38](https://github.com/Necrosiak/BoneCast/issues/38)).

Validation: Python and JavaScript tests pass, with new tests for both; the build passes. On a BC-250, the chat (with and without WebKit), a moving test picture as the webcam and the live bar were drawn together on virtual screens, in 1280x800 and in 4K. The preview adds about 2 to 5% of one processor core to the chat window; its own window uses about 2.5%. The new zoom levels were checked on a test pattern. Not tested: a real webcam, a real live, a real game underneath, SteamOS.

## 0.15.1 — 2026-12-23

### Fixes

- **The live bar and the chat overlay show together again.** On systems without WebKit, BoneCast uses a lighter chat overlay, and that one prevented the live bar from being drawn. Both now show at the same time ([#7](https://github.com/Necrosiak/BoneCast/issues/7)).

Validation: Python and JavaScript tests pass, with new tests for this case. The lighter chat was drawn with the live bar on a virtual screen, in 1280x800 and in 4K: the bar was missing before the fix and shows after it. Not tested: SteamOS, a real live with this version.

## 0.15.0 — 2026-12-22

### New

- **Camera zoom.** A new "Camera zoom" setting on the Camera card (No zoom, 1.25×, 1.5×, 2×) crops the center of your webcam image, so your face looks bigger when you sit far from the TV or your camera films wide. The camera box keeps its size on the stream. It is off by default, and you can change it during a live: the camera reopens in about a second and its last image stays on screen meanwhile. A zoomed camera is read a bit larger to stay sharp, up to 720p to keep the CPU load low. The higher the zoom, the softer the image ([#38](https://github.com/Necrosiak/BoneCast/issues/38)).

Validation: Python and JavaScript tests pass, with new tests for the zoom, the setting and the live change; the build passes. On a BC-250, the new camera reader was fed a 1280x720 test pattern through a virtual camera: 2× showed the center of the pattern, 1× the whole pattern, at the same output size, and switching from 2× to 1× during the capture kept 30 frames per second with no gap. Not tested: a real webcam, a real live, the camera preview in the menu.

## 0.14.0 — 2026-12-20

### New

- **The chat can be read aloud** ([#37](https://github.com/Necrosiak/BoneCast/issues/37)). During a live, a voice reads the Twitch or YouTube chat to you while you play, with or without the chat overlay. There are two separate options, both off by default: hear it yourself (Chat tab), and also play it in the stream (Chat tab, or Output → Sound). You choose the voice's language, volume and speed, and whether it says who is speaking.
- **It does not spam.** One message at a time with a pause you choose, one message per person every 10 seconds, and a copied message is read once. When the chat is too fast, older messages are skipped instead of piling up. Links, commands, emotes and known bots are not read. On Twitch, a message your moderators delete is dropped, even while it is being read.
- **Two kinds of voice.** The light one (espeak-ng) is the default: nothing to download, but it sounds robotic. If you prefer, the card downloads a natural voice for English, French (three voices), German, Spanish, Italian, Portuguese, Dutch, Polish, Russian or Chinese: about 30 MB, and you can delete it from the same place. Japanese, Korean and traditional Chinese keep the light voice.
- **Made to stay out of the game's way.** The natural voice uses one processor core at the lowest priority and about 200 MB of memory, only during a live. It speaks about 2 seconds later. If memory is short or the processor too busy, the light voice takes over.
- Both voices are made on your device, so nothing is sent to a speech service. If BoneCast cannot keep the voice out of your stream's sound, it stays silent unless you allowed it in the stream.

### How to use it

Everything is off until you turn it on, and nothing is downloaded unless you ask.

1. In BoneCast, open **Stream → Chat** and find the **Chat read aloud** card.
2. Turn on **Read the chat aloud**. The voice speaks only during a live, and only you hear it.
3. Choose the **Voice language**, then the **Voice**: **Light (robotic)** works at once; a natural one, such as *LJ (natural)*, sounds closer to a person.
4. For a natural voice, press **Download this voice** while you are not live (about 30 MB). You can delete it from the same place.
5. Press **Try the voice**, then adjust the volume, the speed and the pause between messages.
6. To let your viewers hear it too, turn on **Also play the voice in the stream**. It is a separate choice.

Tested in a real Twitch live, in French, with a game running: it worked perfectly.

### Fixes

- **Every card has its title and icon**: streaming service, stream health, chat service and Steam menu had none ([#32](https://github.com/Necrosiak/BoneCast/issues/32)).

Validation: Python and JavaScript tests, type check and build pass. On a BC-250 with Bazzite, the sound was measured without going live: the voice is absent from the sound sent to the stream when the option is off, and present at the same level when it is on. On a busy Twitch chat, 66 messages came in and 6 were read in 23 seconds. The new card was measured in twelve languages, in the quick menu and the expanded view, also at the size of a Steam Deck screen. With a game running and a chat that never stops, the natural voice took about 1.2% of the processor; the game's frame rate was not measured. In the Twitch test live (76 seconds, a game and a French natural voice), the stream held 30 frames per second, the voice took about 0.6% of the processor and 200 MB of memory, and stopped with the live. All twelve natural voices were generated without error; the French ones were chosen by ear, the others were not checked by native speakers. Not tested: the YouTube chat with the voice, SteamOS, a real Steam Deck.

## 0.13.0 — 2026-12-19

### New

- **The expanded view shares its frame with Steamcord and SkullKey**: same sidebar, spacing and buttons, so the three plugins feel the same ([Steamcord #146](https://github.com/Necrosiak/Steamcord/issues/146)).

### Fixes

- **Up and down keep your column.** Moving from one row of buttons to another could go back to the last button used in that row.
- **The sliders use BoneCast's color again.** Steam changed the internal names our styles relied on, so they had gone back to Steam's blue.

Validation: JavaScript tests, type check and build pass. On a BC-250 in Game Mode, the quick menu and the expanded view were measured in the nine languages, also at the size of a Steam Deck screen: nothing leaves the window. The columns were checked with Steam's own navigation, driven by a script. Streaming itself did not change, and no live was started for this version. Not tested: a real Steam Deck, a real controller on the new frame, a screen reader.

## 0.12.1 — 2026-12-18

### Fixes

- **The update button no longer shows "vv".** GitHub's release tag already starts with a "v", and BoneCast added another one. Every update line now reads "v0.12.1" the same way. The screen that installs an update comes from the version you have, so the fix shows from the update after this one ([#35](https://github.com/Necrosiak/BoneCast/issues/35)).
- The About card no longer shows the BoneCast icon next to the name, so it matches Steamcord's.

Validation: JavaScript tests, type check and build pass. Not yet tested: the update screen itself, which will only show the fix on the next update.

## 0.12.0 — 2026-12-17

### New

- **Crop to 16:9**, for screens taller than 16:9 such as the Steam Deck. A 16:9 game on a 16:10 screen has black bars at the top and bottom; with this option, they are no longer in the live or the recording. It is off by default, in the video settings, and applies from the next live. It is a fixed crop: if the game fills the whole 16:10 screen, the top and bottom of the game are cut too. On a 16:9 screen the option is hidden and nothing changes. Added by [thedavidweng](https://github.com/thedavidweng) ([#34](https://github.com/Necrosiak/BoneCast/pull/34)).
- **PNG avatar (PNGtuber).** In Config, choose "PNG avatar" instead of your camera and pick 2 to 4 PNG images: quiet, talking, and optionally both with closed eyes for blinking. The avatar sits in the corner and at the size you choose, with its transparency, and its mouth moves when you speak. It stays quiet while your microphone is off or muted in the stream, and nothing is listened to then. You can hide or show it during the live from the Live tab, and see it over your game. BoneCast keeps its own copy of the images ([#18](https://github.com/Necrosiak/BoneCast/issues/18)).
- **Live bar over the game.** A small pill with a green, orange or red status icon and the duration of your live, so you always know you are on air. The icon also changes shape, not only color, and turns red while BoneCast reconnects. Choose the position and opacity, and hide either item. Only you see it, and only during a live. It is off by default, in Config ([#7](https://github.com/Necrosiak/BoneCast/issues/7)).
- Game Mode shows one overlay window at a time, so the bar is drawn inside the chat overlay, the webcam preview or the watched streams when one of them is open, and gives way to Steamcord's overlay.

Validation: all Python and JavaScript tests, type check and build pass. On a BC-250 in Game Mode, the new settings were checked on screen, and an avatar was recorded over the Steam interface with its transparency. The microphone detection was tested with a virtual microphone, and the live bar was drawn in the chat and empty windows with simulated live data. Not yet tested: the avatar with a real voice, the bar during a real live, and the 16:9 crop on a Steam Deck since the final adjustments.

## 0.11.0 — 2026-12-17

### New

- **Fullscreen webcam, with a controller shortcut.** During a live or a recording, switch from the normal layout to your camera in fullscreen and back, with a button in the menu or a shortcut you choose, even in game. The live is not interrupted. You can also start every live in fullscreen. It is off by default: turn on "Fullscreen webcam" in Config, and it applies from the next live ([#24](https://github.com/Necrosiak/BoneCast/issues/24)).
- The camera always covers the whole picture, and the game does not come back on its own: if the camera unplugs while it is in fullscreen, its last image stays until you switch back.
- The webcam preview, which only you see, has a red frame while your viewers see the camera in fullscreen.

### Fixes

- **The controller shortcut mixed up X and Y** on Xbox-style controllers, including 8BitDo ones and the virtual controller Steam creates. A+X was read as A+Y, so the clip shortcut never worked ([#30](https://github.com/Necrosiak/BoneCast/issues/30)). If you worked around this by choosing the other button, set your shortcut again.
- **The back paddles of the 8BitDo Ultimate 2C** are now read in game as L4 and R4 ([#30](https://github.com/Necrosiak/BoneCast/issues/30)).

Validation: all Python and JavaScript tests, type check and build pass. The settings were checked on screen on a BC-250 in Game Mode. Switching was tested there with the real FFmpeg pipeline and a simulated camera: no frame was lost, and alerts, the pause screen and a lost camera behaved as described. It used about 20 % more of one CPU core with the option on. Not yet tested: a real webcam, a real live, and a real 8BitDo controller (its button layout comes from the SDL controller database).

## 0.10.0 — 2026-12-17

### Fixes

- **Your Discord call was audible in the live, even with "Add Discord audio" off.** The game sound was taken from everything playing on the console, including Discord. With the option on, voices were even sent twice, slightly apart. BoneCast now separates the two: Discord is in the live only when you ask for it, with its own volume. This had been the case since the option exists, so if you streamed while in a call, the people in that call may have been heard. What you hear yourself does not change.
- **A webcam that drops off USB now comes back during the live**, even if the system gives it another name. It is hidden while it is missing, the live goes on, and the status card says the camera is lost ([#29](https://github.com/Necrosiak/BoneCast/issues/29)).

### New

- **Choose your microphone**, in Output, including during a live. If it is unplugged, BoneCast goes back to the automatic choice. The status card shows which microphone is used ([#33](https://github.com/Necrosiak/BoneCast/issues/33)).
- **Test your microphone** before going live: BoneCast records 4 seconds, plays them back with your volume and noise reduction, and says if the level is too low, good or too high. The recording stays in memory and is never sent ([#33](https://github.com/Necrosiak/BoneCast/issues/33)).
- **Choose which sound output goes in the live**, for example when you use several ([#33](https://github.com/Necrosiak/BoneCast/issues/33)).
- **Microphone level** in the stream health.
- **Text outline for the chat overlay**, adjustable or off, to keep it readable over bright games ([#23](https://github.com/Necrosiak/BoneCast/issues/23)).
- **Live duration on the Stop button** ([#22](https://github.com/Necrosiak/BoneCast/issues/22)).
- **900p** (1600×900) output ([#24](https://github.com/Necrosiak/BoneCast/issues/24)).

### Improvements

- **Webcam in the middle of the left or right side**, in addition to the corners ([#29](https://github.com/Necrosiak/BoneCast/issues/29)).
- **Plugin updates are now below the accounts** in Config ([#32](https://github.com/Necrosiak/BoneCast/issues/32)).
- **Accessibility**: clearer names for screen readers, and the menu follows Steam's high contrast and reduced motion settings.
- **Decky 4**: checked with Decky 4.0.0 and the Steam update of December 17.

Validation: all Python and JavaScript tests, type check and build pass. On a BC-250 in Game Mode with Decky 4.0.0, the menu was checked on screen, and a local recording with two test sounds, one posing as a game and one as Discord, contained only the game. Microphone recording, level and playback were tested with a virtual microphone. Not yet tested: a real microphone, changing it during a real live, a real Discord call, and unplugging a real webcam during a live (this was only tested with a simulated camera).

## 0.9.11 — 2026-12-16

### Fixes

- **Sliders wider than their card.** In the new menu, every slider ran past the right edge of its card and of the panel. Steam gives sliders a fixed minimum width, which was larger than the new cards. They now fit the card ([#32](https://github.com/Necrosiak/BoneCast/issues/32)).

Validation: measured in the real Quick Access menu on a BC-250 in Game Mode. The seven sliders shown in Output and Config went 18 pixels past their card before, and now keep the same margin on both sides; nothing else sticks out in the five screens. Interface tests, type check and build pass. The chat overlay and Watch sliders, which only show when those options are on, and the expanded view were not checked on screen; they use the same slider.

## 0.9.10 — 2026-12-15

### Fixes

- **Lives that stopped right after starting, on Bazzite and other Fedora-based systems.** FFmpeg there talks to Twitch and YouTube through a library, librtmp, that can't complete an encrypted connection with TLS 1.3: the live ended in less than a second with "handshake failed" in the log. BoneCast now detects this FFmpeg and makes it use TLS 1.2. The connection stays encrypted, and other FFmpeg builds are not changed.
- **Expired Twitch session.** When Twitch refuses to renew your login, the Live tab now says so and opens the login settings, instead of failing without a word. BoneCast also renews the session only once at a time, so two requests can no longer cancel each other.

### Improvements

- **New menu**, based on numeraltrace's layout ([#32](https://github.com/Necrosiak/BoneCast/issues/32)):
  - a status card at the top shows whether you are live, on which service, the stream health, the microphone and the webcam;
  - three tabs, Stream, Output and Config, with Live, Chat and Watch inside Stream;
  - one drop-down picks Twitch, YouTube or RTMP, and stays locked during a live or a recording;
  - the stream health can be hidden, and the settings of the chosen service are folded until you need them.
- **New look for the whole plugin.** Every section is a rounded card with its icon, drop-downs use the full width so their value is no longer cut, and descriptions are easier to read.

Validation: on a BC-250 with Bazzite (FFmpeg 9.0.2, librtmp 2.6), one real Twitch live and one real YouTube live of about 30 seconds each, at 30 frames per second with no dropped frames. Before the fix, the Twitch live failed twice, and a test connection to YouTube failed the same way. All Python tests (138), interface tests, type check and build pass. Not yet tested: a long live, and every new control with a controller.

## 0.9.9 — 2026-12-14

### Improvements

- **"Only while live" now works for any live, including custom RTMP.** The chat overlay used to open by itself only when the live went to the same platform as the chat. It now also opens during a custom RTMP live, for example through restream.io, and during a YouTube live if only the Twitch chat has the option on, and the other way round. If both chats have it on, the one matching the live opens; for custom RTMP it is Twitch, or YouTube if no Twitch channel is set. A recording without a live doesn't open the chat ([#32](https://github.com/Necrosiak/BoneCast/issues/32)).

### Fixes

- **Chat left open after a very short live.** If the live ended while the chat overlay was still opening, the overlay stayed on screen. It now closes.

Validation: nine new tests cover custom RTMP, the order of the two chats, recordings and a live that ends while the chat opens. All Python tests (130), type check and build pass. It loads on a BC-250. Not yet tested on a real RTMP live.

## 0.9.8 — 2026-12-14

### Fixes

- **Choppy webcam during a live with stream alerts on.** While no alert is showing, the alerts layer sent FFmpeg very small pictures, and FFmpeg only reads that input in blocks of 4096 bytes: it had to wait 1 to 2 seconds for each block to fill up, holding the game picture and the webcam with it. The layer also started later than the webcam and kept that delay. FFmpeg now takes an alert picture whenever it needs one and never waits for it. Recordings have no alerts layer, which is why they were smooth ([#29](https://github.com/Necrosiak/BoneCast/issues/29)).
- **Alerts show up sooner.** The alert picture now appears about 0.7 seconds after the game picture instead of 2.5, so it is closer to its sound.

Validation: on a test bench with a real camera, real audio and a 720p picture, the webcam preview (limited to about 15 pictures per second) went from 0.8 to 15.9 with alerts on, three runs out of three, with FFmpeg 9.1. The longest wait for the game picture went from 1.3–2 seconds to 0.1. A 1080p animated alert did not slow it down. The original problem was also reproduced on a BC-250 with FFmpeg 9.0.2. All Python tests (121), type check and build pass. Not yet tested on a real live.

## 0.9.7 — 2026-12-12

### Fixes

- **Choppy webcam during a live, continued.** When FFmpeg stops reading the game picture for a moment, BoneCast catches up the missed time so the game and the webcam stay in step. It only caught up the first second. At the start of a live FFmpeg can pause for 1 to 3 seconds, so the game picture stayed behind the webcam for the whole live, and the webcam frames had to wait for it and came out in bursts of about 1 to 2 frames per second. BoneCast now catches up pauses of up to 15 seconds ([#29](https://github.com/Necrosiak/BoneCast/issues/29)).
- **Chat overlay error.** Turning the chat overlay off while it was still starting ended in an `AttributeError` in the log and an error in the panel. It now just stays off.
- **Webcam log line.** The log shows the webcam format again (`-input_format`).

Validation: on a test bench feeding FFmpeg like BoneCast does, with a fake webcam sending 24 changing frames per second, a 2-second pause in the game picture left 22 webcam changes in 25 seconds without the fix and 341 with it (154 with no pause at all). New tests cover the catch-up rule and turning the overlay off while it starts. All Python (119) and JavaScript (21) tests, type check and build pass. Not yet tested on a real live from a Steam Deck.

## 0.9.6 — 2026-12-12

### Fixes

- **Choppy webcam during a live.** BoneCast wrote the live straight to the network from FFmpeg, so each slow network write held everything else. The game picture just waited, but the webcam dropped its frames and came back in bursts: on a Steam Deck, viewers saw it at about 1 frame per second, while a local recording stayed smooth. The live output now goes through FFmpeg's fifo muxer, a queue of about 5 seconds, so a slow network no longer holds the webcam. A network cut still stops the live as before, so the automatic reconnect keeps working ([#29](https://github.com/Necrosiak/BoneCast/issues/29)).
- **Webcam frame rate.** BoneCast now asks the webcam for 30 frames per second instead of keeping the camera's default, which depends on the driver (some cameras default to 120, others to a few frames per second). A camera that can't do 30 picks its nearest rate.

Validation: on a test bench running the same FFmpeg command as BoneCast, with a fake webcam sending 24 changing frames per second, the live server received 220 to 310 webcam changes in 25 seconds before this fix and 415 to 418 after, with FFmpeg 9.0.2 and 7.1.5; the webcam no longer drops frames. A cut RTMP connection still stops FFmpeg after 7 seconds. New tests cover the fifo output, the live + recording output and the webcam rate. All Python (116) and JavaScript (21) tests pass. Not yet tested on a real live from a Steam Deck.

## 0.9.5 — 2026-12-11

### New

- **More buttons for the clip shortcut.** LB, RB, LT, RT (pressed all the way), Start and Select can now be part of the Twitch clip shortcut, on the Steam Deck, the Steam Controller and other controllers, including controllers like 8BitDo pads that Steam passes on to games ([#30](https://github.com/Necrosiak/BoneCast/issues/30)).

Validation: on a BC-250 with a Steam Controller, each new button and the LB+RB and LT+RT combinations were read while held; new tests cover these buttons, the analog triggers and their release. All Python (113) and JavaScript (21) tests, type check and build pass. The Steam Deck's own buttons follow SDL's layout and were not yet tested on a Deck.

## 0.9.4 — 2026-12-11

### New

- **Simplified Chinese, Traditional Chinese, Japanese and Korean.** The QAM panel, the expanded view and both chat overlays are now translated into these four languages, chosen automatically from your Steam language. Translations by [thedavidweng](https://github.com/thedavidweng) ([#31](https://github.com/Necrosiak/BoneCast/pull/31)).

### Fixes

- **Alert animations missing on the stream.** The alert page runs in a hidden browser view that never gets a click, so the browser refused to play the videos Twitch uses for alert animations: the alert sound reached the stream but not the picture. BoneCast now marks the page as touched when it opens and again if it reloads, so these videos play ([#28](https://github.com/Necrosiak/BoneCast/issues/28)).

Validation: on a BC-250, a test page that starts a video 3 seconds after opening sent 1 picture with 0.9.3 and 92 with this version, and the video shows on the recorded stream; new tests cover the page being marked and a closed page. All Python (110) and JavaScript (21) tests, type check and build pass. Not yet tested with a real Twitch alert.

## 0.9.3 — 2026-12-11

### New

- **Stream health panel.** While live, the QAM shows how the stream is doing: time on air, real bitrate against the one you chose, frames per second and encoder speed, dropped and duplicated frames, GPU and CPU load, whether the game sound reaches the stream (with its level) and the state of your mic. A green, orange or red light sums it up. It is refreshed every 2 seconds, only while the menu is open. Idea and code by [dreemur-e](https://github.com/dreemur-e) ([#16](https://github.com/Necrosiak/BoneCast/issues/16)).

### Fixes

- **Tiled black-and-white picture after a game switch.** When the game changes, the Deck capture can switch between two picture formats while keeping the same size, and BoneCast only checked the frame size when the frame carried no size information, so frames of the old format went on air as a tiled pattern. The size is now always checked, and when the format changes without notice the capture restarts at once (at most twice in a row). Found and fixed by [dreemur-e](https://github.com/dreemur-e) ([#16](https://github.com/Necrosiak/BoneCast/issues/16)).

Validation: new tests cover the format switch in both directions, padded frames, the health figures read from ffmpeg and the panel data; all Python (107) and JavaScript tests, type check and build pass. On a BC-250 the sound check costs no measurable CPU. dreemur-e ran these changes on a Steam Deck OLED; not yet run on a Deck in this release.

## 0.9.2 — 2026-12-10

### New

- **Controller shortcut for Twitch clips.** In the Twitch tab, "Set shortcut" records a button or a combination; during a live on Twitch, holding it for half a second creates a clip of the length you chose, even while a game is in front. The hold avoids clips by accident, and a second clip can't be asked within 10 seconds. The result shows in the BoneCast menu. Works with the Steam Deck buttons (including the back buttons L4, R4, L5, R5), the Steam Controller and other controllers (A, B, X, Y, d-pad) ([#30](https://github.com/Necrosiak/BoneCast/issues/30)).
- Steam does not pass controller buttons to plugins while a game is in front, so BoneCast reads the controllers itself, only during a live on Twitch with a shortcut set, without taking them from Steam or the game. No button is ever written to the logs. The controller reader comes from Steamcord's voice shortcut.

Validation: new tests cover the hold, a short press, a partial combination, the 10-second wait, reading only during a Twitch live and the refused buttons; all Python (100) and JavaScript tests, type check and build pass. On a BC-250 the reader found the Steam Controller dongle and the other controllers. Not yet tested with a real clip on a live.

## 0.9.1 — 2026-12-10

### Fixes

- **Choppy lives when the microphone setting is off.** Since 0.8.2 the microphone was part of every live, muted when its setting was off, so it could be turned on mid-live. On a Steam Deck that extra audio input kept making the stream choppy, even after 0.8.11, and removing it made the stream smooth again. The microphone is now only part of a live when "Add microphone" is on when the live starts; it can still be muted and unmuted during the live. If it is off at the start, turn it on and start a new live to add it ([#16](https://github.com/Necrosiak/BoneCast/issues/16)).

Validation: the stream-timing test now covers the microphone on and off; all Python (94) and JavaScript tests, type check and build pass. Not yet confirmed on a Steam Deck.

## 0.9.0 — 2026-12-10

### New

- **Stream alerts from your alert service.** In the stream settings, paste the browser-source link of your alert box (StreamElements, Streamlabs or any service that gives one) and turn on "Show alerts on the stream". During your lives, BoneCast opens that page in a hidden Steam browser view and lays it over the stream picture, with its animations, like a browser source in OBS. Your viewers see the alerts; nothing appears on your screen. The alert sounds play through your speakers and reach the stream with the game sound. Steam's own browser is used, so this works on SteamOS, where no other web engine is available to plugins ([#28](https://github.com/Necrosiak/BoneCast/issues/28)).
- The link contains your service's private token: BoneCast keeps it on your device, never shows it back and never writes it to the logs (only the site name appears).
- Low cost when nothing happens: the page only sends pictures while an alert moves, and between alerts BoneCast feeds ffmpeg a 2×2 transparent picture instead of a full-screen one. Measured on a BC-250: about 4% of one CPU core for ffmpeg between alerts; Steam's browser used about 0.1 s of CPU in 10 s.
- If the page cannot be opened or stops, the live goes on without alerts.

Validation: new tests cover the link check, the token never appearing in the settings or the ffmpeg command, the transparent-picture check, the steady picture feed and the ffmpeg command with and without alerts; all Python (94) and JavaScript tests, type check and build pass. On a BC-250, the exact ffmpeg command built by BoneCast was replayed with test sources and a real hidden Steam browser view showing an animated alert: the alert appeared and disappeared on the recorded stream at the right times, with no delay added to the stream. Not yet tested in a real live or with a real StreamElements or Streamlabs alert box.

## 0.8.13 — 2026-12-10

### New

- **Choose how long your Twitch clips are.** A "Clip length" menu in the Twitch tab offers 15, 30, 45 or 60 seconds; the Clip! button then asks Twitch for that length. Twitch cuts the clip itself, so it costs nothing on the device: no extra encoding or upload. The default stays 30 seconds, as before ([#30](https://github.com/Necrosiak/BoneCast/issues/30)).

Validation: new tests check the length sent to Twitch, the default and the refused values; all Python (83) and JavaScript tests, type check and build pass. Not yet tested with a real clip on a live.

## 0.8.12 — 2026-12-09

### Fixes

- **Tiled game pictures on the stream at a game switch.** On a Steam Deck, the game's splash screen showed up four times side by side on the stream for a few seconds after a game launch, while the Deck's own screen was fine ([#16](https://github.com/Necrosiak/BoneCast/issues/16)). This pattern appears when a picture is read with the wrong line width, which happens if its real size does not match the format the capture announced. BoneCast now checks every captured picture against that format and drops the ones that do not match, or that PipeWire marks as corrupted; the previous picture stays on air instead. If every picture fails the check for more than 2 seconds, the check turns itself off for that capture, so the stream can never freeze because of it.
- The log now records each change of format or size of the captured picture, and how many pictures were dropped and why, to find the cause if the tiling comes back.

Validation: new tests cover the check; a GStreamer run with good, too-small and corrupted pictures keeps only the good ones, and the 2-second safety turns the check off as intended. All Python (80) and JavaScript tests pass. The tiling could not be reproduced on a BC-250 (1920×1080, no capture stop at game switches), so the fix is not confirmed on a Steam Deck yet.

## 0.8.11 — 2026-12-09

### Fixes

- **With a microphone or Discord audio in the live, the sound could lag behind the picture.** Without a webcam, BoneCast dated the game pictures by their arrival time in ffmpeg, while a second live input (the microphone, even muted, or the separate Discord audio) makes ffmpeg read them late and in bursts. BoneCast now uses the same steady timing as with the webcam (0.8.10) whenever such an input is in the live. Lab test on a BC-250 at 60 FPS, with a flash and a beep produced at the same instant every second: the sound came 300 ms after the picture before, 0 ms after; every picture still reached the stream (99% new pictures in both cases). This may also be behind the choppy lives in [#16](https://github.com/Necrosiak/BoneCast/issues/16) and [#26](https://github.com/Necrosiak/BoneCast/issues/26); that is not confirmed yet on a Steam Deck.
- **Drop-down menus: the focus could stay lost after a choice.** When Steam came back to the panel with no control focused, the drop-down did not take the focus back. It now does; opening another drop-down cancels the previous one's wait, and closing the plugin removes its listeners and timers ([#25](https://github.com/Necrosiak/BoneCast/issues/25)).
- The ffmpeg check run before the first live is now stopped if it hangs or if the plugin is unloaded meanwhile, instead of staying in the background.
- The stream log line now says which timing is used (`timing=steady` or `timing=wallclock`).

Validation: new tests cover the timing choice, the drop-down focus and the ffmpeg check; all Python (74) and JavaScript tests pass. Not yet tested on a Steam Deck or with a real microphone.

## 0.8.10 — 2026-12-07

### Fixes

- **With the webcam on, the game was sent at about half its frame rate.** With a webcam, ffmpeg reads the game picture in bursts: it waits 60 to 140 ms, then takes 2 to 4 pictures at once. BoneCast sent the latest captured picture at each read, so a burst sent the same picture several times. Measured on a BC-250 with a game running and a real webcam: only 53% of the stream's pictures showed a new game picture (15.7 new per second out of 30), and the webcam froze for up to 0.9 s. BoneCast now keeps the last 0.4 s of captured pictures, dated by their capture time, and sends at each tick the one taken at the right moment. The picture keeps its timing relative to the sound: it follows the actual read delay, so it can lag by about 0.1 s at most (estimated from the measured delays, not measured on a live). Same test after the fix: 94% new game pictures (30 new per second sent), and no webcam freeze longer than one picture ([#17](https://github.com/Necrosiak/BoneCast/issues/17)).
- The game-picture log line now also gives the read delay of ffmpeg when the webcam is on.

Validation: new unit tests cover bursts, the read delay and capture timestamps. Measured on the BC-250 with Cronos: The New Dawn and a Logitech StreamCam, as local recordings. Not yet tested on a Steam Deck or with the cameras from the report.

## 0.8.9 — 2026-12-06

### Fixes

- **Drop-down menus no longer trigger the setting below them.** After a drop-down menu closed (a choice, B or Cancel), Steam moved the controller focus to the next control instead of the drop-down. Below "Microphone noise reduction" that control is "Record the stream locally", so the next press of A turned recording on. Drop-downs now hand the focus back to themselves when their menu closes. Tested on a BC-250 with controller presses sent through Steam's own input: choosing an option, B and Cancel all leave the focus on the drop-down, and no other setting changes ([#25](https://github.com/Necrosiak/BoneCast/issues/25)).

## 0.8.8 — 2026-12-06

### Fixes

- **Drop-down menus close as soon as they open (0.8.7).** The new drop-down component in 0.8.7 opened its menu and closed it right away with a controller, so no option could be picked. The standard Decky drop-down from 0.8.6 is back: menus open and options can be chosen again. The extra button press in the background reported in [#25](https://github.com/Necrosiak/BoneCast/issues/25) is still being investigated. Thanks to @numeraltrace for the quick report.

## 0.8.7 — 2026-12-06

- Use an owned native context-menu boundary for setting dropdowns in both QAM and expanded views. Consume selection clicks and A/B events at the popup, and dismiss owned menus when their setting view unmounts (#25). Physical-controller confirmation is still pending.
- Share the current Steam menu integration with Steamcord: stable React component identity, cleanup across reloads, and default placement after Friends & Chat or Store. Preserve explicit saved positions (#27).

The intermittent low-FPS stream startup (#26) remains under investigation. No unmeasured encoder change or automatic live-stream restart is included.

## 0.8.6 — 2026-12-01

### New

- **Audio mixer for the stream.** Game, microphone and Discord volumes (0 to 150%) in the Output tab. They change only what your viewers hear, not what you hear, and apply right away, even during a live ([#19](https://github.com/Necrosiak/BoneCast/issues/19)).
- **Microphone noise reduction:** Off, Light or Strong, applied when the next live starts. It is a simple filter for steady background noise (fan, hum): in our measurement it removed about 13 dB (Light) and 22 dB (Strong) of steady noise without lowering the voice. I'm not an audio expert, so if it sounds wrong on your setup, please say so in an issue ([#19](https://github.com/Necrosiak/BoneCast/issues/19)).
- **New tabs:** Stream (Twitch, YouTube, RTMP and their Live, Watch and Chat tabs), Output (the former Settings tab) and a Config gear. The output settings are now shared by the three platforms; the first time, BoneCast keeps your Twitch settings, or your YouTube or RTMP ones if Twitch had none ([#21](https://github.com/Necrosiak/BoneCast/issues/21)).

### Fixes

- **Chat overlay hidden by Steamcord's overlay:** Game Mode shows only one overlay window at a time, so the chat can't be visible while Steamcord's voice or POV overlay is open. The chat settings now say so when that happens ([#20](https://github.com/Necrosiak/BoneCast/issues/20)).

## 0.8.5 — 2026-12-01

### Fixes

- **Choppy lives with the webcam.** With the webcam overlaid, ffmpeg only took about 2 frames per second from the screen capture, so the live stuttered as before 0.8.3. With the webcam on, the game image is now timed by its frame count and the capture keeps an exact real-time pace. In our test with the exact command BoneCast builds, frames reaching ffmpeg went from 2.6 to 59.5 per second, and picture and sound stay within 40 ms of each other. Thanks to @objectivecause for the log and the clip ([#17](https://github.com/Necrosiak/BoneCast/issues/17)).

## 0.8.4 — 2026-11-30

### New

- **The chat overlay speaks your language.** Its messages (connecting, emotes loaded, YouTube chat status, new followers) and its desktop options panel follow the language of the Quick Access Menu, in the nine languages BoneCast supports ([#14](https://github.com/Necrosiak/BoneCast/issues/14)).
- **Two new chat positions:** a full-height bar on the left or right side of the screen, next to the four corners ([#14](https://github.com/Necrosiak/BoneCast/issues/14)).
- **Border on or off:** a new switch removes the thin border around the chat ([#14](https://github.com/Necrosiak/BoneCast/issues/14)).
- **Opacity down to 0%.** Opacity sets the chat's background only; at 0% the messages float over the game with no box, and the text keeps its shadow ([#14](https://github.com/Necrosiak/BoneCast/issues/14)).
- **One folder per scene.** The custom pause screen now lives in `~/BoneCast/scenes/brb`. Files in the old `~/BoneCast-BRB` folder are moved there automatically the next time you go live; nothing is overwritten ([#15](https://github.com/Necrosiak/BoneCast/issues/15)).

### Fixes

- **"Only while live" now really follows the live.** With the option on, the chat opens when the live starts and closes when it ends, even if it was already open; turning the option on outside a live closes the chat right away, and the manual switch is greyed out ([#13](https://github.com/Necrosiak/BoneCast/issues/13)).

## 0.8.3 — 2026-11-30

### Fixes

- **Choppy lives with a microphone.** With the game sound and the microphone mixed, ffmpeg only took about 13 new frames per second from the screen capture, so the live looked like 10 to 15 FPS whatever the encoder. The video and the audio mix are now processed separately and the audio is read in 20 ms chunks: in our measurement, frames reaching ffmpeg went from 13 to 60 per second. Since 0.8.2 adds the microphone to every live, this affected everyone with a microphone. Thanks to the logs from @objectivecause and @lprencipe ([#5](https://github.com/Necrosiak/BoneCast/issues/5), [#10](https://github.com/Necrosiak/BoneCast/issues/10)).
- **Lives did not start with ffmpeg 9.1**, which no longer accepts the input queue option BoneCast passed. BoneCast now checks what the installed ffmpeg accepts.

## 0.8.2 — 2026-11-30

### Security

- **Encrypted connection to Twitch and YouTube.** Lives now go out over RTMPS (port 443) instead of plain RTMP, so the stream key is never sent unencrypted. BoneCast falls back to RTMP only if the installed ffmpeg can't do TLS, and says so in the log. A custom server keeps the address you entered; the log warns when it is a plain `rtmp://` one ([#11](https://github.com/Necrosiak/BoneCast/issues/11)).
- **Verified updates.** The in-plugin updater only installs the built `BoneCast.zip` of an official release, checks it against the SHA-256 checksum published with it, and refuses archives with unsafe paths or links. Releases are built with pinned GitHub Actions and tools, and carry a build provenance attestation ([#11](https://github.com/Necrosiak/BoneCast/issues/11)).
- **Chat overlay hardening.** Chat text, emote names and image addresses are escaped and limited to HTTPS images, and the WebKit overlay no longer gets universal file access ([#11](https://github.com/Necrosiak/BoneCast/issues/11)).

### New

- **Only while live:** a new option opens the chat overlay when your live starts and closes it when it ends. An overlay you opened yourself stays open ([#9](https://github.com/Necrosiak/BoneCast/issues/9)).
- **Live diagnostics:** every 10 seconds the log records how many new frames per second reach ffmpeg, how long each write takes, and ffmpeg's own speed, duplicated and dropped frames ([#5](https://github.com/Necrosiak/BoneCast/issues/5), [#10](https://github.com/Necrosiak/BoneCast/issues/10)).

### Fixes

- **Turning the microphone on during a live** now works without restarting the stream. The microphone is part of every live when one exists and starts muted when the option is off; if BoneCast can't mute it, the live stops instead of broadcasting it ([#8](https://github.com/Necrosiak/BoneCast/issues/8)).
- **Chat overlay on large screens:** it is scaled to the screen size, so it is no longer tiny on a 4K TV ([#6](https://github.com/Necrosiak/BoneCast/issues/6)).
- The README and repository description now mention the Steam Machine ([#12](https://github.com/Necrosiak/BoneCast/issues/12)).

## 0.8.1 — 2026-11-29

### Fixes

- **Choppy lives on handhelds.** A live could reach Twitch at 60 FPS while only about 8 of those frames per second were new, the rest being copies: the screen capture converted and scaled each frame on a single CPU core. It now uses all cores (about 4× faster in our measurement), and the log records how many frames per second the screen capture really delivers, to pin down the cause if a live still stutters ([#5](https://github.com/Necrosiak/BoneCast/issues/5)).

## 0.8.0 — 2026-11-29

### New

- **The chat overlay works without WebKit**, which SteamOS doesn't ship. When WebKitGTK is missing, BoneCast draws the chat with GTK and Cairo instead, like the watch overlay: live Twitch chat, Twitch, 7TV, BTTV and FFZ emotes, cards for subs, gifts, raids, bits, new followers and YouTube Super Chats, the YouTube chat, and the settings from the Quick Access Menu. Systems with WebKitGTK keep the current overlay ([#5](https://github.com/Necrosiak/BoneCast/issues/5)).

## 0.7.2 — 2026-11-24

### Fixes

- Chat overlay on SteamOS: it no longer needs python-xlib, which SteamOS doesn't ship. The overlay now places itself over the game through the system's X11 library directly, like the watch overlay already did ([#5](https://github.com/Necrosiak/BoneCast/issues/5)).
- The chat overlay also works with WebKitGTK 4.0 when 4.1 isn't installed.

## 0.7.1 — 2026-11-24

### Fixes

- The chat overlay no longer fails silently. If it can't start, for example because GTK, WebKitGTK 4.1 or python-xlib is missing on the system, the Quick Access Menu now says so and turns the switch back off instead of showing it on with nothing on screen ([#5](https://github.com/Necrosiak/BoneCast/issues/5)).

## 0.7.0 — 2026-11-22

### New

- Webcam overlay: show your camera in a corner of the stream and of the recording. Pick the corner (top left, top right, bottom left, bottom right) and the size in Config; the setting applies to Twitch, YouTube and custom RTMP alike ([#3](https://github.com/Necrosiak/BoneCast/issues/3)).
- The webcam is hidden while the BRB screen is on, and comes back when you return, without cutting the stream.
- Virtual cameras (OBS Virtual Camera, v4l2loopback) are ignored: BoneCast picks the real camera plugged in. If none is found, the stream starts without it.
- Webcam preview: see your own camera over the game while you stream or record, in the same corner, with adjustable opacity so the game stays visible underneath. Only you see it.
- Webcam switch on every Live tab: turn the camera off or back on during a live or a recording, instantly and without restarting it.

### Changes

- Clearer settings. Each platform's settings page is split into Video, Sound and Recording, and every drop-down now shows what it sets. The settings shared by all platforms (webcam, recordings folder, resume after a drop, pause screen) moved to Config.

### Fixes

- Reloading or updating BoneCast while a live or a recording was running could crash the game session. The screen capture now detaches cleanly from gamescope first.

### Thanks

Thanks to [@numeraltrace](https://github.com/numeraltrace) for the suggestion ([#3](https://github.com/Necrosiak/BoneCast/issues/3)).

**Full changelog:** [v0.6.0...v0.7.0](https://github.com/Necrosiak/BoneCast/compare/v0.6.0...v0.7.0)

## 0.6.0 — 2026-11-22

### New

- A custom RTMP tab streams to any service that gives a server URL and a stream key, such as TikTok LIVE, Kick or Facebook. It has its own stream settings, and the key is never shown again once saved ([#4](https://github.com/Necrosiak/BoneCast/issues/4)).

### Security

- Stream keys are masked in BoneCast's logs. ffmpeg used to copy the full RTMP address, key included, into its error messages.

### Thanks

Thanks to [@dreemur-e](https://github.com/dreemur-e) for the suggestion ([#4](https://github.com/Necrosiak/BoneCast/issues/4)).

**Full changelog:** [v0.5.10...v0.6.0](https://github.com/Necrosiak/BoneCast/compare/v0.5.10...v0.6.0)

## 0.5.10 — 2026-11-10

### Fixes

- Turning off the BoneCast entry in Steam's main menu now lasts after Steam restarts. BoneCast also saves this choice in its own settings, because Steam could reload an older value and bring the entry back (same fix as [Steamcord #86](https://github.com/Necrosiak/Steamcord/issues/86)).

**Full changelog:** [v0.5.9...v0.5.10](https://github.com/Necrosiak/BoneCast/compare/v0.5.9...v0.5.10)

## 0.5.9 — 2026-11-09

### Fixes

- The stream title field no longer drops letters or jitters while typing, on both Twitch and YouTube. Typing now only updates the field itself instead of the whole Live section ([#2](https://github.com/Necrosiak/BoneCast/issues/2)).

### Thanks

Thanks to [@dreemur-e](https://github.com/dreemur-e) for the report ([#2](https://github.com/Necrosiak/BoneCast/issues/2)).

**Full changelog:** [v0.5.8...v0.5.9](https://github.com/Necrosiak/BoneCast/compare/v0.5.8...v0.5.9)

## 0.5.8 — 2026-11-03

### Fixes

- **"Add microphone" uses your real microphone.** When Steamcord is installed on a device without a microphone, the system's default microphone can be Steamcord's silent one. BoneCast then streamed silence instead of your voice. It now skips virtual sources and uses the microphone you actually plugged in.
- BoneCast's background process now stops on its own if Decky Loader goes away without stopping it, instead of staying in memory.

**Full changelog:** [v0.5.7...v0.5.8](https://github.com/Necrosiak/BoneCast/compare/v0.5.7...v0.5.8)

## 0.5.7 — 2026-11-02

### New

- **Hide the BoneCast entry in Steam's main menu.** A new option at the top of Settings removes the entry from the menu; the Quick Access panel stays available.

**Full changelog:** [v0.5.6...v0.5.7](https://github.com/Necrosiak/BoneCast/compare/v0.5.6...v0.5.7)

## 0.5.6 — 2026-11-01

### New

- **An expanded BoneCast view.** Open it from the Steam menu or the Quick Access panel for more room to stream, watch, use chat and adjust settings.

### Improved

- Twitch or YouTube and the selected section follow you between the Quick Access panel and expanded view. Both views use the same controls.
- The sidebar and content scroll separately, with the close button kept in view on smaller screens.
- Interface labels and guides are available in all nine supported languages.

### Fixes

- BoneCast, Steamcord and SkullKey keep separate Steam menu entries without adding duplicates when a plugin reloads.

**Full changelog:** [v0.5.5...v0.5.6](https://github.com/Necrosiak/BoneCast/compare/v0.5.5...v0.5.6)


## 0.5.5 — 2026-10-09

- Notify through Steam when a Twitch or YouTube broadcast stops unexpectedly
  and BoneCast cannot restore it within the configured reconnection window.
  The alert works with the QAM closed, is shown once, and is never sent for
  an intentional stop or a successful reconnection. Requested in [#1](https://github.com/Necrosiak/BoneCast/issues/1).
- When streaming and recording together, an RTMP output failure now ends the
  encoder instead of silently continuing the recording with a false LIVE state.
  This lets the reconnection watchdog detect the failure.

## 0.5.4 — 2026-10-08

- Automatic-update notices can now be opened from Steam's notification center.
  They show the details in a controller-friendly dialog; a failed update also
  offers a link to its GitHub release.
- These status notices no longer sound like incoming Steam chat.
- The click route follows [Steamcord PR #71](https://github.com/Necrosiak/Steamcord/pull/71)
  without using Decky's crash-prone native toaster or intercepting real chats.

## 0.5.3 — 2026-10-01

### Resume a stream after a drop

Requested by [dreemur-e](https://github.com/dreemur-e) in
[#1](https://github.com/Necrosiak/BoneCast/issues/1).

A new **Resume after a drop** setting (Off, 15 s by default, 30 s, 1 min or
2 min), shared by Twitch and YouTube:

- **Network drop or encoder crash:** the stream no longer ends. BoneCast waits
  until the streaming server answers again, then goes live again on its own,
  showing "Reconnecting… X s left" in the meantime. Stop cancels it.
- **Stop pressed by mistake (YouTube):** the YouTube live stays open for the
  chosen time. Going live again continues the **same live**, with the same
  link and the same chat, instead of starting a new one.
- **Restart or crash of the device:** going live again within the chosen time
  after the restart also continues the same YouTube live. Otherwise BoneCast
  ends it cleanly.
- A stream that fails within its first seconds (wrong key, bad setting) is not
  retried in a loop.

### Encoder effort

Also suggested by dreemur-e. When the stream is encoded by the processor (no
hardware encoder, like on the Steam Deck), a new **Encoder effort** setting
picks the trade-off: *Light* uses less CPU so the game keeps its frame rate,
*Quality* gives a sharper picture at the same bitrate for more CPU, and
*Balanced* is what BoneCast used until now.

### Fix

- **Endless echo during a stream when Steamcord is installed.** The link that
  plays Discord back in your headset while BoneCast keeps it out of the stream
  could attach to your headset's own sound instead, sending it back into the
  headset 60 ms later, over and over. It now always listens to Discord only.

## 0.5.2 — 2026-10-01

### No more frozen picture when switching games

Reported, measured and largely fixed by [dreemur-e](https://github.com/dreemur-e) in
[#1](https://github.com/Necrosiak/BoneCast/issues/1), on a Steam Deck OLED.

When you switched or closed a game during a stream or a recording, the video
could freeze on the last picture while the sound kept going. Two things caused
it, and the capture now handles both:

- **gamescope creates a new capture stream when the game changes**, with a new
  id. BoneCast stayed on the old one and never looked for the new one. It now
  looks for the current stream every time it reconnects, and switches to it
  about 2 seconds after the picture stops.
- **The same stream can stop sending pictures without any error.** dreemur-e
  measured it every one or two minutes on the Deck, and a reconnection brings
  it back. BoneCast now reconnects after 5 seconds without a picture. Since a
  still screen (a paused menu) also sends nothing, the wait doubles after each
  try, up to 2 minutes, and goes back to 5 seconds once pictures flow again.
- Every reconnection goes through the clean disconnect added in 0.5.1, so it
  can't make gamescope crash.
- When the stream ends during a game switch, the capture reconnects instead of
  stopping, so the live no longer dies.

The watchdog comes from dreemur-e's own patched build, reviewed and merged.
Thank you!

### Resolution and frame rate are now real

The capture always ran at 1280×720 and 30 fps, whatever the stream settings
said: 1080p was an upscaled 720p, and 60 fps repeated every frame twice. The
capture now runs at the chosen resolution (720p, 800p or a real 1080p) and frame
rate. **Source** uses your screen's native size, read without touching the
capture, capped at 1080p. Higher settings use more CPU with software encoding.

## 0.5.1 — 2026-09-30

Requested and tested by [dreemur-e](https://github.com/dreemur-e) in
[#1](https://github.com/Necrosiak/BoneCast/issues/1).

### Fix: stopping a stream or recording could restart Gaming Mode

Stopping could make gamescope crash, which closes the game and restarts the
Steam session. This comes from a bug in gamescope itself: it can crash if a
screen capture disconnects while it is drawing a frame for it. BoneCast used to
cut the capture off abruptly; it now pauses it first, lets gamescope finish the
frame, and only then disconnects. Every stop in testing since has been clean,
including a 23-minute recording and a Twitch live.

### Save recordings to an SD card or an external drive

A new **Save recordings to** choice in Settings lists the internal storage and
every SD card or external drive that is plugged in, with its free space.
Recordings go into a `BoneCast` folder on that drive. If the drive isn't there
when you record, BoneCast saves to the internal storage instead.

### YouTube stream latency

When you're logged in to YouTube, pick the latency of your live: **Normal**
(about 20 s, best quality), **Low** (about 10 s) or **Ultra-low** (about 5 s,
without captions or 1440p and above). It applies to the next live.

### Animated pause screen

Besides an image, the `BoneCast-BRB` folder now takes a looping video:
`brb.mp4`, `brb.webm`, `brb.mkv`, `brb.mov` or `brb.gif`. Its sound is not
used. Animated `.webp` files can't be decoded, so convert them to `.gif` or
`.mp4`.

### Settings tab

- Your Twitch and YouTube accounts now sit together in an **Accounts**
  section, one line each, with *Log out* next to them. Logging out of YouTube
  is no longer in the Live tab, so it can't be tapped by mistake during a
  live.

## 0.5.0 — 2026-09-29

### Log in with YouTube

Requested in [#1](https://github.com/Necrosiak/BoneCast/issues/1).

- **YouTube login**, like Twitch: tap *Log in*, enter the code on
  `google.com/device`, and BoneCast creates the live for you. No stream key
  to copy. Google shows an "unverified app" warning on the way; that's
  expected, tap *Continue*. The stream key still works if you'd rather not
  log in.
- **Title and visibility** (public, unlisted, private) from the QAM. The
  title can be changed **while live**.
- **Write in your own YouTube chat** from the Chat tab.
- **Clear YouTube errors.** Instead of a raw code, BoneCast now says what to
  do, for example when live streaming isn't enabled on your channel yet
  (YouTube takes up to 24 hours the first time).
- **BoneCast reopens on the platform you used last**, Twitch or YouTube, so
  there's one less tap during a live.

### Chat overlay

- **Live events show as highlighted cards**: subs, resubs, gifted subs,
  raids and bits on Twitch; Super Chats, Super Stickers, new members and
  gifted memberships on YouTube.
- **Unlisted YouTube lives** now show in the chat overlay. The overlay used to
  look for the live on your channel page, where only public lives appear.
- **YouTube chat arrives faster**: every 2 seconds instead of up to 10.

### Your own pause screen

- Put an image named `brb.png` (or `.jpg` / `.webp`) in the `BoneCast-BRB`
  folder of your home folder, from Desktop Mode. BoneCast shows it when you
  press Pause, and picks up a new image the next time you press it. 16:9
  works best; other sizes get black bars. No image, or one that can't be
  read, gives the usual pause screen.

### Fix

- Starting two lives within a second or two (Twitch then YouTube, or a double
  tap) could start two encoders at once. Starts now wait for each other, so
  the second one is refused as it should be. Same for the chat overlay.

## 0.4.1 — 2026-09-29

### Going live works on a stock Steam Deck

Reported in [#1](https://github.com/Necrosiak/BoneCast/issues/1).

- **No more virtual camera.** BoneCast used to pass the game image to the
  encoder through a virtual video device (`/dev/video42`), which needs the
  `v4l2loopback` kernel module. SteamOS doesn't load it, and loading it needs
  `sudo`, so on a stock Steam Deck neither Twitch nor YouTube could go live.
  The capture now hands its frames straight to ffmpeg through a pipe: nothing to
  install, no `sudo`, on any Linux.
- **A steady 30 frames per second.** gamescope sends no image while the screen
  doesn't change (a paused menu, a loading screen). The stream then got no video
  at all, and stopping it could hang for seconds and leave an unreadable
  recording. BoneCast now repeats the last image, so the stream never starves
  and stops in a fraction of a second.
- **The pause screen (BRB)** is drawn by the capture itself, with no second
  encoder. It looks the same and switches instantly both ways.
- **Setup hints are in English**, and BoneCast no longer suggests
  `sudo pacman` on SteamOS, whose system is read-only.

### Fix

- Stopping a BoneCast stream also killed Steamcord's screen capture, which has
  the same file name. BoneCast now only stops its own.

## 0.4.0 — 2026-09-28

### YouTube, next to Twitch

BoneCast now has two platforms, each in its own tab with its own settings:
**Twitch** (Live, Watch, Chat, Settings) and **YouTube** (Live, Chat,
Settings). Updates and About live under the ⚙ tab.

- **Go live on YouTube** with your stream key from YouTube Studio. Everything
  from the Twitch side comes along: pause screen (BRB), live mic mute, local
  recording, Discord audio, and **its own stream settings** — resolution,
  bitrate, encoder and so on are no longer shared with Twitch.
- **YouTube chat overlay** over the game, with no account and no API quota:
  type your channel (`@handle`), and it waits for your live to start, then
  connects on its own. Channel owner, moderators and members are coloured,
  Super Chats show their amount.
- **One at a time:** a Twitch live and a YouTube live never run together, and
  neither do the two chat overlays. The other tab says what is running
  instead of offering a button that would fail.
- Logging in with your YouTube account (stream key and title set
  automatically, writing in your chat) is prepared and comes in the next
  update.

### Tabs and icon

- Tabs now look like Steamcord's: rounded tops, the active one underlined in
  its platform's colour, inactive ones dimmed.
- New plugin icon — a bone and a broadcast signal — instead of the Twitch logo.

### Fix

- When the stream process stopped on its own (network drop, rejected key),
  nothing tidied up after it, and starting a live could report a failure even
  though the stream was running: the method meant to watch for this was called
  but had never been written. It now exists and cleans up like a normal stop.


## 0.3.9 — 2026-09-27

### A successful update now says so

After installing an update, the button went back to "Up to date", exactly like
a click that did nothing. It now reads "Updated to vX ✓", with a note to close
and reopen the Quick Access menu to load the new version. Same fix as
[Steamcord #52](https://github.com/Necrosiak/Steamcord/issues/52), reported by
[@bastiHST90](https://github.com/bastiHST90).

## 0.3.8 — 2026-09-22

### Updates that installed but never loaded

Installing an update wrote the new files and stopped there: the plugin reload
that should follow could never happen, so the update only took effect at the
next boot — with nothing said about it either way. Two measured reasons: Decky's
loader is a PyInstaller bundle, so every plugin backend inherits its library path
and `systemctl` cannot even start from one; and restarting a system service is
refused to a plugin that does not run as root. Nothing read the result.

The update button now asks the loader — which does run as root — to reload this
plugin alone, and reports the new version when it is done. Automatic updates say
the update takes effect the next time Steam starts, instead of claiming a reload
that never came.

Found through [Steamcord #52](https://github.com/Necrosiak/Steamcord/issues/52),
reported by [@bastiHST90](https://github.com/bastiHST90); the same defect was in
this plugin.

### Unload

The microphone state was only restored after the audio bridge had been torn
down — an await that never resumes during an unload, so it was skipped whenever
the bridge lingered. It now happens first.

## 0.3.7 — 2026-09-15

### Notifications wait until you stop streaming

A Steam notification that pops up while you are live ends up in the video:
gamescope draws it over the game, and that is the picture BoneCast captures.
The same goes for a local recording, where it would end up in the file.

BoneCast now tells the other plugins when it is **streaming or recording**, and
its own notifications are **held until you stop**. It follows the *Streamer
mode* setting in [Steamcord](https://github.com/Necrosiak/Steamcord)
(Automatic, Always on, Off): with Steamcord installed, Steamcord's notifications
and the toasts of other Decky plugins are held too, and so are those of
[SkullKey](https://github.com/Necrosiak/SkullKey) and
[BC250 Toolkit](https://github.com/Necrosiak/bc250-toolkit-decky). Without
Steamcord, BoneCast's own notifications still wait while it is live or recording.

## 0.3.6 — 2026-09-15

### Watch Twitch over your game

A new **Watch** tab plays up to **four live streams on top of the game** in
Gaming Mode.

- **Followed channels that are live** are listed with a thumbnail, a LIVE badge,
  the viewer count and what they are playing. Tap a card and it plays; tap it
  again to remove it. Channels can also be typed in by name.
- **Layouts** for one to four streams — corners, left or right side, stacked,
  column, grid, picture-in-picture, full screen — plus size, opacity (50 % by
  default) and a 30 or 60 fps cap. Moving a stream no longer leaves a frozen
  copy of it behind, and nothing is drawn under the Steam bars.
- **Sound**: pick whose sound you hear. The first stream you start is heard
  right away; after that your choice is kept. The volume slider (0–150 %)
  changes the level **without cutting the sound**, and the sound comes back on
  its own after a reconnect or a resize — before, it stayed silent until the
  next setting change.
- The sound always goes to your **default audio output**, and follows it if you
  switch outputs while watching. WirePlumber remembers the output of an app
  whose stream was once moved by hand and would have sent every later stream
  there; BoneCast's watch audio opts out of that.
- Stream quality follows the size on screen: a thumbnail does not decode
  1080p.

**Reconnect to Twitch once** after updating if you want the followed-channels
list: it needs a new permission (`user:read:follows`) that existing logins do
not have. Everything else works without it.

Sound and picture are read over two separate connections; they have looked in
sync in testing, but that has not been measured.

## 0.3.5 — 2026-09-13

### Updates no longer stop at the first thing they cannot write, or at DNS

Two separate faults, both silent:

- The update was applied file by file and gave up on the first one it could not
  write — leaving the plugin **half updated**, part old code and part new. It now
  surveys everything first: a code file it cannot write cancels the update
  without touching anything, while documentation, licences and `plugin.json`
  are skipped and the update proceeds.
- The release check ran once, a few seconds after boot, which is often **before
  the network is up** — and nothing retried, so the plugin stayed on its version
  until a boot that happened to be luckier. It now retries while the failure is
  the network. On the machine this was found on, three boots out of four had
  been dying on `Temporary failure in name resolution`.

When an update genuinely cannot be applied, the plugin now says so instead of
writing one line to a log nobody reads.

### A stray decorator that would have broken updates on a newer Python

`_autoupdate_check` carried two stacked `@classmethod` decorators — a leftover
from a section header, present since the first commit. The bundled Python still
accepts that; chaining `classmethod` was removed in Python 3.13, so the day
Decky moves on, the update check would have raised `'classmethod' object is not
callable` at startup and stopped there.

## 0.3.4 — 2026-08-25

### Fixed

- **The active Steam account could no longer be identified, after Steam changed
  its files.** Steam stopped publishing a numeric `ActiveUser` in `registry.vdf`
  — it now publishes `AutoLoginUser`, holding the account *name* — and dropped
  `MostRecent` from `loginusers.vdf` in favour of `AutoLogin` and `Timestamp`.
  Both probes came back empty and everything fell back to a generic profile.
  The account is now resolved from `AutoLoginUser` matched by name, then
  `AutoLogin`, then the most recent `Timestamp`; the older keys are still tried
  first, so an older Steam behaves exactly as before.

## 0.3.3 — 2026-08-09

### Fixed

- **The in-plugin updater could not update anything on a normal install, and
  said it had.** Decky root-owns the plugin's top-level directory, so creating
  the temporary file the updater writes through failed with `Permission
  denied` — even though the files being replaced belong to the user. Writing
  in place is now used as a fallback when the temporary file cannot be created
  but the destination exists and is writable.

  Worse, the failure was reported as a success: `apply()` returns a dict, and
  `{"ok": False, "error": …}` is always truthy in Python, so the auto-updater
  logged "update installed" and restarted Decky anyway — on every boot, since
  the installed version never changed. It now reads the result and logs why it
  gave up.

## 0.3.2 — 2026-08-09

### Fixed

- **Controller navigation in rows of buttons.** `flow-children="horizontal"`
  is not a value the Steam client's focus engine accepts: it falls through to
  a default branch that logs `Unhandled flow-children` on every render and
  produces no focus flow at all, which can break controller navigation and
  even swallow state updates on rows that re-render often. Replaced with
  `row`. This was fixed in the repository on 2026-07-23 and never made it
  into a release until now.

## 0.3.1 — 2026-07-20

### Changed
- **Monochrome SVG icons across the QAM UI**, matching the rest of the
  Necrosiak plugin suite (Steamcord v1.16.1). Color emoji (save, controller,
  broadcast, clip, mic, key, send, refresh, GitHub, logout, tabs) were
  replaced with monochrome vector icons that inherit the surrounding text
  size and color.

### Fixed
- **In-plugin updates failed on root-owned installs.** The updater overwrote
  files with `shutil.copy2`, which ends with a `chmod` on the destination —
  something a non-root process cannot do on root-owned files even when they
  are world-writable. Files are now replaced via a temp file + atomic
  `os.replace`, which only needs write permission on the directory — and
  every replaced file becomes owned by the user, so a root-owned install
  heals itself as it updates.

## 0.3.0 — 2026-07-12

> ⚠️ This release adds Twitch permissions (`clips:edit`, `user:write:chat`).
> **Existing logins must reconnect once** — the plugin detects it and asks.

### Added
- **🌍 Full UI localization** — the plugin interface is now translated into
  9 languages (EN/FR/DE/ES/IT/PT/NL/PL/RU) and follows your SteamOS language
  automatically, like the rest of the Necrosiak suite.
- **🎬 Instant clips** — while live, one button clips the last ~30 seconds
  through the Twitch API (the clip is published to your dashboard ~15 s later).
- **💬 Send chat messages** — talk in your own Twitch chat straight from the
  QAM, next to the read-only overlay.
- **⏸️ BRB mode** — one tap replaces the game feed with a clean pause screen
  and mutes your microphone; one tap brings the game back. The RTMP stream
  never drops, so viewers stay connected.
- **⏺️ Local recording** — record your session as an MKV in
  `~/Videos/BoneCast/` (localized XDG folder), either alongside the live
  stream (single-encode `tee`, no extra CPU cost) or **without streaming at
  all** via the new "record without streaming" button. The file path is shown
  when you stop.
- Status badges in the Go-live panel now distinguish **live / paused (BRB) /
  recording**.

### Fixed
- **Overlay settings finally apply live.** Position, size and opacity changes
  from the QAM had no effect: in WebKitGTK a `fetch()` on a `file://` URL
  returns HTTP status 0 even on success, so the overlay discarded every state
  update. Changes now apply within ~1 s.
- **Overlay stays visible when Big Picture has the focus** — the overlay
  window is now on the KDE on-screen-display layer (like the volume popup)
  instead of relying on keep-above, which a focused fullscreen window beats.
- The overlay no longer inherits the plugin's PyInstaller `LD_LIBRARY_PATH`
  (spurious libssl/gio warnings in the logs).
- Leftover Steamcord naming purged from the overlay (window title, default
  state directory).

## 0.2.2 — 2026-07-10

### Fixed
- **Debian/Ubuntu compatibility:** the capture feeder ran the hardcoded
  `/usr/bin/python`, which does not exist on Debian/Ubuntu. The system python
  is now resolved from `PATH`.

### Added
- **libx264 probe before going live.** Fedora's default `ffmpeg` (ffmpeg-free)
  ships without the H.264 software encoder — the stream now fails with a clear
  message pointing at the full RPM Fusion ffmpeg instead of an opaque ffmpeg
  crash. `get_encoders` also reports x264 availability.
- **GStreamer/PipeWire pre-check** before starting the capture: missing python
  bindings or `pipewiresrc` (stock Arch/Fedora/Debian) now produce the exact
  package command for your OS in the QAM (new `no_gst` error).
- openSUSE (`zypper`) is now covered by the OS-specific install hints; unknown
  stream errors now display the backend hint when available.

## 0.2.1 — 2026-07-09

### Fixed
- **Update failures are now visible.** When installing an update fails — for
  example on a root-owned local install (`Permission denied`) — the panel
  shows the exact error under the update button instead of staying on
  "installing…" forever. The silent boot-time auto-update path is unchanged
  (failures were already logged).

## 0.2.0 — 2026-07-09

### Added
- **Runtime dependency checks** — one build for every Linux distro: going live
  now verifies what the machine has.
- **ffmpeg presence check** before starting a stream, with the exact install
  command for the detected package manager (pacman / rpm-ostree / dnf / apt).
- **Better v4l2loopback errors.** The "no loopback" error now distinguishes
  "module not installed" (package + modprobe command) from "installed but not
  loaded" (modprobe only), shown right under the live button.

## 0.1.0 — 2026-07-07

Initial release — Twitch split out of Steamcord into its own plugin.

- Twitch login via OAuth device flow (gamepad friendly), stream key fetched
  automatically through the Helix API.
- Go live / stop from the QAM (gamescope → v4l2 loopback → ffmpeg → RTMP),
  hardware encoder auto-detection with software x264 fallback.
- Editable stream title and automatic game category.
- Transparent read-only chat overlay over the game (native + BTTV/7TV/FFZ
  emotes).
- Live mic mute, per-account stream settings, optional Discord audio bridge
  via Steamcord.
- Release-based auto-update.
