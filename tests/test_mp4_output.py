"""Izbor „MP4" daje MP4 i kad sajt nudi samo drugi spoj (Astrina proba 7.12.2026: Wikimedia .ogv ostao je .ogv).
Pravo preuzimanje s lokalnog servera; ffprobe provjerava kodeke izlaza."""

import functools
import http.server
import json
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from videodl.download import download, mp4_args
from videodl.jobs import ItemStatus
from videodl.presets import build_ydl_options, get_preset

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


class Mp4ArgsTest(unittest.TestCase):
    def test_codecs_that_fit_mp4_are_copied(self):
        args = mp4_args([{"codec_type": "video", "codec_name": "h264"}, {"codec_type": "audio", "codec_name": "aac"}])
        self.assertIn("-c:v", args)
        self.assertEqual(args[args.index("-c:v") + 1], "copy")
        self.assertEqual(args[args.index("-c:a") + 1], "copy")
        vp9 = mp4_args([{"codec_type": "video", "codec_name": "vp9"}, {"codec_type": "audio", "codec_name": "opus"}])
        self.assertEqual((vp9[vp9.index("-c:v") + 1], vp9[vp9.index("-c:a") + 1]), ("copy", "copy"))

    def test_theora_and_vorbis_become_h264_and_aac(self):
        args = mp4_args([{"codec_type": "video", "codec_name": "theora"},
                         {"codec_type": "audio", "codec_name": "vorbis"}])
        self.assertEqual(args[args.index("-c:v") + 1], "libx264")
        self.assertEqual(args[args.index("-c:a") + 1], "aac")
        self.assertIn("+faststart", args)

    def test_cover_picture_does_not_force_reencoding(self):
        args = mp4_args([{"codec_type": "video", "codec_name": "h264"},
                         {"codec_type": "video", "codec_name": "mjpeg", "disposition": {"attached_pic": 1}},
                         {"codec_type": "audio", "codec_name": "mp3"}])
        self.assertEqual(args[args.index("-c:v") + 1], "copy")

    def test_mp4_presets_expect_an_mp4_and_original_does_not(self):
        for key in ("best", "1080p", "720p", "480p"):
            self.assertEqual(build_ydl_options(get_preset(key), r"C:\P")["final_ext"], "mp4")
        self.assertNotIn("final_ext", build_ydl_options(get_preset("original"), r"C:\P"))


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def _codecs(path: str) -> list[str]:
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_name", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    return sorted(s["codec_name"] for s in json.loads(out)["streams"])


@unittest.skipUnless(FFMPEG and FFPROBE, "ffmpeg nije instaliran")
class Mp4OutputTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.served = tempfile.TemporaryDirectory()
        root = Path(cls.served.name)
        subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10", "-f", "lavfi",
                        "-i", "sine=frequency=440", "-t", "2", "-c:v", "libtheora", "-c:a", "libvorbis",
                        "-shortest", str(root / "clip.ogv")], check=True)
        page = '<!doctype html><html><head><title>Ogv</title></head><body><video src="clip.ogv"></video></body></html>'
        (root / "objava.html").write_text(page, encoding="utf-8")
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(root)))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/objava.html"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.served.cleanup()

    def test_mp4_choice_turns_ogv_into_h264_mp4_and_recognizes_it_next_time(self):
        with tempfile.TemporaryDirectory() as out:
            first = download(self.url, get_preset("best"), out)
            self.assertEqual(first.status, ItemStatus.DONE, first.message)
            self.assertEqual(Path(first.filepath).suffix, ".mp4")
            self.assertEqual(_codecs(first.filepath), ["aac", "h264"])
            self.assertEqual(sorted(p.suffix for p in Path(out).iterdir()), [".mp4"])  # bez .ogv i privremenih
            again = download(self.url, get_preset("best"), out)
            self.assertTrue(again.already_existed)
            self.assertEqual(again.filepath, first.filepath)

    def test_original_choice_keeps_the_ogv(self):
        with tempfile.TemporaryDirectory() as out:
            result = download(self.url, get_preset("original"), out)
            self.assertEqual(result.status, ItemStatus.DONE, result.message)
            self.assertEqual(Path(result.filepath).suffix, ".ogv")

    def test_existing_ogv_from_an_older_version_is_left_alone(self):
        with tempfile.TemporaryDirectory() as out:
            old = download(self.url, get_preset("original"), out)
            result = download(self.url, get_preset("best"), out)
            self.assertEqual(result.status, ItemStatus.DONE, result.message)
            self.assertTrue(Path(old.filepath).is_file())


if __name__ == "__main__":
    unittest.main()
