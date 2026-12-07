"""Sajt iza Cloudflare-a (ili druge zaštite od programa) odbija običan zahtjev s 403. Program tada sam ponovi isti
zahtjev predstavljen kao browser (`impersonate`, curl_cffi je u paketu). Spisak iz istraživanja 7.12.2026, B4.
Pravo čitanje i preuzimanje s lokalnog servera koji se ponaša kao Cloudflare."""

import functools
import http.server
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from videodl import download as download_module, probe as probe_module
from videodl.download import download
from videodl.jobs import ItemStatus
from videodl.presets import get_preset
from videodl.probe import probe
from videodl.ytdl import impersonate_options, needs_impersonation

FFMPEG = shutil.which("ffmpeg")
PAGE = '<!doctype html><html><head><title>Zasticeno</title></head><body><video src="clip.mp4"></video></body></html>'
CLOUDFLARE = ('ERROR: [generic] Got HTTP Error 403 caused by Cloudflare anti-bot challenge; '
              'try again with  --extractor-args "generic:impersonate"')


class MessageTest(unittest.TestCase):
    def test_only_refusals_are_repeated_as_a_browser(self):
        from videodl.i18n import MESSAGE_DRM

        for message in (CLOUDFLARE, "Unable to download webpage: HTTP Error 403: Forbidden"):
            self.assertTrue(needs_impersonation(message), message)
        for message in ("HTTP Error 404: Not Found", "The read operation timed out", MESSAGE_DRM, ""):
            self.assertFalse(needs_impersonation(message), message)

    def test_without_curl_cffi_there_is_nothing_to_retry_with(self):
        self.assertIn("impersonate", impersonate_options())  # curl_cffi je u paketu
        with mock.patch.dict(sys.modules, {"yt_dlp.networking._curlcffi": None}):
            self.assertEqual(impersonate_options(), {})


class _Guarded(http.server.SimpleHTTPRequestHandler):
    """Kao Cloudflare: zahtjev koji ne izgleda kao iz browsera dobija 403 i izazov."""

    def _refuse(self) -> bool:
        if "sec-ch-ua" in self.headers:
            return False
        self.server.refused += 1
        self.send_response(403)
        self.send_header("cf-mitigated", "challenge")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return True

    def do_GET(self):
        if not self._refuse():
            super().do_GET()

    def do_HEAD(self):
        if not self._refuse():
            super().do_HEAD()

    def log_message(self, *args):
        pass


@unittest.skipUnless(FFMPEG and impersonate_options(), "ffmpeg ili curl_cffi nije instaliran")
class CloudflareTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.served = tempfile.TemporaryDirectory()
        root = Path(cls.served.name)
        subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10", "-f", "lavfi",
                        "-i", "sine=frequency=440", "-t", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        "-shortest", str(root / "clip.mp4")], check=True)
        (root / "objava.html").write_text(PAGE, encoding="utf-8")
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Guarded, directory=str(root)))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/objava.html"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.served.cleanup()

    def setUp(self):
        self.server.refused = 0

    def test_reading_is_repeated_as_a_browser(self):
        result = probe(self.url)
        self.assertEqual(len(result.entries), 1)
        self.assertGreater(self.server.refused, 0)  # prvi, običan zahtjev je stvarno odbijen

    def test_download_is_repeated_as_a_browser(self):
        with tempfile.TemporaryDirectory() as out:
            result = download(self.url, get_preset("best"), out)
            self.assertEqual(result.status, ItemStatus.DONE, result.message)
            self.assertTrue(Path(result.filepath).is_file())
        self.assertGreater(self.server.refused, 0)

    def test_without_curl_cffi_the_refusal_is_reported(self):
        with mock.patch.object(probe_module, "impersonate_options", return_value={}):
            with self.assertRaisesRegex(Exception, "Cloudflare"):
                probe(self.url)
        with tempfile.TemporaryDirectory() as out, \
                mock.patch.object(download_module, "impersonate_options", return_value={}):
            result = download(self.url, get_preset("best"), out)
        self.assertEqual(result.status, ItemStatus.FAILED)
        self.assertIn("403", result.message)


if __name__ == "__main__":
    unittest.main()
