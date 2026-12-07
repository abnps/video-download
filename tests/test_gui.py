"""GUI test bez ekrana: pravi prozor i red, lažno čitanje linkova, preuzimanje i sličice."""

import os
import tempfile
from pathlib import Path
import threading
import time
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSettings  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from videodl.browser import BrowserRequest, Cookie  # noqa: E402
from videodl.download import DOWNLOADING, PROCESSING, DownloadResult, Progress  # noqa: E402
from videodl.gui import (  # noqa: E402
    MainWindow, apply_theme, extract_urls, format_eta, format_progress, format_speed,
)
from videodl.i18n import get_language, set_language, tr  # noqa: E402
from videodl.jobs import ItemStatus, QueueItem  # noqa: E402
from videodl.probe import Entry, ProbeResult  # noqa: E402
from videodl.widgets import format_duration, format_size  # noqa: E402
from videodl.ytdl import NotMediaError  # noqa: E402

app = QApplication.instance() or QApplication([])
apply_theme(app)
set_language("bs")


def wait_until(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    app.processEvents()
    return condition()


def png_bytes() -> bytes:
    image = QImage(64, 36, QImage.Format.Format_RGB32)
    image.fill(QColor("#e53935"))
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data)


def fake_probe(url, http_headers=None):
    if "lista" in url:
        return ProbeResult("Moja lista", (
            Entry("https://v/1", "Major Lazer – Cold Water (Official Lyric Video)", "https://img/1.jpg", 189),
            Entry("https://v/2", "Peace Is The Mission (Extended)", None, 1275)), True)
    if "lose" in url:
        raise RuntimeError("ERROR: Unsupported URL")
    return ProbeResult("Jedan", (Entry(url, "Jedan", None, 61),), False)


class FormattingTest(unittest.TestCase):
    def test_formatting(self):
        self.assertEqual(format_speed(3.2 * 1024 * 1024), "3,2 MB/s")
        self.assertEqual(format_eta(7), "7 s")
        self.assertEqual(format_eta(185), "3:05")
        self.assertEqual(format_eta(3725), "1:02:05")
        text = format_progress(Progress(DOWNLOADING, 0.456, 2048, 12, "video"))
        self.assertEqual(text, "Preuzimanje (video) · 46% · 2,0 KB/s · još 12 s")
        self.assertEqual(format_progress(Progress(PROCESSING, None, label="Konverzija zvuka")),
                         "Konverzija zvuka…")
        self.assertEqual(format_duration(189), "3:09")
        self.assertEqual(format_duration(3725), "1:02:05")
        self.assertEqual(format_duration(None), "")
        self.assertEqual(format_size(int(23.8 * 1024 * 1024)), "23,8 MB")
        set_language("en")
        try:
            self.assertEqual((format_speed(3.2 * 1024 * 1024), format_size(int(23.8 * 1024 * 1024))),
                             ("3.2 MB/s", "23.8 MB"))
        finally:
            set_language("bs")

    def test_extract_urls_from_mixed_text(self):
        text = "Pogledaj https://youtu.be/abc, i (https://vimeo.com/1). Isto: https://youtu.be/abc\nnije-link"
        self.assertEqual(extract_urls(text), ["https://youtu.be/abc", "https://vimeo.com/1"])
        self.assertEqual(extract_urls("bez linka"), [])


class MainWindowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = QSettings(os.path.join(self.tmp.name, "settings.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("language", "bs")
        self.release = threading.Event()
        self.calls = []
        self.extras = []

    def tearDown(self):
        self.release.set()
        self.tmp.cleanup()

    def make_window(self, download_fn, probe_fn=fake_probe, thumbnail_fetch=lambda url: None, parallel=1):
        window = MainWindow(settings=self.settings, probe_fn=probe_fn, download_fn=download_fn,
                            thumbnail_fetch=thumbnail_fetch, data_dir_path=self.tmp.name,
                            pick_playlist=lambda parent, result: range(len(result.entries)))  # cijela plejlista
        window.set_output_dir(self.tmp.name)
        window.set_parallel(parallel)
        self.addCleanup(window.deleteLater)
        return window

    def quick_download(self, url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
        self.calls.append((url, preset.key, output_dir, subfolder))
        self.extras.append(extra)
        on_progress(Progress(DOWNLOADING, 0.5, 1024, 3))
        return DownloadResult(ItemStatus.DONE, filepath=os.path.join(output_dir, f"{url[-1]}.mp4"))

    def blocking_download(self, url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
        self.calls.append((url, preset.key, output_dir, subfolder))
        on_progress(Progress(DOWNLOADING, 0.1, None, None))
        while not cancel_event.is_set() and not self.release.is_set():
            time.sleep(0.01)
        if cancel_event.is_set():
            return DownloadResult(ItemStatus.CANCELLED, message="Otkazano")
        return DownloadResult(ItemStatus.DONE, filepath=url)

    def statuses(self, window):
        return [item.status for item in window._queue.items()]

    def test_corner_folder_link_fits_after_language_and_theme_changes(self):
        window = self.make_window(self.quick_download)
        window.show()
        app.processEvents()
        self.addCleanup(set_language, get_language())
        for theme_name in ("light", "dark"):
            window.set_theme(theme_name, save=False)
            for width in (1366, 860, 640):
                window.resize(width, 768)
                for language in ("en", "bs", "de", "es", "fr", "en"):
                    with self.subTest(theme=theme_name, width=width, language=language):
                        window.change_language(language)
                        app.processEvents()
                        link = window.corner_link
                        self.assertGreaterEqual(link.width(), link.sizeHint().width())
                        self.assertTrue(window.menuBar().rect().contains(link.geometry()))
                        for action in window.menuBar().actions():
                            self.assertFalse(window.menuBar().actionGeometry(action).intersects(link.geometry()))
        with mock.patch.object(window, "_open_folder") as open_folder:
            window.corner_link.linkActivated.emit("open")
        open_folder.assert_called_once_with()

    def test_pasted_links_wait_for_download_button(self):
        window = self.make_window(self.quick_download)
        self.assertEqual(window.stack.currentIndex(), 0)  # prazan ekran
        self.assertFalse(window.download_button.isEnabled())
        window.preset_combo.setCurrentIndex(window.preset_combo.findData("mp3"))
        QApplication.clipboard().setText("https://v/lista")
        window._paste_from_clipboard()

        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        self.assertEqual(window.stack.currentIndex(), 1)
        time.sleep(0.1)
        app.processEvents()
        self.assertEqual(self.calls, [])  # kao u uzoru: tek „Preuzmi" pokreće
        self.assertEqual(window.download_button.text(), "Preuzmi")
        self.assertTrue(window.download_button.isEnabled())

        window.download_button.click()
        self.assertTrue(wait_until(lambda: self.statuses(window) == [ItemStatus.DONE, ItemStatus.DONE]))
        self.assertEqual(self.calls, [
            ("https://v/1", "mp3", self.tmp.name, "Moja lista"),
            ("https://v/2", "mp3", self.tmp.name, "Moja lista"),
        ])
        row = window._rows[window._queue.items()[0].id]
        self.assertTrue(row.status_label.text().startswith("Završeno"))
        self.assertEqual(row.action_button.property("kind"), "folder")
        self.assertIn("završeno: 2", window.summary_label.text())
        self.assertEqual(window.download_button.text(), "Preuzmi")
        self.assertEqual(self.settings.value("preset_key"), "mp3")

        window._clear_finished()
        self.assertEqual(window._rows, {})
        self.assertEqual(window.stack.currentIndex(), 0)

    def test_finished_row_shows_real_format_height_and_size_as_pills(self):
        target = os.path.join(self.tmp.name, "Video [a].mp4")

        def download(url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
            with open(target, "wb") as file:
                file.write(b"x" * 2048)
            return DownloadResult(ItemStatus.DONE, filepath=target, height=1080)

        window = self.make_window(download)
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        item = window._queue.items()[0]
        row = window._rows[item.id]
        self.assertTrue(row.height_pill.isHidden())  # prije preuzimanja nema oznaka
        window._start_all()
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.DONE))
        self.assertEqual(row.height_pill.text(), "1080p")
        self.assertIn(">MP4<", row.ext_pill.text())  # stvarni format fajla, ne izbor „MP4 najbolji"
        self.assertFalse(row.ext_pill.isHidden())
        self.assertTrue(row.format_link.isHidden())

    def test_partly_failed_list_offers_retry_of_just_the_failed_items(self):
        calls = []

        def flaky(url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
            calls.append(url)
            if url.endswith("/2"):
                return DownloadResult(ItemStatus.FAILED, message="ERROR: Unsupported URL")
            return self.quick_download(url, preset, output_dir, subfolder, on_progress, cancel_event, **extra)

        window = self.make_window(flaky)
        window.add_links_from_text("https://v/lista")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        good, bad = window._queue.items()
        window._start_all()
        self.assertTrue(wait_until(lambda: window._card_mode == "partial"))
        self.assertEqual(window.pause_title.text(), tr("partial.title", done=1, total=2))
        self.assertEqual(window.pause_primary.text(), tr("partial.retry", count=1))
        window.pause_primary.click()  # ponavlja samo neuspjelu stavku, gotova se ne preuzima ponovo
        self.assertTrue(wait_until(lambda: calls.count("https://v/2") == 2 and bad.status == ItemStatus.FAILED))
        self.assertEqual(calls.count("https://v/1"), 1)
        self.assertEqual(good.status, ItemStatus.DONE)

    def test_filter_tabs_count_and_hide_other_rows(self):
        window = self.make_window(lambda *args, **kwargs: DownloadResult(ItemStatus.FAILED, message="x"))
        window.add_links_from_text("https://v/a https://v/b https://v/c")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 3))
        first = window._queue.items()[0]
        first.status = ItemStatus.FAILED
        window._refresh_row(first)
        self.assertFalse(window.filter_bar.isHidden())
        self.assertIn("(3)", window.filter_bar.buttons["all"].text())
        self.assertIn("(1)", window.filter_bar.buttons["failed"].text())
        self.assertIn("(2)", window.filter_bar.buttons["waiting"].text())
        self.assertFalse(window.filter_bar.buttons["done"].isEnabled())  # prazna kartica je isključena
        window.filter_bar.select("failed")
        visible = [item.id for item in window._queue.items() if not window._rows[item.id].isHidden()]
        self.assertEqual(visible, [first.id])
        window.filter_bar.select("all")
        self.assertTrue(all(not window._rows[item.id].isHidden() for item in window._queue.items()))

    def test_settings_dialog_changes_the_same_options_as_the_menus(self):
        from videodl.gui import NAME_TEMPLATES, PARALLEL_CHOICES, RATE_CHOICES
        from videodl.settings_dialog import SettingsDialog

        window = self.make_window(self.quick_download)
        dialog = SettingsDialog(window, RATE_CHOICES, PARALLEL_CHOICES, NAME_TEMPLATES)
        self.addCleanup(dialog.deleteLater)
        dialog.subtitles.setChecked(not window._subtitles)
        self.assertEqual(window.subtitles_action.isChecked(), window._subtitles)  # meni prati Postavke
        dialog.parallel.setCurrentIndex(dialog.parallel.findData(3))
        self.assertEqual(window._parallel, 3)
        dialog.rate.setCurrentIndex(dialog.rate.findData(5))
        self.assertEqual(window._rate_limit, 5)
        self.assertTrue(next(a for a in window.rate_actions.actions() if a.data() == 5).isChecked())
        dialog.clipboard.setChecked(False)
        self.assertFalse(window._watch_clipboard)
        dialog.theme.setCurrentIndex(dialog.theme.findData("dark"))
        self.assertEqual(window._theme, "dark")
        self.assertEqual(self.settings.value("rate_limit", type=int), 5)  # sačuvano odmah, bez „Sačuvaj"
        # Poglavlja uključena odmah, SponsorBlock tek kad ga korisnik uključi (pita vanjski servis).
        self.assertTrue(dialog.chapters.isChecked())
        self.assertFalse(dialog.sponsorblock.isChecked())
        dialog.sponsorblock.setChecked(True)
        dialog.chapters.setChecked(False)
        self.assertTrue(self.settings.value("sponsorblock", type=bool))
        item = window._queue.add("https://www.youtube.com/watch?v=x", "x", "best", self.tmp.name)
        options = window._download_options(item)
        self.assertTrue(options["sponsorblock"])
        self.assertNotIn("chapters", options)

    def test_latest_regular_ytdlp_offers_the_nightly_version(self):
        from PySide6.QtWidgets import QMessageBox

        window = self.make_window(self.quick_download)
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes) as ask,                 mock.patch.object(window, "update_ytdlp") as update:
            window._on_ytdlp_updated(None, None, True)  # ručna provjera: redovna je već najnovija
        self.assertIn("noćnu", ask.call_args.args[2])
        update.assert_called_once_with(manual=True, nightly=True)
        window._ytdlp_nightly = True
        with mock.patch.object(QMessageBox, "information") as info, mock.patch.object(QMessageBox, "question") as ask:
            window._on_ytdlp_updated(None, None, True)  # ni noćne nema: samo obavještenje, bez novog pitanja
        ask.assert_not_called()
        info.assert_called_once()

    def test_play_button_opens_downloaded_file(self):
        target = os.path.join(self.tmp.name, "a.mp4")

        def download_real_file(url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
            with open(target, "wb") as file:
                file.write(b"x" * 2048)
            return DownloadResult(ItemStatus.DONE, filepath=target)

        window = self.make_window(download_real_file)
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        item = window._queue.items()[0]
        row = window._rows[item.id]
        self.assertTrue(row.play_button.isHidden())  # nema šta da se pusti prije preuzimanja

        window._start_all()
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.DONE))
        self.assertFalse(row.play_button.isHidden())
        self.assertEqual(row.play_button.toolTip(), "Pusti video")
        self.assertEqual(row.size_pill.text(), "2 KB")  # veličina je oznaka („pilula"), ne dio teksta
        self.assertFalse(row.size_pill.isHidden())
        if os.environ.get("VIDEODL_SCREENSHOT"):
            window.resize(820, 200)
            window.show()
            wait_until(lambda: False, timeout=0.2)
            window.grab().save(os.environ["VIDEODL_SCREENSHOT"].replace(".png", "-pusti.png"))
        with mock.patch("videodl.gui.play_file") as play:
            row.play_button.click()
        play.assert_called_once_with(target)

        os.remove(target)
        with mock.patch("videodl.gui.play_file") as play:
            row.play_button.click()
        play.assert_not_called()
        self.assertIn("ne postoji", window.status_label.text())

    def test_invalid_clipboard_and_probe_error_are_reported(self):
        window = self.make_window(self.quick_download)
        QApplication.clipboard().setText("nije link")
        window._paste_from_clipboard()
        self.assertIn("nema linka", window.status_label.text())

        window.add_links_from_text("https://v/lose")
        # Greška yt-dlp-a „Unsupported URL" se prikazuje razumljivo, na jeziku programa.
        self.assertTrue(wait_until(lambda: "Ovaj link nije podržan" in window.status_label.text()))
        self.assertNotIn("ERROR", window.status_label.text())
        self.assertTrue(wait_until(lambda: not window._probe_jobs))

        # Neuspio link je vidljiv crveni red, a „Pokušaj ponovo" ga daje yt-dlp-u direktno.
        [failed] = window._queue.items()
        row = window._rows[failed.id]
        self.assertEqual(failed.status, ItemStatus.FAILED)
        self.assertIn("Ovaj link nije podržan", row.status_label.text())
        self.assertIn("Unsupported URL", row.status_label.toolTip())  # original greške ostaje u oblačiću
        self.assertEqual(row.action_button.property("kind"), "retry")
        row.action_button.click()
        self.assertTrue(wait_until(lambda: failed.status == ItemStatus.DONE))
        self.assertEqual(self.calls[0][0], "https://v/lose")

    def test_stop_then_row_retry_downloads_only_that_item(self):
        window = self.make_window(self.blocking_download)
        window.add_links_from_text("https://v/a https://v/b")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        first, second = window._queue.items()
        window._start_all()
        self.assertTrue(wait_until(lambda: "10%" in window._rows[first.id].status_label.text()))
        self.assertEqual(window.download_button.text(), "Zaustavi")
        self.assertEqual(window._rows[first.id].action_button.property("kind"), "stop")

        window.download_button.click()
        self.assertTrue(wait_until(lambda: first.status == ItemStatus.CANCELLED))
        self.assertEqual(second.status, ItemStatus.WAITING)
        self.assertEqual(window._download_jobs, {})
        self.assertEqual(window.download_button.text(), "Preuzmi")
        self.assertEqual(window._rows[first.id].action_button.property("kind"), "retry")

        self.release.set()
        window._rows[first.id].action_button.click()
        self.assertTrue(wait_until(lambda: first.status == ItemStatus.DONE))
        time.sleep(0.1)
        app.processEvents()
        self.assertEqual(second.status, ItemStatus.WAITING)  # pokrenut je samo taj red

        window._start_all()
        self.assertTrue(wait_until(lambda: second.status == ItemStatus.DONE))
        self.assertEqual([c[0] for c in self.calls], ["https://v/a", "https://v/a", "https://v/b"])

    def reading_download(self, url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
        """Yt-dlp još čita informacije o videu: napredak se ne javlja i prekid tu ne djeluje."""
        self.calls.append((url, preset.key, output_dir, subfolder))
        while not self.release.is_set():
            time.sleep(0.01)
        if cancel_event.is_set():
            return DownloadResult(ItemStatus.CANCELLED)
        return DownloadResult(ItemStatus.DONE, filepath=url)

    def test_stop_while_reading_link_reacts_at_once(self):
        window = self.make_window(self.reading_download)
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        item = window._queue.items()[0]
        window._start_all()
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.ACTIVE))

        window.download_button.click()  # nit još visi na čitanju linka
        self.assertEqual(item.status, ItemStatus.CANCELLED)  # bez čekanja
        self.assertEqual(window._download_jobs, {})
        self.assertEqual(window.download_button.text(), "Preuzmi")

        # Kasni odgovor napuštene niti ne smije pregaziti novi pokušaj.
        self.release.set()
        time.sleep(0.2)
        app.processEvents()
        window._rows[item.id].action_button.click()
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.DONE))

    def test_download_all_while_link_is_read_starts_when_ready(self):
        # „Preuzmi sve" dok se link još čita ne smije propasti: preuzimanje kreće čim link stigne.
        started = threading.Event()

        def slow_probe(url, **access):
            started.set()
            self.release.wait(5)
            return ProbeResult("V", (Entry(url, "V"),), is_playlist=False)

        window = self.make_window(self.quick_download, probe_fn=slow_probe)
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(started.is_set))
        window._start_all()
        self.assertIn("još čita", window.status_label.text())  # korisnik zna da klik nije propao
        self.release.set()
        self.assertTrue(wait_until(lambda: self.statuses(window) == [ItemStatus.DONE]))

    def test_failed_read_after_download_all_does_not_start_later_links(self):
        def failing_probe(url, **access):
            if url.endswith("/lose"):
                raise RuntimeError("ne postoji")
            return ProbeResult("V", (Entry(url, "V"),), is_playlist=False)

        window = self.make_window(self.quick_download, probe_fn=failing_probe)
        window.add_links_from_text("https://v/lose")
        window._start_all()  # dok se čita
        self.assertTrue(wait_until(lambda: not window._probe_jobs))
        window.add_links_from_text("https://v/b")  # kasnije zalijepljen link samo čeka dugme
        self.assertTrue(wait_until(lambda: any(i.url.endswith("/b") for i in window._queue.items())))
        time.sleep(0.2)
        app.processEvents()
        self.assertEqual([i.status for i in window._queue.items() if i.url.endswith("/b")], [ItemStatus.WAITING])

    def test_stop_while_reading_links_drops_pending_results(self):
        started = threading.Event()

        def slow_probe(url, **access):
            started.set()
            self.release.wait(5)
            return ProbeResult("Kasni", (Entry(url, "Kasni"),), is_playlist=False)

        window = self.make_window(self.quick_download, probe_fn=slow_probe)
        window.add_links_from_text("https://v/sporo")
        self.assertTrue(wait_until(started.is_set))
        window.download_button.click()  # „Zaustavi" dok traje čitanje
        self.release.set()
        time.sleep(0.3)
        app.processEvents()
        self.assertEqual(window._queue.items(), [])  # rezultat se više ne koristi

    def test_same_link_can_be_added_again_right_after_stop(self):
        calls = []
        first_started = threading.Event()
        first_release = threading.Event()

        def probe(url, **access):
            calls.append(url)
            if len(calls) == 1:  # prvi pokušaj visi dok ga korisnik ne zaustavi
                first_started.set()
                first_release.wait(5)
                return ProbeResult("Stari pokušaj", (Entry(url, "Stari pokušaj"),), is_playlist=False)
            return ProbeResult("Novi pokušaj", (Entry(url, "Novi pokušaj"),), is_playlist=False)

        window = self.make_window(self.quick_download, probe_fn=probe)
        window.add_links_from_text("https://v/isti")
        self.assertTrue(wait_until(first_started.is_set))
        window.download_button.click()  # „Zaustavi" dok traje čitanje
        window.add_links_from_text("https://v/isti")  # isti link odmah ponovo
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        self.assertEqual(len(calls), 2)
        first_release.set()  # zakašnjeli odgovor prvog pokušaja ne smije ništa promijeniti
        time.sleep(0.3)
        app.processEvents()
        self.assertEqual([item.title for item in window._queue.items()], ["Novi pokušaj"])
        self.assertEqual(window._probing, set())

    def test_failed_save_is_shown_not_hidden(self):
        blocked = Path(self.tmp.name) / "nije-folder"
        blocked.write_text("x", encoding="utf-8")  # folder podataka se ne može napraviti
        window = MainWindow(settings=self.settings, probe_fn=fake_probe, download_fn=self.quick_download,
                            thumbnail_fetch=lambda url: None, data_dir_path=str(blocked / "podaci"))
        self.addCleanup(window.deleteLater)
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        window._save_queue()
        self.assertIn("nisu sačuvani", window.status_label.text())
        self.assertTrue(any("nisu sačuvani" in error for error in window._errors))  # ide i u izvještaj

    def test_same_video_twice_at_once_waits_instead_of_writing_one_file(self):
        # Isti link i format dva puta (npr. prozor + browser): drugi čeka da prvi završi.
        window = self.make_window(self.blocking_download, parallel=2)
        first = window._queue.add("https://v/isti", "Isti", "best", self.tmp.name)
        second = window._queue.add("https://v/isti", "Isti", "best", self.tmp.name)
        other = window._queue.add("https://v/drugi", "Drugi", "best", self.tmp.name)
        for item in (first, second, other):
            window._append_row(item)
        window._start_all()
        self.assertTrue(wait_until(lambda: len(window._download_jobs) == 2))
        self.assertEqual([first.status, second.status, other.status],
                         [ItemStatus.ACTIVE, ItemStatus.WAITING, ItemStatus.ACTIVE])
        self.release.set()
        self.assertTrue(wait_until(lambda: second.status == ItemStatus.DONE))
        self.assertEqual([call[0] for call in self.calls].count("https://v/isti"), 2)

    def test_same_title_from_another_video_is_downloaded_with_id_in_name(self):
        # Šablon bez ID-a: postojeći „Film.mp4" pripada drugom linku (istorija), pa ovo nije „već preuzeto".
        from videodl import store

        existing = os.path.join(self.tmp.name, "Film.mp4")
        with open(existing, "wb") as file:
            file.write(b"x")
        other = QueueItem(1, "https://v/prvi-film", "Film", "best", self.tmp.name)
        other.filepath = existing
        store.append_history(other, store.history_path(Path(self.tmp.name)), 1)

        def download(url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
            self.extras.append(extra)
            if extra.get("name_template") == "title_id":
                path = os.path.join(output_dir, "Film [id2].mp4")
                with open(path, "wb") as file:
                    file.write(b"y")
                return DownloadResult(ItemStatus.DONE, filepath=path)
            return DownloadResult(ItemStatus.DONE, filepath=existing, already_existed=True)

        window = self.make_window(download)
        window._set_option("_name_template", "title")
        window.add_links_from_text("https://v/drugi-film")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        item = window._queue.items()[0]
        window._start_all()
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.DONE and len(self.extras) == 2))
        self.assertEqual(item.filepath, os.path.join(self.tmp.name, "Film [id2].mp4"))
        self.assertNotEqual(item.message, "@exists")

    def test_existing_file_with_unknown_owner_is_not_claimed_as_already_downloaded(self):
        # Istorija ne zna čiji je „Film.mp4" (obrisana ili prestara): ne tvrditi „već preuzeto" — ID u ime.
        existing = os.path.join(self.tmp.name, "Film.mp4")
        with open(existing, "wb") as file:
            file.write(b"x")

        def download(url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
            self.extras.append(extra)
            if extra.get("name_template") == "title_id":
                return DownloadResult(ItemStatus.DONE, filepath=os.path.join(output_dir, "Film [id].mp4"))
            return DownloadResult(ItemStatus.DONE, filepath=existing, already_existed=True)

        window = self.make_window(download)
        window._set_option("_name_template", "title")
        window.add_links_from_text("https://v/film")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        item = window._queue.items()[0]
        window._start_all()
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.DONE and len(self.extras) == 2))
        self.assertTrue(item.force_id_name)

    def test_two_videos_with_the_same_title_never_write_one_file_at_once(self):
        # Različiti linkovi, isti naslov, šablon „Samo naslov": isto ime fajla → drugi čeka.
        def same_title(url, **access):
            return ProbeResult("Film", (Entry(url, "Film"),), is_playlist=False)

        window = self.make_window(self.blocking_download, probe_fn=same_title, parallel=2)
        window._set_option("_name_template", "title")
        window.add_links_from_text("https://v/a https://v/b")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        window._start_all()
        self.assertTrue(wait_until(lambda: len(self.calls) >= 1))
        time.sleep(0.3)
        app.processEvents()
        self.assertEqual(len(self.calls), 1)  # drugi ne kreće dok prvi piše „Film.mp4"
        self.release.set()
        self.assertTrue(wait_until(lambda: self.statuses(window) == [ItemStatus.DONE, ItemStatus.DONE]))

        # Uz ID u imenu (podrazumijevano) isti naslovi ne smetaju: oba idu odjednom.
        self.release.clear()
        self.calls.clear()
        window2 = self.make_window(self.blocking_download, probe_fn=same_title, parallel=2)
        window2._set_option("_name_template", "title_id")
        window2.add_links_from_text("https://v/c https://v/d")
        self.assertTrue(wait_until(lambda: len(window2._queue.items()) == 2))
        window2._start_all()
        self.assertTrue(wait_until(lambda: len(self.calls) == 2))
        self.release.set()

    def test_stopping_all_jobs_has_one_shared_deadline(self):
        stubborn_started = threading.Event()

        def stubborn(url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
            stubborn_started.set()
            self.release.wait(10)  # posao koji ne reaguje na prekid (npr. zaglavljen proces)
            return DownloadResult(ItemStatus.CANCELLED)

        window = self.make_window(stubborn, parallel=2)
        window.add_links_from_text("https://v/a https://v/b")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        window._start_all()
        self.assertTrue(wait_until(lambda: len(window._download_jobs) == 2 and stubborn_started.is_set()))
        started = time.monotonic()
        window._stop_all_jobs(0.5)  # dva zaglavljena posla: čeka se ukupno pola sekunde, ne 2×
        self.assertLess(time.monotonic() - started, 1.5)
        self.release.set()

    def test_update_waits_for_every_kind_of_work(self):
        window = self.make_window(self.quick_download)
        self.assertFalse(window._busy_for_update())
        window._convert_jobs[1] = object()  # pretvaranje u MP3 u toku
        self.assertTrue(window._busy_for_update())
        window._convert_jobs.clear()
        window._probe_jobs[1] = object()  # čitanje linka u toku
        self.assertTrue(window._busy_for_update())
        window._probe_jobs.clear()
        window._running = True  # red još čeka obradu
        self.assertTrue(window._busy_for_update())
        window._running = False

    def test_two_downloads_run_at_once_when_allowed(self):
        window = self.make_window(self.blocking_download, parallel=2)
        window.add_links_from_text("https://v/a https://v/b https://v/c")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 3))
        first, second, third = window._queue.items()
        window._start_all()
        self.assertTrue(wait_until(lambda: len(window._download_jobs) == 2))
        self.assertEqual([first.status, second.status, third.status],
                         [ItemStatus.ACTIVE, ItemStatus.ACTIVE, ItemStatus.WAITING])
        self.assertIn("2", window.summary_label.text())

        self.release.set()  # oba završavaju, treći kreće sam
        # Poslovi završavaju nezavisno: treći može završiti prije prvog ili drugog.
        self.assertTrue(wait_until(lambda: all(item.status == ItemStatus.DONE for item in (first, second, third))
                                   and not window._download_jobs))
        self.assertEqual(window._download_jobs, {})

    def test_stop_cancels_every_running_download(self):
        window = self.make_window(self.blocking_download, parallel=2)
        window.add_links_from_text("https://v/a https://v/b")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        window._start_all()
        self.assertTrue(wait_until(lambda: len(window._download_jobs) == 2))
        window.download_button.click()
        self.assertTrue(wait_until(lambda: self.statuses(window) == [ItemStatus.CANCELLED, ItemStatus.CANCELLED]))
        self.assertEqual(window._download_jobs, {})

    def test_broken_connection_retries_by_itself(self):
        attempts = []

        def flaky(url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
            attempts.append(url)
            if len(attempts) < 3:
                return DownloadResult(ItemStatus.FAILED, message="Unable to download video data: Connection reset")
            return DownloadResult(ItemStatus.DONE, filepath=os.path.join(output_dir, "a.mp4"))

        window = self.make_window(flaky)
        with mock.patch("videodl.gui.AUTO_RETRY_DELAY_MS", 10):
            window.add_links_from_text("https://v/a")
            self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
            item = window._queue.items()[0]
            window._start_all()
            self.assertTrue(wait_until(lambda: item.status == ItemStatus.DONE, timeout=10))
        self.assertEqual((len(attempts), item.auto_retries), (3, 2))

    def test_other_errors_are_not_retried(self):
        def refused(url, preset, output_dir, subfolder, on_progress, cancel_event, **extra):
            self.calls.append(url)
            return DownloadResult(ItemStatus.FAILED, message="Unsupported URL: https://v/a")

        window = self.make_window(refused)
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        item = window._queue.items()[0]
        window._start_all()
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.FAILED))
        time.sleep(0.2)
        app.processEvents()
        self.assertEqual((len(self.calls), item.auto_retries), (1, 0))

    def test_copied_link_is_caught_from_clipboard(self):
        window = self.make_window(self.quick_download)
        QApplication.clipboard().setText("https://v/kopirano")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        self.assertEqual(self.calls, [])  # samo u redu, preuzimanje čeka „Preuzmi"

        # Isti tekst po drugi put ne dodaje ništa novo.
        window._on_clipboard_change()
        time.sleep(0.1)
        app.processEvents()
        self.assertEqual(len(window._queue.items()), 1)

        # Isključeno hvatanje: kopiran link se ignoriše.
        window.set_watch_clipboard(False)
        QApplication.clipboard().setText("https://v/drugi")
        time.sleep(0.2)
        app.processEvents()
        self.assertEqual(len(window._queue.items()), 1)
        self.assertEqual(self.settings.value("watch_clipboard"), False)

    def test_clipboard_switch_on_main_screen_and_no_focus_stealing(self):
        # Faza 2: prekidač je na glavnom ekranu, usklađen s menijem; kopiran link ne podiže prozor.
        window = self.make_window(self.quick_download)
        self.assertTrue(window.watch_clipboard_box.isChecked())
        with mock.patch.object(window, "activateWindow") as activate, mock.patch.object(window, "raise_") as raise_:
            QApplication.clipboard().setText("https://v/u-pozadini")
            self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        activate.assert_not_called()
        raise_.assert_not_called()
        window.watch_clipboard_box.setChecked(False)
        self.assertFalse(window._watch_clipboard)
        self.assertFalse(window.watch_clipboard_action.isChecked())
        window.watch_clipboard_action.trigger()
        self.assertTrue(window.watch_clipboard_box.isChecked())

    def test_playlist_files_are_numbered_and_fast_cut_is_passed_on(self):
        window = self.make_window(self.quick_download)
        self.assertFalse(window._number_playlist)  # kao u 1.0.5: bez brojeva dok se ne uključi u Postavkama
        window._number_playlist = True
        window.add_links_from_text("https://v/lista")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        first, second = window._queue.items()
        self.assertEqual((first.number, second.number), ("01", "02"))
        first.section = (5.0, 9.0)
        window._precise_cut = False
        self.assertEqual(window._download_options(first)["number"], "01")
        self.assertFalse(window._download_options(first)["precise_cut"])
        window._number_playlist = False
        window.add_links_from_text("https://v/lista2")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 4))
        self.assertIsNone(window._queue.items()[2].number)

    def test_cancelled_speech_subtitle_is_made_on_retry(self):
        from videodl.i18n import MESSAGE_SPEECH

        window = self.make_window(self.quick_download)
        window._subtitles = window._subtitles_speech = True
        item = window._queue.add("https://v/titl", "Titl", "best", self.tmp.name)
        with mock.patch("videodl.speech.model_ready", return_value=True):
            self.assertNotIn("speech_pending", window._download_options(item))
            window._on_download_finished(item.id, DownloadResult(ItemStatus.CANCELLED, speech_pending=True))
            self.assertTrue(item.speech_pending)
            self.assertTrue(window._download_options(item)["speech_pending"])
            # Prekid prije titla ne briše oznaku; tek gotov pokušaj je skida.
            window._on_download_finished(item.id, DownloadResult(ItemStatus.CANCELLED))
            self.assertTrue(item.speech_pending)
            path = os.path.join(self.tmp.name, "Titl.mp4")
            window._on_download_finished(item.id, DownloadResult(ItemStatus.DONE, path, MESSAGE_SPEECH,
                                                                 already_existed=True))
        self.assertFalse(item.speech_pending)
        self.assertEqual(item.message, MESSAGE_SPEECH)  # ne „Već preuzeto": titl je tek sada napravljen

    def test_channel_folder_puts_single_video_in_channel_subfolder(self):
        def probe(url, http_headers=None):
            if "lista" in url:
                return fake_probe(url)
            return ProbeResult("Jedan", (Entry(url, "Jedan", None, 61, channel="Kanal X"),), False)

        window = self.make_window(self.quick_download, probe_fn=probe)
        self.assertFalse(window._channel_folder)  # isključeno dok se ne uključi u Postavkama
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        self.assertIsNone(window._queue.items()[0].subfolder)
        window._channel_folder = True
        window.add_links_from_text("https://v/b")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        item = window._queue.items()[1]
        self.assertEqual((item.subfolder, item.channel_folder), ("Kanal X", True))
        window.add_links_from_text("https://v/lista")  # plejlista ostaje u svom folderu
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 4))
        self.assertEqual({i.subfolder for i in window._queue.items()[2:]}, {"Moja lista"})
        self.assertFalse(any(i.channel_folder for i in window._queue.items()[2:]))

    def test_text_without_link_in_clipboard_is_ignored(self):
        window = self.make_window(self.quick_download)
        QApplication.clipboard().setText("obična bilješka bez linka")
        time.sleep(0.2)
        app.processEvents()
        self.assertEqual(window._queue.items(), [])

    def test_copied_link_that_is_not_media_makes_no_row(self):
        probed = []

        def probe(url, http_headers=None):
            probed.append(url)
            if "preuzmi" in url:
                raise NotMediaError(url)  # npr. link bez ekstenzije koji vodi na .zip
            return fake_probe(url)

        window = self.make_window(self.quick_download, probe_fn=probe)
        exe = "https://github.com/abnps/video-download/releases/download/v0.7.7/VideoDownload-Setup-0.7.7.exe"
        QApplication.clipboard().setText(exe)
        self.assertTrue(wait_until(lambda: "preskočeno" in window.status_label.text()))
        self.assertEqual(probed, [])  # .exe se ne šalje ni na čitanje

        QApplication.clipboard().setText("https://x.test/preuzmi?id=7")
        self.assertTrue(wait_until(lambda: probed == ["https://x.test/preuzmi?id=7"] and not window._probe_jobs))
        self.assertIn("preskočeno", window.status_label.text())
        self.assertEqual(window._queue.items(), [])

        # Pravi video iz clipboarda i dalje dolazi u red.
        QApplication.clipboard().setText("https://v/kopirano")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))

    def test_pasted_or_browser_link_that_is_not_media_makes_no_row_either(self):
        from videodl.probe import probe  # pravo čitanje: .exe odbija bez interneta

        window = self.make_window(self.quick_download, probe_fn=probe)
        QApplication.clipboard().setText("https://x.test/Setup.exe")
        window._paste_from_clipboard()  # dugme „Zalijepi"
        self.assertTrue(wait_until(lambda: "preskočeno" in window.status_label.text() and not window._probe_jobs))
        window._on_browser_request(BrowserRequest("https://x.test/arhiva.zip", "Arhiva"))
        self.assertTrue(wait_until(lambda: not window._probe_jobs))
        self.assertIn("arhiva.zip", window.status_label.text())
        self.assertEqual(window._queue.items(), [])
        self.assertEqual(window._rows, {})

    def test_old_exe_card_is_not_restored(self):
        from videodl import store

        store.save_queue([
            QueueItem(1, "https://github.com/abnps/video-download/releases/download/v0.7.7/VideoDownload-Setup-0.7.7.exe",
                      "Setup", "best", self.tmp.name),
            QueueItem(2, "https://v/pravi", "Pravi video", "best", self.tmp.name)],
            store.queue_path(Path(self.tmp.name)))
        window = self.make_window(self.quick_download)
        self.assertEqual([item.url for item in window._queue.items()], ["https://v/pravi"])

    def test_queue_survives_restart_and_history_is_written(self):
        window = self.make_window(self.quick_download)
        window.add_links_from_text("https://v/a https://v/b")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        first = window._queue.items()[0]
        window._rows[first.id].action_button.click()  # preuzmi samo prvi
        self.assertTrue(wait_until(lambda: first.status == ItemStatus.DONE))
        window.close()

        # Novi prozor sa istim folderom podataka: nedovršeno se vraća, gotovo ne.
        again = self.make_window(self.quick_download)
        urls = [item.url for item in again._queue.items()]
        self.assertEqual(urls, ["https://v/b"])
        self.assertEqual(again._queue.items()[0].status, ItemStatus.WAITING)

        from videodl import store
        history = store.load_history(store.history_path(Path(self.tmp.name)))
        self.assertEqual([entry.url for entry in history], ["https://v/a"])

    def test_browser_request_can_ask_for_mp3(self):
        window = self.make_window(self.quick_download)
        window.preset_combo.setCurrentIndex(window.preset_combo.findData("best"))
        window.browser_request.emit(BrowserRequest(page_url="https://v/pjesma", page_title="Pjesma",
                                                   media_url="https://v/pjesma.m3u8", preset="mp3"))
        self.assertTrue(wait_until(lambda: self.statuses(window) == [ItemStatus.DONE]))
        item = window._queue.items()[0]
        self.assertEqual((item.preset_key, item.custom_format), ("mp3", True))
        self.assertEqual(self.calls[0][1], "mp3")

        # Promjena glavnog formata ne dira stavku koja je došla sa izabranim formatom.
        window.preset_combo.setCurrentIndex(window.preset_combo.findData("720p"))
        self.assertEqual(item.preset_key, "mp3")

    def test_browser_page_request_with_mp3_marks_every_item(self):
        window = self.make_window(self.quick_download)
        window.browser_request.emit(BrowserRequest(page_url="https://v/lista", page_title="Lista", preset="mp3"))
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        self.assertEqual({item.preset_key for item in window._queue.items()}, {"mp3"})

    def test_menu_options_reach_the_download(self):
        window = self.make_window(self.quick_download)
        window._set_option("_subtitles", True)
        window._set_option("_thumbnail_cover", True)
        window._set_option("_rate_limit", 2)
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        item = window._queue.items()[0]
        window.set_item_section(item.id, (150.0, 370.0))
        self.assertIn("2:30", window._rows[item.id].format_link.text())

        window._start_all()
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.DONE))
        extra = self.extras[0]
        self.assertEqual(extra["section"], (150.0, 370.0))
        self.assertTrue(extra["subtitles"] and extra["thumbnail"])
        self.assertEqual(extra["subtitle_langs"][0], "bs")
        budget = extra["ratelimit"]
        self.assertEqual(budget.total, 2 * 1024 * 1024)
        self.assertEqual(budget.share(), 2 * 1024 * 1024)  # jedno preuzimanje dobija cijeli limit
        self.assertTrue(window.subtitles_action.isChecked())

        # Budžet je isti za sva preuzimanja; dijeli se tek kad dva stvarno rade (ne po podešavanju).
        window.set_parallel(4)
        self.assertIs(window._download_options(item)["ratelimit"], budget)
        self.assertEqual(budget.share(), 2 * 1024 * 1024)

    def test_plain_download_gets_no_extra_options(self):
        window = self.make_window(self.quick_download)
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        window._start_all()
        self.assertTrue(wait_until(lambda: self.statuses(window) == [ItemStatus.DONE]))
        for key in ("section", "subtitles", "thumbnail", "ratelimit"):
            self.assertNotIn(key, self.extras[0])

    def test_whole_playlist_option_reaches_link_reading(self):
        seen = []

        def probe_fn(url, http_headers=None, whole_playlist=False):
            seen.append(whole_playlist)
            return fake_probe(url)

        window = self.make_window(self.quick_download, probe_fn=probe_fn)
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: len(seen) == 1))
        window._set_option("_whole_playlist", True)
        window.add_links_from_text("https://v/b")
        self.assertTrue(wait_until(lambda: len(seen) == 2))
        self.assertEqual(seen, [False, True])

    def test_options_and_clip_survive_restart(self):
        window = self.make_window(self.quick_download)
        window._set_option("_thumbnail_cover", True)
        window._set_option("_rate_limit", 5)
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        window.set_item_section(window._queue.items()[0].id, (10.0, 20.0))
        window.close()

        again = self.make_window(self.quick_download)
        self.assertTrue(again._thumbnail_cover)
        self.assertEqual(again._rate_limit, 5)
        self.assertEqual(again._queue.items()[0].section, (10.0, 20.0))

    def test_remove_active_row_cancels_and_removes(self):
        window = self.make_window(self.blocking_download)
        window.add_links_from_text("https://v/a https://v/b")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        first, second = window._queue.items()
        window._rows[second.id].remove_button.click()
        self.assertEqual([i.id for i in window._queue.items()], [first.id])

        window._rows[first.id].action_button.click()  # pojedinačno pokretanje
        self.assertTrue(wait_until(lambda: first.status == ItemStatus.ACTIVE))
        window._rows[first.id].remove_button.click()
        self.assertTrue(wait_until(lambda: not window._queue.items()))
        self.assertEqual(window._rows, {})
        self.assertEqual(window._download_jobs, {})

    def test_format_change_applies_to_waiting_but_not_custom_items(self):
        window = self.make_window(self.quick_download)
        window.add_links_from_text("https://v/a https://v/b")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        first, second = window._queue.items()
        window.set_item_preset(first.id, "m4a")
        self.assertIn("M4A", window._rows[first.id].format_link.text())

        window.preset_combo.setCurrentIndex(window.preset_combo.findData("720p"))
        self.assertEqual((first.preset_key, second.preset_key), ("m4a", "720p"))
        self.assertIn("MP4 720p", window._rows[second.id].format_link.text())

        window._start_all()
        self.assertTrue(wait_until(lambda: self.statuses(window) == [ItemStatus.DONE, ItemStatus.DONE]))
        window.set_item_preset(first.id, "mp3")  # drugi format već preuzetog videa: ponovo u red
        self.assertEqual(first.status, ItemStatus.WAITING)

    def test_browser_media_request_starts_only_that_item_with_headers(self):
        window = self.make_window(self.quick_download)
        window.add_links_from_text("https://v/zalijepljen")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 1))
        window.preset_combo.setCurrentIndex(window.preset_combo.findData("720p"))
        headers = {"Referer": "https://sajt.ba/lekcija", "User-Agent": "UA"}
        # Emit iz druge niti, kao što radi lokalni most.
        threading.Thread(target=window.browser_request.emit, args=(BrowserRequest(
            "https://sajt.ba/lekcija", "Lekcija 3", "https://cdn.sajt.ba/a/index.m3u8", "hls", headers),)).start()

        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2
                                   and window._queue.items()[1].status == ItemStatus.DONE))
        pasted, browser_item = window._queue.items()
        self.assertEqual(pasted.status, ItemStatus.WAITING)
        self.assertEqual(browser_item.title, "Lekcija 3")
        self.assertEqual(self.calls, [("https://cdn.sajt.ba/a/index.m3u8", "720p", self.tmp.name, None)])
        self.assertEqual(self.extras, [{"http_headers": headers, "filename_title": "Lekcija 3",
                                        "chapters": True}])  # poglavlja su uključena odmah
        self.assertIn("Iz browsera", window.status_label.text())

    def test_browser_page_request_is_probed_with_headers_and_started(self):
        seen = []

        def probe_with_headers(url, http_headers=None):
            seen.append((url, http_headers))
            return ProbeResult("Video", (Entry(url, "Video"),), False)

        window = self.make_window(self.quick_download, probe_fn=probe_with_headers)
        window.browser_request.emit(BrowserRequest("https://www.youtube.com/watch?v=x", "YT", headers={"User-Agent": "UA"}))

        self.assertTrue(wait_until(lambda: window._queue.items()
                                   and window._queue.items()[0].status == ItemStatus.DONE))
        self.assertEqual(seen, [("https://www.youtube.com/watch?v=x", {"User-Agent": "UA"})])
        self.assertEqual(self.extras, [{"http_headers": {"User-Agent": "UA"}, "filename_title": None,
                                        "chapters": True}])

    def test_browser_cookies_reach_probe_and_download(self):
        seen = []

        def probe_with_access(url, http_headers=None, cookies=()):
            seen.append(cookies)
            return ProbeResult("Storija", (Entry(url, "Storija"),), False)

        window = self.make_window(self.quick_download, probe_fn=probe_with_access)
        cookies = (Cookie(".instagram.com", "sessionid", "tajna", host_only=False),)
        window.browser_request.emit(BrowserRequest("https://www.instagram.com/stories/nalog/1/", "Priče",
                                                   headers={"User-Agent": "UA"}, cookies=cookies))
        self.assertTrue(wait_until(lambda: window._queue.items()
                                   and window._queue.items()[0].status == ItemStatus.DONE))
        self.assertEqual(seen, [cookies])
        self.assertEqual(self.extras[0]["cookies"], cookies)
        self.assertNotIn("tajna", repr(window._queue.items()[0]))

    def test_thumbnail_and_duration_are_shown(self):
        fetched = []

        def fetch(url):
            fetched.append(url)
            return png_bytes()

        window = self.make_window(self.quick_download, thumbnail_fetch=fetch)
        window.add_links_from_text("https://v/lista")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 2))
        first, second = window._queue.items()
        self.assertTrue(wait_until(lambda: window._rows[first.id].thumbnail.has_pixmap()))
        self.assertFalse(window._rows[second.id].thumbnail.has_pixmap())  # nema sličice: zamjenska
        self.assertEqual(window._rows[second.id].thumbnail._duration, "21:15")
        self.assertEqual(fetched, ["https://img/1.jpg"])

    def test_settings_are_restored(self):
        self.settings.setValue("output_dir", r"D:\Filmovi")
        self.settings.setValue("preset_key", "720p")
        window = MainWindow(settings=self.settings, probe_fn=fake_probe, download_fn=self.quick_download,
                            thumbnail_fetch=lambda url: None, data_dir_path=self.tmp.name)  # ne pravi red korisnika
        self.addCleanup(window.deleteLater)
        self.assertEqual(window.output_dir, r"D:\Filmovi")
        self.assertIn("Filmovi", window.folder_label.text())
        self.assertEqual(window.preset_combo.currentData(), "720p")

    def test_screenshots_render(self):
        target = os.environ.get("VIDEODL_SCREENSHOT")
        window = self.make_window(self.blocking_download, thumbnail_fetch=lambda url: png_bytes())
        window.resize(820, 440)
        window.show()
        wait_until(lambda: False, timeout=0.2)
        empty = window.grab()
        self.assertFalse(empty.isNull())
        if target:
            empty.save(target.replace(".png", "-prazno.png"))

        window.add_links_from_text("https://v/lista https://v/jedan")
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == 3))
        window._start_all()
        self.assertTrue(wait_until(lambda: bool(window._download_jobs)))
        wait_until(lambda: False, timeout=0.3)
        full = window.grab()
        self.assertFalse(full.isNull())
        if target:
            full.save(target)
        window._stop_all()
        self.assertTrue(wait_until(lambda: not window._download_jobs))


if __name__ == "__main__":
    unittest.main()
