"""Release-based auto-updater for the BoneCast Decky plugin.

Checks the latest GitHub Release of the repo, compares it to the installed
version (plugin.json), and — if newer — downloads the release ZIP and unpacks
it over the plugin directory, then restarts plugin_loader to reload the code.

The plugin backend runs as root (plugin_loader User=root) and the plugin dir
is root-owned, so it can write to itself and restart the loader without sudo.
Network/disk work runs in a thread executor so the asyncio loop never blocks.
"""

import asyncio
import json
import os
import shutil
import ssl
import subprocess
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from decky import logger, DECKY_PLUGIN_DIR  # type: ignore


def _ssl_context():
    """Le Python embarqué de plugin_loader (PyInstaller) n'embarque pas de bundle CA
    → urllib échoue en 'CERTIFICATE_VERIFY_FAILED'. On pointe explicitement le bundle
    CA du système (présent sur Bazzite/Fedora) pour une vérif TLS correcte."""
    for ca in ("/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/certs/ca-certificates.crt", "/etc/ssl/cert.pem"):
        if os.path.exists(ca):
            try:
                return ssl.create_default_context(cafile=ca)
            except Exception:
                pass
    try:
        return ssl.create_default_context()
    except Exception:
        return None

# --- per-plugin configuration -------------------------------------------------
GITHUB_REPO = "Necrosiak/BoneCast"
# -----------------------------------------------------------------------------

RELEASES_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
SETTINGS_DIR = Path(os.environ.get("DECKY_PLUGIN_SETTINGS_DIR", DECKY_PLUGIN_DIR))
SETTINGS_FILE = SETTINGS_DIR / "updater.json"
_USER_AGENT = f"{GITHUB_REPO.split('/')[-1]}-updater"


def _parse_version(v: str) -> tuple:
    """'v1.2.10' / '1.2.10' -> (1, 2, 10). Non-numeric chunks become 0."""
    out = []
    for chunk in str(v).strip().lstrip("vV").split("."):
        digits = "".join(c for c in chunk if c.isdigit())
        out.append(int(digits) if digits else 0)
    return tuple(out) or (0,)


def get_current_version() -> str:
    # The installed version lives in package.json (plugin.json has no version field).
    try:
        data = json.loads((Path(DECKY_PLUGIN_DIR) / "package.json").read_text())
        return str(data.get("version", "0.0.0"))
    except Exception as e:
        logger.warning(f"[updater] cannot read current version: {e}")
        return "0.0.0"


def is_autoupdate_enabled() -> bool:
    try:
        return bool(json.loads(SETTINGS_FILE.read_text()).get("autoupdate", True))
    except Exception:
        return True  # default ON


def set_autoupdate_enabled(enabled: bool) -> bool:
    try:
        SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps({"autoupdate": bool(enabled)}))
    except Exception as e:
        logger.warning(f"[updater] cannot persist autoupdate flag: {e}")
    return bool(enabled)


def _fetch_latest_blocking() -> dict:
    req = urllib.request.Request(
        RELEASES_API,
        headers={"User-Agent": _USER_AGENT, "Accept": "application/vnd.github+json"},
    )
    with _urlopen(req, timeout=15) as resp:
        rel = json.loads(resp.read().decode("utf-8"))

    tag = rel.get("tag_name") or rel.get("name") or ""
    # Only the built archive (#11): a source zipball has neither the built
    # frontend nor the published checksum.
    download_url = ""
    for asset in rel.get("assets", []):
        name = asset.get("name") or ""
        if name == _ASSET:
            download_url = asset.get("browser_download_url", "")
            break
    if not download_url:
        raise ValueError(f"release has no built {_ASSET} asset")
    return {"tag": tag, "url": download_url, "notes": rel.get("body", "") or ""}


