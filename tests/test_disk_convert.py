"""Pretvaranje fajlova s diska (D9): pravi ffmpeg za sva 4 cilja i prozor iz menija Fajl."""

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from videodl import convert  # noqa: E402
from videodl.gui import MainWindow  # noqa: E402
from videodl.i18n import set_language, tr  # noqa: E402

app = QApplication.instance() or QApplication([])
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def wait_until(condition, timeout=20.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    app.processEvents()
    return condition()


def make(path: Path, *codec_args: str, size="160x90", video=True, audio=True, seconds=3) -> Path:
    inputs = []
    if video:
        inputs += ["-f", "lavfi", "-i", f"testsrc=size={size}:rate=25"]
    if audio:
        inputs += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000"]
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", *inputs, "-t", str(seconds), *codec_args,
                    str(path)], check=True, timeout=120)
    return path


def streams(path) -> dict:
    data = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,format_name:stream=codec_type,codec_name,width,height,sample_rate,pix_fmt",
         "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout)
    by_type = {}
    for stream in data["streams"]:
        by_type.setdefault(stream["codec_type"], stream)
    by_type["format"] = data["format"]
    return by_type


@unittest.skipUnless(HAS_FFMPEG, "potreban ffmpeg")
class RealTargetsTest(unittest.TestCase):
    def setUp(self):
        set_language("bs")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        # Stari MKV (MPEG-4 Part 2 + MP3, 48 kHz): ništa od toga ne ide u „kompatibilni MP4" bez pretvaranja.
        self.mkv = make(self.folder / "Film.mkv", "-c:v", "mpeg4", "-c:a", "libmp3lame")

    def leftovers(self):
        return sorted(p.name for p in self.folder.iterdir() if p.name.endswith(".part") or p.stat().st_size == 0)

    def test_compatible_mp4_from_old_mkv(self):
        steps = []
        out = convert.convert_file(str(self.mkv), "mp4", on_progress=steps.append)
        self.assertEqual(Path(out).name, "Film.mp4")
        info = streams(out)
        self.assertEqual((info["video"]["codec_name"], info["video"]["pix_fmt"]), ("h264", "yuv420p"))
        self.assertEqual(info["audio"]["codec_name"], "aac")
        self.assertAlmostEqual(float(info["format"]["duration"]), 3.0, delta=0.3)
        self.assertTrue(self.mkv.is_file())  # original ostaje
        self.assertEqual(steps[-1], 1.0)
        self.assertGreater(len(steps), 1)  # trajanje je pročitano, pa ima stvarnog napretka
        self.assertEqual(self.leftovers(), [])

    def test_h264_aac_is_copied_and_never_overwrites_the_original(self):
        mp4 = make(self.folder / "Klip.mp4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac")
        self.assertIn("copy", convert._target_args("mp4", convert.probe_media(str(mp4))))
        out = convert.convert_file(str(mp4), "mp4")
        self.assertEqual(Path(out).name, "Klip (1).mp4")
        self.assertEqual(streams(out)["video"]["codec_name"], "h264")
        self.assertGreater(mp4.stat().st_size, 0)

    def test_odd_size_video_still_becomes_h264(self):
        odd = make(self.folder / "Neparan.mkv", "-c:v", "mpeg4", "-c:a", "libmp3lame", size="161x91")
        info = streams(convert.convert_file(str(odd), "mp4"))
        self.assertEqual((info["video"]["width"], info["video"]["height"]), (160, 90))

    def test_car_video_matches_the_download_format(self):
        out = convert.convert_file(str(self.mkv), "car")
        self.assertEqual(Path(out).name, "Film [car].avi")
        info = streams(out)
        self.assertEqual((info["video"]["codec_name"], info["video"]["width"], info["video"]["height"]),
                         ("mpeg4", 720, 480))
        self.assertEqual((info["audio"]["codec_name"], info["audio"]["sample_rate"]), ("mp3", "44100"))

    def test_mp3_and_car_mp3(self):
        mp3 = streams(convert.convert_file(str(self.mkv), "mp3"))
        self.assertNotIn("video", mp3)
        car = convert.convert_file(str(self.mkv), "mp3car")
        self.assertEqual(Path(car).name, "Film [car].mp3")
        info = streams(car)
        self.assertNotIn("video", info)
        self.assertEqual((info["audio"]["codec_name"], info["audio"]["sample_rate"]), ("mp3", "44100"))

    def test_missing_picture_or_sound_is_a_clear_error_without_leftovers(self):
        song = make(self.folder / "Pjesma.m4a", "-c:a", "aac", video=False)
        silent = make(self.folder / "Nijemo.mp4", "-c:v", "libx264", "-pix_fmt", "yuv420p", audio=False)
        for source, target, key in ((song, "mp4", "convert.no_video"), (song, "car", "convert.no_video"),
                                    (silent, "mp3", "convert.no_audio"), (silent, "mp3car", "convert.no_audio")):
            with self.subTest(target=target), self.assertRaises(convert.ConvertError) as caught:
                convert.convert_file(str(source), target)
            self.assertEqual(str(caught.exception), tr(key))
        # Nijem video se ipak može pretvoriti u sliku bez zvuka.
        self.assertNotIn("audio", streams(convert.convert_file(str(silent), "car")))
        self.assertEqual(self.leftovers(), [])
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()),
                         ["Film.mkv", "Nijemo [car].avi", "Nijemo.mp4", "Pjesma.m4a"])

    def test_cancel_leaves_nothing_behind(self):
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(convert.ConvertError):
            convert.convert_file(str(self.mkv), "mp4", cancel_event=cancel)
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()), ["Film.mkv"])


