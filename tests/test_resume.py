"""Nastavak prekinutog preuzimanja od sačuvanih bajtova (D10): prekid i pucanje veze ostavljaju dijelove, sljedeći
pokušaj traži samo ostatak (HTTP Range), a dijelovi se brišu kad se stavka ukloni ili završi."""

import functools
import http.server
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from videodl import download as download_module, store  # noqa: E402
from videodl.download import DownloadResult, Progress, download, is_partial_name, remove_partials  # noqa: E402
from videodl.gui import MainWindow  # noqa: E402
from videodl.i18n import set_language, tr  # noqa: E402
from videodl.jobs import ItemStatus  # noqa: E402
from videodl.presets import get_preset  # noqa: E402
from videodl.probe import Entry, ProbeResult  # noqa: E402

app = QApplication.instance() or QApplication([])
FFMPEG = shutil.which("ffmpeg")


def wait_until(condition, timeout=10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    return condition()


class _Slow(http.server.SimpleHTTPRequestHandler):
    """Fajl s podrškom za Range („bytes=N-"), polako, da se preuzimanje može prekinuti usred posla."""

    def do_GET(self):
        path = Path(self.directory) / self.path.lstrip("/")
        if not path.is_file():
            self.send_error(404)
            return
        data = path.read_bytes()
        wanted = self.headers.get("Range")
        self.server.ranges.append(wanted)
        start = int(wanted.split("=")[1].split("-")[0]) if wanted else 0
        self.send_response(206 if wanted else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(data) - start))
        if wanted:
            self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
        self.end_headers()
        try:
            for offset in range(start, len(data), 32 * 1024):
                self.wfile.write(data[offset:offset + 32 * 1024])
                time.sleep(self.server.delay)
        except (ConnectionError, OSError):
            pass

    def do_HEAD(self):
        path = Path(self.directory) / self.path.lstrip("/")
        self.send_response(200 if path.is_file() else 404)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(path.stat().st_size if path.is_file() else 0))
        self.end_headers()

    def log_message(self, *args):
        pass


@unittest.skipUnless(FFMPEG, "ffmpeg nije instaliran")
class RealResumeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.served = tempfile.TemporaryDirectory()
        root = Path(cls.served.name)
        # Šum se slabo sažima, pa je i kratak video dovoljno velik (oko 2 MB) da se prekine usred preuzimanja.
        subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "nullsrc=s=320x180:r=25,geq=random(1)*255:128:128",
                        "-f", "lavfi", "-i", "sine=frequency=440", "-t", "3", "-c:v", "mpeg4", "-q:v", "2",
                        "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(root / "film.mp4")], check=True)
        cls.source = (root / "film.mp4").read_bytes()
        assert len(cls.source) > 1_000_000, len(cls.source)
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Slow, directory=str(root)))
        cls.server.ranges = []
        cls.server.delay = 0.02
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/film.mp4"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.served.cleanup()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.server.ranges.clear()

    def stopped_halfway(self, preset):
        cancel = threading.Event()

        def progress(update: Progress):
            if update.fraction and update.fraction > 0.3:
                cancel.set()

        result = download(self.url, get_preset(preset), self.tmp.name, on_progress=progress, cancel_event=cancel)
        self.assertEqual(result.status, ItemStatus.CANCELLED)
        self.assertTrue(result.partials)
        return result

    def all_files(self):
        return sorted(str(p.relative_to(self.tmp.name)) for p in Path(self.tmp.name).rglob("*") if p.is_file())

    def test_stopped_download_continues_from_the_saved_bytes(self):
        result = self.stopped_halfway("best")
        parts = [p for p in Path(self.tmp.name).iterdir() if p.name.endswith(".part")]
        self.assertEqual(len(parts), 1, self.all_files())
        saved = parts[0].stat().st_size
        self.assertGreater(saved, 0)
        self.assertLess(saved, len(self.source))
        self.assertIn(str(parts[0]), result.partials)
        self.server.ranges.clear()
        self.server.delay = 0
        try:
            done = download(self.url, get_preset("best"), self.tmp.name)
        finally:
            self.server.delay = 0.02
        self.assertEqual(done.status, ItemStatus.DONE, done.message)
        self.assertIn(f"bytes={saved}-", self.server.ranges)  # samo ostatak, ne ispočetka
        self.assertEqual(Path(done.filepath).read_bytes(), self.source)
        self.assertEqual(self.all_files(), [Path(done.filepath).name])

    def test_stopped_mp3_keeps_its_hidden_work_folder_until_done(self):
        result = self.stopped_halfway("mp3")
        self.assertEqual(len(result.partials), 1)
        work = Path(result.partials[0])
        self.assertTrue(work.is_dir() and work.name.startswith(".videodl-"))
        saved = sum(p.stat().st_size for p in work.iterdir() if p.name.endswith(".part"))
        self.assertGreater(saved, 0)
        self.server.ranges.clear()
        self.server.delay = 0
        try:
            done = download(self.url, get_preset("mp3"), self.tmp.name)
        finally:
            self.server.delay = 0.02
        self.assertEqual(done.status, ItemStatus.DONE, done.message)
        self.assertIn(f"bytes={saved}-", self.server.ranges)
        self.assertFalse(work.exists())
        self.assertEqual(self.all_files(), [Path(done.filepath).name])

    def test_removing_the_item_deletes_what_was_saved(self):
        result = self.stopped_halfway("best")
        remove_partials(result.partials)
        self.assertEqual(self.all_files(), [])


