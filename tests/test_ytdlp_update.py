"""Ažuriranje samog yt-dlp-a: čitanje sa PyPI-ja, SHA-256, raspakivanje i aktivacija."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from videodl import ytdlp_update

PYPI = "https://pypi.org/pypi/yt-dlp/json"
WHEEL = "https://files.pythonhosted.org/packages/yt_dlp-2099.1.1-py3-none-any.whl"
EJS_PAGE = "https://pypi.org/pypi/yt-dlp-ejs/0.99.0/json"
EJS_WHEEL = "https://files.pythonhosted.org/packages/yt_dlp_ejs-0.99.0-py3-none-any.whl"


def make_ejs_wheel(version: str = "0.99.0") -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("yt_dlp_ejs/__init__.py", f'version = "{version}"\n')
        archive.writestr("yt_dlp_ejs/yt/solver/lib.min.js", "// js\n")
        archive.writestr(f"yt_dlp_ejs-{version}.dist-info/METADATA", "Name: yt-dlp-ejs\n")
    return data.getvalue()


def make_wheel(version: str, extra: dict | None = None) -> bytes:
    """Najmanji wheel oblika kakav PyPI ima za yt-dlp."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("yt_dlp/__init__.py", "from .version import __version__\n")
        archive.writestr("yt_dlp/version.py", f'__version__ = "{version}"\n')
        archive.writestr(f"yt_dlp-{version}.dist-info/METADATA", "Name: yt-dlp\n")
        for name, text in (extra or {}).items():
            archive.writestr(name, text)
    return data.getvalue()


