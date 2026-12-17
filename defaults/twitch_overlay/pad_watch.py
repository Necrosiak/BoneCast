"""BoneCast #30 : boutons de manette lus pendant un jeu, pour le raccourci de clip.

Repris de Steamcord (defaults/input_watch.py, même auteur, Steamcord #60) :
SteamClient.Input ne livre plus aucun bouton au frontend quand un jeu a le
focus, donc on lit les manettes en PASSIF côté backend, en parallèle de Steam,
sans rien lui retirer (jamais d'EVIOCGRAB) :
  * manette intégrée du Steam Deck et Steam Controller (2026) en hidraw ;
  * manettes classiques (Xbox, DualSense, 8BitDo…) et manettes virtuelles de
    Steam en evdev.
Les identifiants de boutons sont ceux de Steam (EGamepadButton), les mêmes que
la capture du frontend enregistre. Aucun bouton n'est journalisé.

Seule la partie MANETTE de Steamcord est reprise : pas de clavier ni de souris.
"""

import ctypes
import fcntl
import glob
import os
import re
import struct

EV_KEY = 0x01
KEY_MAX = 0x2FF
EV_MAX = 0x1F
VENDOR_VALVE = 0x28DE


class InputId(ctypes.Structure):
    """struct input_id (EVIOCGID)."""

    _fields_ = [
        ("bustype", ctypes.c_ushort),
        ("vendor", ctypes.c_ushort),
        ("product", ctypes.c_ushort),
        ("version", ctypes.c_ushort),
    ]


_IOC_NRBITS, _IOC_TYPEBITS, _IOC_SIZEBITS = 8, 8, 14
_IOC_NRSHIFT = 0
_IOC_TYPESHIFT = _IOC_NRSHIFT + _IOC_NRBITS
_IOC_SIZESHIFT = _IOC_TYPESHIFT + _IOC_TYPEBITS
_IOC_DIRSHIFT = _IOC_SIZESHIFT + _IOC_SIZEBITS
_IOC_READ = 2


def _ioc(direction, typ, nr, size):
    return (
        (direction << _IOC_DIRSHIFT)
        | (typ << _IOC_TYPESHIFT)
        | (nr << _IOC_NRSHIFT)
        | (size << _IOC_SIZESHIFT)
    )


def _EVIOCGNAME(n):
    return _ioc(_IOC_READ, ord("E"), 0x06, n)


def _EVIOCGID():
    return _ioc(_IOC_READ, ord("E"), 0x02, ctypes.sizeof(InputId))


def _EVIOCGBIT(ev, n):
    return _ioc(_IOC_READ, ord("E"), 0x20 + ev, n)


def _test_bit(buf, bit):
    idx = bit // 8
    return idx < len(buf) and bool(buf[idx] & (1 << (bit % 8)))


def _bits(fd, ev_type, max_code):
    size = (max_code + 8) // 8
    buf = bytearray(size)
    try:
        fcntl.ioctl(fd, _EVIOCGBIT(ev_type, size), buf, True)
    except OSError:
        return bytearray()
    return buf



def _ident(fd):
    iid = InputId()
    try:
        fcntl.ioctl(fd, _EVIOCGID(), iid, True)
    except OSError:
        return (0, 0, 0)
    return (iid.bustype, iid.vendor, iid.product)


def _node_num(path):
    m = re.sub(r"\D", "", os.path.basename(path))
    return int(m) if m else 0



# ── Manettes ────────────────────────────────────────────────────────────────
HID_VENDOR_VALVE = 0x28DE
# 0x1302 filaire, 0x1303 BLE, 0x1304/0x1305 dongles (Proteus / Nereid).
HID_TRITON_PRODUCTS = {0x1302, 0x1303, 0x1304, 0x1305}
# 0x42 état, 0x45 état BLE, 0x47 état horodaté : même en-tête dans les trois.
HID_TRITON_STATE_REPORTS = {0x42, 0x45, 0x47}
HID_TRITON_WIRELESS = 0x79        # octet 1 : 1 = déconnexion, 2 = connexion
HID_TRITON_DISCONNECT = 1

