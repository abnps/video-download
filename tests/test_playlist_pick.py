"""Plejlista na računaru: izbor videa prije dodavanja u listu, kao na Androidu (spisak iz istraživanja 7.12.2026,
C6). Svi su unaprijed izabrani; iz dodatka za browser plejlista i dalje kreće cijela, bez pitanja."""

import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from videodl.download import DownloadResult  # noqa: E402
from videodl.gui import MainWindow  # noqa: E402
from videodl.i18n import get_language, set_language  # noqa: E402
from videodl.jobs import ItemStatus  # noqa: E402
from videodl.playlist_dialog import PlaylistDialog  # noqa: E402
from videodl.probe import Entry, ProbeResult  # noqa: E402

app = QApplication.instance() or QApplication([])

PLAYLIST = ProbeResult("Lista <b>", (Entry("https://v/1", "Prvi", None, 61), Entry("https://v/2", "Drugi"),
                                     Entry("https://v/3", "Treći", None, 3725)), True)


class PlaylistDialogTest(unittest.TestCase):
    def setUp(self):
        language = get_language()
        self.addCleanup(set_language, language)
        set_language("bs")
        self.dialog = PlaylistDialog(PLAYLIST)
        self.addCleanup(self.dialog.deleteLater)

    def test_everything_is_chosen_at_first(self):
        self.assertEqual(self.dialog.chosen(), [0, 1, 2])
        self.assertEqual(self.dialog.count_label.text(), "Izabrano: 3 od 3")
        self.assertEqual(self.dialog.add_button.text(), "Dodaj izabrane (3)")
        self.assertEqual(self.dialog.toggle_button.text(), "Poništi izbor")
        self.assertEqual(self.dialog.list.item(0).text(), "1. Prvi  ·  1:01")
        self.assertEqual(self.dialog.list.item(1).text(), "2. Drugi")  # bez trajanja
        self.assertEqual(self.dialog.list.item(2).text(), "3. Treći  ·  1:02:05")

    def test_clear_then_pick_one(self):
        self.dialog.toggle_button.click()
        self.assertEqual(self.dialog.chosen(), [])
        self.assertFalse(self.dialog.add_button.isEnabled())  # ništa izabrano: nema šta dodati
        self.assertEqual(self.dialog.toggle_button.text(), "Izaberi sve")
        self.dialog.list.item(2).setCheckState(Qt.CheckState.Checked)
        self.assertEqual(self.dialog.chosen(), [2])
        self.assertTrue(self.dialog.add_button.isEnabled())
        self.assertEqual(self.dialog.add_button.text(), "Dodaj izabrane (1)")
        self.dialog.toggle_button.click()
        self.assertEqual(self.dialog.chosen(), [0, 1, 2])


class PlaylistPickTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = QSettings(os.path.join(self.tmp.name, "settings.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("language", "bs")
        self.settings.setValue("number_playlist", True)
        self.asked = []
        self.answer = None

    def window(self) -> MainWindow:
        def pick(parent, result):
            self.asked.append(result.title)
            return self.answer

        window = MainWindow(settings=self.settings, probe_fn=lambda *a, **k: None,
                            download_fn=lambda *a, **k: DownloadResult(ItemStatus.CANCELLED),
                            thumbnail_fetch=lambda url: None, data_dir_path=self.tmp.name, pick_playlist=pick)
        self.addCleanup(window.deleteLater)
        return window

    def test_only_chosen_videos_are_added_with_their_playlist_numbers(self):
        window = self.window()
        self.answer = [0, 2]
        window._on_probed(PLAYLIST, self.tmp.name, {}, False)
        items = window._queue.items()
        self.assertEqual(self.asked, ["Lista <b>"])
        self.assertEqual([(item.url, item.number) for item in items], [("https://v/1", "01"), ("https://v/3", "03")])
        self.assertIn("2 videa", window.status_label.text())

    def test_cancel_adds_nothing(self):
        window = self.window()
        window._on_probed(PLAYLIST, self.tmp.name, {}, False)
        self.assertEqual(window._queue.items(), [])
        self.assertIn("nije dodana", window.status_label.text())

    def test_no_question_for_one_video_or_from_the_browser(self):
        window = self.window()
        window._on_probed(ProbeResult("Jedan", (Entry("https://v/9", "Jedini"),), True), self.tmp.name, {}, False)
        window._on_probed(PLAYLIST, self.tmp.name, {}, True)  # dodatak za browser: kreće odmah, cijela
        self.assertEqual(self.asked, [])
        self.assertEqual(len(window._queue.items()), 4)


if __name__ == "__main__":
    unittest.main()
