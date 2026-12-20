"""Sépare le son du jeu de celui de Discord pour le live, sans rien déplacer.

Avant (jusqu'à 0.9.11), Vesktop était déplacé dans une sortie virtuelle puis
renvoyé vers la vraie sortie pour qu'on l'entende : la voix Discord repassait
donc dans le moniteur de la vraie sortie, celui que le live capte comme « son du
jeu ». Mesuré le 17/12 : elle y était à plein niveau, option décochée comprise.

Ici, chaque programme garde sa sortie. On ajoute seulement des liens PipeWire
vers deux sorties virtuelles que personne n'entend : une pour Discord, une pour
tout le reste. Ce fichier ne fait que le calcul des liens ; main.py les pose.
"""

VIRTUAL = ("steamcord_", "bonecast_")
TTS = "bonecast_tts"                # voix qui lit le chat (chat_tts.py, #37)


def _props(obj):
    return (obj.get("info") or {}).get("props") or {}


def is_discord(props):
    blob = " ".join(str(v) for v in props.values()).lower()
    return "vesktop" in blob or "discord" in blob or "electron" in blob


def _targets(channel, dest):
    """Entrées de `dest` ({canal: port}) pour un canal de programme. Canal absent
    de la destination : son côté, ou les deux s'il est central."""
    if channel in dest:
        return [dest[channel]]
    if channel == "LFE":
        return []
    side = "FL" if channel.endswith("L") else "FR" if channel.endswith("R") else None
    return [dest[c] for c in ((side,) if side else ("FL", "FR")) if c in dest]


def plan(objs, game_sink, discord_sink, only_sink="", split_discord=True, tts=False):
    """(liens voulus, liens à nous déjà posés), en couples (port de sortie, port
    d'entrée), d'après `pw-dump`. `only_sink` : ne garder comme son du jeu que ce
    qui joue sur cette sortie. `split_discord` : mettre Discord à part, sinon il
    reste avec le jeu. `tts` : faire entendre dans le live la voix qui lit le chat.
    None si les sorties virtuelles manquent."""
    nodes, ports, links = {}, {}, []
    for o in objs:
        kind = str(o.get("type", "")).rsplit(":", 1)[-1]
        if kind == "Node":
            nodes[o["id"]] = _props(o)
        elif kind == "Port":
            p = _props(o)
            ports[o["id"]] = (p.get("node.id"), (o.get("info") or {}).get("direction"),
                              p.get("audio.channel"), str(p.get("port.monitor", "")).lower() == "true")
        elif kind == "Link":
            i = o.get("info") or {}
            links.append((i.get("output-node-id"), i.get("output-port-id"),
                          i.get("input-node-id"), i.get("input-port-id")))
    ids = {p.get("node.name"): n for n, p in nodes.items()
           if str(p.get("media.class", "")).startswith("Audio/Sink")}
    if game_sink not in ids or discord_sink not in ids:
        return None
    dest = {}
    for name in (game_sink, discord_sink):
        dest[name] = {ch: pid for pid, (node, way, ch, _) in ports.items()
                      if node == ids[name] and way == "input"}
    ours = {ids[game_sink], ids[discord_sink]}
    # Renvois de nos sorties virtuelles (ou de celles de Steamcord) vers la vraie :
    # leur son est déjà pris à la source, les compter le doublerait.
    echo = {nodes[i].get("node.link-group") for o, _, i, _ in links
            if i in nodes and str(nodes.get(o, {}).get("node.name", "")).startswith(VIRTUAL)}
    echo.discard(None)
    wanted = set()
    for node, props in nodes.items():
        if props.get("media.class") != "Stream/Output/Audio" or props.get("node.link-group") in echo:
            continue
        outs = {i for o, _, i, _ in links if o == node and i not in ours}
        if TTS in (props.get("media.name"), props.get("node.name")):
            if not tts:
                continue
            to = dest[game_sink]
        elif split_discord and is_discord(props):
            to = dest[discord_sink]
        elif only_sink and not any(
                n == only_sink or n.startswith(VIRTUAL)      # déplacé par Steamcord
                for n in (str(nodes.get(i, {}).get("node.name", "")) for i in outs)):
            continue
        else:
            to = dest[game_sink]
        for pid, (owner, way, ch, monitor) in ports.items():
            if owner == node and way == "output" and not monitor:
                wanted |= {(pid, t) for t in _targets(str(ch or "MONO"), to)}
    return wanted, {(op, ip) for _, op, i, ip in links if i in ours}