# Bit du masque Triton -> identifiant de bouton Steam (celui que la capture du
# frontend enregistre dans la liaison). Mesurés en croisant hidraw et
# RegisterForControllerInputMessages : A, B, la croix, L4, L5. X, Y, R4, R5
# suivent la même énumération Steam (32/33 = L5/R5, 44/45 = L4/R4).
HID_TRITON_TO_STEAM = {
    0x00000001: 0,    # A
    0x00000002: 1,    # B
    0x00000004: 2,    # X
    0x00000008: 3,    # Y
    0x00002000: 20,   # croix haut
    0x00000400: 21,   # croix bas
    0x00001000: 22,   # croix gauche
    0x00000800: 23,   # croix droite
    0x00040000: 32,   # L5
    0x00000100: 33,   # R5
    0x00020000: 44,   # L4
    0x00000080: 45,   # R4
    # Mesurés le 11/12 sur une Steam Controller (dongle) en croisant hidraw et
    # RegisterForControllerInputMessages ; mêmes bits que la table de SDL.
    0x00080000: 30,   # LB
    0x00000200: 31,   # RB
    0x08000000: 28,   # LT enfoncée à fond
    0x00800000: 29,   # RT enfoncée à fond
    0x00000040: 35,   # View
    0x00004000: 36,   # Menu
}

# Manette intégrée du Steam Deck (28de:1205, interface manette). Rapport de
# 64 octets sans ID : octet 2 = type 0x09 (état), boutons sur 64 bits à
# l'octet 8. Bits = ceux du pilote Steam Deck de SDL (hidapi_steamdeck.c,
# STEAMDECK_LBUTTON_* puis STEAMDECK_HBUTTON_* décalés de 32), mappés sur les
# MÊMES identifiants Steam que la Steam Controller : une liaison enregistrée
# sur l'une marche sur l'autre.
HID_DECK_PRODUCTS = {0x1205}
HID_DECK_STATE = 0x09
HID_DECK_TO_STEAM = {
    0x00000080: 0,     # A
    0x00000020: 1,     # B
    0x00000040: 2,     # X
    0x00000010: 3,     # Y
    0x00000100: 20,    # croix haut
    0x00000800: 21,    # croix bas
    0x00000400: 22,    # croix gauche
    0x00000200: 23,    # croix droite
    0x00008000: 32,    # L5
    0x00010000: 33,    # R5
    1 << 41: 44,       # L4
    1 << 42: 45,       # R4
    # Bits de SDL (non mesurés sur un Deck), identifiants Steam mesurés le 11/12.
    0x00000008: 30,    # L1
    0x00000004: 31,    # R1
    0x00000002: 28,    # L2 enfoncée à fond
    0x00000001: 29,    # R2 enfoncée à fond
    0x00001000: 35,    # View
    0x00004000: 36,    # Menu
}
HID_SUPPORTED_BUTTONS = frozenset(HID_TRITON_TO_STEAM.values()) | frozenset(HID_DECK_TO_STEAM.values())

# Manettes classiques (Xbox, DualSense, 8BitDo…) lues en evdev : elles portent
# BTN_SOUTH (spécification « gamepad » du noyau) et, comme tout joystick, ont
# l'ACL uaccess. Les manettes Valve physiques sont lues en hidraw ci-dessus.
# Les manettes VIRTUELLES de Steam (28de:11ff, « X-Box 360 pad N ») sont lues
# aussi : c'est le seul accès aux manettes que Steam monopolise (Switch 2 Pro
# en USB, mesuré le 12/10/2026 : plus aucun nœud evdev/hidraw une fois prise
# par Steam), et Steam ne les alimente que quand un jeu a le focus. Pas de
# double appui : les boutons tenus de toutes les sources sont réunis (une même
# touche vue deux fois reste UNE touche tenue). Mêmes identifiants Steam.
BTN_SOUTH = 0x130
STEAM_VIRTUAL_GAMEPAD = 0x11FF
EV_ABS = 0x03
ABS_HAT0X, ABS_HAT0Y = 0x10, 0x11
# Le noyau nomme X/Y de deux façons (BoneCast #30 : A+X lu comme A+Y). xpad, les
# manettes HID génériques (8BitDo…) et la manette virtuelle de Steam envoient
# BTN_X (0x133, alias BTN_NORTH) pour X. hid-playstation et hid-nintendo suivent
# la position : BTN_WEST (0x134) à gauche, BTN_NORTH (0x133) en haut.
EVDEV_TO_STEAM = {
    0x130: 0,     # BTN_SOUTH = A
    0x131: 1,     # BTN_EAST  = B
    0x133: 2,     # BTN_X
    0x134: 3,     # BTN_Y
    0x220: 20,    # BTN_DPAD_UP
    0x221: 21,    # BTN_DPAD_DOWN
    0x222: 22,    # BTN_DPAD_LEFT
    0x223: 23,    # BTN_DPAD_RIGHT
    0x136: 30,    # BTN_TL     = LB
    0x137: 31,    # BTN_TR     = RB
    0x138: 28,    # BTN_TL2    = LT (manettes à gâchettes tout-ou-rien)
    0x139: 29,    # BTN_TR2    = RT
    0x13A: 35,    # BTN_SELECT = View
    0x13B: 36,    # BTN_START  = Menu
}
# Gâchettes analogiques de la manette virtuelle de Steam (« X-Box 360 pad »,
# 0..255) : comptées comme tenues une fois presque au fond. Seulement sur elle :
# ailleurs ABS_Z/ABS_RZ peut être un stick, qu'on ne doit pas prendre pour une
# gâchette.
ABS_Z, ABS_RZ = 0x02, 0x05
TRIGGER_AXES = {ABS_Z: 28, ABS_RZ: 29}
TRIGGER_ON, TRIGGER_OFF = 200, 150
_EVENT = struct.Struct("llHHi")
POSITIONAL_VENDORS = {0x054C, 0x057E}       # Sony, Nintendo
# Palettes arrière de la 8BitDo Ultimate 2C (Bluetooth, USB), d'après la table
# de manettes de SDL : BTN_C et BTN_Z, sans ce sens sur d'autres manettes.
PADDLES = {(0x2DC8, 0x301B): {0x132: 44, 0x135: 45}, (0x2DC8, 0x301D): {0x132: 44, 0x135: 45}}