class FakeResponse(io.BytesIO):
    def __init__(self, data: bytes):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class YtdlpUpdateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.dict(os.environ, {"VIDEODL_DATA_DIR": self.tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.wheel = make_wheel("2099.1.1")
        self.digest = hashlib.sha256(self.wheel).hexdigest()

    def pypi_json(self, version="2099.1.1", digest=None, requires=None):
        return json.dumps({
            "info": {"version": version, "requires_dist": requires or []},
            "urls": [
                {"filename": "yt_dlp-2099.1.1.tar.gz", "url": "https://x/tar.gz", "packagetype": "sdist"},
                {"filename": f"yt_dlp-{version}-py3-none-any.whl", "url": WHEEL,
                 "digests": {"sha256": digest or self.digest}, "size": len(self.wheel)},
            ],
        }).encode("utf-8")

    def opener(self, pages):
        def open_url(request, timeout):
            return FakeResponse(pages[request.full_url])
        return open_url

    def test_fetch_and_install_puts_version_in_user_folder(self):
        pages = {PYPI: self.pypi_json(), WHEEL: self.wheel}
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.8.19"):
            release = ytdlp_update.fetch_latest(opener=self.opener(pages))
            self.assertEqual((release.version, release.sha256), ("2099.1.1", self.digest))
            progress = []
            version = ytdlp_update.install(release, on_progress=lambda d, t: progress.append((d, t)),
                                           opener=self.opener(pages))
        self.assertEqual(version, "2099.1.1")
        self.assertEqual(ytdlp_update.installed_versions(), ["2099.1.1"])
        self.assertEqual(progress[-1], (len(self.wheel), len(self.wheel)))
        self.assertFalse(list(ytdlp_update.store_dir().glob("*.whl")))
        self.assertFalse(list(ytdlp_update.store_dir().glob("*.novi")))

    def test_newest_or_equal_version_is_not_downloaded_again(self):
        pages = {PYPI: self.pypi_json(version="2026.8.19")}
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.8.19"):
            self.assertIsNone(ytdlp_update.fetch_latest(opener=self.opener(pages)))

        pages = {PYPI: self.pypi_json(), WHEEL: self.wheel}
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.8.19"):
            ytdlp_update.install(ytdlp_update.fetch_latest(opener=self.opener(pages)), opener=self.opener(pages))
            # Preuzeto čeka sljedeće pokretanje: isti paket se ne preuzima ponovo.
            self.assertIsNone(ytdlp_update.fetch_latest(opener=self.opener(pages)))
            self.assertEqual(ytdlp_update.pending_version(), "2099.1.1")

    def test_wrong_checksum_leaves_nothing_behind(self):
        pages = {PYPI: self.pypi_json(digest="0" * 64), WHEEL: self.wheel}
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.8.19"):
            release = ytdlp_update.fetch_latest(opener=self.opener(pages))
            with self.assertRaises(ytdlp_update.YtdlpUpdateError) as caught:
                ytdlp_update.install(release, opener=self.opener(pages))
        self.assertEqual(caught.exception.key, "ytdlp.checksum")
        self.assertEqual(ytdlp_update.installed_versions(), [])

    def test_files_outside_the_package_are_not_extracted(self):
        wheel = make_wheel("2099.1.1", {"../pobjegao.txt": "x", "drugi_paket/zlo.py": "x"})
        pages = {PYPI: self.pypi_json(digest=hashlib.sha256(wheel).hexdigest()), WHEEL: wheel}
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.8.19"):
            ytdlp_update.install(ytdlp_update.fetch_latest(opener=self.opener(pages)), opener=self.opener(pages))
        folder = ytdlp_update.store_dir() / "2099.1.1"
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["yt_dlp"])
        self.assertFalse((ytdlp_update.store_dir() / "pobjegao.txt").exists())

    def ejs_json(self, wheel: bytes, digest=None):
        return json.dumps({"info": {"version": "0.99.0"}, "urls": [
            {"filename": "yt_dlp_ejs-0.99.0-py3-none-any.whl", "url": EJS_WHEEL,
             "digests": {"sha256": digest or hashlib.sha256(wheel).hexdigest()}, "size": len(wheel)}]}).encode("utf-8")

    def test_matching_ejs_is_installed_next_to_new_ytdlp(self):
        """yt-dlp 2026.12.6 traži yt-dlp-ejs 0.9.0; uz stariji iz paketa YouTube zadaci ostaju neriješeni (6.12.2026)."""
        requires = ["yt-dlp-ejs==0.99.0; extra == \"default\"", "certifi>=2026.10.19; extra == \"default\""]
        ejs = make_ejs_wheel()
        pages = {PYPI: self.pypi_json(requires=requires), WHEEL: self.wheel, EJS_PAGE: self.ejs_json(ejs), EJS_WHEEL: ejs}
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.8.19"):
            release = ytdlp_update.fetch_latest(opener=self.opener(pages))
            self.assertEqual(release.ejs_version, "0.99.0")
            ytdlp_update.install(release, opener=self.opener(pages))
        folder = ytdlp_update.store_dir() / "2099.1.1"
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["yt_dlp", "yt_dlp_ejs"])
        self.assertIn('"0.99.0"', (folder / "yt_dlp_ejs" / "__init__.py").read_text(encoding="utf-8"))
        self.assertFalse(list(ytdlp_update.store_dir().glob("*.whl")))

    def test_bad_ejs_does_not_block_the_ytdlp_update(self):
        requires = ["yt-dlp-ejs==0.99.0; extra == \"default\""]
        ejs = make_ejs_wheel()
        pages = {PYPI: self.pypi_json(requires=requires), WHEEL: self.wheel,
                 EJS_PAGE: self.ejs_json(ejs, digest="0" * 64), EJS_WHEEL: ejs}
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.8.19"):
            ytdlp_update.install(ytdlp_update.fetch_latest(opener=self.opener(pages)), opener=self.opener(pages))
        folder = ytdlp_update.store_dir() / "2099.1.1"
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["yt_dlp"])  # yt-dlp ipak stiže

    def test_missing_ejs_is_completed_at_the_next_check(self):
        """Prvi put yt-dlp-ejs nije stigao; sljedeća provjera ga dopuni, a yt-dlp se ne preuzima ponovo."""
        requires = ["yt-dlp-ejs==0.99.0; extra == \"default\""]
        ejs = make_ejs_wheel()
        broken = {PYPI: self.pypi_json(requires=requires), WHEEL: self.wheel,
                  EJS_PAGE: self.ejs_json(ejs, digest="0" * 64), EJS_WHEEL: ejs}
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.8.19"):
            ytdlp_update.install(ytdlp_update.fetch_latest(opener=self.opener(broken)), opener=self.opener(broken))
            folder = ytdlp_update.store_dir() / "2099.1.1"
            self.assertFalse((folder / "yt_dlp_ejs").exists())
            fixed = {PYPI: self.pypi_json(requires=requires), EJS_PAGE: self.ejs_json(ejs), EJS_WHEEL: ejs}
            release = ytdlp_update.fetch_latest(opener=self.opener(fixed))  # bez WHEEL: yt-dlp se ne skida
            self.assertIsNotNone(release)
            ytdlp_update.install(release, opener=self.opener(fixed))
        self.assertTrue((folder / "yt_dlp_ejs" / "__init__.py").is_file())
        self.assertTrue((folder / "yt_dlp" / "version.py").is_file())
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.8.19"):
            self.assertIsNone(ytdlp_update.fetch_latest(opener=self.opener(fixed)))  # sada je sve tu

    def test_ejs_pin_is_read_from_requires_dist(self):
        self.assertEqual(ytdlp_update.ejs_pin({"requires_dist": ["mutagen; extra == \"default\"",
                                                                "yt-dlp-ejs==0.9.0; extra == \"default\""]}), "0.9.0")
        self.assertIsNone(ytdlp_update.ejs_pin({"requires_dist": None}))
        self.assertIsNone(ytdlp_update.ejs_pin({}))

    def make_installed(self, *versions):
        for version in versions:
            target = ytdlp_update.store_dir() / version / "yt_dlp"
            target.mkdir(parents=True)
            (target / "version.py").write_text(f'__version__ = "{version}"\n', encoding="utf-8")

    def test_old_versions_are_removed_but_never_the_active_one(self):
        self.make_installed("2097.1.1", "2098.1.1", "2099.1.1")
        with mock.patch.object(ytdlp_update, "active_version", return_value="2098.1.1"):
            ytdlp_update.prune(keep=("2099.1.1",))
        self.assertEqual(ytdlp_update.installed_versions(), ["2099.1.1", "2098.1.1"])

    def test_update_while_running_keeps_the_version_in_use(self):
        # Program radi s ranije preuzetom verzijom; nova se preuzme, a ona u upotrebi ostaje
        # (učitava module tek kad zatrebaju) i služi kao posljednja ispravna za povratak.
        self.make_installed("2098.1.1")
        pages = {PYPI: self.pypi_json(), WHEEL: self.wheel}
        with mock.patch.object(ytdlp_update, "active_version", return_value="2098.1.1"):
            ytdlp_update.install(ytdlp_update.fetch_latest(opener=self.opener(pages)), opener=self.opener(pages))
        self.assertEqual(ytdlp_update.installed_versions(), ["2099.1.1", "2098.1.1"])
        self.assertTrue((ytdlp_update.store_dir() / "2098.1.1" / "yt_dlp" / "version.py").is_file())

    def test_version_that_failed_at_startup_is_not_downloaded_again(self):
        ytdlp_update.store_dir().mkdir(parents=True, exist_ok=True)
        (ytdlp_update.store_dir() / f"2099.1.1{ytdlp_update.BAD_SUFFIX}").write_text("", encoding="utf-8")
        pages = {PYPI: self.pypi_json(), WHEEL: self.wheel}
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.8.19"):
            self.assertIsNone(ytdlp_update.fetch_latest(opener=self.opener(pages)))

    def nightly_json(self, stable="2026.8.19", nightly=("2026.9.16.232951.dev0", "2026.9.27.232945.dev0")):
        releases = {stable: [{"filename": f"yt_dlp-{stable}-py3-none-any.whl", "url": "https://x/s.whl",
                              "digests": {"sha256": "a" * 64}, "size": 1}]}
        for version in nightly:
            releases[version] = [{"filename": f"yt_dlp-{version}.tar.gz", "url": "https://x/n.tar.gz"},
                                 {"filename": f"yt_dlp-{version}-py3-none-any.whl", "url": f"https://x/{version}.whl",
                                  "digests": {"sha256": self.digest}, "size": len(self.wheel)}]
        return json.dumps({"info": {"version": stable}, "urls": [], "releases": releases}).encode("utf-8")

    def test_nightly_is_the_newest_dev_build_with_its_wheel(self):
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.08.19"):
            release = ytdlp_update.fetch_nightly(opener=self.opener({PYPI: self.nightly_json()}))
        self.assertEqual(release.version, "2026.9.27.232945.dev0")
        self.assertEqual(release.url, "https://x/2026.9.27.232945.dev0.whl")
        self.assertEqual(release.sha256, self.digest)

    def test_no_nightly_when_regular_release_is_newer_or_already_running(self):
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.08.19"):
            newer_stable = self.nightly_json(stable="2026.10.3")
            self.assertIsNone(ytdlp_update.fetch_nightly(opener=self.opener({PYPI: newer_stable})))
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.09.27.232945"):
            self.assertIsNone(ytdlp_update.fetch_nightly(opener=self.opener({PYPI: self.nightly_json()})))

    def test_nightly_installs_like_a_regular_release(self):
        pages = {PYPI: self.nightly_json(), "https://x/2026.9.27.232945.dev0.whl": self.wheel}
        with mock.patch.object(ytdlp_update, "active_version", return_value="2026.08.19"):
            release = ytdlp_update.fetch_nightly(opener=self.opener(pages))
            self.assertEqual(ytdlp_update.install(release, opener=self.opener(pages)), "2026.9.27.232945.dev0")
        self.assertIn("2026.9.27.232945.dev0", ytdlp_update.installed_versions())

    def test_insecure_url_is_refused(self):
        with self.assertRaises(ytdlp_update.YtdlpUpdateError):
            ytdlp_update.fetch_latest(url="http://pypi.example/json", opener=self.opener({}))


