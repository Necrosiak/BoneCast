# BoneCast: Funciones

[← Volver al README](README.es.md) · La [versión en inglés](FEATURES.md) es la más actualizada.

**Vista ampliada** — Abre BoneCast desde el menú principal de Steam o elige **Abrir vista ampliada** en su panel de acceso rápido. La barra lateral ofrece las mismas funciones que el panel.

BoneCast pone todo lo necesario para transmitir en **Twitch** directamente en el **Menú de acceso rápido** de Steam — sin escritorio, sin teclado, pensado para el mando desde el inicio de sesión hasta salir en directo.

- **Un único inicio de sesión en Twitch** *(código de dispositivo — apto para mando)*: introduces un código corto en `twitch.tv/activate` y BoneCast obtiene tu **clave de transmisión automáticamente**. Nunca más copiar y pegar.
- **▶️ YouTube** *(nuevo en 0.4.0)* — sal en directo en YouTube con tu clave de transmisión, con **sus propios ajustes** (resolución, bitrate, codificador, micro, audio de Discord, grabación), pantalla de pausa y silencio del micro en directo, además de un **overlay del chat de YouTube** sobre el juego, sin cuenta. Un solo directo y un solo overlay de chat a la vez: Twitch y YouTube nunca funcionan juntos. **Nuevo en 0.5.0:** inicia sesión con tu cuenta de YouTube (un código en `google.com/device`) y BoneCast crea el directo por ti, con tu título, la visibilidad y tu propio chat desde el QAM, sin clave de transmisión. Elige la latencia del directo (normal, baja o ultrabaja) *(0.5.1)*.
- **Sal en directo desde el QAM** — un botón inicia y detiene el flujo RTMP. Una insignia **● EN DIRECTO** se muestra mientras transmites.
- **🩺 Estado del directo** *(nuevo en 0.9.3)* — durante el directo, el QAM muestra el bitrate real, las imágenes por segundo, las imágenes perdidas, la carga del codificador y si el sonido del juego y tu micro llegan al directo, con un indicador verde, naranja o rojo.
- **Título del directo editable** — se define desde el plugin y se puede cambiar **incluso en directo**.
- **Categoría de juego automática** — leída del juego de Steam en ejecución (también funciona con accesos directos no-Steam) y actualizada al vuelo. Si un juego no tiene categoría de Twitch equivalente, se usa *Just Chatting*.
- **Overlay de chat transparente** — el chat de Twitch en solo lectura dibujado **sobre el juego** en Modo Juego (plano external-overlay de gamescope), con emotes nativos + **BTTV / 7TV / FFZ**. La posición, el tamaño y la opacidad se ajustan en vivo desde el QAM, y sigue visible incluso con Big Picture en primer plano. Los subs, raids y bits (Twitch), los Super Chats y nuevos miembros (YouTube) aparecen como tarjetas destacadas *(0.5.0)*.
- **📺 Ve Twitch sobre tu juego** — hasta **cuatro directos** dibujados sobre el juego en el Modo Juego. Tus **canales seguidos en directo** aparecen con miniatura y número de espectadores: tócalo y empieza. Disposición, tamaño, opacidad y fotogramas se ajustan desde el QAM; eliges **qué sonido** escuchas, con su propio volumen, siempre en tu salida de audio predeterminada. *(Los canales seguidos requieren volver a conectar Twitch una vez tras actualizar, para conceder el nuevo permiso.)*
- **🎬 Clips instantáneos** — en directo, un botón recorta los últimos 15, 30, 45 o 60 segundos (a elegir) mediante la API de Twitch; el clip aparece en tu panel unos 15 segundos después. O define un atajo de mando (mantenido medio segundo), que también funciona jugando.
- **🔔 Alertas en el directo** *(nuevo en 0.9.0)* — pega el enlace de fuente de navegador de tu servicio de alertas (StreamElements, Streamlabs…) y sus alertas, con animaciones y sonidos, aparecen en tu directo como en OBS. Tus espectadores las ven; tu pantalla queda limpia. La página se ejecuta en una vista de navegador de Steam oculta, así que también funciona en SteamOS.
- **💬 Habla en tu propio chat** — envía mensajes a tu chat de Twitch directamente desde el QAM, sin malabares de teclado sobre el escritorio.
- **⏸️ Modo BRB** — un toque sustituye la imagen del juego por una pantalla de pausa limpia y silencia tu micrófono; otro toque te trae de vuelta. La transmisión nunca se corta. **Tu propia pantalla de pausa** *(0.5.0)*: desde el modo Escritorio, pon una imagen llamada `brb.png` en la carpeta `BoneCast/scenes/brb` de tu carpeta personal. También animada *(0.5.1)*: `brb.mp4`, `brb.webm` o `brb.gif`, en bucle.
- **⏺️ Grabación local** — guarda tu sesión como MKV en `~/Vídeos/BoneCast/`, en paralelo al directo o **sin transmitir nada** (sin clave de transmisión de por medio). Guarda en el almacenamiento interno, una tarjeta SD o un disco externo *(0.5.1)*.
- **Silenciar el micro en directo** — corta tu micrófono **en la transmisión** con un toque, sin detener el directo (y sin silenciar tu llamada de Discord).
- **Ajustes de transmisión por cuenta** — resolución, fps, tasa de bits de vídeo/audio, intervalo de fotogramas clave y un **codificador autodetectado** (NVENC ▸ VAAPI ▸ x264 por software). Solo se ofrecen los codificadores que realmente funcionan en tu hardware.
- **Puente de audio de Discord** *(si [Steamcord](https://github.com/Necrosiak/Steamcord) está instalado)*: un interruptor opcional mezcla tu **voz de Discord** en la transmisión, para que tu grupo sea escuchado por los espectadores — mientras tú los sigues oyendo con normalidad.
- **Lectura del chat** *(nuevo en 0.14.0)*: una voz te lee el chat durante el directo y solo tú la oyes. Otra opción la hace sonar también en el directo. Ambas están desactivadas al principio. Un mensaje a la vez, con la pausa que elijas; se saltan el spam, los enlaces, los comandos, los emotes y los bots. Se puede descargar una voz natural opcional para diez idiomas (unos 30 MB).

<a id="voice"></a>

## Configurar la voz del chat

Todo está desactivado hasta que lo actives, y no se descarga nada sin tu permiso.

1. En BoneCast, abre **Emisión → Chat** y busca la tarjeta **Lectura del chat**.
2. Activa **Leer el chat en voz alta**. La voz solo habla durante un directo, y solo tú la oyes.
3. Elige el **Idioma de la voz** y luego la **Voz**: **Ligera (robótica)** funciona al momento; una natural, como *Dave (natural)*, suena más humana.
4. Para una voz natural, pulsa **Descargar esta voz** cuando no estés en directo (unos 30 MB). Puedes borrarla en el mismo sitio.
5. Pulsa **Probar la voz** y ajusta el volumen, la velocidad y la pausa entre mensajes.
6. Para que tus espectadores también la oigan, activa **Oír también la voz en el directo**. Es una opción aparte.

Probado en un directo real de Twitch, en francés, con un juego en marcha: funcionó perfectamente. El chat de YouTube aún no se ha probado.

## Cómo funciona

Twitch no tiene API de envío de vídeo, así que salir en directo siempre implica un **push RTMP** por debajo. BoneCast se encarga por ti:

1. El **flujo OAuth por código de dispositivo** te conecta a Twitch y obtiene tu clave de transmisión, tu título y tu categoría mediante la API Helix — nunca tocas la clave.
2. La imagen del juego se captura desde **gamescope** y pasa directamente a **ffmpeg** por una tubería (sin cámara virtual, nada que instalar), que la codifica (por hardware si está disponible, con `libx264` por software si no) y la envía a `rtmp://…/<tu-clave>`.
3. El **overlay de chat** es una superficie WebKit transparente promovida al plano external-overlay de gamescope, que lee el IRC de Twitch de forma anónima y muestra los emotes.

Todo se controla desde el QAM y sobrevive a los reinicios.