def evdev_table(vendor, product):
    """Code evdev -> bouton Steam pour cette manette."""
    table = dict(EVDEV_TO_STEAM)
    if vendor in POSITIONAL_VENDORS:
        table[0x134], table[0x133] = 2, 3
    table.update(PADDLES.get((vendor, product), {}))
    return table


def list_evdev_gamepads():
    """Nœuds /dev/input/event* des manettes non-Valve réellement lisibles."""
    out = []
    for path in sorted(glob.glob("/dev/input/event*"), key=_node_num):
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        except OSError:
            continue
        try:
            if not _test_bit(_bits(fd, 0, EV_MAX), EV_KEY):
                continue
            if not _test_bit(_bits(fd, EV_KEY, KEY_MAX), BTN_SOUTH):
                continue
            _bus, vendor, product = _ident(fd)
            if vendor == VENDOR_VALVE and product != STEAM_VIRTUAL_GAMEPAD:
                continue
            out.append("input/" + os.path.basename(path))
        except OSError:
            continue
        finally:
            os.close(fd)
    return out


def _steam_buttons(table, raw):
    return frozenset(steam for bit, steam in table.items() if raw & bit)


def list_hid_controllers():
    """Nœuds hidraw des manettes prises en charge qui s'ouvrent RÉELLEMENT."""
    out = []
    for dev in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        try:
            with open(os.path.join(dev, "device", "uevent")) as f:
                uevent = f.read()
        except OSError:
            continue
        m = re.search(r"^HID_ID=[0-9A-Fa-f]+:([0-9A-Fa-f]+):([0-9A-Fa-f]+)$", uevent, re.M)
        if not m:
            continue
        if int(m.group(1), 16) != HID_VENDOR_VALVE:
            continue
        product = int(m.group(2), 16)
        if product not in HID_TRITON_PRODUCTS and product not in HID_DECK_PRODUCTS:
            continue
        node = os.path.basename(dev)
        # Même règle que pour /dev/input : on NE DEVINE PAS la lisibilité.
        try:
            os.close(os.open("/dev/" + node, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC))
        except OSError:
            continue
        out.append(node)
    return out


