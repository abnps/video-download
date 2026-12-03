"""Prenosiva Windows verzija: oznaka portable.txt → podaci u „Podaci" pored programa, bez instalera pri ažuriranju."""

import hashlib
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from videodl import native_host, runtime, updater  # noqa: E402


class PortableDetectionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = Path(self.tmp.name) / "VideoDownload"
        (self.app / "host").mkdir(parents=True)
        self.exe = self.app / "VideoDownload.exe"
        self.host = self.app / "host" / "videodl-host.exe"
        for path in (self.exe, self.host):
            path.write_bytes(b"")

    def mark(self):
        (self.app / runtime.PORTABLE_MARKER).write_text("prenosiva", encoding="utf-8")

    def test_installed_app_is_not_portable(self):
        self.assertIsNone(runtime.portable_dir(str(self.exe), frozen=True, platform="win32"))

    def test_marker_next_to_app_or_above_host(self):
        self.mark()
        self.assertEqual(runtime.portable_dir(str(self.exe), frozen=True, platform="win32"), self.app.resolve())
        self.assertEqual(runtime.portable_dir(str(self.host), frozen=True, platform="win32"), self.app.resolve())

    def test_only_packaged_windows_app_can_be_portable(self):
        self.mark()
        self.assertIsNone(runtime.portable_dir(str(self.exe), frozen=False, platform="win32"))
        self.assertIsNone(runtime.portable_dir(str(self.exe), frozen=True, platform="darwin"))

    def test_portable_mode_points_all_data_to_podaci(self):
        self.mark()
        environ = {}
        data = runtime.enable_portable_mode(environ, executable=str(self.exe), frozen=True, platform="win32")
        self.assertEqual(Path(environ["VIDEODL_DATA_DIR"]), self.app.resolve() / runtime.PORTABLE_DATA)
        self.assertTrue(data.is_dir())

    def test_explicit_data_dir_is_respected(self):
        self.mark()
        environ = {"VIDEODL_DATA_DIR": "D:/drugo"}
        self.assertIsNone(runtime.enable_portable_mode(environ, executable=str(self.exe), frozen=True, platform="win32"))
        self.assertEqual(environ["VIDEODL_DATA_DIR"], "D:/drugo")

    @unittest.skipUnless(sys.platform == "win32", "host traži oznaku samo na Windowsu")
    def test_browser_host_finds_portable_data_without_environment(self):
        # Browser pokreće host bez VIDEODL_DATA_DIR: bridge.json mora biti u istom „Podaci" kao kod programa.
        self.mark()
        env = {key: value for key, value in os.environ.items() if key != "VIDEODL_DATA_DIR"}
        with patch.dict(os.environ, env, clear=True), patch.object(sys, "frozen", True, create=True), \
                patch.object(sys, "executable", str(self.host)):
            self.assertEqual(native_host.data_dir(), self.app.resolve() / "Podaci")


class PortableUpdateTest(unittest.TestCase):
    def test_portable_windows_does_not_run_the_installer(self):
        with patch.object(runtime, "portable_dir", return_value=Path("E:/VideoDownload")):
            self.assertFalse(updater.can_self_install(platform="win32"))
        with patch.object(runtime, "portable_dir", return_value=None):
            self.assertTrue(updater.can_self_install(platform="win32"))

    def test_update_link_is_the_permanent_zip(self):
        self.assertTrue(updater.PORTABLE_URL.endswith("/releases/latest/download/VideoDownload-Windows-portable.zip"))


class PortableZipTest(unittest.TestCase):
    def test_zip_has_app_folder_marker_checksum_and_stable_copy(self):
        import build_release

        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "app"
            (app / "host").mkdir(parents=True)
            (app / "VideoDownload.exe").write_bytes(b"exe")
            (app / "host" / "videodl-host.exe").write_bytes(b"host")
            out = Path(tmp) / "out"
            out.mkdir()
            target = build_release.make_portable_zip(app, out, "9.9.9")
            self.assertEqual(target.name, "VideoDownload-Windows-portable-9.9.9.zip")
            with zipfile.ZipFile(target) as archive:
                names = set(archive.namelist())
                note = archive.read("VideoDownload/portable.txt").decode("ascii")
            self.assertEqual(names, {"VideoDownload/VideoDownload.exe", "VideoDownload/host/videodl-host.exe",
                                     "VideoDownload/portable.txt"})
            self.assertIn("terms.html", note)
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            self.assertEqual((out / f"{target.name}.sha256").read_text(encoding="ascii"), f"{digest}  {target.name}\n")
            self.assertEqual((out / build_release.PORTABLE_ZIP).read_bytes(), target.read_bytes())

    def test_release_requires_the_portable_files(self):
        import publish_release

        names = publish_release.required_assets("9.9.9", "9.9.9")
        for name in ("VideoDownload-Windows-portable-9.9.9.zip", "VideoDownload-Windows-portable-9.9.9.zip.sha256",
                     "VideoDownload-Windows-portable.zip"):
            self.assertIn(name, names)


class PortableBrowserLinkTest(unittest.TestCase):
    """Proba 26.11.2026: probni .zip je preuzeo vezu s browserom od instalirane Store verzije."""

    def setUp(self):
        from videodl import native_messaging

        self.nm = native_messaging
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.install_dir = self.root / "native-host"
        self.install_dir.mkdir()
        self.portable = self.root / "usb" / "VideoDownload"
        (self.portable / "host").mkdir(parents=True)

    def register(self, path: Path):
        import json

        manifest = self.install_dir / f"{native_host.HOST_NAME}.json"
        manifest.write_text(json.dumps({"name": native_host.HOST_NAME, "path": str(path)}), encoding="utf-8")

    def test_no_link_yet_portable_registers(self):
        self.assertTrue(self.nm.portable_may_register(self.portable, self.install_dir))

    def test_installed_app_keeps_its_link(self):
        installed = self.root / "WindowsApps" / "abnps-videodl-host.exe"
        installed.parent.mkdir()
        installed.write_bytes(b"")
        self.register(installed)
        self.assertFalse(self.nm.portable_may_register(self.portable, self.install_dir))

    def test_stale_link_is_replaced(self):
        self.register(self.root / "obrisano" / "videodl-host.exe")  # program obrisan ili USB izvađen
        self.assertTrue(self.nm.portable_may_register(self.portable, self.install_dir))

    def test_own_link_is_refreshed(self):
        host = self.portable / "host" / "videodl-host.exe"
        host.write_bytes(b"")
        self.register(host)
        self.assertTrue(self.nm.portable_may_register(self.portable, self.install_dir))


if __name__ == "__main__":
    unittest.main()
