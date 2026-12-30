# BoneCast 🦴📡

**Стримы на Twitch и YouTube прямо из игрового режима Steam.**

[![Release](https://img.shields.io/github/v/release/Necrosiak/BoneCast?style=flat-square)](https://github.com/Necrosiak/BoneCast/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/Necrosiak/BoneCast/total?style=flat-square)](https://github.com/Necrosiak/BoneCast/releases)

🌍 [English](../README.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Português](README.pt.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · **Русский**

Плагин [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) для Steam Deck, Steam Machine, Bazzite, SteamOS и других Linux. Всё делается с геймпада, без рабочего стола.

<p align="center">
  <img src="img/bonecast-golive.jpg" width="49%" alt="BoneCast"/>
  <img src="img/bonecast-settings.jpg" width="49%" alt="BoneCast: Output + Config"/>
</p>

## Возможности

- 🔴 **Twitch, YouTube или любой RTMP-сервис** (TikTok, Kick…): для Twitch и YouTube вход по коду, без ключа трансляции
- 💬 **Чат поверх игры**, [который может читать голос](FEATURES.ru.md#voice), со смайлами, подписками, рейдами и Super Chat
- 📷 **Веб-камера или PNG-аватар**, следующий за голосом
- ⏸️ **Экран паузы** со своей картинкой или видео и отключение микрофона в эфире
- 🎬 **Мгновенные клипы Twitch и локальная запись**, даже без стрима
- 🩺 **Состояние стрима и оповещения** (StreamElements, Streamlabs…)
- 📺 **Просмотр до четырёх стримов Twitch** поверх игры
- 🎧 **Голос Discord в стриме** вместе со [Steamcord](https://github.com/Necrosiak/Steamcord)

## Установка

1. Установите [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader).
2. В настройках Decky включите **режим разработчика**, откройте **Разработчик** → *Установить плагин по URL* и вставьте:
   ```
   https://github.com/Necrosiak/BoneCast/releases/latest/download/BoneCast.zip
   ```
3. Decky предупредит, что плагин не из его магазина: подождите 5 секунд и подтвердите. Дальше плагин обновляется сам.

## Документация

- [Все возможности подробно](FEATURES.ru.md)
- [Заметки по дистрибутивам Linux](OS-NOTES.md)
- [История версий](../CHANGELOG.md)
- [Авторы и благодарности](../CREDITS.md)

## Ошибки и идеи

Откройте [issue](https://github.com/Necrosiak/BoneCast/issues), даже по мелочи. Больше всего помогают версия плагина, ваша система и журналы (**Сохранить журналы в «Загрузки»** в настройках, или `~/homebrew/logs/BoneCast/`).

---

[Ko-fi](https://ko-fi.com/nekyron) ☕ · [Лицензия](../LICENSE)

<sub>ИИ (Claude от Anthropic и Codex от OpenAI) используется для обратной разработки, программирования и документации, но не для графики и художественных текстов. Всё публикуемое проверяет человек, ответственность за результат несу я.</sub>