class HidControllerWatcher:
    """Suit les boutons tenus des manettes Valve et signale chaque changement.

    `on_change(held)` reçoit l'ensemble des identifiants de boutons Steam tenus,
    toutes manettes confondues. Piloté par loop.add_reader, comme Watcher.
    """

    def __init__(self, loop, on_change, log=None):
        self._loop = loop
        self._on_change = on_change
        self._log = log
        self._fds = {}                   # fd -> node
        self._masks = {}                 # fd -> boutons Steam tenus (frozenset)
        self._tables = {}                # fd -> codes evdev de cette manette
        self._trig = set()               # fd dont les gâchettes analogiques comptent
        self._held = frozenset()
        self._closed = False
        self._last_count = -1

    @property
    def device_count(self):
        return len(self._fds)

    def rescan(self):
        if self._closed:
            return
        wanted = set(list_hid_controllers()) | set(list_evdev_gamepads())
        for fd, node in list(self._fds.items()):
            if node not in wanted:
                self._drop(fd)
        have = set(self._fds.values())
        for node in wanted - have:
            try:
                fd = os.open("/dev/" + node, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
            except OSError:
                continue
            self._fds[fd] = node
            self._masks[fd] = frozenset()
            if node.startswith("input/"):
                try:
                    _bus, vendor, product = _ident(fd)
                    self._tables[fd] = evdev_table(vendor, product)
                    if self._log:
                        self._log("controller_hid: pad %04x:%04x" % (vendor, product))
                    if vendor == VENDOR_VALVE and product == STEAM_VIRTUAL_GAMEPAD:
                        self._trig.add(fd)
                except OSError:
                    pass
            try:
                self._loop.add_reader(fd, self._readable, fd)
            except Exception:
                os.close(fd)
                self._fds.pop(fd, None)
                self._masks.pop(fd, None)
        if self._log and len(self._fds) != self._last_count:
            self._log("controller_hid: %d readable node(s)" % len(self._fds))
        self._last_count = len(self._fds)
        self._publish()

    def _drop(self, fd):
        try:
            self._loop.remove_reader(fd)
        except Exception:
            pass
        try:
            os.close(fd)
        except OSError:
            pass
        self._fds.pop(fd, None)
        self._masks.pop(fd, None)
        self._tables.pop(fd, None)
        self._trig.discard(fd)

    def close(self):
        self._closed = True
        for fd in list(self._fds):
            self._drop(fd)
        self._publish()

    def _readable(self, fd):
        if fd not in self._fds:
            return
        node = self._fds[fd]
        changed = False
        while True:
            try:
                data = os.read(fd, 64 * _EVENT.size if self._fds[fd].startswith("input/") else 64)
            except BlockingIOError:
                break
            except OSError:
                # Manette/dongle débranché ou réveil de veille : un bouton tenu à
                # cet instant ne sera jamais relâché sur ce fd → on le lâche (ce
                # qui retire ses boutons de l'ensemble tenu) et le rescan
                # périodique rouvrira le nœud s'il revient.
                self._drop(fd)
                changed = True
                break
            if not data:
                break
            if node.startswith("input/"):
                # evdev : suite d'input_event ; on suit les boutons tenus.
                held = set(self._masks.get(fd, frozenset()))
                table = self._tables.get(fd, EVDEV_TO_STEAM)
                for i in range(0, len(data) - _EVENT.size + 1, _EVENT.size):
                    _s, _us, etype, code, value = _EVENT.unpack_from(data, i)
                    if etype == EV_KEY and code in table:
                        (held.add if value else held.discard)(table[code])
                    elif etype == EV_ABS and code in TRIGGER_AXES and fd in self._trig:
                        btn = TRIGGER_AXES[code]
                        if value >= TRIGGER_ON:
                            held.add(btn)
                        elif value <= TRIGGER_OFF:
                            held.discard(btn)
                    elif etype == EV_ABS and code in (ABS_HAT0X, ABS_HAT0Y):
                        neg, pos = (22, 23) if code == ABS_HAT0X else (20, 21)
                        held.discard(neg)
                        held.discard(pos)
                        if value < 0:
                            held.add(neg)
                        elif value > 0:
                            held.add(pos)
                mask = frozenset(held)
            elif len(data) >= 16 and data[0] == 0x01 and data[2] == HID_DECK_STATE:
                # Steam Deck (aucun rapport Triton ne commence par 0x01).
                mask = _steam_buttons(HID_DECK_TO_STEAM, int.from_bytes(data[8:16], "little"))
            elif data[0] in HID_TRITON_STATE_REPORTS and len(data) >= 6:
                mask = _steam_buttons(HID_TRITON_TO_STEAM, int.from_bytes(data[2:6], "little"))
            elif data[0] == HID_TRITON_WIRELESS and len(data) >= 2 \
                    and data[1] == HID_TRITON_DISCONNECT:
                mask = frozenset()       # manette éteinte : plus rien n'est tenu
            else:
                continue
            if mask != self._masks.get(fd):
                self._masks[fd] = mask
                changed = True
        if changed:
            self._publish()

    def _publish(self):
        held = frozenset().union(*self._masks.values())
        if held == self._held:
            return
        self._held = held
        try:
            self._on_change(held)
        except Exception:
            pass
