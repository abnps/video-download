"""Novi raspored Postavki i dodaci uz njega (spisak iz istraživanja 7.12.2026, C8):
„Uz video" je podijeljeno na Titlovi i Fajl, plejlista je na „Preuzimanje", tu je i „Ako fajl već postoji";
meni Preuzimanja → „Kad se sve preuzme": otvori folder i/ili ugasi računar (samo ovaj put)."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from videodl import gui as gui_module  # noqa: E402
from videodl.desktop import power_off  # noqa: E402
from videodl.download import DownloadResult  # noqa: E402
from videodl.gui import MainWindow  # noqa: E402
from videodl.gui_util import PARALLEL_CHOICES, RATE_CHOICES  # noqa: E402
from videodl.i18n import get_language, set_language  # noqa: E402
from videodl.jobs import ItemStatus  # noqa: E402
from videodl.presets import NAME_TEMPLATES, build_ydl_options, get_preset  # noqa: E402
from videodl.probe import Entry, ProbeResult  # noqa: E402
from videodl.settings_dialog import SettingsDialog  # noqa: E402

app = QApplication.instance() or QApplication([])


def wait_until(condition, timeout=5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    return condition()


class Base(unittest.TestCase):
    def setUp(self):
        language = get_language()
        self.addCleanup(set_language, language)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = QSettings(os.path.join(self.tmp.name, "settings.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("language", "bs")
        self.powered_off = []

    def window(self, download_fn=None) -> MainWindow:
        def done(url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
            path = Path(output_dir) / f"{url[-1]}.mp4"
            path.write_bytes(b"x")
            return DownloadResult(ItemStatus.DONE, filepath=str(path))

        window = MainWindow(settings=self.settings, probe_fn=lambda url, **k: ProbeResult(url, (Entry(url, "V"),), False),
                            download_fn=download_fn or done, thumbnail_fetch=lambda url: None,
                            data_dir_path=self.tmp.name, power_off_fn=lambda: self.powered_off.append(True))
        window.set_output_dir(self.tmp.name)
        self.addCleanup(window.deleteLater)
        return window


class LayoutTest(Base):
    def dialog(self, window) -> SettingsDialog:
        dialog = SettingsDialog(window, RATE_CHOICES, PARALLEL_CHOICES, NAME_TEMPLATES)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def page_titles(self, dialog, index: int) -> list[str]:
        page = dialog.pages.widget(index).widget()
        return [label.text() for label in page.findChildren(QLabel) if label.objectName() == "rowTitle"]

    def test_pages_and_where_the_options_are(self):
        dialog = self.dialog(self.window())
        download, subtitles, file = (self.page_titles(dialog, index) for index in range(3))
        for title in ("cijelu plejlistu", "Ako fajl već postoji"):
            self.assertTrue(any(title in text for text in download), (title, download))
        self.assertTrue(any("Titl upiši u sliku" in text for text in subtitles), subtitles)
        self.assertFalse(any("plejlist" in text.lower() for text in subtitles + file))
        self.assertTrue(any("SponsorBlock" in text for text in file), file)

    def test_if_exists_choice_is_saved_and_reaches_the_download(self):
        window = self.window()
        dialog = self.dialog(window)
        self.assertEqual(dialog.if_exists.currentData(), "skip")
        item = window._queue.add("https://v/1", "V", "best", self.tmp.name)
        self.assertNotIn("overwrite", window._download_options(item))
        dialog.if_exists.setCurrentIndex(dialog.if_exists.findData("replace"))
        self.assertEqual(window._if_exists, "replace")
        self.assertEqual(self.settings.value("if_exists"), "replace")
        self.assertTrue(window._download_options(item)["overwrite"])
        self.assertEqual(self.window()._if_exists, "replace")  # pamti se i poslije ponovnog pokretanja

    def test_overwrite_option_for_yt_dlp(self):
        self.assertNotIn("overwrites", build_ydl_options(get_preset("best"), self.tmp.name))
        self.assertTrue(build_ydl_options(get_preset("best"), self.tmp.name, overwrite=True)["overwrites"])


class WhenDoneTest(Base):
    def run_batch(self, window, url="https://v/a") -> None:
        window.add_links_from_text(url)
        self.assertTrue(wait_until(lambda: len(window._queue.items()) >= 1))
        window._start_all()
        self.assertTrue(wait_until(lambda: not window._download_jobs and not window._batch))

    def test_open_folder_shows_the_last_file(self):
        window = self.window()
        with mock.patch.object(gui_module, "reveal") as reveal:
            self.run_batch(window)
            reveal.assert_not_called()  # isključeno: ništa se ne otvara
            window.open_when_done_action.trigger()
            self.assertTrue(self.settings.value("open_when_done", type=bool))
            self.run_batch(window, "https://v/b")
        reveal.assert_called_once_with(os.path.join(self.tmp.name, "b.mp4"))

    def test_shutdown_counts_down_once_and_can_be_cancelled(self):
        window = self.window()
        window.shutdown_when_done_action.trigger()
        self.run_batch(window)
        countdown = window._shutdown_countdown
        self.assertFalse(window.shutdown_when_done_action.isChecked())  # samo jednom
        self.assertIn("60 s", countdown.text())
        countdown.reject()  # „Ne gasi"
        self.assertEqual(window.status_label.text(), "Gašenje računara je otkazano.")
        self.assertEqual(self.powered_off, [])

        window.shutdown_when_done_action.trigger()
        self.run_batch(window, "https://v/c")
        countdown = window._shutdown_countdown
        countdown.remaining = 2
        countdown.tick()
        self.assertIn("1 s", countdown.text())
        countdown.tick()
        self.assertEqual(self.powered_off, [True])
        self.assertNotIn("otkazano", window.status_label.text())

    def test_shutdown_is_not_remembered(self):
        window = self.window()
        window.shutdown_when_done_action.trigger()
        window._save_settings()
        self.assertFalse(self.window().shutdown_when_done_action.isChecked())

    def test_menu_checkboxes_change_the_setting(self):
        # Ranije: addAction(tekst, lambda checked: …) zvao je funkciju bez stanja (TypeError), pa klik u meniju
        # Preuzimanja nije mijenjao ni čuvao postavku (od v0.9.0).
        window = self.window()
        for action, attr, key in ((window.notify_action, "_notify_done", "notify_done"),
                                  (window.subtitles_action, "_subtitles", "subtitles"),
                                  (window.thumbnail_action, "_thumbnail_cover", "thumbnail_cover"),
                                  (window.whole_playlist_action, "_whole_playlist", "whole_playlist")):
            before = getattr(window, attr)
            action.trigger()
            self.assertEqual(getattr(window, attr), not before, attr)
            self.assertEqual(self.settings.value(key, type=bool), not before, key)

    def test_power_off_commands(self):
        for platform, command in (("win32", ["shutdown", "/s", "/t", "0"]),
                                  ("darwin", ["osascript", "-e", 'tell application "System Events" to shut down']),
                                  ("linux", ["systemctl", "poweroff"])):
            calls = []
            power_off(platform, popen=lambda args, **kwargs: calls.append(args))
            self.assertEqual(calls, [command], platform)


if __name__ == "__main__":
    unittest.main()
