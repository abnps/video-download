"""„Prikaži u folderu" označi sve fajlove jednog preuzimanja: video, titlove i folder s poglavljima
(Codexov pregled 6.12.2026: „Prikaži sve fajlove ovog preuzimanja")."""

import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from videodl import desktop  # noqa: E402
from videodl.download import DownloadResult, companion_files  # noqa: E402
from videodl.gui import MainWindow  # noqa: E402
from videodl.i18n import set_language, tr  # noqa: E402
from videodl.jobs import ItemStatus  # noqa: E402
from videodl.probe import Entry, ProbeResult  # noqa: E402

app = QApplication.instance() or QApplication([])


def wait_until(condition, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    app.processEvents()
    return condition()


class Folder(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)

    def touch(self, *names):
        for name in names:
            path = self.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
        return [str(self.folder / name) for name in names]


class CompanionFilesTest(Folder):
    def test_subtitles_and_chapter_folder_of_the_same_video(self):
        video, srt, english, _mp3, _other, _similar, first, second = self.touch(
            "Film [ab].mp4", "Film [ab].srt", "Film [ab].en.vtt", "Film [ab].mp3", "Drugi [cd].srt",
            "Film [ab]x.srt", "Film [ab]/01 - Uvod.mp4", "Film [ab]/02 - Kraj.mp4")
        info = {"chapters": [{"filepath": first}, {"filepath": second}, {"title": "bez fajla"}]}
        self.assertEqual(companion_files(video, info), (english, srt, str(self.folder / "Film [ab]")))

    def test_nothing_else_and_missing_file(self):
        (video,) = self.touch("Sam [ab].mp4")
        self.assertEqual(companion_files(video, {"chapters": [{"filepath": str(self.folder / "nema.mp4")}]}), ())
        self.assertEqual(companion_files(None), ())


class RevealAllTest(Folder):
    def setUp(self):
        super().setUp()
        self.video, self.srt, self.part = self.touch("Film [ab].mp4", "Film [ab].srt", "Film [ab]/01 - Uvod.mp4")
        self.chapters = str(self.folder / "Film [ab]")
        self.selected, self.opened = [], []

    def reveal_all(self, paths, platform="win32", select=None):
        desktop.reveal_all(paths, platform=platform, popen=self.opened.append,
                           select=select or (lambda folder, items: self.selected.append((folder, items))),
                           run=lambda job: job())

    def test_windows_selects_video_subtitles_and_chapter_folder_together(self):
        elsewhere = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, elsewhere, True)
        (elsewhere / "x.srt").write_bytes(b"x")
        self.reveal_all([self.video, self.video, self.srt, self.chapters, str(elsewhere / "x.srt"),
                         str(self.folder / "obrisan.srt")])
        self.assertEqual(self.selected, [(str(self.folder), [self.video, self.srt, self.chapters])])
        self.assertEqual(self.opened, [])

    def test_explorer_refusal_falls_back_to_the_video(self):
        def refuse(folder, items):
            raise OSError("ne može")

        self.reveal_all([self.video, self.srt], select=refuse)
        self.assertEqual(self.opened, [f'explorer /select,"{os.path.normpath(self.video)}"'])

    def test_mac_and_single_file_reveal_only_the_video(self):
        self.reveal_all([self.video, self.srt], platform="darwin")
        self.reveal_all([self.video], platform="win32")
        self.assertEqual(self.opened, [["open", "-R", self.video], f'explorer /select,"{os.path.normpath(self.video)}"'])
        self.assertEqual(self.selected, [])


class WindowShowsAllFilesTest(Folder):
    def test_folder_button_of_a_finished_row_selects_all_files(self):
        set_language("bs")
        video, srt = self.touch("Film [ab].mp4", "Film [ab].srt")
        settings = QSettings(str(self.folder / "s.ini"), QSettings.Format.IniFormat)
        window = MainWindow(settings=settings,
                            probe_fn=lambda url, **_k: ProbeResult("Film", (Entry(url, "Film", None, 4),), False),
                            download_fn=lambda *a, **k: DownloadResult(ItemStatus.DONE, video, extra_files=(srt,)),
                            thumbnail_fetch=lambda u: None, data_dir_path=str(self.folder))
        self.addCleanup(window.deleteLater)
        window.set_output_dir(str(self.folder))
        window.add_links_from_text("https://v.test/a")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        item = window._queue.items()[0]
        window._start_all()
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.DONE))
        self.assertEqual(item.extra_files, (srt,))
        row = window._rows[item.id]
        expected_tip = tr("row.reveal_all_tip") if os.name == "nt" else tr("row.reveal_tip")
        self.assertEqual(row.action_button.toolTip(), expected_tip)
        with mock.patch("videodl.gui.reveal_all") as reveal_all:
            row.action_button.click()
        reveal_all.assert_called_once_with([video, video, srt])


if __name__ == "__main__":
    unittest.main()