class FakeFailureTest(unittest.TestCase):
    """Veza pukne (dijelovi ostaju za ponovni pokušaj) ili je greška druge vrste (brišu se kao i ranije)."""

    def run_failing(self, message):
        from yt_dlp.utils import DownloadError

        folder = self.tmp.name

        class FakeYDL:
            def __init__(self, params):
                self.params = params

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def add_post_processor(self, *args, **kwargs):
                pass

            def extract_info(self, url, download=True):
                final = os.path.join(folder, "Video [x].mp4")
                Path(final + ".part").write_bytes(b"x" * 100)
                for hook in self.params["progress_hooks"]:
                    hook({"status": "downloading", "info_dict": {}, "downloaded_bytes": 100,
                          "tmpfilename": final + ".part", "filename": final})
                raise DownloadError(message)

        with mock.patch.object(download_module, "YoutubeDL", FakeYDL):
            return download("https://v/1", get_preset("best"), folder)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_network_failure_keeps_the_bytes(self):
        result = self.run_failing("ERROR: Unable to download video data: <urlopen error timed out>")
        self.assertEqual(result.status, ItemStatus.FAILED)
        part = os.path.join(self.tmp.name, "Video [x].mp4.part")
        self.assertIn(part, result.partials)
        self.assertTrue(os.path.isfile(part))

    def test_other_failure_cleans_up_like_before(self):
        result = self.run_failing("ERROR: HTTP Error 404: Not Found")
        self.assertEqual(result.status, ItemStatus.FAILED)
        self.assertEqual(result.partials, ())
        self.assertEqual(os.listdir(self.tmp.name), [])


class NamesTest(unittest.TestCase):
    def test_only_pieces_are_ever_deleted_by_name(self):
        for name in ("V [x].mp4.part", "V [x].mp4.ytdl", "V [x].mp4.part-Frag12", "V [x].f137.mp4",
                     "V [x].f140.m4a", "V [x].fhls-1080p.mp4"):
            self.assertTrue(is_partial_name(name), name)
        for name in ("V [x].mp4", "Pjesma.mp3", "V [x] [1080p].mp4"):
            self.assertFalse(is_partial_name(name), name)

    def test_remove_keeps_finished_files_and_foreign_folders(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {name: root / name for name in ("V [x].mp4", "V [x].mp4.part", "V [x].mp4.ytdl",
                                                     "V [x].mp4.part-Frag3", "V [x].f137.mp4")}
            for path in files.values():
                path.write_bytes(b"x")
            other = root / "Moj folder"
            other.mkdir()
            work = root / ".videodl-abc"
            work.mkdir()
            (work / "a.part").write_bytes(b"x")
            remove_partials([str(files["V [x].mp4"]), str(files["V [x].mp4.part"]), str(files["V [x].f137.mp4"]),
                             str(other), str(work)])
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["Moj folder", "V [x].mp4"])


