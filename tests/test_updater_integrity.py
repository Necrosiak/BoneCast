"""#11: the self-updater only installs the official built archive whose
published checksum matches."""
import hashlib
import io
import sys
import tempfile
import types
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "defaults"))
sys.modules.setdefault("decky", types.SimpleNamespace(
    logger=types.SimpleNamespace(info=lambda *a: None, warning=lambda *a: None, error=lambda *a: None),
    DECKY_PLUGIN_DIR="/tmp"))
import updater  # noqa: E402

URL = "https://github.com/Necrosiak/BoneCast/releases/download/v9.9.9/BoneCast.zip"


def make_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr("BoneCast/" + name, data)
    return buf.getvalue()


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def serve(zip_bytes, checksum):
    def opener(req, timeout):
        url = req.full_url
        if url.endswith(".sha256"):
            if checksum is None:
                raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
            return FakeResp(f"{checksum}  BoneCast.zip\n".encode())
        return FakeResp(zip_bytes)
    return opener


class UpdaterIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.plugin = Path(self.tmp.name)
        (self.plugin / "main.py").write_text("old main")
        (self.plugin / "a.py").write_text("old a")
        patcher = mock.patch.object(updater, "DECKY_PLUGIN_DIR", str(self.plugin))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def apply(self, zip_bytes, checksum):
        with mock.patch.object(updater, "_urlopen", serve(zip_bytes, checksum)):
            updater._apply_blocking(URL)

    def test_release_without_built_asset_does_not_fall_back_to_source(self):
        import json
        metadata = {"tag_name": "v9.9.9", "assets": [],
                    "zipball_url": "https://api.github.com/repos/Necrosiak/BoneCast/zipball/v9.9.9"}
        with mock.patch.object(updater, "_urlopen", return_value=FakeResp(json.dumps(metadata).encode())):
            with self.assertRaisesRegex(ValueError, "no built BoneCast.zip"):
                updater._fetch_latest_blocking()

    def test_invalid_asset_is_refused_before_any_download(self):
        with mock.patch.object(updater, "_urlopen") as fetch:
            with self.assertRaises(ValueError):
                updater._apply_blocking("https://example.invalid/BoneCast.zip")
            fetch.assert_not_called()

    def test_matching_checksum_installs(self):
        z = make_zip({"main.py": "new main", "a.py": "new a"})
        self.apply(z, hashlib.sha256(z).hexdigest())
        self.assertEqual((self.plugin / "main.py").read_text(), "new main")

    def test_missing_checksum_refuses_without_changing_files(self):
        with self.assertRaisesRegex(ValueError, "checksum is missing"):
            self.apply(make_zip({"main.py": "new main"}), None)
        self.assertEqual((self.plugin / "main.py").read_text(), "old main")

    def test_source_archive_is_refused(self):
        with self.assertRaisesRegex(ValueError, "official BoneCast.zip release"):
            updater._verify_checksum("https://api.github.com/repos/Necrosiak/BoneCast/zipball/v9.9.9", Path("not-read"))

    def test_malformed_checksum_changes_nothing(self):
        with self.assertRaises(ValueError):
            self.apply(make_zip({"main.py": "new main"}), "bad-checksum")
        self.assertEqual((self.plugin / "main.py").read_text(), "old main")

    def test_wrong_checksum_changes_nothing(self):
        with self.assertRaises(ValueError):
            self.apply(make_zip({"main.py": "evil"}), "0" * 64)
        self.assertEqual((self.plugin / "main.py").read_text(), "old main")

    def test_path_escape_is_refused(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("BoneCast/../../evil.py", "x")
        data = buf.getvalue()
        with self.assertRaisesRegex(ValueError, "unsafe path"):
            self.apply(data, hashlib.sha256(data).hexdigest())
        self.assertEqual((self.plugin / "main.py").read_text(), "old main")


if __name__ == "__main__":
    unittest.main()
