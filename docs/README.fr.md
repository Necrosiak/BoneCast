# BoneCast 🦴📡

**0.8.7** — Les listes déroulantes du QAM et de la vue étendue gardent leurs actions de sélection/annulation dans le menu. L’entrée Steam se place après « Amis et chat » (repli après le Store), sans changer une position déjà choisie. Le démarrage parfois limité à quelques FPS ([#26](https://github.com/Necrosiak/BoneCast/issues/26)) reste en cours de diagnostic.

<!-- expanded-navigation -->
**Vue étendue** — Ouvrez BoneCast depuis le menu principal Steam ou choisissez **Ouvrir la vue étendue** dans son panneau d’accès rapide. La barre latérale donne accès aux mêmes fonctions que le panneau.


**Nouveau en v0.5.4 :** les notifications de mise à jour s’ouvrent depuis Steam. Une fenêtre adaptée à la manette affiche les détails et, en cas d’échec, un lien vers la version.

**Twitch et YouTube en Mode Jeu Steam** — un plugin [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) pour Steam Deck / Bazzite / SteamOS.

🌍 **Langues :** [English](../README.md) · **Français** · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Português](README.pt.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md)

> Fait partie de la suite de plugins Necrosiak, aux côtés de
> [SkullKey](https://github.com/Necrosiak/SkullKey),
> [Steamcord](https://github.com/Necrosiak/Steamcord) et BC250-Toolkit.
> L'interface du plugin est traduite en 13 langues (dont le chinois simplifié et traditionnel, le japonais et le coréen) et suit automatiquement la langue de SteamOS.

---

## Ce que ça fait

BoneCast met tout ce qu'il faut pour streamer sur **Twitch** directement dans le **Menu d'accès rapide** de Steam — sans bureau, sans clavier, pensé pour la manette du login jusqu'au passage en live.

- **Une seule connexion Twitch** *(code d'appareil — compatible manette)* : tu saisis un code court sur `twitch.tv/activate`, et BoneCast récupère ta **clé de stream automatiquement**. Plus jamais de copier-coller.
- **▶️ YouTube** *(nouveau en 0.4.0)* — passe en live sur YouTube avec ta clé de stream, avec **ses propres réglages** (résolution, débit, encodeur, micro, son Discord, enregistrement), l'écran pause et la coupure du micro en direct, plus un **overlay du chat YouTube** par-dessus le jeu, sans compte. Un seul live et un seul overlay de chat à la fois : Twitch et YouTube ne tournent jamais ensemble. **Nouveau en 0.5.0 :** connecte-toi avec ton compte YouTube (un code sur `google.com/device`) et BoneCast crée le live pour toi, avec ton titre, la visibilité et ton propre chat depuis le QAM, sans clé de stream. Choisis la latence du live (normale, faible ou ultra-faible) *(0.5.1)*.
- **Passe en live depuis le QAM** — un bouton démarre et arrête le flux RTMP. Un badge **● EN DIRECT** s'affiche pendant la diffusion.
- **🩺 Santé du live** *(nouveau en 0.9.3)* — pendant un live, le QAM affiche le débit réel, les images par seconde, les images perdues, la charge de l'encodeur et si le son du jeu et ton micro arrivent bien au stream, avec un voyant vert, orange ou rouge.
- **Titre du stream modifiable** — défini depuis le plugin, changeable **même en direct**.
- **Catégorie de jeu automatique** — lue depuis le jeu Steam en cours (fonctionne aussi pour les raccourcis non-Steam) et mise à jour à la volée. Repli sur *Just Chatting* quand un jeu n'a pas de catégorie Twitch correspondante.
- **Overlay de chat transparent** — le chat Twitch en lecture seule dessiné **par-dessus le jeu** en Mode Jeu (plan external-overlay de gamescope), avec les émotes natives + **BTTV / 7TV / FFZ**. Position, taille et opacité se règlent en direct depuis le QAM, et il reste visible même quand Big Picture a le focus. Les subs, raids et bits (Twitch), les Super Chats et nouveaux membres (YouTube) s'affichent en cartes mises en avant *(0.5.0)*.
- **📺 Regarde Twitch par-dessus ton jeu** — jusqu'à **quatre lives** dessinés par-dessus le jeu en Mode Jeu. Tes **chaînes suivies en direct** sont listées avec miniature et nombre de spectateurs : un appui et le live démarre. Disposition, taille, opacité et fréquence d'image se règlent depuis le QAM ; tu choisis **quel son** tu écoutes, avec son propre volume, toujours sur ta sortie audio par défaut. *(Les chaînes suivies demandent une reconnexion Twitch après la mise à jour, pour accorder la nouvelle permission.)*
- **🎬 Clips instantanés** — en live, un bouton clippe les 15, 30, 45 ou 60 dernières secondes (au choix) via l'API Twitch ; le clip arrive sur ton tableau de bord environ 15 secondes plus tard. Ou règle un raccourci manette (à tenir une demi-seconde), qui marche aussi en jeu.
- **🔔 Alertes sur le live** *(nouveau en 0.9.0)* — colle le lien « source navigateur » de ton service d'alertes (StreamElements, Streamlabs…) : ses alertes, avec leurs animations et leurs sons, apparaissent sur ton live comme dans OBS. Tes spectateurs les voient, ton écran reste propre. La page tourne dans une vue de navigateur Steam cachée : ça marche aussi sous SteamOS.
- **💬 Parle dans ton propre chat** — envoie des messages dans ton chat Twitch directement depuis le QAM, sans gymnastique clavier-sur-bureau.
- **⏸️ Mode BRB** — un appui remplace l'image du jeu par un écran de pause propre et coupe ton micro ; un appui te ramène. Le stream ne coupe jamais. **Ton propre écran pause** *(0.5.0)* : en mode Bureau, dépose une image nommée `brb.png` dans le dossier `BoneCast-BRB` de ton dossier personnel. Animé aussi *(0.5.1)* : `brb.mp4`, `brb.webm` ou `brb.gif`, en boucle.
- **⏺️ Enregistrement local** — sauvegarde ta session en MKV dans `~/Vidéos/BoneCast/`, en parallèle du live ou **sans streamer du tout** (aucune clé de stream impliquée). Enregistre sur le stockage interne, une carte SD ou un disque externe *(0.5.1)*.
- **Coupure micro en direct** — coupe ton micro **sur le stream** d'un seul appui, sans arrêter la diffusion (et sans couper ton vocal Discord).
- **Réglages de stream par compte** — résolution, fps, débit vidéo/audio, intervalle d'image-clé, et un **encodeur auto-détecté** (NVENC ▸ VAAPI ▸ x264 logiciel). Seuls les encodeurs qui marchent réellement sur ton matériel sont proposés.
- **Pont audio Discord** *(si [Steamcord](https://github.com/Necrosiak/Steamcord) est installé)* : une case optionnelle mixe ta **voix Discord** dans le stream, pour que ton groupe soit entendu des spectateurs — tout en continuant à les entendre normalement.

---

## Comment ça marche

Twitch n'a pas d'API de push vidéo, donc passer en live implique toujours un **push RTMP** en coulisses. BoneCast s'en occupe pour toi :

1. Le **flux OAuth par code d'appareil** te connecte à Twitch et récupère ta clé de stream, ton titre et ta catégorie via l'API Helix — tu ne touches jamais à la clé.
2. L'image du jeu est capturée depuis **gamescope** et transmise directement à **ffmpeg** par un tuyau (pas de caméra virtuelle, rien à installer), qui l'encode (matériel si disponible, logiciel `libx264` sinon) et la pousse vers `rtmp://…/<ta-clé>`.
3. L'**overlay de chat** est une surface WebKit transparente promue sur le plan external-overlay de gamescope, qui lit l'IRC Twitch de façon anonyme et affiche les émotes.

Tout se pilote depuis le QAM et survit aux redémarrages.

---

## 📸 Captures d'écran

<p align="center">
  <img src="img/bonecast-golive.jpg" width="60%" alt="Panneau de passage en live"/>
</p>

## Installation

1. Installe [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader).
2. Active le **Mode développeur** dans les réglages généraux de Decky, puis réglages Decky → **Développeur** → *Installer un plugin depuis une URL* :
   `https://github.com/Necrosiak/BoneCast/releases/latest/download/BoneCast.zip`
   (ou récupère `BoneCast.zip` sur la page des [Releases](https://github.com/Necrosiak/BoneCast/releases) et installe depuis le ZIP).
   > ⚠️ Decky Loader 3.3 et plus récent affiche ici un avertissement *Installation d'un plugin tiers*, car le plugin ne vient pas du Decky Store. C'est normal : attendez 5 secondes et confirmez. Il n'apparaît qu'une fois, et les mises à jour s'installent ensuite toutes seules.
3. Ouvre le **Menu d'accès rapide → BoneCast**, connecte-toi à Twitch, et passe en live.

BoneCast **se met à jour automatiquement** depuis les Releases GitHub (activable dans la section *Mises à jour* du plugin).

---

## 🐧 Compatibilité

BoneCast vise **toutes les distributions Linux** capables de lancer Steam en
Mode Jeu / Big Picture : un seul build, détection à l'exécution de tout ce qui
est externe (ffmpeg, libx264, GStreamer), et la commande
d'installation exacte pour ton gestionnaire de paquets affichée dans le QAM
quand quelque chose manque.
Notes de paquets par distribution : [OS-NOTES.md](OS-NOTES.md).

## 🐛 Bugs & idées — n'hésite pas !

Un bug, un comportement bizarre sur ta distribution, ou une fonctionnalité qui
manque ? **Ouvre une [issue](https://github.com/Necrosiak/BoneCast/issues)** —
chaque signalement oriente directement ce qui sera construit ensuite. Si tu
peux, indique :

- ta distribution & version (Bazzite 42, CachyOS, Ubuntu 24.04…) et ton GPU (pour les sondes d'encodeur)
- la version du plugin et ce que tu faisais (passage en live, overlay, OAuth…)
- ce que tu attendais vs ce qui s'est passé
- les logs : `~/homebrew/logs/BoneCast/`

Les demandes de fonctionnalités et les retours « ça marche ! » sur des configs
inhabituelles sont tout aussi précieux.

## Crédits

Créé et maintenu par **Necrosiak**. Fait partie de la suite de plugins Necrosiak pour le Mode Jeu Steam. Merci à [dreemur-e](https://github.com/dreemur-e) pour ses tests sur Steam Deck OLED, ses idées pour YouTube et le chien de garde de la capture qui a réglé l'image figée ([#1](https://github.com/Necrosiak/BoneCast/issues/1)).

Merci aussi à [dreemur-e](https://github.com/dreemur-e) pour les signalements sur le micro, le titre et les saccades ([#2](https://github.com/Necrosiak/BoneCast/issues/2), corrigés en v0.5.9 ; [#16](https://github.com/Necrosiak/BoneCast/issues/16), v0.8.11–v0.9.1 ; le code de la correction des changements de jeu et du panneau de santé du live, v0.9.3) et l’idée TikTok devenue le RTMP personnalisé ([#4](https://github.com/Necrosiak/BoneCast/issues/4), v0.6.0) ; à [numeraltrace](https://github.com/numeraltrace) pour la demande de webcam ([#3](https://github.com/Necrosiak/BoneCast/issues/3), v0.7.0; [#7](https://github.com/Necrosiak/BoneCast/issues/7), v0.12.0: la barre de live sur le jeu; [#35](https://github.com/Necrosiak/BoneCast/issues/35), v0.12.1: le numéro de version des mises à jour) et l’overlay du chat pendant tous les lives ([#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.9.9) et l’organisation du nouveau menu (v0.9.10) et le signalement des curseurs (v0.9.11; [#23](https://github.com/Necrosiak/BoneCast/issues/23), [#32](https://github.com/Necrosiak/BoneCast/issues/32), v0.10.0) ; et à [objectivecause](https://github.com/objectivecause) pour les essais de l’overlay du chat sous SteamOS sur Legion Go S ([#5](https://github.com/Necrosiak/BoneCast/issues/5), v0.7.1 et v0.7.2; [#22](https://github.com/Necrosiak/BoneCast/issues/22), v0.10.0).

Merci à [th3tricster](https://github.com/th3tricster) pour les idées de la durée des clips, du raccourci manette du clip et des alertes sur le live ([#30](https://github.com/Necrosiak/BoneCast/issues/30), v0.8.13, v0.9.2, v0.9.5, v0.11.0 ; [#28](https://github.com/Necrosiak/BoneCast/issues/28), v0.9.0, v0.9.4; [#29](https://github.com/Necrosiak/BoneCast/issues/29), v0.9.6, v0.9.7, v0.9.8, v0.10.0; [#33](https://github.com/Necrosiak/BoneCast/issues/33), v0.10.0). Merci à [thedavidweng](https://github.com/thedavidweng) pour les traductions en chinois simplifié et traditionnel, japonais et coréen ([#31](https://github.com/Necrosiak/BoneCast/pull/31), v0.9.4; [#34](https://github.com/Necrosiak/BoneCast/pull/34), v0.12.0: le recadrage en 16:9). Merci à [lprencipe](https://github.com/lprencipe) pour les journaux de la ROG Xbox Ally X et l’idée du 900p ([#10](https://github.com/Necrosiak/BoneCast/issues/10), v0.8.3; [#24](https://github.com/Necrosiak/BoneCast/issues/24), v0.10.0, v0.11.0: l’idée de la webcam en plein écran). Merci à [nightnightaim](https://github.com/nightnightaim) pour l’idée de l’avatar PNG ([#18](https://github.com/Necrosiak/BoneCast/issues/18), v0.12.0).

## Mention IA

L'IA (Claude d'Anthropic et Codex d'OpenAI) a été utilisée dans la réalisation de ce projet — pour la rétro-ingénierie, le développement et la documentation. Elle n'a **pas** servi pour de l'art ni de l'écriture créative. Tout ce qui est publié est relu par un humain, et le résultat reste sous ma responsabilité. Si cela vous dérange, vous voilà informé.

## Soutenir le développement

Si ce projet vous est utile, vous pouvez soutenir son développement continu sur [Ko-fi](https://ko-fi.com/nekyron).

[![Soutenez-moi sur Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/nekyron)
