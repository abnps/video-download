"""Preuzimanja → „Pokreni preuzimanje u…" (D10): vrijeme danas/sutra, pokretanje u zadato vrijeme, otkazivanje i
računar koji ne zaspi dok zakazano čeka i preuzima."""

import datetime
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, QTime  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from videodl import desktop  # noqa: E402
from videodl.download import DownloadResult  # noqa: E402
from videodl.gui import MainWindow  # noqa: E402
from videodl.i18n import set_language  # noqa: E402
from videodl.jobs import ItemStatus  # noqa: E402
from videodl.probe import Entry, ProbeResult  # noqa: E402
from videodl.start_later import DEFAULT_TIME, StartTimeDialog, next_start, parse_time  # noqa: E402

app = QApplication.instance() or QApplication([])
EVENING = datetime.datetime(2026, 12, 7, 22, 0, 30)


def wait_until(condition, timeout=5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    return condition()


class TimeTest(unittest.TestCase):
    def test_today_if_still_ahead_otherwise_tomorrow(self):
        self.assertEqual(next_start(EVENING, 23, 0), datetime.datetime(2026, 12, 7, 23, 0))
        self.assertEqual(next_start(EVENING, 2, 0), datetime.datetime(2026, 12, 8, 2, 0))
        self.assertEqual(next_start(EVENING, 22, 0), datetime.datetime(2026, 12, 8, 22, 0))  # upravo prošlo
        new_year = datetime.datetime(2026, 12, 31, 23, 30)
        self.assertEqual(next_start(new_year, 0, 15), datetime.datetime(2027, 1, 1, 0, 15))

    def test_saved_time(self):
        self.assertEqual(parse_time("23:05"), (23, 5))
        for broken in ("", None, "25:00", "aa:bb", "7"):
            self.assertEqual(parse_time(broken), DEFAULT_TIME)

    def test_dialog_says_today_or_tomorrow(self):
        set_language("bs")
        dialog = StartTimeDialog((23, 0), now=lambda: EVENING)
        self.addCleanup(dialog.deleteLater)
        self.assertEqual(dialog.when.text(), "Kreće danas u 23:00.")
        dialog.time.setTime(QTime(6, 30))
        self.assertEqual(dialog.when.text(), "Kreće sutra u 06:30.")
        self.assertEqual(dialog.chosen(), (6, 30))


class KeepAwakeTest(unittest.TestCase):
    def test_windows_asks_the_system_not_to_sleep_and_gives_it_back(self):
        calls = []
        kernel32 = mock.Mock(SetThreadExecutionState=calls.append)
        desktop.keep_awake(True, platform="win32", kernel32=kernel32)
        desktop.keep_awake(False, platform="win32", kernel32=kernel32)
        self.assertEqual(calls, [0x80000001, 0x80000000])

    def test_mac_and_linux_use_one_helper_process(self):
        for platform, tool in (("darwin", "caffeinate"), ("linux", "systemd-inhibit")):
            with self.subTest(platform=platform):
                started = []
                process = mock.Mock(poll=lambda: None)

                def popen(command, **_kwargs):
                    started.append(command)
                    return process

                desktop.keep_awake(True, platform=platform, popen=popen)
                desktop.keep_awake(True, platform=platform, popen=popen)  # već radi: ne pokreće drugi
                self.assertEqual([command[0] for command in started], [tool])
                desktop.keep_awake(False, platform=platform, popen=popen)
                process.terminate.assert_called_once()

    def test_missing_helper_is_not_an_error(self):
        def missing(*_args, **_kwargs):
            raise FileNotFoundError("caffeinate")

        desktop.keep_awake(True, platform="darwin", popen=missing)
        desktop.keep_awake(False, platform="darwin", popen=missing)


class ScheduleWindowTest(unittest.TestCase):
    def setUp(self):
        set_language("bs")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = QSettings(os.path.join(self.tmp.name, "s.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("language", "bs")
        # prozor ostaje do kraja testova; bez ovoga bi hvatao linkove koje drugi testovi kopiraju
        self.settings.setValue("watch_clipboard", False)
        self.clock = EVENING
        self.awake = []
        self.downloaded = []
        self.asked = []
        self.powered_off = []

    def window(self, links=("https://v/a",), answer=(23, 0)):
        def download(url, preset, output_dir, subfolder, on_progress, cancel_event, **options):
            self.downloaded.append(url)
            path = Path(output_dir) / f"{url[-1]}.mp4"
            path.write_bytes(b"x")
            return DownloadResult(ItemStatus.DONE, filepath=str(path))

        window = MainWindow(settings=self.settings, probe_fn=lambda url, **k: ProbeResult(url, (Entry(url, "V"),), False),
                            download_fn=download, thumbnail_fetch=lambda url: None, data_dir_path=self.tmp.name,
                            power_off_fn=lambda: self.powered_off.append(True))
        self.addCleanup(window.deleteLater)
        window.set_output_dir(self.tmp.name)
        window._now = lambda: self.clock
        window._keep_awake = self.awake.append
        window._ask_start_time = lambda parent, default: self.asked.append(default) or answer
        for link in links:
            window.add_links_from_text(link)
        self.assertTrue(wait_until(lambda: len(window._queue.items()) == len(links)))
        return window

    def test_queue_starts_at_the_chosen_time_and_the_computer_may_sleep_again_after(self):
        window = self.window()
        self.assertEqual(window.schedule_action.text(), "Pokreni preuzimanje u…")
        window.schedule_action.trigger()
        self.assertEqual(self.asked, [DEFAULT_TIME])  # prvi put: 02:00
        self.assertEqual(window._scheduled_at, datetime.datetime(2026, 12, 7, 23, 0))
        self.assertEqual(window.status_label.text(), "Kreće danas u 23:00.")
        self.assertEqual(window.schedule_action.text(), "Otkaži zakazano preuzimanje (23:00)")
        self.assertTrue(window._schedule_timer.isActive())
        self.assertEqual(self.awake, [True])
        self.assertEqual(self.settings.value("schedule_time"), "23:00")
        self.clock = datetime.datetime(2026, 12, 7, 22, 59, 59)
        window._check_schedule()
        app.processEvents()
        self.assertEqual(self.downloaded, [])  # još nije vrijeme
        self.clock = datetime.datetime(2026, 12, 7, 23, 0, 4)
        window._check_schedule()
        self.assertTrue(wait_until(lambda: window._queue.items()[0].status == ItemStatus.DONE))
        self.assertEqual(self.downloaded, ["https://v/a"])
        self.assertTrue(wait_until(lambda: self.awake == [True, False]), self.awake)
        self.assertTrue(window.status_label.text())  # poruka o gotovom preuzimanju (ili „počelo")
        self.assertIsNone(window._scheduled_at)
        self.assertFalse(window._schedule_timer.isActive())
        self.assertEqual(window.schedule_action.text(), "Pokreni preuzimanje u…")

    def test_cancel_and_remembered_time(self):
        window = self.window(answer=(6, 15))
        self.settings.setValue("schedule_time", "05:45")
        window.schedule_action.trigger()
        self.assertEqual(self.asked, [(5, 45)])
        self.assertEqual(window._scheduled_at, datetime.datetime(2026, 12, 8, 6, 15))  # sutra
        window.schedule_action.trigger()  # „Otkaži zakazano"
        self.assertIsNone(window._scheduled_at)
        self.assertEqual(window.status_label.text(), "Zakazano preuzimanje je otkazano.")
        self.assertEqual(self.awake, [True, False])
        self.clock = datetime.datetime(2026, 12, 8, 7, 0)
        window._check_schedule()
        app.processEvents()
        self.assertEqual(self.downloaded, [])

    def test_cancelled_question_schedules_nothing(self):
        window = self.window(answer=None)
        window.schedule_action.trigger()
        self.assertIsNone(window._scheduled_at)
        self.assertEqual(self.awake, [])

    def test_nothing_to_download_lets_the_computer_sleep(self):
        window = self.window(links=())
        window.schedule_action.trigger()
        self.clock = datetime.datetime(2026, 12, 7, 23, 0)
        window._check_schedule()
        self.assertEqual(self.awake, [True, False])
        self.assertFalse(window._scheduled_batch)

    def test_night_download_then_shutdown(self):
        window = self.window()
        window.shutdown_when_done_action.setChecked(True)
        window.schedule_action.trigger()
        self.clock = datetime.datetime(2026, 12, 7, 23, 0)
        window._check_schedule()
        self.assertTrue(wait_until(lambda: getattr(window, "_shutdown_countdown", None) is not None))
        countdown = window._shutdown_countdown
        for _ in range(countdown.remaining):
            countdown.tick()
        self.assertEqual(self.powered_off, [True])

    def test_closing_lets_the_computer_sleep(self):
        window = self.window()
        window.schedule_action.trigger()
        window.close()
        self.assertEqual(self.awake, [True, False])
        self.assertIsNone(window._scheduled_at)


if __name__ == "__main__":
    unittest.main()
