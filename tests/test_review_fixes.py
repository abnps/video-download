"""Ispravke iz Codexovog pregleda 1.0.10 (3.12.2026): MP3 uz oštećen fajl, statistika isječka, host iz izvora
na Linuxu i poruka kad je izdanje objavljeno, a pomoćni korak nije uspio."""

import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from videodl import download as dl
from videodl import native_host
from videodl.download import DownloadResult, free_path
from videodl.gui_support import SupportMixin
from videodl.jobs import DownloadQueue, ItemStatus
from videodl.presets import get_preset

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import publish_release  # noqa: E402


class AudioNextToBrokenFileTest(unittest.TestCase):
    """Prazan ili oštećen MP3 istog imena ne smije progutati novo ispravno preuzimanje („Već preuzeto")."""

    def run_audio(self, existing: bytes | None):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        name = "Pjesma [abc].mp3"
        if existing is not None:
            (folder / name).write_bytes(existing)

        def fake_download(url, preset, output_dir, subfolder, on_progress, cancel_event, **options):
            path = Path(output_dir) / name
            path.write_bytes(b"novi ispravan zvuk")
            return DownloadResult(ItemStatus.DONE, str(path))

        with mock.patch.object(dl, "download", side_effect=fake_download), \
                mock.patch.object(dl, "output_is_usable", side_effect=lambda p: os.path.getsize(p) > 0):
            result = dl._download_audio("https://v/1", get_preset("mp3"), str(folder), None, None, None)
        return folder, name, result

    def test_empty_existing_file_keeps_new_one_under_free_name(self):
        folder, name, result = self.run_audio(b"")
        self.assertEqual(result.status, ItemStatus.DONE)
        self.assertFalse(result.already_existed)
        self.assertEqual(Path(result.filepath).name, "Pjesma [abc] (2).mp3")
        self.assertEqual(Path(result.filepath).read_bytes(), b"novi ispravan zvuk")
        self.assertEqual((folder / name).read_bytes(), b"")  # korisnikov fajl se ne dira
        self.assertEqual([p.name for p in folder.iterdir() if p.name.startswith(".videodl-")], [])

    def test_good_existing_file_stays_and_counts_as_already_downloaded(self):
        folder, name, result = self.run_audio(b"stari ispravan zvuk")
        self.assertTrue(result.already_existed)
        self.assertEqual(Path(result.filepath).name, name)
        self.assertEqual((folder / name).read_bytes(), b"stari ispravan zvuk")

    def test_free_path_skips_taken_numbers(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        for taken in ("a.mp3", "a (2).mp3", "a (3).mp3"):
            (folder / taken).write_bytes(b"x")
        self.assertEqual(free_path(folder / "a.mp3").name, "a (4).mp3")


class ClipStatisticsTest(unittest.TestCase):
    def test_clip_counts_its_own_length_and_real_subtitles(self):
        queue = DownloadQueue()
        item = queue.add("https://v/1", "Film", "best", "C:/Videi", duration=7200.0)
        self.assertEqual(item.played_duration, 7200.0)
        item.section = (60.0, 70.0)
        self.assertEqual(item.played_duration, 10.0)  # deset sekundi iz dvosatnog videa
        recorded = []
        window = SimpleNamespace(_achievements=SimpleNamespace(record=recorded.append), _sizes={},
                                 _download_jobs={}, _subtitles=True)
        SupportMixin._record_achievements(window, item, DownloadResult(ItemStatus.DONE, "x.mp4", subtitles=False))
        self.assertEqual((recorded[0].duration, recorded[0].subtitles, recorded[0].clip), (10.0, False, True))


class StandaloneLinuxHostTest(unittest.TestCase):
    def test_copied_host_reads_language_without_package(self):
        """Instalacija iz izvora kopira native_host.py kao samostalni host.py (bez paketa videodl)."""
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        script = folder / "host.py"
        shutil.copyfile(native_host.__file__, script)
        config = folder / "config" / "VideoDownload"
        config.mkdir(parents=True)
        (config / "VideoDownload.conf").write_text("[General]\nlanguage=de\n", encoding="utf-8")
        spec = importlib.util.spec_from_file_location("host_standalone_test", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(folder / "config")}):
            self.assertEqual(module._linux_saved_language(), "de")


class WindowsButtonTextTest(unittest.TestCase):
    def test_exe_button_says_windows_10_and_11_next_to_the_store(self):
        import site_home

        self.assertEqual(set(site_home.EXE_BUTTON), set(site_home.HOME))
        root = Path(__file__).resolve().parents[1] / "site"
        for lang, page in (("en", root / "index.html"), ("bs", root / "bs" / "index.html")):
            html = page.read_text(encoding="utf-8")
            self.assertIn("Windows 11", html)  # dugme Storea ostaje
            self.assertIn(site_home.EXE_BUTTON[lang], html)


class PublishedWithErrorsTest(unittest.TestCase):
    def test_failed_winget_copy_after_publish_is_not_reported_as_unpublished(self):
        def fake_run(*args, **kwargs):
            if args[:3] == ("gh", "release", "view"):
                return "v1.0.10\n"
            return ""

        failure = subprocess.CalledProcessError(1, "gh")
        with mock.patch.object(publish_release, "run", side_effect=fake_run), \
                mock.patch.object(publish_release, "copy_to_installers_repo", side_effect=failure), \
                mock.patch("sys.stdout", io.StringIO()):
            with self.assertRaises(publish_release.PublishedWithErrors) as caught:
                publish_release.publish_latest("v1.0.11")
        self.assertIn("JE objavljen", str(caught.exception))
        self.assertIn("--installers-only", str(caught.exception))

        stderr = io.StringIO()
        with mock.patch.object(publish_release, "validate_draft", side_effect=caught.exception), \
                mock.patch.object(sys, "argv", ["publish_release.py", "--tag", "v1.0.11", "--publish"]), \
                redirect_stderr(stderr):
            self.assertEqual(publish_release.main(), 1)
        self.assertIn("JE objavljen", stderr.getvalue())
        self.assertNotIn("nije objavljeno", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
