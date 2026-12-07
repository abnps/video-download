"""Proxy (D10): provjera adrese, tri izbora i pravo čitanje linka, preuzimanje i „Provjeri vezu" kroz lokalni proxy."""

import functools
import http.server
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from videodl.download import DownloadResult, download  # noqa: E402
from videodl.gui import MainWindow  # noqa: E402
from videodl.gui_util import PARALLEL_CHOICES, RATE_CHOICES  # noqa: E402
from videodl.i18n import set_language  # noqa: E402
from videodl.jobs import ItemStatus  # noqa: E402
from videodl.presets import NAME_TEMPLATES, get_preset  # noqa: E402
from videodl.probe import Entry, ProbeResult, probe  # noqa: E402
from videodl.proxy import NO_PROXY, ProxyCheckError, check_connection, normalize, ydl_proxy  # noqa: E402
from videodl.settings_dialog import SettingsDialog  # noqa: E402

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


class AddressTest(unittest.TestCase):
    def test_valid_addresses_get_their_full_form(self):
        cases = {
            "192.168.1.10:8080": "http://192.168.1.10:8080",
            " proxy.firma.ba:3128 ": "http://proxy.firma.ba:3128",
            "SOCKS5://127.0.0.1:1080": "socks5://127.0.0.1:1080",
            "socks5h://ja:tajna@host:1080/": "socks5h://ja:tajna@host:1080",
            "https://[::1]:8443": "https://[::1]:8443",
        }
        for text, expected in cases.items():
            self.assertEqual(normalize(text), expected, text)

    def test_invalid_addresses_are_refused(self):
        for text in ("", "   ", "proxy.firma.ba", "host:0", "host:70000", "host:port", "ftp://host:21",
                     "http://host:8080/put", "http://host:8080?x=1", "ho st:8080", "http://:8080"):
            self.assertIsNone(normalize(text), text)

    def test_modes(self):
        self.assertIsNone(ydl_proxy("system", "http://h:1"))  # sistemski: opcija se ne postavlja (kao ranije)
        self.assertEqual(ydl_proxy("none", ""), NO_PROXY)
        self.assertEqual(ydl_proxy("manual", "h:3128"), "http://h:3128")
        self.assertIsNone(ydl_proxy("manual", "pokvareno"))  # oštećena podešavanja = sistemski