async def check() -> dict:
    """Return {current, latest, update_available, url, notes, error?}."""
    current = get_current_version()
    try:
        loop = asyncio.get_event_loop()
        latest = await loop.run_in_executor(None, _fetch_latest_blocking)
    except Exception as e:
        logger.warning(f"[updater] check failed: {e}")
        return {"current": current, "latest": None, "update_available": False,
                "url": "", "notes": "", "error": str(e)}

    available = (
        bool(latest["tag"])
        and bool(latest["url"])
        and _parse_version(latest["tag"]) > _parse_version(current)
    )
    return {
        "current": current,
        "latest": latest["tag"],
        "update_available": available,
        "url": latest["url"],
        "notes": latest["notes"],
    }


def _content_root(extracted: Path) -> Path:
    """The release ZIP wraps everything in a single top-level folder."""
    entries = [p for p in extracted.iterdir() if not p.name.startswith("__MACOSX")]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return extracted


# Fichiers dont l'absence ne casse RIEN si on ne peut pas les écrire : de la
# doc, une licence, des images, et plugin.json (que Decky garde root et qui ne
# change qu'au nom/à l'auteur/aux flags). Tout le reste — le code — est vital :
# sauter un .py, c'est livrer un plugin à moitié à jour, donc cassé.
_SKIPPABLE_NAMES = {"LICENSE", "LICENSE.md", "NOTICE", "plugin.json"}
_SKIPPABLE_SUFFIXES = {".md", ".txt", ".png", ".jpg", ".jpeg", ".svg", ".webp"}


def _writable_as_us(dst: Path) -> bool:
    """Peut-on écrire `dst` sans être root ?

    Decky laisse le dossier de PREMIER NIVEAU et `plugin.json` à root, et chowne
    tout le reste à l'utilisateur. Deux cas donc, et un seul est possible :
    écraser un fichier qui existe déjà et nous appartient (droit sur le FICHIER)
    fonctionne ; créer une nouvelle entrée exige le droit sur le DOSSIER, que
    nous n'avons pas. Mesuré le 13/09 sur l'install réelle de BoneCast.
    """
    if dst.exists():
        return os.access(dst, os.W_OK)
    parent = dst.parent
    while not parent.exists():
        parent = parent.parent
    return os.access(parent, os.W_OK)


def _survey(root: Path, plugin_dir: Path):
    """(bloquants, ignorables) — ce que cette mise à jour ne pourra pas écrire."""
    hard, soft = [], []
    for src in root.rglob("*"):
        if src.is_dir():
            continue
        rel = src.relative_to(root)
        dst = plugin_dir / rel
        if _writable_as_us(dst):
            continue
        skippable = (dst.name in _SKIPPABLE_NAMES
                     or dst.suffix.lower() in _SKIPPABLE_SUFFIXES)
        (soft if skippable else hard).append(rel)
    return hard, soft


_ASSET = GITHUB_REPO.split("/")[-1] + ".zip"


def _urlopen(req, timeout):
    return urllib.request.urlopen(req, timeout=timeout, context=_ssl_context())


def _require_release_asset(url: str) -> None:
    """Only an asset of an official release of this repository (#11)."""
    from urllib.parse import urlsplit
    parsed = urlsplit(url or "")
    if (parsed.scheme != "https" or parsed.netloc != "github.com"
            or not parsed.path.startswith(f"/{GITHUB_REPO}/releases/download/")
            or not parsed.path.endswith("/" + _ASSET) or parsed.query or parsed.fragment):
        raise ValueError(f"update must be an official {_ASSET} release asset")


