# BoneCast: Fonctionnalités

[← Retour au README](README.fr.md) · La [version anglaise](FEATURES.md) est la plus à jour.

**Vue étendue** — Ouvrez BoneCast depuis le menu principal Steam ou choisissez **Ouvrir la vue étendue** dans son panneau d’accès rapide. La barre latérale donne accès aux mêmes fonctions que le panneau.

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
- **⏸️ Mode BRB** — un appui remplace l'image du jeu par un écran de pause propre et coupe ton micro ; un appui te ramène. Le stream ne coupe jamais. **Ton propre écran pause** *(0.5.0)* : en mode Bureau, dépose une image nommée `brb.png` dans le dossier `BoneCast/scenes/brb` de ton dossier personnel. Animé aussi *(0.5.1)* : `brb.mp4`, `brb.webm` ou `brb.gif`, en boucle.
- **⏺️ Enregistrement local** — sauvegarde ta session en MKV dans `~/Vidéos/BoneCast/`, en parallèle du live ou **sans streamer du tout** (aucune clé de stream impliquée). Enregistre sur le stockage interne, une carte SD ou un disque externe *(0.5.1)*.
- **Coupure micro en direct** — coupe ton micro **sur le stream** d'un seul appui, sans arrêter la diffusion (et sans couper ton vocal Discord).
- **Réglages de stream par compte** — résolution, fps, débit vidéo/audio, intervalle d'image-clé, et un **encodeur auto-détecté** (NVENC ▸ VAAPI ▸ x264 logiciel). Seuls les encodeurs qui marchent réellement sur ton matériel sont proposés.
- **Pont audio Discord** *(si [Steamcord](https://github.com/Necrosiak/Steamcord) est installé)* : une case optionnelle mixe ta **voix Discord** dans le stream, pour que ton groupe soit entendu des spectateurs — tout en continuant à les entendre normalement.
- **Lecture du chat** *(nouveau en 0.14.0)* : une voix te lit le chat pendant le live, et toi seul l’entends. Une option à part la fait aussi entendre dans le live. Les deux sont désactivées au départ. Un message à la fois, avec la pause de ton choix ; spam, liens, commandes, emotes et bots sont ignorés. Une voix naturelle facultative se télécharge pour dix langues (environ 30 Mo).

<a id="voice"></a>

## Régler la voix qui lit le chat

Tout est désactivé tant que tu ne l’actives pas, et rien n’est téléchargé sans ton accord.

1. Dans BoneCast, ouvre **Stream → Chat** et cherche la carte **Lecture du chat**.
2. Active **Lire le chat à voix haute**. La voix parle seulement pendant un live, et toi seul l’entends.
3. Choisis la **Langue de la voix**, puis la **Voix** : **Légère (robot)** marche tout de suite ; une voix naturelle, comme *Jessica (naturelle)*, est plus proche d’une vraie personne.
4. Pour une voix naturelle, appuie sur **Télécharger cette voix** hors live (environ 30 Mo). Tu peux la supprimer au même endroit.
5. Appuie sur **Essayer la voix**, puis règle le volume, la vitesse et la pause entre les messages.
6. Pour que tes spectateurs l’entendent aussi, active **Faire entendre la voix dans le live**. C’est un choix à part.

Testé dans un vrai live Twitch, en français, avec un jeu lancé : tout a parfaitement fonctionné. Le chat YouTube n’a pas encore été testé.

## Comment ça marche

Twitch n'a pas d'API de push vidéo, donc passer en live implique toujours un **push RTMP** en coulisses. BoneCast s'en occupe pour toi :

1. Le **flux OAuth par code d'appareil** te connecte à Twitch et récupère ta clé de stream, ton titre et ta catégorie via l'API Helix — tu ne touches jamais à la clé.
2. L'image du jeu est capturée depuis **gamescope** et transmise directement à **ffmpeg** par un tuyau (pas de caméra virtuelle, rien à installer), qui l'encode (matériel si disponible, logiciel `libx264` sinon) et la pousse vers `rtmp://…/<ta-clé>`.
3. L'**overlay de chat** est une surface WebKit transparente promue sur le plan external-overlay de gamescope, qui lit l'IRC Twitch de façon anonyme et affiche les émotes.

Tout se pilote depuis le QAM et survit aux redémarrages.
