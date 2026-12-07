"""Postavke → Preuzimanje → „Ako fajl već postoji" (spisak iz istraživanja 7.12.2026, C8). „Preskoči" ostavlja
postojeći fajl („Već postoji"); „Preuzmi ponovo i zamijeni" ga preuzima iznova pod istim imenom, bez kopije „(2)".
Pravo preuzimanje s lokalnog servera, za video i za MP3."""

import functools
import http.server
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from videodl.download import download
from videodl.jobs import ItemStatus
from videodl.presets import get_preset

FFMPEG = shutil.which("ffmpeg")
OLD = 1_000_000_000  # 2001. godina: zamijenjen fajl dobija novo vrijeme izmjene


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(FFMPEG, "ffmpeg nije instaliran")
class IfExistsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.served = tempfile.TemporaryDirectory()
        root = Path(cls.served.name)
        subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10", "-f", "lavfi",
                        "-i", "sine=frequency=440", "-t", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        "-shortest", str(root / "klip.mp4")], check=True)
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(root)))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/klip.mp4"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.served.cleanup()

    def check(self, preset_key: str) -> None:
        with tempfile.TemporaryDirectory() as out:
            first = download(self.url, get_preset(preset_key), out)
            self.assertEqual(first.status, ItemStatus.DONE, first.message)
            self.assertFalse(first.already_existed)
            os.utime(first.filepath, (OLD, OLD))
            kept = download(self.url, get_preset(preset_key), out)
            self.assertEqual(kept.status, ItemStatus.DONE, kept.message)
            self.assertTrue(kept.already_existed)  # „Preskoči" (podrazumijevano)
            self.assertEqual(os.path.getmtime(first.filepath), OLD)
            again = download(self.url, get_preset(preset_key), out, overwrite=True)
            self.assertEqual(again.status, ItemStatus.DONE, again.message)
            self.assertFalse(again.already_existed)
            self.assertEqual(again.filepath, first.filepath)
            self.assertGreater(os.path.getmtime(again.filepath), OLD)  # stvarno preuzet ponovo
            self.assertEqual([p.name for p in Path(out).iterdir()], [Path(first.filepath).name])  # bez „(2)"

    def test_video(self):
        self.check("best")

    def test_mp3(self):
        self.check("mp3")


if __name__ == "__main__":
    unittest.main()
