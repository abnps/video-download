"""Zaključane verzije za izdanje: lock fajlovi se slažu, a pravne napomene navode tačan ffmpeg."""

import json
import os
import re
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import build_release  # noqa: E402

from videodl import legal  # noqa: E402


class BuildLockTest(unittest.TestCase):
    def setUp(self):
        self.lock = build_release.load_lock()

    def test_requirements_lock_matches_build_lock(self):
        pinned = dict(re.findall(r"^([A-Za-z0-9_.-]+)==(\S+)$", (ROOT / "requirements-lock.txt").read_text(
            encoding="utf-8"), re.MULTILINE))
        self.assertEqual(pinned, self.lock["packages"])

    def test_every_bundled_tool_has_version_hash_and_source(self):
        self.assertEqual(set(self.lock["tools"]), {"ffmpeg", "ffprobe", "node"})
        for name, spec in self.lock["tools"].items():
            with self.subTest(tool=name):
                self.assertRegex(spec["sha256"], r"^[0-9a-f]{64}$")
                self.assertTrue(spec["version"] and spec["source"].startswith("https://"))

    def test_legal_notice_names_the_exact_ffmpeg_build_and_source(self):
        ffmpeg = legal.FFMPEG_WINDOWS
        spec = self.lock["tools"]["ffmpeg"]
        self.assertIn(spec["version"], ffmpeg.note)
        self.assertIn(spec["source"], ffmpeg.note)
        self.assertIn(spec["version"].split("-")[0], ffmpeg.name)
        self.assertIn(legal.FFMPEG, legal.COMPONENTS)  # tačno jedan FFmpeg, onaj za ovaj sistem

    def test_windows_build_on_github_uses_pinned_archives(self):
        # Faza 5: posao „Windows paket" preuzima samo ove arhive; raspakovani alati se još provjeravaju po „tools".
        archives = self.lock["windows_archives"]
        self.assertEqual({k for k in archives if k != "comment"}, {"ffmpeg", "node"})
        for name in ("ffmpeg", "node"):
            with self.subTest(tool=name):
                self.assertRegex(archives[name]["sha256"], r"^[0-9a-f]{64}$")
                self.assertTrue(archives[name]["url"].startswith("https://"))
        self.assertIn(self.lock["tools"]["node"]["version"], archives["node"]["url"])
        self.assertIn(self.lock["tools"]["ffmpeg"]["version"].split("-")[0], archives["ffmpeg"]["url"])

    def test_mac_tools_are_pinned_by_url_and_hash(self):
        mac = self.lock["macos_tools"]
        self.assertEqual({k for k in mac if k != "comment"}, {"ffmpeg", "ffprobe", "node"})
        for name in ("ffmpeg", "ffprobe", "node"):
            with self.subTest(tool=name):
                self.assertRegex(mac[name]["sha256"], r"^[0-9a-f]{64}$")
                self.assertTrue(mac[name]["url"].startswith("https://"))
        self.assertIn(mac["ffmpeg"]["source"], legal.FFMPEG_MAC.note)
        self.assertIn(mac["ffmpeg"]["version"].split()[0], legal.FFMPEG_MAC.name)
        self.assertEqual(mac["node"]["version"], self.lock["tools"]["node"]["version"])  # isti Node na oba sistema

    def test_packaged_python_components_are_listed(self):
        listed = {name.lower() for name in legal.PYTHON_DISTRIBUTIONS}
        for package in self.lock["packages"]:
            if package.lower() in ("pyside6", "shiboken6", "pyinstaller"):
                continue  # Qt je posebna komponenta; PyInstaller se ne distribuira (samo alat za build)
            with self.subTest(package=package):
                self.assertIn(package.lower(), listed)

    def test_wrong_tool_hash_is_refused(self):
        broken = json.loads(json.dumps(self.lock))
        broken["tools"]["node"]["sha256"] = "0" * 64
        broken["packages"]["yt-dlp"] = "1999.1.1"
        problems = build_release.verify_environment(broken)
        self.assertTrue(any(p.startswith("node: SHA-256") for p in problems))
        self.assertTrue(any(p.startswith("yt-dlp ") for p in problems))

    def test_version_with_leading_zero_is_the_same_version(self):
        # yt-dlp 2026.12.6 sa PyPI-ja u METADATA piše „2026.12.06"; build zbog toga ne smije stati
        self.assertTrue(build_release.same_version("2026.12.06", "2026.12.6"))
        self.assertFalse(build_release.same_version("2026.12.05", "2026.12.6"))
        self.assertFalse(build_release.same_version(None, "2026.12.6"))

    def test_mac_and_linux_accept_the_same_version_written_differently(self):
        # 8.12.2026: Mac i Linux paket 1.0.12 pali su na „yt-dlp 2026.12.06, a traži se 2026.12.6"
        import importlib.metadata
        import platform
        from unittest import mock

        import build_linux
        import build_macos

        lock = json.loads(json.dumps(self.lock))
        lock["packages"]["yt-dlp"] = "2026.12.6"
        lock["python"] = f"{sys.version_info.major}.{sys.version_info.minor}"
        written = {**lock["packages"], "yt-dlp": "2026.12.06"}
        for module, system, machine in ((build_macos, "darwin", "arm64"), (build_linux, "linux", "x86_64")):
            with self.subTest(module=module.__name__), mock.patch.object(sys, "platform", system),                     mock.patch.object(platform, "machine", return_value=machine),                     mock.patch.object(importlib.metadata, "version", side_effect=written.__getitem__):
                module.check_environment(lock)  # ne smije stati
                written["yt-dlp"] = "2026.12.05"
                with self.assertRaises(SystemExit):
                    module.check_environment(lock)
                written["yt-dlp"] = "2026.12.06"

    def test_cleanup_removes_readonly_output_without_leaving_old_files(self):
        build_release.BUILD.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=build_release.BUILD) as temp:
            output = Path(temp) / "dist"
            output.mkdir()
            icon = output / "icon.png"
            icon.write_bytes(b"test")
            os.chmod(icon, stat.S_IREAD)
            try:
                build_release.clean_output(output)
                self.assertFalse(output.exists())
            finally:
                if icon.exists():
                    os.chmod(icon, stat.S_IWRITE)


if __name__ == "__main__":
    unittest.main()