class NamesTest(unittest.TestCase):
    def test_target_names(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "Video.webm"
            self.assertEqual([convert.target_path(source, key).name for key in convert.TARGETS],
                             ["Video.mp4", "Video.mp3", "Video [car].avi", "Video [car].mp3"])
            (Path(folder) / "Video [car].avi").write_bytes(b"x")
            self.assertEqual(convert.target_path(source, "car").name, "Video [car] (1).avi")

    def test_unreadable_file_is_unknown_not_an_error(self):
        with tempfile.TemporaryDirectory() as folder:
            broken = Path(folder) / "x.mp4"
            broken.write_bytes(b"nije video")
            self.assertFalse(convert.probe_media(str(broken)).known)
        self.assertFalse(convert.probe_media("x", ffprobe="nema-takvog-programa").known)


class ConvertDialogTest(unittest.TestCase):
    def setUp(self):
        set_language("bs")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = QSettings(os.path.join(self.tmp.name, "s.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("language", "bs")
        # prozor ostaje do kraja testova; bez ovoga bi hvatao linkove koje drugi testovi kopiraju
        self.settings.setValue("watch_clipboard", False)
        self.calls = []
        self.release = threading.Event()
        self.release.set()

    def fake_convert(self, source, target, on_progress=None, cancel_event=None):
        self.calls.append((Path(source).name, target))
        on_progress(0.5)
        while not self.release.wait(0.02):
            if cancel_event.is_set():
                raise convert.ConvertError("Prekinuto.")
        if "pokvaren" in source:
            raise convert.ConvertError(tr("convert.no_audio"))
        out = convert.target_path(Path(source), target)
        out.write_bytes(b"novi")
        return str(out)

    def window(self, files):
        window = MainWindow(settings=self.settings, probe_fn=lambda *a, **k: None, download_fn=lambda *a, **k: None,
                            thumbnail_fetch=lambda u: None, data_dir_path=self.tmp.name)
        self.addCleanup(window.deleteLater)
        self.picked = []
        window._pick_media_files = lambda parent, folder: self.picked.append(folder) or files
        window._disk_convert_fn = self.fake_convert
        return window

    def sources(self, *names):
        paths = []
        for name in names:
            path = Path(self.tmp.name) / name
            path.write_bytes(b"x")
            paths.append(str(path))
        return paths

    def test_menu_converts_each_file_and_one_failure_does_not_stop_the_rest(self):
        files = self.sources("a.mkv", "pokvaren.mkv", "c.webm")
        window = self.window(files)
        self.assertEqual(window.convert_files_action.text(), "Pretvori fajlove s diska…")
        window.convert_files_action.trigger()
        dialog = window._convert_dialog
        self.assertIsNotNone(dialog)
        self.assertTrue(dialog.radios["mp4"].isChecked())  # prvi put: kompatibilni MP4
        dialog.radios["mp3car"].setChecked(True)
        self.assertEqual(dialog.description.text(), tr("convert.desc.mp3car"))
        dialog.start_button.click()
        self.assertTrue(wait_until(lambda: not dialog.busy()))
        self.assertEqual(self.calls, [("a.mkv", "mp3car"), ("pokvaren.mkv", "mp3car"), ("c.webm", "mp3car")])
        self.assertEqual([Path(p).name for p in dialog.results()], ["a [car].mp3", "c [car].mp3"])
        rows = [dialog.list.item(row).text() for row in range(3)]
        self.assertEqual(rows[0], "a.mkv  ·  ✓ a [car].mp3")
        self.assertEqual(rows[1], "pokvaren.mkv  ·  ✗ Fajl nema zvuk.")
        self.assertEqual(dialog.summary.text(), "Pretvoreno 2 od 3.")
        self.assertTrue(all(Path(p).is_file() for p in files))  # originali ostaju
        # Izbor se pamti za sljedeći put.
        self.assertEqual(self.settings.value("convert_target"), "mp3car")
        dialog.close()
        again = self.window(files)
        again.convert_files_action.trigger()
        self.assertTrue(again._convert_dialog.radios["mp3car"].isChecked())
        again._convert_dialog.close()

    def test_cancelled_picker_opens_nothing(self):
        window = self.window([])
        window.convert_files_action.trigger()
        self.assertIsNone(window._convert_dialog)
        self.assertEqual(self.picked, [window._output_dir])

    def test_stop_and_closing_the_app_stop_the_conversion(self):
        files = self.sources("a.mkv", "b.mkv")
        window = self.window(files)
        window.convert_files_action.trigger()
        dialog = window._convert_dialog
        self.release.clear()
        dialog.start_button.click()
        self.assertTrue(wait_until(lambda: self.calls))
        self.assertTrue(window._disk_converting())
        self.assertFalse(dialog.radios["mp3"].isEnabled())  # cilj se ne mijenja usred posla
        # Glavni prozor pri zatvaranju gasi i ovaj posao (isti postupak kao za preuzimanja).
        window._stop_all_jobs(5)
        self.assertTrue(wait_until(lambda: not dialog.busy()))
        self.assertEqual(self.calls, [("a.mkv", "mp4")])  # drugi fajl nije ni počeo
        self.assertEqual(dialog.list.item(0).text(), "a.mkv  ·  zaustavljeno")
        self.assertEqual(dialog.list.item(1).text(), "b.mkv  ·  zaustavljeno")
        self.assertEqual(dialog.summary.text(), "Pretvoreno 0 od 2.")
        self.assertFalse(window._disk_converting())

    def test_closing_the_dialog_stops_it_too(self):
        files = self.sources("a.mkv")
        window = self.window(files)
        window.convert_files_action.trigger()
        dialog = window._convert_dialog
        dialog.show()
        self.release.clear()
        dialog.start_button.click()
        self.assertTrue(wait_until(lambda: self.calls))
        dialog.close()
        self.assertFalse(dialog.busy())
        self.assertEqual(sorted(p.name for p in Path(self.tmp.name).iterdir() if p.suffix != ".ini"), ["a.mkv"])


if __name__ == "__main__":
    unittest.main()