class _Forwarding(http.server.BaseHTTPRequestHandler):
    """Najjednostavniji HTTP proxy: pamti svaki zahtjev i prosljeđuje ga dalje (direktno, bez drugog proxyja)."""

    def _forward(self):
        self.server.seen.append(f"{self.command} {self.path}")
        if self.server.auth and self.headers.get("Proxy-Authorization") != self.server.auth:
            self.send_response(407)
            self.send_header("Proxy-Authenticate", 'Basic realm="proxy"')
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        request = urllib.request.Request(self.path, method=self.command, headers={
            key: value for key, value in self.headers.items() if not key.lower().startswith("proxy-")})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            response = opener.open(request, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        body = response.read()
        self.send_response(response.status if hasattr(response, "status") else response.code)
        for key, value in response.headers.items():
            if key.lower() not in ("transfer-encoding", "connection"):
                self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    do_GET = do_HEAD = _forward

    def log_message(self, *args):
        pass


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(handler, **attributes):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    for key, value in attributes.items():
        setattr(server, key, value)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@unittest.skipUnless(FFMPEG, "ffmpeg nije instaliran")
class RealProxyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.served = tempfile.TemporaryDirectory()
        root = Path(cls.served.name)
        subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10", "-f", "lavfi",
                        "-i", "sine=frequency=440", "-t", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        "-shortest", str(root / "clip.mp4")], check=True)
        cls.site = serve(functools.partial(_Quiet, directory=str(root)))
        cls.url = f"http://127.0.0.1:{cls.site.server_address[1]}/clip.mp4"

    @classmethod
    def tearDownClass(cls):
        cls.site.shutdown()
        cls.site.server_close()
        cls.served.cleanup()

    def setUp(self):
        self.proxy = serve(_Forwarding, seen=[], auth=None)
        self.addCleanup(self.proxy.server_close)
        self.addCleanup(self.proxy.shutdown)
        self.address = f"http://127.0.0.1:{self.proxy.server_address[1]}"
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_read_and_download_go_through_the_manual_proxy(self):
        result = probe(self.url, proxy=self.address)
        self.assertEqual(len(result.entries), 1)
        self.assertTrue(any(self.url in line for line in self.proxy.seen), self.proxy.seen)
        self.proxy.seen.clear()
        done = download(self.url, get_preset("best"), self.tmp.name, proxy=self.address)
        self.assertEqual(done.status, ItemStatus.DONE, done.message)
        self.assertTrue(Path(done.filepath).is_file())
        self.assertTrue(any(line.startswith("GET " + self.url) for line in self.proxy.seen), self.proxy.seen)

    def test_no_proxy_ignores_the_system_proxy(self):
        env = {"HTTP_PROXY": self.address, "http_proxy": self.address, "NO_PROXY": "", "no_proxy": ""}
        with mock.patch.dict(os.environ, env):
            # Sistemski (opcija se ne postavlja): ide preko proxyja iz sistema.
            probe(self.url)
            self.assertTrue(self.proxy.seen)
            self.proxy.seen.clear()
            # „Bez proxyja": direktno, iako sistem ima proxy.
            probe(self.url, proxy=NO_PROXY)
            done = download(self.url, get_preset("best"), self.tmp.name, proxy=NO_PROXY)
        self.assertEqual(done.status, ItemStatus.DONE, done.message)
        self.assertEqual(self.proxy.seen, [])

    def test_connection_check_and_password(self):
        seconds = check_connection(self.address, url=self.url, timeout=5)
        self.assertLess(seconds, 5)
        self.assertEqual(self.proxy.seen, [f"HEAD {self.url}"])
        # Proxy s lozinkom: bez nje ne pušta, s njom radi; poruka greške ne otkriva adresu ni lozinku.
        self.proxy.auth = "Basic amE6dGFqbmE="  # ja:tajna
        with self.assertRaises(ProxyCheckError) as caught:
            check_connection(self.address, url=self.url, timeout=5)
        self.assertNotIn("127.0.0.1", str(caught.exception))
        with_password = self.address.replace("http://", "http://ja:tajna@")
        self.assertLess(check_connection(with_password, url=self.url, timeout=5), 5)
        self.proxy.auth = "Basic drugo"
        with self.assertRaises(ProxyCheckError) as caught:
            check_connection(with_password, url=self.url, timeout=5)
        self.assertNotIn("tajna", str(caught.exception))

    def test_dead_proxy_is_a_clear_error(self):
        dead = serve(_Forwarding, seen=[], auth=None)
        port = dead.server_address[1]
        dead.shutdown()
        dead.server_close()
        with self.assertRaises(ProxyCheckError):
            check_connection(f"http://127.0.0.1:{port}", url=self.url, timeout=3)


