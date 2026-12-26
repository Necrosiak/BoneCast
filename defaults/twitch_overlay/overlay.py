#!/usr/bin/env python3
# Fenêtre overlay du chat Twitch pour Steamcord.
# WebKitGTK plein écran TRANSPARENTE chargeant chat.html ; pose l'atome
# GAMESCOPE_EXTERNAL_OVERLAY sur son window X11 (= mécanisme mangoapp) → en
# gamemode, gamescope la peint sur le plan overlay au-dessus du jeu.
#
# Usage : overlay.py --channel <login> [--state-dir <dir>]
#   --state-dir : dossier où vit overlay_state.json (piloté par le QAM), poll-é
#                 en live par la page, + data dir WebKit persistant (localStorage).
import os, sys, json, argparse
os.environ["GDK_BACKEND"] = "x11"  # window X11 sous XWayland → XID + atome settable

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

# WebKitGTK 4.1 (libsoup 3) d'abord, 4.0 (libsoup 2) en repli : même API GTK 3.
# SteamOS n'en livre AUCUN (BoneCast #5) : le chat passe alors par le rendu
# GTK/Cairo de cairo_chat.py. BONECAST_CHAT_RENDERER=cairo le force (essais).
WebKit2 = None
if os.environ.get("BONECAST_CHAT_RENDERER") != "cairo":
    for _wk in ("4.1", "4.0"):
        try:
            gi.require_version("WebKit2", _wk)
            from gi.repository import WebKit2
            break
        except (ValueError, ImportError):
            WebKit2 = None

HERE = os.path.dirname(os.path.abspath(__file__))
CHAT_HTML = os.path.join(HERE, "chat.html")


def _set_overlay_atom_ctypes(xid):
    """Même chose via libX11 directement : python-xlib est absent de SteamOS
    (BoneCast #5). Repris de watch_overlay.py."""
    from ctypes import cdll, c_char_p, c_int, c_ulong, c_void_p, POINTER
    x = cdll.LoadLibrary("libX11.so.6")
    x.XOpenDisplay.argtypes = [c_char_p]; x.XOpenDisplay.restype = c_void_p
    x.XInternAtom.argtypes = [c_void_p, c_char_p, c_int]; x.XInternAtom.restype = c_ulong
    x.XChangeProperty.argtypes = [c_void_p, c_ulong, c_ulong, c_ulong, c_int, c_int,
                                  POINTER(c_ulong), c_int]
    x.XSync.argtypes = [c_void_p, c_int]
    x.XCloseDisplay.argtypes = [c_void_p]
    d = x.XOpenDisplay(None)
    if not d:
        raise RuntimeError("XOpenDisplay failed")
    try:
        XA_ATOM, XA_CARDINAL, REPLACE = 4, 6, 0
        one = (c_ulong * 1)(1)
        x.XChangeProperty(d, xid, x.XInternAtom(d, b"GAMESCOPE_EXTERNAL_OVERLAY", False),
                          XA_CARDINAL, 32, REPLACE, one, 1)
        types = (c_ulong * 2)(
            x.XInternAtom(d, b"_KDE_NET_WM_WINDOW_TYPE_ON_SCREEN_DISPLAY", False),
            x.XInternAtom(d, b"_NET_WM_WINDOW_TYPE_NOTIFICATION", False))
        x.XChangeProperty(d, xid, x.XInternAtom(d, b"_NET_WM_WINDOW_TYPE", False),
                          XA_ATOM, 32, REPLACE, types, 2)
        x.XSync(d, False)
    finally:
        x.XCloseDisplay(d)