class QueuePartialsTest(unittest.TestCase):
    def setUp(self):
        set_language("bs")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = QSettings(os.path.join(self.tmp.name, "s.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("language", "bs")
        # prozor ostaje do kraja testova; bez ovoga bi hvatao linkove koje drugi testovi kopiraju
        self.settings.setValue("watch_clipboard", False)
        self.out = Path(self.tmp.name) / "out"
        self.out.mkdir()
        self.results = []

    def window(self):
        def fake_download(url, preset, output_dir, subfolder, on_progress, cancel_event, **options):
            part = self.out / "V [x].mp4.part"
            part.write_bytes(b"x" * 10)
            on_progress(Progress("downloading", 0.4, files=(str(part), str(self.out / "V [x].mp4"))))
            return self.results.pop(0)(part)

        window = MainWindow(settings=self.settings, probe_fn=lambda url, **k: ProbeResult(url, (Entry(url, "V"),), False),
                            download_fn=fake_download, thumbnail_fetch=lambda url: None, data_dir_path=self.tmp.name)
        window.set_output_dir(str(self.out))
        self.addCleanup(window.deleteLater)
        return window

    def stopped(self, part):
        return DownloadResult(ItemStatus.CANCELLED, partials=(str(part), str(part)[:-5]))

    def test_stopped_item_shows_it_is_kept_and_removing_it_deletes_the_bytes(self):
        window = self.window()
        self.results.append(self.stopped)
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: window._queue.items()))
        window._start_all()
        item = window._queue.items()[0]
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.CANCELLED))
        self.assertTrue(item.partials)
        self.assertEqual(window._rows[item.id].status_label.text(), tr("row.cancelled_kept"))
        self.assertTrue((self.out / "V [x].mp4.part").exists())
        window._remove_item(item.id)
        self.assertEqual(os.listdir(self.out), [])

    def test_finished_download_clears_old_pieces_but_never_the_file(self):
        window = self.window()

        def done(part):
            final = self.out / "V [x].mp4"
            part.unlink()
            final.write_bytes(b"gotov")
            (self.out / "V [x].f251.webm").write_bytes(b"ostatak ranijeg formata")
            return DownloadResult(ItemStatus.DONE, filepath=str(final))

        self.results += [self.stopped, done]
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: window._queue.items()))
        item = window._queue.items()[0]
        window._start_all()
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.CANCELLED))
        item.partials += (str(self.out / "V [x].f251.webm"),)
        window._retry_items([item.id])
        self.assertTrue(wait_until(lambda: item.status == ItemStatus.DONE))
        self.assertEqual(item.partials, ())
        self.assertEqual(os.listdir(self.out), ["V [x].mp4"])

    def test_pieces_survive_closing_the_app(self):
        window = self.window()
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: window._queue.items()))
        item = window._queue.items()[0]
        item.partials = (str(self.out / "V [x].mp4.part"),)
        window._save_queue()
        rows = store.load_queue(store.queue_path(Path(self.tmp.name)))
        self.assertEqual(rows[0]["partials"], [str(self.out / "V [x].mp4.part")])
        again = self.window()
        self.assertEqual(again._queue.items()[0].partials, (str(self.out / "V [x].mp4.part"),))


if __name__ == "__main__":
    unittest.main()