def _verify_checksum(url: str, zip_path: Path) -> None:
    """Compare the archive with the `.sha256` published next to it by the
    release workflow (#11). Missing, malformed or different = refused, before
    any installed file is touched."""
    import hashlib
    _require_release_asset(url)
    req = urllib.request.Request(url + ".sha256", headers={"User-Agent": _USER_AGENT})
    try:
        with _urlopen(req, timeout=15) as resp:
            expected = (resp.read(512).decode("ascii", "replace").split() or [""])[0].lower()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError("release checksum is missing; update refused") from e
        raise
    if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise ValueError("release checksum is malformed")
    h = hashlib.sha256()
    with open(zip_path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != expected:
        raise ValueError("downloaded update does not match its published checksum")
    logger.info("[updater] checksum verified")


def _check_members(z: "zipfile.ZipFile") -> None:
    """Refuse absolute paths, '..' and symbolic links in the archive (#11)."""
    import stat
    for info in z.infolist():
        name = info.filename.replace("\\", "/")
        parts = [p for p in name.split("/") if p]
        if name.startswith("/") or ".." in parts or (parts and ":" in parts[0]):
            raise ValueError(f"unsafe path in update archive: {info.filename!r}")
        if stat.S_ISLNK(info.external_attr >> 16):
            raise ValueError(f"symbolic link in update archive: {info.filename!r}")


def _apply_blocking(url: str) -> None:
    _require_release_asset(url)
    plugin_dir = Path(DECKY_PLUGIN_DIR)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        zip_path = tmp / "update.zip"
        req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
        with _urlopen(req, timeout=120) as resp, open(zip_path, "wb") as f:
            shutil.copyfileobj(resp, f)
        _verify_checksum(url, zip_path)

        extract_dir = tmp / "x"
        with zipfile.ZipFile(zip_path) as z:
            _check_members(z)
            z.extractall(extract_dir)

        root = _content_root(extract_dir)

        # Recenser AVANT d'écrire quoi que ce soit. L'ancienne boucle écrivait au
        # fil de l'eau et levait au premier fichier impossible : le plugin
        # restait à moitié mis à jour, moitié ancien code, moitié nouveau — bien
        # pire que pas de mise à jour du tout.
        hard, soft = _survey(root, plugin_dir)
        if hard:
            names = ", ".join(sorted(str(h) for h in hard)[:6])
            raise PermissionError(
                f"cette version touche des fichiers que le plugin ne peut pas "
                f"écrire lui-même ({names}) — une install par Decky est requise")
        if soft:
            logger.info("[updater] ignorés (non essentiels, non inscriptibles) : "
                        + ", ".join(sorted(str(x) for x in soft)))

        # Overlay-copy onto the plugin dir (don't wipe — keeps settings/runtime files).
        skip = set(soft)
        for src in root.rglob("*"):
            rel = src.relative_to(root)
            dst = plugin_dir / rel
            if src.is_dir():
                if _writable_as_us(dst) or dst.exists():
                    dst.mkdir(parents=True, exist_ok=True)
            elif rel not in skip:
                dst.parent.mkdir(parents=True, exist_ok=True)
                _replace_file(src, dst)


def _replace_file(src: Path, dst: Path) -> None:
    """Copy src over dst via a same-directory tmp file + atomic os.replace.

    shutil.copy2 ends with a chmod on the destination, which a non-root
    process cannot do on root-owned files even when they are world-writable —
    so updates failed on root-owned installs. os.replace only needs write
    permission on the parent directory, and the replaced file then belongs to
    the current user, healing such installs one update at a time.

    But Decky only root-owns the plugin's top-level directory and plugin.json
    at install time (everything else is chowned to the host user recursively) —
    so on a real install it is the *directory* that is unwritable, while dst
    itself, when it already exists, usually is not. tmp+rename cannot work
    there, since creating the tmp file needs directory write access too, while
    overwriting an existing file's content only needs write permission on the
    file. Fall back to that. Same fix as SkullKey v1.11.2 and Steamcord #16.
    """
    tmp_dst = dst.parent / (dst.name + ".bonecast-new")
    try:
        shutil.copyfile(src, tmp_dst)
        shutil.copymode(src, tmp_dst)  # our own file: keeps +x on binaries
        if dst.suffix in (".sh", ".py"):
            # chmod the tmp file, which is ours — chmod-ing a root-owned dst
            # is the same EPERM trap that copy2's copystat fell into.
            os.chmod(tmp_dst, 0o755)
        os.replace(tmp_dst, dst)
        return
    except PermissionError:
        try:
            os.unlink(tmp_dst)
        except OSError:
            pass
        if not dst.exists() or not os.access(dst, os.W_OK):
            raise
    except OSError:
        try:
            os.unlink(tmp_dst)
        except OSError:
            pass
        raise

    # Non-atomic (a crash mid-write leaves dst truncated), but src has already
    # been downloaded and extracted successfully before this ever runs, and the
    # alternative here is a guaranteed Permission denied.
    with open(src, "rb") as s, open(dst, "wb") as d:
        shutil.copyfileobj(s, d)
    shutil.copymode(src, dst)
    if dst.suffix in (".sh", ".py"):
        os.chmod(dst, 0o755)


async def apply(url: str) -> dict:
    """{"ok": True} ou {"ok": False, "error": "…"} — l'erreur remonte au QAM
    (avant, un échec — ex. Permission denied sur une install root-owned —
    laissait le bouton bloqué sur « installation » pour toujours)."""
    if not url:
        return {"ok": False, "error": "no url"}
    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _apply_blocking, url)
        logger.info("[updater] update unpacked; restarting plugin_loader")
        return {"ok": True}
    except PermissionError as e:
        logger.error(f"[updater] apply failed: {e}")
        # Files are replaced via os.replace (only needs directory write
        # access), so reaching this means a *directory* is not writable.
        return {"ok": False,
                "error": f"Permission denied ({getattr(e, 'filename', '')}) — "
                         "run: sudo chown -R $(id -un) "
                         f"{DECKY_PLUGIN_DIR} then retry"}
    except Exception as e:
        logger.error(f"[updater] apply failed: {e}")
        return {"ok": False, "error": str(e)}


