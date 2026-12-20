# BoneCast: Funkcje

[← Powrót do README](README.pl.md) · [Wersja angielska](FEATURES.md) jest najbardziej aktualna.

**Widok rozszerzony** — Otwórz BoneCast z głównego menu Steam lub wybierz **Otwórz widok rozszerzony** w panelu szybkiego dostępu. Pasek boczny udostępnia te same funkcje co panel.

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
- **⏸️ Tryb BRB** — jedno naciśnięcie zastępuje obraz gry czystym ekranem pauzy i wycisza mikrofon; kolejne przywraca grę. Transmisja nigdy się nie zrywa. **Własny ekran pauzy** *(0.5.0)*: w trybie pulpitu umieść obraz o nazwie `brb.png` w folderze `BoneCast/scenes/brb` w folderze domowym. Także animowany *(0.5.1)*: `brb.mp4`, `brb.webm` lub `brb.gif`, w pętli.
- **⏺️ Nagrywanie lokalne** — zapisz sesję jako MKV w `~/Wideo/BoneCast/`, równolegle do transmisji na żywo lub **w ogóle bez streamowania** (bez udziału klucza streamowania). Zapisuj w pamięci wewnętrznej, na karcie SD lub na dysku zewnętrznym *(0.5.1)*.
- **Wyciszanie mikrofonu na żywo** — wytnij mikrofon **na streamie** jednym naciśnięciem, bez zatrzymywania transmisji (i bez wyciszania rozmowy na Discordzie).
- **Ustawienia streamu per konto** — rozdzielczość, fps, bitrate wideo/audio, interwał klatek kluczowych oraz **automatycznie wykrywany enkoder** (NVENC ▸ VAAPI ▸ programowy x264). Proponowane są tylko enkodery, które naprawdę działają na Twoim sprzęcie.
- **Most audio Discorda** *(gdy zainstalowany jest [Steamcord](https://github.com/Necrosiak/Steamcord))*: opcjonalny przełącznik miksuje Twój **głos z Discorda** do streamu, dzięki czemu widzowie słyszą Twoją drużynę — a Ty nadal słyszysz ją normalnie.
- **Czytanie czatu** *(nowość w 0.14.0)*: głos czyta Ci czat podczas transmisji i słyszysz go tylko Ty. Osobna opcja odtwarza go także w transmisji. Obie są domyślnie wyłączone. Jedna wiadomość naraz, z wybraną przerwą; spam, linki, komendy, emotki i boty są pomijane. Dla dziesięciu języków można pobrać opcjonalny naturalny głos (około 30 MB).

<a id="voice"></a>

## Ustawianie głosu czatu

Wszystko jest wyłączone, dopóki tego nie włączysz, i nic nie jest pobierane bez Twojej zgody.

1. W BoneCast otwórz **Stream → Czat** i znajdź kartę **Czytanie czatu**.
2. Włącz **Czytaj czat na głos**. Głos mówi tylko podczas transmisji i słyszysz go tylko Ty.
3. Wybierz **Język głosu**, a potem **Głos**: **Lekki (robot)** działa od razu; naturalny, na przykład *Gosia (naturalny)*, brzmi bardziej ludzko.
4. Aby użyć naturalnego głosu, naciśnij **Pobierz ten głos**, gdy nie nadajesz (około 30 MB). Usuniesz go w tym samym miejscu.
5. Naciśnij **Wypróbuj głos**, a potem ustaw głośność, szybkość i przerwę między wiadomościami.
6. Jeśli widzowie też mają go słyszeć, włącz **Odtwarzaj głos także w transmisji**. To osobna opcja.

Sprawdzone w prawdziwej transmisji na Twitchu, po francusku, z uruchomioną grą: działało idealnie. Czat YouTube nie był jeszcze testowany.

## Jak to działa

Twitch nie ma API do wypychania wideo, więc wejście na żywo zawsze oznacza **push RTMP** pod spodem. BoneCast zajmuje się tym za Ciebie:

1. **Przepływ OAuth z kodem urządzenia** loguje Cię do Twitcha i pobiera klucz streamowania, tytuł i kategorię przez API Helix — nigdy nie dotykasz klucza.
2. Obraz gry jest przechwytywany z **gamescope** i przekazywany bezpośrednio do **ffmpeg** przez potok (bez wirtualnej kamery, nic do instalowania), który go koduje (sprzętowo, gdy to możliwe, programowo `libx264` w przeciwnym razie) i wysyła do `rtmp://…/<twój-klucz>`.
3. **Nakładka czatu** to przezroczysta powierzchnia WebKit wyniesiona na warstwę external-overlay gamescope, która anonimowo czyta IRC Twitcha i renderuje emotki.

Wszystkim steruje się z QAM i wszystko przeżywa restarty.
