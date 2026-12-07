"""Prvi isječak u praznom folderu je NOVO preuzimanje, a ne „Već preuzeto" (Astrina proba 7.12.2026: yt-dlp reže
preko ffmpeg-a, koji ne javlja „downloading"). Isti isječak drugi put jeste već preuzet. Pravo preuzimanje s
lokalnog servera."""

import functools
import http.server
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
FFPROBE = shutil.which("ffprobe")
PAGE = '<!doctype html><html><head><title>Isjecak</title></head><body><video src="clip.mp4"></video></body></html>'


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(FFMPEG and FFPROBE, "ffmpeg nije instaliran")
class SectionStatusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.served = tempfile.TemporaryDirectory()
        root = Path(cls.served.name)
        subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10", "-f", "lavfi",
                        "-i", "sine=frequency=440", "-t", "4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        "-shortest", str(root / "clip.mp4")], check=True)
        (root / "objava.html").write_text(PAGE, encoding="utf-8")
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(root)))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/objava.html"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.served.cleanup()

    def test_first_clip_is_new_and_the_same_clip_again_already_existed(self):
        with tempfile.TemporaryDirectory() as out:
            first = download(self.url, get_preset("best"), out, section=(1.0, 3.0))
            self.assertEqual(first.status, ItemStatus.DONE, first.message)
            self.assertFalse(first.already_existed)
            again = download(self.url, get_preset("best"), out, section=(1.0, 3.0))
            self.assertEqual(again.status, ItemStatus.DONE, again.message)
            self.assertTrue(again.already_existed)
            self.assertEqual(again.filepath, first.filepath)


if __name__ == "__main__":
    unittest.main()
