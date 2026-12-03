"""Pretraga u glavnoj listi: sve riječi, bez velikih slova i kvačica, zajedno s karticama filtera."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from videodl.jobs import ItemStatus, QueueItem
from videodl.widgets import fold_text, search_matches


def _item(title, url="https://example.test/v/1", filepath=None, status=ItemStatus.WAITING):
    item = QueueItem(1, url, title, "best", "C:/Videi")
    item.filepath = filepath
    item.status = status
    return item


class SearchMatchTest(unittest.TestCase):
    def test_letter_case_and_accents_do_not_matter(self):
        item = _item("Džamija na Jaliji – Ćuprija i ŠUMA")
        for query in ("dzamija", "DŽAMIJA", "cuprija suma", "jaliji"):
            with self.subTest(query=query):
                self.assertTrue(search_matches(item, query))

    def test_all_words_must_match(self):
        item = _item("Planinarska tura – Prokoško jezero")
        self.assertTrue(search_matches(item, "tura jezero"))
        self.assertFalse(search_matches(item, "tura more"))

    def test_link_and_file_name_are_searched_too(self):
        item = _item("Bez naslova", url="https://example.test/watch?v=abc123",
                     filepath=r"C:\Videi\koncert uzivo [abc123].mp4", status=ItemStatus.DONE)
        self.assertTrue(search_matches(item, "abc123"))
        self.assertTrue(search_matches(item, "koncert"))

    def test_empty_search_matches_everything(self):
        self.assertTrue(search_matches(_item("Bilo šta"), "   "))

    def test_fold_text(self):
        self.assertEqual(fold_text("Đurđevak ČĆŠŽ"), "durdevak ccsz")


class ListSearchGuiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile

        os.environ["VIDEODL_DATA_DIR"] = tempfile.mkdtemp(prefix="videodl-pretraga-")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_search_hides_rows_and_shows_no_match_message(self):
        from PySide6.QtCore import QSettings

        from videodl import gui

        settings = QSettings(os.path.join(os.environ["VIDEODL_DATA_DIR"], "t.ini"), QSettings.Format.IniFormat)
        window = gui.MainWindow(settings=settings)
        self.addCleanup(window.close)
        first = window._queue.add("https://example.test/1", "Džamija na Jaliji", "best", "C:/Videi")
        second = window._queue.add("https://example.test/2", "Podcast o putovanjima", "mp3", "C:/Videi")
        for item in (first, second):
            window._append_row(item)
        window.show()

        window.filter_bar.search.setText("dzamija")
        self.assertTrue(window._rows[first.id].isVisibleTo(window))
        self.assertFalse(window._rows[second.id].isVisibleTo(window))
        self.assertFalse(window.no_match.isVisibleTo(window))

        window.filter_bar.search.setText("nepostojece")
        self.assertFalse(window._rows[first.id].isVisibleTo(window))
        self.assertTrue(window.no_match.isVisibleTo(window))
        self.assertIn("nepostojece", window.no_match.text())

        window.filter_bar.search.clear()
        self.assertTrue(window._rows[first.id].isVisibleTo(window))
        self.assertTrue(window._rows[second.id].isVisibleTo(window))
        self.assertFalse(window.no_match.isVisibleTo(window))


if __name__ == "__main__":
    unittest.main()