class SettingsProxyTest(unittest.TestCase):
    def setUp(self):
        set_language("bs")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = QSettings(os.path.join(self.tmp.name, "s.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("language", "bs")
        # prozor ostaje do kraja testova; bez ovoga bi hvatao linkove koje drugi testovi kopiraju
        self.settings.setValue("watch_clipboard", False)
        self.probed = []
        self.downloads = []

    def window(self):
        def fake_probe(url, **options):
            self.probed.append(options)
            return ProbeResult("V", (Entry(url, "V"),), False)

        def fake_download(url, preset, output_dir, subfolder, on_progress, cancel_event, **options):
            self.downloads.append(options)
            path = Path(output_dir) / "v.mp4"
            path.write_bytes(b"x")
            return DownloadResult(ItemStatus.DONE, filepath=str(path))

        window = MainWindow(settings=self.settings, probe_fn=fake_probe, download_fn=fake_download,
                            thumbnail_fetch=lambda url: None, data_dir_path=self.tmp.name)
        window.set_output_dir(self.tmp.name)
        self.addCleanup(window.deleteLater)
        return window

    def dialog(self, window):
        dialog = SettingsDialog(window, RATE_CHOICES, PARALLEL_CHOICES, NAME_TEMPLATES)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def test_default_is_the_system_proxy_like_before(self):
        window = self.window()
        self.assertEqual(window._proxy_option(), {})
        dialog = self.dialog(window)
        self.assertEqual(dialog.proxy.currentData(), "system")
        self.assertTrue(dialog.proxy_address.isHidden())

    def test_manual_address_is_checked_saved_and_used(self):
        window = self.window()
        dialog = self.dialog(window)
        dialog.proxy.setCurrentIndex(dialog.proxy.findData("manual"))
        self.assertFalse(dialog.proxy_address.isHidden())
        self.assertEqual(window._proxy_option(), {})  # bez adrese još sistemski
        dialog.proxy_address.setText("proxy.firma.ba")  # nema porta
        dialog.proxy_address.editingFinished.emit()
        self.assertIn("nije ispravna", dialog.proxy_result.text())
        self.assertEqual(self.settings.value("proxy_address"), "")
        dialog.proxy_address.setText("proxy.firma.ba:3128")
        dialog.proxy_address.editingFinished.emit()
        self.assertEqual(dialog.proxy_address.text(), "http://proxy.firma.ba:3128")
        self.assertEqual(dialog.proxy_result.text(), "")
        self.assertEqual((self.settings.value("proxy_mode"), self.settings.value("proxy_address")),
                         ("manual", "http://proxy.firma.ba:3128"))
        # Čitanje linka i preuzimanje dobijaju proxy.
        window.add_links_from_text("https://v/a")
        self.assertTrue(wait_until(lambda: self.probed and window._queue.items()))
        self.assertEqual(self.probed[-1]["proxy"], "http://proxy.firma.ba:3128")
        window._start_all()
        self.assertTrue(wait_until(lambda: self.downloads))
        self.assertEqual(self.downloads[-1]["proxy"], "http://proxy.firma.ba:3128")
        # Pamti se i poslije ponovnog pokretanja.
        again = self.window()
        self.assertEqual(again._proxy_option(), {"proxy": "http://proxy.firma.ba:3128"})

    def test_no_proxy_choice(self):
        window = self.window()
        dialog = self.dialog(window)
        dialog.proxy.setCurrentIndex(dialog.proxy.findData("none"))
        self.assertEqual(window._proxy_option(), {"proxy": NO_PROXY})
        window.add_links_from_text("https://v/b")
        self.assertTrue(wait_until(lambda: self.probed))
        self.assertEqual(self.probed[-1]["proxy"], NO_PROXY)  # ne gubi se usput kao prazna vrijednost

    def test_check_button_shows_the_result(self):
        window = self.window()
        asked = []

        def check(value):
            asked.append(value)
            if value == NO_PROXY:
                raise ProxyCheckError("Connection refused")
            return 0.34

        window._proxy_check_fn = check
        dialog = self.dialog(window)
        dialog.proxy.setCurrentIndex(dialog.proxy.findData("manual"))
        dialog.proxy_check.click()  # bez adrese se ništa ne šalje
        self.assertIn("nije ispravna", dialog.proxy_result.text())
        self.assertEqual(asked, [])
        dialog.proxy_address.setText("10.0.0.1:8080")
        dialog.proxy_check.click()
        self.assertEqual(dialog.proxy_result.text(), "Provjeravam vezu…")
        self.assertTrue(wait_until(lambda: dialog.proxy_check.isEnabled()))
        self.assertEqual(asked, ["http://10.0.0.1:8080"])
        self.assertEqual(dialog.proxy_result.text(), "✓ Veza radi (0,3 s).")
        dialog.proxy.setCurrentIndex(dialog.proxy.findData("none"))
        dialog.proxy_check.click()
        self.assertTrue(wait_until(lambda: dialog.proxy_check.isEnabled()))
        self.assertEqual(dialog.proxy_result.text(), "✗ Veza ne radi: Connection refused")

    def test_report_names_the_choice_but_never_the_address(self):
        window = self.window()
        window.set_proxy("manual", "ja:tajna@10.0.0.1:8080")
        chosen = os.path.join(self.tmp.name, "izvjestaj.txt")
        with mock.patch("videodl.gui_support.QFileDialog.getSaveFileName", return_value=(chosen, "")), \
                mock.patch("videodl.gui_support.reveal"):
            window._save_report()
        text = Path(chosen).read_text(encoding="utf-8")
        self.assertIn("proxy: manual", text)
        self.assertNotIn("tajna", text)
        self.assertNotIn("10.0.0.1", text)


if __name__ == "__main__":
    unittest.main()
