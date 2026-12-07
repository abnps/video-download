"""HLS i DASH: više dijelova toka odjednom (spisak iz istraživanja 7.12.2026, B5). Uz ograničenje brzine iz Postavki
ostaje jedan po jedan, jer yt-dlp ograničava svaki dio posebno. Pravo preuzimanje HLS toka s lokalnog servera
koji broji koliko dijelova šalje istovremeno."""

import functools
import http.server
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

from videodl.download import download
from videodl.jobs import ItemStatus
from videodl.presets import FRAGMENTS_AT_ONCE, build_ydl_options, get_preset

FFMPEG = shutil.which("ffmpeg")


class OptionsTest(unittest.TestCase):
    def test_fragments_at_once_only_without_a_speed_limit(self):
        opts = build_ydl_options(get_preset("best"), tempfile.gettempdir())
        self.assertEqual(opts["concurrent_fragment_downloads"], FRAGMENTS_AT_ONCE)
        self.assertGreater(FRAGMENTS_AT_ONCE, 1)
        limited = build_ydl_options(get_preset("best"), tempfile.gettempdir(), ratelimit=2_000_000)
        self.assertNotIn("concurrent_fragment_downloads", limited)  # yt-dlp: jedan dio po jedan
        self.assertEqual(limited["ratelimit"], 2_000_000)


class _Counting(http.server.SimpleHTTPRequestHandler):
    """Dio toka (.ts) se šalje sporo, pa se vidi koliko ih program traži istovremeno."""

    def do_GET(self):
        if not self.path.endswith(".ts"):
            return super().do_GET()
        server = self.server
        with server.lock:
            server.active += 1
            server.peak = max(server.peak, server.active)
        try:
            time.sleep(0.15)
            super().do_GET()
        finally:
            with server.lock:
                server.active -= 1

    def log_message(self, *args):
        pass


@unittest.skipUnless(FFMPEG, "ffmpeg nije instaliran")
class HlsFragmentsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.served = tempfile.TemporaryDirectory()
        root = Path(cls.served.name)
        subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10", "-f", "lavfi",
                        "-i", "sine=frequency=440", "-t", "4", "-c:v", "libx264", "-g", "5", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-shortest", "-f", "hls", "-hls_time", "0.5", "-hls_list_size", "0",
                        "-hls_segment_filename", str(root / "dio%03d.ts"), str(root / "tok.m3u8")], check=True)
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                                     functools.partial(_Counting, directory=str(root)))
        cls.server.lock = threading.Lock()
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/tok.m3u8"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.served.cleanup()

    def setUp(self):
        self.server.active = self.server.peak = 0

    def fetch(self, **kwargs) -> int:
        with tempfile.TemporaryDirectory() as out:
            result = download(self.url, get_preset("best"), out, **kwargs)
            self.assertEqual(result.status, ItemStatus.DONE, result.message)
            self.assertTrue(Path(result.filepath).is_file())
        return self.server.peak

    def test_parts_come_several_at_once(self):
        self.assertGreater(self.fetch(), 1)

    def test_speed_limit_keeps_one_part_at_a_time(self):
        self.assertEqual(self.fetch(ratelimit=50_000_000), 1)


if __name__ == "__main__":
    unittest.main()