class ActivationTest(unittest.TestCase):
    """Aktivacija se provjerava u zasebnom procesu: uvoz yt_dlp-a se u ovom više ne može poništiti."""

    def run_child(self, store: Path, expected: str) -> str:
        code = textwrap.dedent(f"""
            import os, sys
            os.environ["VIDEODL_DATA_DIR"] = {str(store)!r}
            sys.path.insert(0, {str(Path.cwd())!r})
            from videodl.ytdlp_update import activate, active_version
            activate()
            print(active_version())
        """)
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    @staticmethod
    def make_package(store: Path, version: str, init_extra: str = "", internal: str | None = None) -> Path:
        package = store / version / "yt_dlp"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(
            "from .version import __version__\n" + init_extra +
            "class YoutubeDL:\n    def __init__(self, params=None): pass\n    def close(self): pass\n",
            encoding="utf-8")
        (package / "version.py").write_text(f'__version__ = "{internal or version}"\n', encoding="utf-8")
        return package

    def test_pypi_and_package_spell_the_same_version_differently(self):
        # PyPI „2099.1.1", paket „2099.01.01" (kao stvarni yt-dlp 2026.8.19 / 2026.08.19): ista verzija, radi.
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "yt-dlp"
            self.make_package(store, "2099.1.1", internal="2099.01.01")
            self.assertEqual(self.run_child(Path(tmp), "2099.01.01"), "2099.01.01")
            self.assertTrue((store / "2099.1.1").exists())
            self.assertFalse((store / "2099.1.1.neispravna").exists())

    def test_new_version_that_cannot_work_falls_back_to_last_good(self):
        # Broj verzije je ispravan, ali paket ne radi s našim zavisnostima: radi prethodna ispravna.
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "yt-dlp"
            self.make_package(store, "2098.1.1")
            self.make_package(store, "2099.1.1", init_extra="import nepostojeca_zavisnost\n")
            self.assertEqual(self.run_child(Path(tmp), "2098.1.1"), "2098.1.1")
            self.assertFalse((store / "2099.1.1").exists())
            self.assertTrue((store / "2099.1.1.neispravna").is_file())  # ne preuzima se ponovo
            self.assertTrue((store / "2098.1.1").exists())

    def test_ejs_next_to_downloaded_ytdlp_is_the_one_imported(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "yt-dlp"
            self.make_package(store, "2099.1.1")
            ejs = store / "2099.1.1" / "yt_dlp_ejs"
            ejs.mkdir()
            (ejs / "__init__.py").write_text('version = "0.99.0"\n', encoding="utf-8")
            code = textwrap.dedent(f"""
                import os, sys
                os.environ["VIDEODL_DATA_DIR"] = {str(tmp)!r}
                sys.path.insert(0, {str(Path.cwd())!r})
                from videodl.ytdlp_update import activate
                activate()
                import yt_dlp_ejs
                print(yt_dlp_ejs.version)
            """)
            result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "0.99.0")

    def test_downloaded_version_wins_and_broken_one_is_dropped(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "yt-dlp"
            package = self.make_package(store, "2099.1.1")
            self.assertEqual(self.run_child(Path(tmp), "2099.1.1"), "2099.1.1")

            # Neispravan paket: aplikacija se vraća na yt-dlp iz instalacije, a folder se briše.
            (package / "version.py").write_text("raise RuntimeError('pokvaren')\n", encoding="utf-8")
            import yt_dlp

            self.assertEqual(self.run_child(Path(tmp), yt_dlp.version.__version__), yt_dlp.version.__version__)
            self.assertFalse((store / "2099.1.1").exists())


class JobTest(unittest.TestCase):
    """Posao u pozadinskoj niti javlja rezultat u glavnu nit (prozor ne smije stati na mreži)."""

    def test_job_reports_version_and_error(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from videodl.gui import YtdlpUpdateJob

        app = QApplication.instance() or QApplication([])
        release = ytdlp_update.YtdlpRelease("2099.1.1", WHEEL, "a" * 64, 10)
        for fetch, install, expected in (
                (lambda: release, lambda r: r.version, ("2099.1.1", None)),
                (lambda: None, lambda r: self.fail("ne smije se instalirati"), (None, None)),
                (lambda: (_ for _ in ()).throw(ytdlp_update.YtdlpUpdateError("x", key="ytdlp.failed")), None, (None, "ytdlp.failed")),
        ):
            with self.subTest(expected=expected):
                results = []
                job = YtdlpUpdateJob(manual=True, fetch=fetch, install=install)
                job.finished.connect(lambda version, error, manual: results.append((version, error)))
                job.start()
                for _ in range(300):
                    app.processEvents()
                    if results:
                        break
                    threading.Event().wait(0.01)
                self.assertTrue(results)
                version, error = results[0]
                self.assertEqual((version, getattr(error, "key", None)), expected)


if __name__ == "__main__":
    unittest.main()