def restart_loader() -> bool:
    """Restart Decky so the new code loads. True only if systemd accepted it.

    Two independent reasons make this fail from inside a plugin, both measured
    on 2026-09-22 (Steamcord #52 — « I click update and nothing happens »):

    1. Decky's loader is a PyInstaller bundle, so it exports its extraction dir
       on LD_LIBRARY_PATH and every plugin backend inherits it. `systemctl` then
       resolves the BUNDLED libcrypto and cannot even start:
           systemctl: /tmp/_MEIxxxxxx/libcrypto.so.3: version `OPENSSL_3.4.0'
           not found (required by …/libsystemd-shared-259.9-1.fc44.so)
       This one hits every plugin, root or not. PyInstaller keeps the caller's
       own value in LD_LIBRARY_PATH_ORIG, so restoring it hands `systemctl` a
       sane environment again.
    2. `plugin_loader` is a SYSTEM unit, so polkit answers `auth_admin` to an
       unprivileged caller — only a plugin whose `flags` contain "root" gets
       past this:
           Failed to restart plugin_loader.service: Access denied as the
           requested operation requires interactive authentication.

    `Popen` hid both: nothing waited on the child, nothing read its status,
    nothing logged. The update was written to disk and then simply never
    loaded — no progress, no message, and the new version only appeared after
    the next boot. Returning a real answer lets the caller hand the reload to
    the frontend, which can ask the loader — root — to reload this plugin alone.
    """
    env = dict(os.environ)
    orig = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if orig:
        env["LD_LIBRARY_PATH"] = orig
    else:
        env.pop("LD_LIBRARY_PATH", None)
    try:
        proc = subprocess.run(
            ["systemctl", "restart", "plugin_loader"],
            capture_output=True, text=True, timeout=30, env=env,
        )
    except Exception as e:
        logger.error(f"[updater] restart failed: {e}")
        return False
    # Only reached when the restart was REFUSED: an accepted one kills this very
    # process long before subprocess.run() can return.
    msg = (proc.stderr or proc.stdout or "").strip().splitlines()
    logger.warning(
        f"[updater] loader restart refused (exit {proc.returncode}): "
        f"{msg[0] if msg else 'no output'}"
    )
    return proc.returncode == 0