def set_overlay_atom(xid):
    """Pose GAMESCOPE_EXTERNAL_OVERLAY=1 (comme mangoapp) + type fenêtre OSD.
    Le type KDE « on-screen-display » (popup de volume) vit dans une couche
    KWin AU-DESSUS du plein écran ACTIF — sans lui, Big Picture focalisé
    recouvre l'overlay (la couche notification passe dessous)."""
    try:
        _set_overlay_atom_ctypes(xid)
        return True
    except Exception as e:
        print("[overlay] atome KO:", e, flush=True)
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", default="")
    # YouTube : l'overlay est le même, seul le chat change de source (lu par
    # yt_chat.py ici, puis poussé dans la page — voir window.bcYt).
    ap.add_argument("--platform", default="twitch", choices=("twitch", "youtube"))
    ap.add_argument("--yt-source", default="")
    ap.add_argument("--state-dir", default=os.path.expanduser("~/.local/share/bonecast/twitch_overlay"))
    args = ap.parse_args()

    channel = args.channel.strip().lstrip("#").lower()
    state_dir = args.state_dir
    os.makedirs(state_dir, exist_ok=True)
    state_path = os.path.join(state_dir, "overlay_state.json")
    # Config initiale = overlay_state.json s'il existe (posé par le QAM).
    init = {}
    try:
        with open(state_path) as f:
            init = json.load(f)
    except Exception:
        pass
    init["channel"] = channel
    init["platform"] = args.platform
    init["ytSource"] = args.yt_source
    init["stateUrl"] = "file://" + state_path

    if WebKit2 is None:
        sys.path.insert(0, HERE)
        from cairo_chat import CairoChat
        title = "BoneCast YouTube Chat" if args.platform == "youtube" else "BoneCast Twitch Chat"
        CairoChat(init, state_dir, set_overlay_atom).run(title, args.yt_source)
        return

    # Contexte WebKit à data dir PERSISTANT → le localStorage (réglages du
    # panneau ⚙ en desktop) survit aux relances.
    dm = WebKit2.WebsiteDataManager(
        base_data_directory=os.path.join(state_dir, "wk-data"),
        base_cache_directory=os.path.join(state_dir, "wk-cache"),
    )
    ctx = WebKit2.WebContext.new_with_website_data_manager(dm)

    # Injecte window.OVERLAY_CFG AVANT le chargement du document.
    ucm = WebKit2.UserContentManager()
    script = "window.OVERLAY_CFG = %s;" % json.dumps(init)
    ucm.add_script(WebKit2.UserScript(
        script, WebKit2.UserContentInjectedFrames.ALL_FRAMES,
        WebKit2.UserScriptInjectionTime.START, None, None))

    win = Gtk.Window()
    win.set_decorated(False)
    win.set_skip_taskbar_hint(True)
    win.set_skip_pager_hint(True)
    win.set_app_paintable(True)
    win.set_title("BoneCast YouTube Chat" if args.platform == "youtube" else "BoneCast Twitch Chat")
    # Overlay = affichage PUR : ne doit JAMAIS prendre le focus ni manger les
    # inputs. En gamemode gamescope l'isole déjà (plan overlay), mais en
    # Bureau/Big Picture la fenêtre plein écran volait le focus de Steam →
    # plus aucun input possible. accept_focus(False) + keep_above + région
    # d'input VIDE (posée au map, plus bas) = clics/manette traversent.
    win.set_accept_focus(False)
    win.set_focus_on_map(False)
    win.set_can_focus(False)
    win.set_keep_above(True)
    win.set_type_hint(Gdk.WindowTypeHint.NOTIFICATION)

    # Taille EXPLICITE = plein écran de la sortie (gamescope over-game ne honore
    # pas toujours fullscreen() → sans taille, GTK dimensionne la fenêtre à la
    # taille naturelle du contenu, ancrée en 0,0 : la boîte de chat « bas-droite »
    # se retrouve tronquée dans le coin top-left). On force la géométrie du moniteur.
    sw, sh = 1920, 1080
    try:
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        geo = mon.get_geometry()
        if geo.width > 0 and geo.height > 0:
            sw, sh = geo.width, geo.height
    except Exception as e:
        print("[overlay] géométrie moniteur KO, fallback 1920x1080:", e, flush=True)
    win.set_default_size(sw, sh)
    win.set_size_request(sw, sh)
    win.move(0, 0)
    win.fullscreen()

    rgba = win.get_screen().get_rgba_visual()
    if rgba:
        win.set_visual(rgba)

    wv = WebKit2.WebView(web_context=ctx, user_content_manager=ucm)
    wv.set_background_color(Gdk.RGBA(0, 0, 0, 0))
    # #6 : la page est en pixels CSS du Steam Deck ; sur une TV 4K on zoome
    # d'autant, sinon le chat est minuscule.
    try:
        sys.path.insert(0, HERE)
        from chat_parse import display_scale
        wv.set_zoom_level(display_scale(sw, sh))
    except Exception as e:
        print("[overlay] zoom KO:", e, flush=True)
    # file:// a besoin de pouvoir fetch les CDN emotes + WSS → autorise l'accès.
    s = wv.get_settings()
    s.set_property("allow-file-access-from-file-urls", True)
    # #11 : pas d'accès universel. Mesuré le 30/11 dans WebKitGTK 4.1 : le
    # fichier d'état local et les API d'emotes (7TV, BTTV, FFZ) se lisent sans.
    s.set_property("allow-universal-access-from-file-urls", False)
    wv.load_uri("file://" + CHAT_HTML + "?channel=" + channel)
    win.add(wv)
    try:
        sys.path.insert(0, HERE)
        import cam_view                          # #7 : aperçu de la webcam
        cam_view.attach(wv)
    except Exception as e:
        print("[campv]", repr(e), flush=True)
    try:
        import live_bar                          # #7 : pastille « en direct »
        live_bar.attach(wv)
    except Exception as e:
        print("[livebar]", repr(e), flush=True)

    def on_map(_w):
        gdk_win = win.get_window()
        xid = gdk_win.get_xid()
        ok = set_overlay_atom(xid)
        # Région d'input VIDE (X11 Shape) : la fenêtre devient transparente aux
        # clics/touches — tout passe à la fenêtre du dessous (Steam/jeu). À poser
        # après le map, sinon GTK/WebKit la réinitialise.
        try:
            import cairo
            gdk_win.input_shape_combine_region(cairo.Region(), 0, 0)
            passthrough = True
        except Exception as e:
            passthrough = False
            print("[overlay] input passthrough KO:", e, flush=True)
        print("[overlay] mapped xid=%s atom=%s passthrough=%s channel=%s"
              % (hex(xid), ok, passthrough, channel), flush=True)

    win.connect("map", on_map)

    if args.platform == "youtube":
        import yt_chat

        def js(code):
            # Toujours depuis le thread GTK : WebKit n'est pas thread-safe.
            def run():
                try:
                    wv.evaluate_javascript(code, -1, None, None, None, None, None)
                except Exception:
                    wv.run_javascript(code, None, None, None)
                return False
            GLib.idle_add(run)

        def on_messages(msgs):
            js("window.bcYt && window.bcYt.push(%s);" % json.dumps(msgs))

        def on_status(state, detail):
            print("[overlay] youtube %s %s" % (state, detail), flush=True)
            js("window.bcYt && window.bcYt.status(%s, %s);"
               % (json.dumps(state), json.dumps(detail)))

        # Démarré au chargement de la page, pas avant : sinon les premiers
        # messages arriveraient avant que window.bcYt existe.
        started = {"t": None}

        def on_load(_wv, event):
            if event == WebKit2.LoadEvent.FINISHED and started["t"] is None:
                started["t"] = yt_chat.YtChat(args.yt_source, on_messages, on_status)
                started["t"].start()
        wv.connect("load-changed", on_load)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
