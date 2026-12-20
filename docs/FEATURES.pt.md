# BoneCast: Funcionalidades

[← Voltar ao README](README.pt.md) · A [versão em inglês](FEATURES.md) é a mais atualizada.

**Vista ampliada** — Abre BoneCast no menu principal do Steam ou escolhe **Abrir vista ampliada** no painel de acesso rápido. A barra lateral dá acesso às mesmas funções do painel.

O BoneCast coloca tudo o que você precisa para transmitir na **Twitch** diretamente no **Menu de acesso rápido** do Steam — sem desktop, sem teclado, pensado para o controle do login até entrar ao vivo.

- **Um único login na Twitch** *(código de dispositivo — amigável ao controle)*: você digita um código curto em `twitch.tv/activate` e o BoneCast obtém sua **chave de transmissão automaticamente**. Nunca mais copiar e colar.
- **▶️ YouTube** *(novo na 0.4.0)* — entre ao vivo no YouTube com sua chave de transmissão, com **ajustes próprios** (resolução, bitrate, codificador, microfone, áudio do Discord, gravação), tela de pausa e microfone mudo ao vivo, além de um **overlay do chat do YouTube** sobre o jogo, sem conta. Uma única live e um único overlay de chat por vez: Twitch e YouTube nunca rodam juntos. **Novo na 0.5.0:** entre com sua conta do YouTube (um código em `google.com/device`) e o BoneCast cria a live para você, com título, visibilidade e seu próprio chat pelo QAM, sem chave de transmissão. Escolha a latência da live (normal, baixa ou ultrabaixa) *(0.5.1)*.
- **Entre ao vivo pelo QAM** — um botão inicia e para o fluxo RTMP. Um selo **● AO VIVO** aparece enquanto você transmite.
- **🩺 Saúde da live** *(novo na 0.9.3)* — durante a live, o QAM mostra o bitrate real, os quadros por segundo, os quadros perdidos, a carga do codificador e se o som do jogo e seu microfone chegam à live, com um indicador verde, laranja ou vermelho.
- **Título da transmissão editável** — definido no plugin, alterável **mesmo ao vivo**.
- **Categoria de jogo automática** — lida do jogo Steam em execução (funciona também com atalhos não-Steam) e atualizada em tempo real. Se um jogo não tiver categoria correspondente na Twitch, usa-se *Just Chatting*.
- **Overlay de chat transparente** — o chat da Twitch em somente leitura desenhado **por cima do jogo** no Modo Jogo (plano external-overlay do gamescope), com emotes nativos + **BTTV / 7TV / FFZ**. Posição, tamanho e opacidade se ajustam ao vivo pelo QAM, e ele continua visível mesmo com o Big Picture em foco. Subs, raids e bits (Twitch), Super Chats e novos membros (YouTube) aparecem como cartões destacados *(0.5.0)*.
- **📺 Assista à Twitch por cima do jogo** — até **quatro lives** desenhadas sobre o jogo no Modo Jogo. Seus **canais seguidos ao vivo** aparecem com miniatura e número de espectadores: toque e a live começa. Disposição, tamanho, opacidade e taxa de quadros são ajustados no QAM; você escolhe **qual som** ouvir, com volume próprio, sempre na saída de áudio padrão. *(Os canais seguidos exigem reconectar a Twitch uma vez após a atualização, para conceder a nova permissão.)*
- **🎬 Clipes instantâneos** — ao vivo, um botão recorta os últimos 15, 30, 45 ou 60 segundos (à escolha) pela API da Twitch; o clipe chega ao seu painel cerca de 15 segundos depois. Ou defina um atalho no controle (segurado meio segundo), que também funciona jogando.
- **🔔 Alertas na live** *(novo na 0.9.0)* — cole o link de fonte de navegador do seu serviço de alertas (StreamElements, Streamlabs…) e os alertas, com animações e sons, aparecem na sua live como no OBS. Seus espectadores os veem; sua tela fica limpa. A página roda em uma visualização de navegador oculta do Steam, então funciona também no SteamOS.
- **💬 Fale no seu próprio chat** — envie mensagens para o seu chat da Twitch direto do QAM, sem malabarismo de teclado sobre o desktop.
- **⏸️ Modo BRB** — um toque substitui a imagem do jogo por uma tela de pausa limpa e silencia seu microfone; outro toque traz você de volta. A transmissão nunca cai. **Sua própria tela de pausa** *(0.5.0)*: no modo Área de Trabalho, coloque uma imagem chamada `brb.png` na pasta `BoneCast/scenes/brb` da sua pasta pessoal. Também animada *(0.5.1)*: `brb.mp4`, `brb.webm` ou `brb.gif`, em loop.
- **⏺️ Gravação local** — salve sua sessão como MKV em `~/Vídeos/BoneCast/`, em paralelo à transmissão ao vivo ou **sem transmitir nada** (nenhuma chave de transmissão envolvida). Salve no armazenamento interno, num cartão SD ou num disco externo *(0.5.1)*.
- **Mudo do microfone ao vivo** — corte seu microfone **na transmissão** com um toque, sem parar a transmissão (e sem silenciar sua chamada do Discord).
- **Configurações de transmissão por conta** — resolução, fps, taxa de bits de vídeo/áudio, intervalo de quadros-chave e um **codificador autodetectado** (NVENC ▸ VAAPI ▸ x264 por software). Só são oferecidos os codificadores que realmente funcionam no seu hardware.
- **Ponte de áudio do Discord** *(quando o [Steamcord](https://github.com/Necrosiak/Steamcord) está instalado)*: uma opção mistura sua **voz do Discord** na transmissão, para que seu grupo seja ouvido pelos espectadores — enquanto você continua a ouvi-los normalmente.
- **Leitura do chat** *(novo na 0.14.0)*: uma voz lê o chat para você durante a live, e só você a ouve. Uma opção separada também a toca na live. As duas vêm desativadas. Uma mensagem por vez, com a pausa que você escolher; spam, links, comandos, emotes e bots são pulados. Uma voz natural opcional pode ser baixada para dez idiomas (cerca de 30 MB).

<a id="voice"></a>

## Configurar a voz do chat

Tudo fica desativado até você ativar, e nada é baixado sem a sua permissão.

1. No BoneCast, abra **Stream → Chat** e procure o cartão **Leitura do chat**.
2. Ative **Ler o chat em voz alta**. A voz só fala durante uma live, e só você a ouve.
3. Escolha o **Idioma da voz** e depois a **Voz**: **Leve (robótica)** funciona na hora; uma natural, como *Faber (natural)*, soa mais humana.
4. Para uma voz natural, pressione **Baixar esta voz** quando não estiver ao vivo (cerca de 30 MB). Você pode excluí-la no mesmo lugar.
5. Pressione **Testar a voz** e ajuste o volume, a velocidade e a pausa entre mensagens.
6. Para que seus espectadores também a ouçam, ative **Tocar a voz também na live**. É uma opção separada.

Testado em uma live real na Twitch, em francês, com um jogo aberto: funcionou perfeitamente. O chat do YouTube ainda não foi testado.

## Como funciona

A Twitch não tem API de envio de vídeo, então entrar ao vivo sempre significa um **push RTMP** por baixo dos panos. O BoneCast cuida disso para você:

1. O **fluxo OAuth por código de dispositivo** conecta você à Twitch e obtém sua chave de transmissão, título e categoria pela API Helix — você nunca toca na chave.
2. A imagem do jogo é capturada do **gamescope** e passada diretamente ao **ffmpeg** por um pipe (sem câmera virtual, nada a instalar), que a codifica (por hardware quando disponível, com `libx264` por software caso contrário) e a envia para `rtmp://…/<sua-chave>`.
3. O **overlay de chat** é uma superfície WebKit transparente promovida ao plano external-overlay do gamescope, que lê o IRC da Twitch anonimamente e renderiza os emotes.

Tudo é controlado pelo QAM e sobrevive a reinicializações.
