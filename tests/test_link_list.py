"""Lista linkova u TXT fajlu: uvoz (nevažeći i dupli redovi se pokažu, ne dodaju se) i izvoz svih linkova iz liste.
Spisak iz istraživanja 7.12.2026, C7."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from videodl import gui as gui_module  # noqa: E402
from videodl.download import DownloadResult  # noqa: E402
from videodl.gui import MainWindow  # noqa: E402
from videodl.gui_util import link_list_text, parse_link_list  # noqa: E402
from videodl.i18n import get_language, set_language  # noqa: E402
from videodl.jobs import ItemStatus  # noqa: E402
from videodl.probe import Entry, ProbeResult  # noqa: E402

app = QApplication.instance() or QApplication([])


def wait_until(condition, timeout=5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    return condition()


class ParseTest(unittest.TestCase):
    def test_lines_are_sorted_into_new_invalid_and_duplicate(self):
        text = ("# moja lista\n"
                "https://v.test/1\n"
                "\n"
                "nije link\n"
                "  https://v.test/1   https://v.test/2  \n"
                "https://v.test/program.exe\n"
                "ftp://v.test/3\n"
                "Pogledaj ovo: https://v.test/4.\n")
        links = parse_link_list(text, known=["https://v.test/2"])
        self.assertEqual(links.urls, ("https://v.test/1", "https://v.test/4"))
        self.assertEqual(links.invalid, ((4, "nije link"), (6, "https://v.test/program.exe"), (7, "ftp://v.test/3")))
        self.assertEqual(links.duplicates, ((5, "https://v.test/1"), (5, "https://v.test/2")))  # 2 je već u listi

    def test_export_text_has_each_link_once(self):
        self.assertEqual(link_list_text(["https://v/1", "https://v/2", "https://v/1"]), "https://v/1\nhttps://v/2\n")
        self.assertEqual(link_list_text([]), "")


class LinkFileTest(unittest.TestCase):
    def setUp(self):
        language = get_language()
        self.addCleanup(set_language, language)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        settings = QSettings(os.path.join(self.tmp.name, "settings.ini"), QSettings.Format.IniFormat)
        settings.setValue("language", "bs")
        self.probed = []

        def probe(url, **kwargs):
            self.probed.append(url)
            return ProbeResult(url, (Entry(url, url.rsplit("/", 1)[-1]),), False)

        self.window = MainWindow(settings=settings, probe_fn=probe,
                                 download_fn=lambda *a, **k: DownloadResult(ItemStatus.CANCELLED),
                                 thumbnail_fetch=lambda url: None, data_dir_path=self.tmp.name)
        self.window.set_output_dir(self.tmp.name)
        self.addCleanup(self.window.deleteLater)

    def write(self, name: str, data: bytes) -> str:
        path = Path(self.tmp.name) / name
        path.write_bytes(data)
        return str(path)

    def test_import_adds_new_links_and_reports_the_rest(self):
        self.window._queue.add("https://v.test/staro", "Staro", "best", self.tmp.name)
        path = self.write("linkovi.txt", "﻿https://v.test/1\r\nnešto\r\nhttps://v.test/staro\r\n"
                                         "https://v.test/2\r\nhttps://v.test/1\r\n".encode("utf-8"))
        self.window.import_links_file(path)
        self.assertTrue(wait_until(lambda: len(self.window._queue.items()) == 3))
        self.assertEqual(sorted(self.probed), ["https://v.test/1", "https://v.test/2"])  # BOM ne kvari prvi link
        report = self.window._import_report
        self.assertEqual(report.text(), "Novih linkova: 2. Preskočeno redova: 3.")
        self.assertEqual(report.informativeText().splitlines(), [
            "Red 2: nije link na video — nešto",
            "Red 3: već je u listi — https://v.test/staro",
            "Red 5: već je u listi — https://v.test/1",
        ])
        report.close()

    def test_nothing_new_and_unreadable_or_huge_files(self):
        self.window.import_links_file(self.write("prazno.txt", b"# samo komentar\n\n"))
        self.assertEqual(self.window.status_label.text(), "U fajlu nema novih linkova.")
        self.assertFalse(hasattr(self.window, "_import_report"))  # ništa preskočeno: nema prozora
        self.window.import_links_file(str(Path(self.tmp.name) / "nema.txt"))
        self.assertIn("nije moguće pročitati", self.window.status_label.text())
        with mock.patch.object(gui_module, "MAX_LINK_FILE_BYTES", 10):
            self.window.import_links_file(self.write("veliki.txt", b"https://v.test/1\n" * 5))
        self.assertIn("prevelik", self.window.status_label.text())
        self.assertEqual(self.probed, [])

    def test_export_writes_every_link_once(self):
        self.window._export_links()  # prazna lista: ni prozora za čuvanje
        self.assertEqual(self.window.status_label.text(), "Lista je prazna: nema linkova za izvoz.")
        for url in ("https://v.test/a", "https://v.test/b", "https://v.test/a"):
            self.window._queue.add(url, url, "best", self.tmp.name)
        target = Path(self.tmp.name) / "izvoz.txt"
        self.window.export_links_file(str(target))
        self.assertEqual(target.read_text(encoding="utf-8"), "https://v.test/a\nhttps://v.test/b\n")
        self.assertEqual(self.window.status_label.text(), "Sačuvano linkova: 2 (izvoz.txt).")
        self.window.export_links_file(str(Path(self.tmp.name) / "nema-foldera" / "x.txt"))
        self.assertIn("Fajl nije sačuvan", self.window.status_label.text())


if __name__ == "__main__":
    unittest.main()
