# BoneCast 🦴📡

<!-- expanded-navigation -->
**Widok rozszerzony** — Otwórz BoneCast z głównego menu Steam lub wybierz **Otwórz widok rozszerzony** w panelu szybkiego dostępu. Pasek boczny udostępnia te same funkcje co panel.


**Nowość w v0.5.4:** powiadomienia o aktualizacji można otworzyć w Steam. Okno dostosowane do kontrolera pokazuje szczegóły, a przy błędzie link do wydania.

**Twitch i YouTube w Trybie Gry Steam** — wtyczka [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) dla Steam Deck / Bazzite / SteamOS.

🌍 **Języki:** [English](../README.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Português](README.pt.md) · [Nederlands](README.nl.md) · **Polski** · [Русский](README.ru.md)

> Część pakietu wtyczek Necrosiak, obok
> [SkullKey](https://github.com/Necrosiak/SkullKey),
> [Steamcord](https://github.com/Necrosiak/Steamcord) i BC250-Toolkit.
> Interfejs wtyczki jest przetłumaczony na 13 języków (w tym chiński uproszczony i tradycyjny, japoński i koreański) i automatycznie podąża za językiem SteamOS.

---

## Co robi

BoneCast umieszcza wszystko, czego potrzebujesz do streamowania na **Twitch**, bezpośrednio w **Menu szybkiego dostępu** Steam — bez pulpitu, bez klawiatury, w pełni obsługiwane padem od logowania aż po wejście na żywo.

- **Jedno logowanie do Twitcha** *(kod urządzenia — przyjazny padowi)*: wpisujesz krótki kod na `twitch.tv/activate`, a BoneCast pobiera Twój **klucz streamowania automatycznie**. Nigdy więcej ręcznego kopiowania.
- **▶️ YouTube** *(nowość w 0.4.0)* — nadawaj na YouTube za pomocą klucza transmisji, z **własnymi ustawieniami** (rozdzielczość, bitrate, enkoder, mikrofon, dźwięk Discorda, nagrywanie), ekranem pauzy i wyciszaniem mikrofonu na żywo, a do tego **nakładka czatu YouTube** na grze, bez konta. Zawsze tylko jedna transmisja i jedna nakładka czatu: Twitch i YouTube nigdy nie działają razem. **Nowość w 0.5.0:** zaloguj się kontem YouTube (kod na `google.com/device`), a BoneCast utworzy transmisję za Ciebie, z tytułem, widocznością i własnym czatem z QAM, bez klucza transmisji. Wybierz opóźnienie transmisji (normalne, niskie lub bardzo niskie) *(0.5.1)*.
- **Wejdź na żywo z QAM** — jeden przycisk uruchamia i zatrzymuje strumień RTMP. Podczas nadawania widoczna jest plakietka **● NA ŻYWO**.
- **🩺 Stan transmisji** *(nowość w 0.9.3)* — podczas transmisji QAM pokazuje rzeczywisty bitrate, klatki na sekundę, utracone klatki, obciążenie kodera i to, czy dźwięk gry i twój mikrofon trafiają do streamu, z zieloną, pomarańczową lub czerwoną lampką.
- **Edytowalny tytuł streamu** — ustawiany z wtyczki, zmienialny **nawet w trakcie transmisji**.
- **Automatyczna kategoria gry** — odczytywana z uruchomionej gry Steam (działa też dla skrótów spoza Steam) i aktualizowana na bieżąco. Gdy gra nie ma pasującej kategorii Twitcha, używane jest *Just Chatting*.
- **Przezroczysta nakładka czatu** — czat Twitcha (tylko do odczytu) rysowany **nad grą** w Trybie Gry (warstwa external-overlay gamescope), z emotkami natywnymi + **BTTV / 7TV / FFZ**. Pozycję, rozmiar i przezroczystość ustawiasz na żywo z QAM, a nakładka pozostaje widoczna nawet gdy Big Picture ma fokus. Suby, rajdy i bitsy (Twitch), Super Chaty i nowi członkowie (YouTube) pojawiają się jako wyróżnione karty *(0.5.0)*.
- **📺 Oglądaj Twitcha nad grą** — do **czterech transmisji** wyświetlanych nad grą w Trybie gry. Twoje **obserwowane kanały na żywo** są na liście z miniaturą i liczbą widzów: dotknij i transmisja rusza. Układ, rozmiar, krycie i liczbę klatek ustawiasz w QAM; wybierasz, **czyj dźwięk** słyszysz, z osobną głośnością, zawsze na domyślnym wyjściu audio. *(Obserwowane kanały wymagają jednorazowego ponownego połączenia z Twitchem po aktualizacji, aby nadać nowe uprawnienie.)*
- **🎬 Błyskawiczne klipy** — podczas transmisji jeden przycisk wycina ostatnie 15, 30, 45 lub 60 sekund (do wyboru) przez API Twitcha; klip pojawia się na Twoim panelu po około 15 sekundach. Albo ustaw skrót na padzie (przytrzymany pół sekundy), który działa też w grze.
- **🔔 Alerty na transmisji** *(nowość w 0.9.0)* — wklej link źródła przeglądarki z usługi alertów (StreamElements, Streamlabs…), a alerty z animacjami i dźwiękami pojawią się na transmisji jak w OBS. Widzowie je widzą, Twój ekran pozostaje czysty. Strona działa w ukrytym widoku przeglądarki Steam, więc działa też na SteamOS.
- **💬 Pisz na własnym czacie** — wysyłaj wiadomości na swój czat Twitcha prosto z QAM, bez żonglowania klawiaturą nad pulpitem.
- **⏸️ Tryb BRB** — jedno naciśnięcie zastępuje obraz gry czystym ekranem pauzy i wycisza mikrofon; kolejne przywraca grę. Transmisja nigdy się nie zrywa. **Własny ekran pauzy** *(0.5.0)*: w trybie pulpitu umieść obraz o nazwie `brb.png` w folderze `BoneCast-BRB` w folderze domowym. Także animowany *(0.5.1)*: `brb.mp4`, `brb.webm` lub `brb.gif`, w pętli.
- **⏺️ Nagrywanie lokalne** — zapisz sesję jako MKV w `~/Wideo/BoneCast/`, równolegle do transmisji na żywo lub **w ogóle bez streamowania** (bez udziału klucza streamowania). Zapisuj w pamięci wewnętrznej, na karcie SD lub na dysku zewnętrznym *(0.5.1)*.
- **Wyciszanie mikrofonu na żywo** — wytnij mikrofon **na streamie** jednym naciśnięciem, bez zatrzymywania transmisji (i bez wyciszania rozmowy na Discordzie).
- **Ustawienia streamu per konto** — rozdzielczość, fps, bitrate wideo/audio, interwał klatek kluczowych oraz **automatycznie wykrywany enkoder** (NVENC ▸ VAAPI ▸ programowy x264). Proponowane są tylko enkodery, które naprawdę działają na Twoim sprzęcie.
- **Most audio Discorda** *(gdy zainstalowany jest [Steamcord](https://github.com/Necrosiak/Steamcord))*: opcjonalny przełącznik miksuje Twój **głos z Discorda** do streamu, dzięki czemu widzowie słyszą Twoją drużynę — a Ty nadal słyszysz ją normalnie.

---

## Jak to działa

Twitch nie ma API do wypychania wideo, więc wejście na żywo zawsze oznacza **push RTMP** pod spodem. BoneCast zajmuje się tym za Ciebie:

1. **Przepływ OAuth z kodem urządzenia** loguje Cię do Twitcha i pobiera klucz streamowania, tytuł i kategorię przez API Helix — nigdy nie dotykasz klucza.
2. Obraz gry jest przechwytywany z **gamescope** i przekazywany bezpośrednio do **ffmpeg** przez potok (bez wirtualnej kamery, nic do instalowania), który go koduje (sprzętowo, gdy to możliwe, programowo `libx264` w przeciwnym razie) i wysyła do `rtmp://…/<twój-klucz>`.
3. **Nakładka czatu** to przezroczysta powierzchnia WebKit wyniesiona na warstwę external-overlay gamescope, która anonimowo czyta IRC Twitcha i renderuje emotki.

Wszystkim steruje się z QAM i wszystko przeżywa restarty.

---

## 📸 Zrzuty ekranu

<p align="center">
  <img src="img/bonecast-golive.jpg" width="60%" alt="Panel wejścia na żywo"/>
</p>

## Instalacja

1. Zainstaluj [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader).
2. Włącz **Tryb dewelopera** w ogólnych ustawieniach Decky, następnie ustawienia Decky → **Deweloper** → *Zainstaluj wtyczkę z adresu URL*:
   `https://github.com/Necrosiak/BoneCast/releases/latest/download/BoneCast.zip`
   (albo pobierz `BoneCast.zip` ze strony [Releases](https://github.com/Necrosiak/BoneCast/releases) i zainstaluj z pliku ZIP).
   > ⚠️ Od Decky Loader 3.3 pojawia się tu ostrzeżenie *Third-Party Plugin Installation*, bo wtyczka nie pochodzi z Decky Store. To normalne: odczekaj 5 sekund i potwierdź. Pojawia się tylko raz, a aktualizacje instalują się potem same.
3. Otwórz **Menu szybkiego dostępu → BoneCast**, zaloguj się do Twitcha i wejdź na żywo.

BoneCast **aktualizuje się automatycznie** z GitHub Releases (do wyłączenia w sekcji *Aktualizacje* wtyczki).

---

## 🐧 Kompatybilność

BoneCast celuje w **każdą dystrybucję Linuksa**, która potrafi uruchomić Steam
w Trybie Gry / Big Picture: jeden build, wykrywanie w czasie działania
wszystkiego, co zewnętrzne (ffmpeg, libx264, GStreamer), oraz
dokładne polecenie instalacji dla Twojego menedżera pakietów wyświetlane w
QAM, gdy czegoś brakuje. Uwagi o pakietach per dystrybucja:
[OS-NOTES.md](OS-NOTES.md).

## 🐛 Błędy i pomysły — nie wahaj się!

Znalazłeś błąd, coś dziwnie działa na Twojej dystrybucji albo brakuje funkcji?
**Otwórz [issue](https://github.com/Necrosiak/BoneCast/issues)** — każde
zgłoszenie bezpośrednio kształtuje to, co powstanie dalej. Jeśli możesz,
podaj:

- swoją dystrybucję i wersję (Bazzite 42, CachyOS, Ubuntu 24.04…) oraz GPU (dla sond enkodera)
- wersję wtyczki i co robiłeś (wejście na żywo, nakładka, OAuth…)
- czego oczekiwałeś, a co się stało
- logi: `~/homebrew/logs/BoneCast/`

Prośby o funkcje i zgłoszenia „działa!" na nietypowych konfiguracjach są
równie cenne.

## Autorzy

Stworzone i utrzymywane przez **Necrosiak**. Część pakietu wtyczek Necrosiak dla Trybu Gry Steam. Podziękowania dla [dreemur-e](https://github.com/dreemur-e) za testy na Steam Deck OLED, pomysły do YouTube i strażnika przechwytywania, który usunął zamrożony obraz ([#1](https://github.com/Necrosiak/BoneCast/issues/1)).

Dziękuję też [dreemur-e](https://github.com/dreemur-e) za zgłoszenia dotyczące mikrofonu, tytułu i przycięć ([#2](https://github.com/Necrosiak/BoneCast/issues/2), poprawione w v0.5.9; [#16](https://github.com/Necrosiak/BoneCast/issues/16), v0.8.11–v0.9.1; kod poprawki przy zmianie gry i panelu stanu transmisji, v0.9.3) oraz pomysł z TikTokiem, z którego powstał własny RTMP ([#4](https://github.com/Necrosiak/BoneCast/issues/4), v0.6.0); [numeraltrace](https://github.com/numeraltrace) za prośbę o kamerę ([#3](https://github.com/Necrosiak/BoneCast/issues/3), v0.7.0; [#7](https://github.com/Necrosiak/BoneCast/issues/7), v0.12.0: pasek live nad grą; [#35](https://github.com/Necrosiak/BoneCast/issues/35), v0.12.1: numer wersji w aktualizacjach) i nakładkę czatu podczas każdej transmisji ([#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.9.9) oraz układ nowego menu (v0.9.10) oraz zgłoszenie dotyczące suwaków (v0.9.11; [#23](https://github.com/Necrosiak/BoneCast/issues/23), [#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.10.0); oraz [objectivecause](https://github.com/objectivecause) za testy nakładki czatu na SteamOS na Legion Go S ([#5](https://github.com/Necrosiak/BoneCast/issues/5), v0.7.1 i v0.7.2; [#22](https://github.com/Necrosiak/BoneCast/issues/22), v0.10.0).

Dziękuję [th3tricster](https://github.com/th3tricster) za pomysły z długością klipów, skrótem klipu na padzie i alertami na transmisji ([#30](https://github.com/Necrosiak/BoneCast/issues/30), v0.8.13, v0.9.2, v0.9.5, v0.11.0; [#28](https://github.com/Necrosiak/BoneCast/issues/28), v0.9.0, v0.9.4; [#29](https://github.com/Necrosiak/BoneCast/issues/29), v0.9.6, v0.9.7, v0.9.8, v0.10.0; [#33](https://github.com/Necrosiak/BoneCast/issues/33), v0.10.0). Podziękowania dla [thedavidweng](https://github.com/thedavidweng) za tłumaczenia na chiński uproszczony i tradycyjny, japoński i koreański ([#31](https://github.com/Necrosiak/BoneCast/pull/31), v0.9.4; [#34](https://github.com/Necrosiak/BoneCast/pull/34), v0.12.0: przycięcie do 16:9). Podziękowania dla [lprencipe](https://github.com/lprencipe) za logi z ROG Xbox Ally X i pomysł na 900p ([#10](https://github.com/Necrosiak/BoneCast/issues/10), v0.8.3; [#24](https://github.com/Necrosiak/BoneCast/issues/24), v0.10.0, v0.11.0: pomysł kamery na pełnym ekranie). Podziękowania dla [nightnightaim](https://github.com/nightnightaim) za pomysł na awatar PNG ([#18](https://github.com/Necrosiak/BoneCast/issues/18), v0.12.0).

## Informacja o AI

Przy tworzeniu tego projektu korzystano z AI (Claude od Anthropic i Codex od OpenAI) — do inżynierii wstecznej, programowania i dokumentacji. **Nie** do grafiki ani twórczego pisania. Wszystko, co publikowane, przechodzi przez człowieka, a za wynik odpowiadam ja. Jeśli ci to nie odpowiada, teraz już wiesz.

## Wesprzyj rozwój

Jeśli ten projekt jest dla Ciebie przydatny, możesz wesprzeć jego dalszy rozwój na [Ko-fi](https://ko-fi.com/nekyron).

[![Wesprzyj mnie na Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/nekyron)
