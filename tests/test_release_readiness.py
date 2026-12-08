"""Provjere nacrta izdanja ne smiju pokrenuti objavu kada neki fajl nedostaje."""

import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import publish_release  # noqa: E402


class ReleaseReadinessTest(unittest.TestCase):
    def test_android_change_requires_new_version_code(self):
        previous = {"versionCode": 4, "sha256": "a" * 64}
        with self.assertRaises(publish_release.ReleaseError):
            publish_release.check_android_upgrade({"versionCode": 4, "sha256": "b" * 64}, previous)
        publish_release.check_android_upgrade({"versionCode": 5, "sha256": "b" * 64}, previous)

    def test_missing_mac_or_android_prevents_publication(self):
        tag = f"v{publish_release.__version__}"
        draft = {"id": 1, "tag_name": tag, "draft": True, "assets": [
            {"name": name, "state": "uploaded"} for name in
            publish_release.required_assets(publish_release.__version__, "0.2.0")[:5]
        ]}
        with patch.object(publish_release, "check_checkout"), patch.object(publish_release, "draft", return_value=draft), \
             patch.object(publish_release, "run") as run:
            with self.assertRaisesRegex(publish_release.ReleaseError, "Nacrt nema sve"):
                publish_release.validate_draft(tag, publish=True)
            run.assert_not_called()

    def test_failed_download_is_still_counted_as_ours(self):
        # 5.10.2026: skidanje za provjeru puklo na pola, GitHub je izbrojao fajlove, a mi ih nismo upisali.
        tag = f"v{publish_release.__version__}"
        names = publish_release.required_assets(publish_release.__version__, "0.2.0")
        draft = {"id": 1, "tag_name": tag, "draft": True, "assets": [{"name": n, "state": "uploaded"} for n in names]}
        with patch.object(publish_release, "check_checkout"), patch.object(publish_release, "draft", return_value=draft), \
             patch.object(publish_release, "android_version", return_value=(1, "0.2.0")), \
             patch.object(publish_release, "run", side_effect=subprocess.CalledProcessError(1, "gh")), \
             patch.object(publish_release, "record_own") as own:
            with self.assertRaises(subprocess.CalledProcessError):
                publish_release.validate_draft(tag)
        # Tri pokušaja skidanja, svaki upisan kao naš.
        self.assertEqual(own.call_count, 3)
        own.assert_called_with(names)

    def test_publish_keeps_previous_release_public_until_the_site_moves(self):
        # Novo postaje latest; prethodno ostaje javno dok sajt ne ponudi novo (ABNP 6.12.2026), pa ništa ne ide u nacrt.
        def fake_run(*args, **kwargs):
            if args[1:3] == ("release", "view") and publish_release.INSTALLERS_REPO in args:
                raise subprocess.CalledProcessError(1, args)  # u repou za winget izdanja još nema
            return "v0.9.7"

        with patch.object(publish_release, "run", side_effect=fake_run) as run, patch("sys.stdout", io.StringIO()):
            publish_release.publish_latest("v0.9.8")
        edits = [call.args for call in run.call_args_list if call.args[2] == "edit"]
        self.assertEqual(edits[0][3:], ("v0.9.8", "--repo", publish_release.REPO, "--draft=false", "--latest"))
        self.assertFalse(any("--draft=true" in call.args for call in run.call_args_list))
        self.assertFalse(any("delete" in call.args for call in run.call_args_list))
        # Isti instaler ide i u repo za winget (stalni link).
        create = [call.args for call in run.call_args_list if call.args[1:3] == ("release", "create")]
        self.assertEqual(len(create), 1)
        self.assertIn(publish_release.INSTALLERS_REPO, create[0])
        self.assertTrue(any(str(arg).endswith("VideoDownload-Setup-0.9.8.exe") for arg in create[0]))

    def test_interrupted_installers_copy_is_completed_not_duplicated(self):
        # 0.9.8: kopija za winget pala usred slanja i ostala nacrt; ponovni pokušaj dopuni i objavi to izdanje.
        with patch.object(publish_release, "run", return_value="") as run:
            publish_release.copy_to_installers_repo("v0.9.8")
        steps = [call.args[1:3] for call in run.call_args_list]
        self.assertNotIn(("release", "create"), steps)
        upload = next(call.args for call in run.call_args_list if call.args[1:3] == ("release", "upload"))
        self.assertIn("--clobber", upload)
        self.assertIn(publish_release.INSTALLERS_REPO, upload)
        edit = next(call.args for call in run.call_args_list if call.args[1:3] == ("release", "edit"))
        self.assertIn("--draft=false", edit)

    def test_mac_signature_is_required_and_made_from_the_draft_dmg(self):
        # Plan 1.0, tačka 7: bez release-macos.json(.sig) Mac ne može sam preći na novo izdanje.
        names = publish_release.required_assets(publish_release.__version__, "0.2.0")
        self.assertIn("release-macos.json", names)
        self.assertIn("release-macos.json.sig", names)

        import hashlib
        import os
        import tempfile

        import sign_macos
        from Cryptodome.PublicKey import ECC
        from videodl import release_signing

        version = publish_release.__version__
        dmg_name = f"VideoDownload-macOS-arm64-{version}.dmg"
        uploaded = {}

        def fake_run(*args, **kwargs):
            if args[1:3] == ("release", "download"):
                folder = Path(args[args.index("--dir") + 1])
                (folder / dmg_name).write_bytes(b"dmg" * 100)
                digest = hashlib.sha256(b"dmg" * 100).hexdigest()
                (folder / (dmg_name + ".sha256")).write_text(f"{digest}  {dmg_name}\n", encoding="ascii")
            elif args[1:3] == ("release", "upload"):
                for arg in args:
                    if arg.endswith((".json", ".sig")):
                        uploaded[Path(arg).name] = Path(arg).read_bytes()
            return ""

        key = ECC.generate(curve="ed25519")
        with tempfile.TemporaryDirectory() as temp:
            key_file = Path(temp) / "test-key.pem"
            key_file.write_text(key.export_key(format="PEM"), encoding="ascii")
            with patch.dict(os.environ, {"VIDEODL_SIGNING_KEY": str(key_file)}), \
                    patch.object(sign_macos, "draft"), patch.object(sign_macos, "run", side_effect=fake_run):
                sign_macos.sign_mac(f"v{version}")
        self.assertEqual(set(uploaded), {"release-macos.json", "release-macos.json.sig"})
        manifest = release_signing.verify_manifest(uploaded["release-macos.json"],
                                                   uploaded["release-macos.json.sig"].decode("ascii"),
                                                   public_keys=(release_signing.public_key_hex(key),))
        self.assertEqual((manifest["installer"], manifest["version"]), (dmg_name, version))

    def test_windows_installer_built_on_github_is_signed_locally(self):
        # Faza 5: GitHub gradi bez ključa; sign_windows potpiše release.json iz nacrta i vrati veličinu instalera.
        import hashlib
        import os
        import tempfile

        import sign_macos
        import sign_windows
        from Cryptodome.PublicKey import ECC
        from videodl import release_signing

        version = publish_release.__version__
        exe = f"VideoDownload-Setup-{version}.exe"
        uploaded = {}

        def fake_run(*args, **kwargs):
            if args[1:3] == ("release", "download"):
                folder = Path(args[args.index("--dir") + 1])
                (folder / exe).write_bytes(b"exe" * 100)
                digest = hashlib.sha256(b"exe" * 100).hexdigest()
                (folder / (exe + ".sha256")).write_text(f"{digest}  {exe}\n", encoding="ascii")
            elif args[1:3] == ("release", "upload"):
                for arg in args:
                    if arg.endswith((".json", ".sig")):
                        uploaded[Path(arg).name] = Path(arg).read_bytes()
            return ""

        key = ECC.generate(curve="ed25519")
        with tempfile.TemporaryDirectory() as temp:
            key_file = Path(temp) / "test-key.pem"
            key_file.write_text(key.export_key(format="PEM"), encoding="ascii")
            with patch.dict(os.environ, {"VIDEODL_SIGNING_KEY": str(key_file)}), \
                    patch.object(sign_macos, "draft"), patch.object(sign_macos, "run", side_effect=fake_run):
                size = sign_windows.sign_windows(f"v{version}")
        self.assertEqual(size, 300)
        self.assertEqual(set(uploaded), {"release.json", "release.json.sig"})
        manifest = release_signing.verify_manifest(uploaded["release.json"], uploaded["release.json.sig"].decode("ascii"),
                                                   public_keys=(release_signing.public_key_hex(key),))
        self.assertEqual((manifest["installer"], manifest["version"]), (exe, version))

    def test_linux_signature_is_required_and_made_from_the_draft_appimage(self):
        names = publish_release.required_assets(publish_release.__version__, "0.2.0")
        for name in ("release-linux.json", "release-linux.json.sig", "VideoDownload-linux-x86_64.AppImage",
                     f"VideoDownload-linux-x86_64-{publish_release.__version__}.AppImage"):
            self.assertIn(name, names)

        import hashlib
        import os
        import tempfile

        import sign_linux
        import sign_macos
        from Cryptodome.PublicKey import ECC
        from videodl import release_signing

        version = publish_release.__version__
        app_name = f"VideoDownload-linux-x86_64-{version}.AppImage"
        uploaded = {}

        def fake_run(*args, **kwargs):
            if args[1:3] == ("release", "download"):
                self.assertIn(app_name, args)
                folder = Path(args[args.index("--dir") + 1])
                (folder / app_name).write_bytes(b"app" * 100)
                digest = hashlib.sha256(b"app" * 100).hexdigest()
                (folder / (app_name + ".sha256")).write_text(f"{digest}  {app_name}\n", encoding="ascii")
            elif args[1:3] == ("release", "upload"):
                for arg in args:
                    if arg.endswith((".json", ".sig")):
                        uploaded[Path(arg).name] = Path(arg).read_bytes()
            return ""

        key = ECC.generate(curve="ed25519")
        with tempfile.TemporaryDirectory() as temp:
            key_file = Path(temp) / "test-key.pem"
            key_file.write_text(key.export_key(format="PEM"), encoding="ascii")
            with patch.dict(os.environ, {"VIDEODL_SIGNING_KEY": str(key_file)}), \
                    patch.object(sign_macos, "draft"), patch.object(sign_macos, "run", side_effect=fake_run):
                sign_linux.sign_linux(f"v{version}")
        self.assertEqual(set(uploaded), {"release-linux.json", "release-linux.json.sig"})
        manifest = release_signing.verify_manifest(uploaded["release-linux.json"],
                                                   uploaded["release-linux.json.sig"].decode("ascii"),
                                                   public_keys=(release_signing.public_key_hex(key),))
        self.assertEqual((manifest["installer"], manifest["version"]), (app_name, version))


class OwnDownloadsTest(unittest.TestCase):
    """Naša preuzimanja (provjera izdanja, Mac potpis, kopija za winget) se oduzimaju u statistici."""

    def test_counts_only_installers_and_daily_check_files(self):
        import vlastita

        counted = vlastita.classify(["VideoDownload-Setup-1.0.0.exe", "VideoDownload-Setup-1.0.0.exe.sha256",
                                     "VideoDownload-Setup.exe", "VideoDownload-macOS-arm64-1.0.0.dmg",
                                     "VideoDownload-android-1.0.0.apk", "release.json", "release.json.sig",
                                     "release-macos.json", "android.json"])
        self.assertEqual(counted["downloads"], {"windows": 2, "mac": 1, "linux": 0, "android": 1})
        self.assertEqual(counted["checks"], {"windows": 1, "mac": 1, "linux": 0, "android": 1})
        linux = vlastita.classify(["VideoDownload-linux-x86_64-1.1.0.AppImage", "release-linux.json"])
        self.assertEqual((linux["downloads"]["linux"], linux["checks"]["linux"]), (1, 1))

    def test_record_adds_to_the_local_total_only(self):
        import json
        import tempfile

        import vlastita

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "vlastita.json"
            vlastita.record(["VideoDownload-Setup-1.0.0.exe", "release.json"], path)
            vlastita.record(["VideoDownload-Setup-1.0.0.exe"], path)
            total = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(total["downloads"]["windows"], 2)
        self.assertEqual(total["checks"]["windows"], 1)

    def test_own_checks_are_kept_per_day(self):
        # Dan objave: naše provjere opisa verzija ne smiju izgledati kao skok aktivnih korisnika.
        import tempfile
        import vlastita
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "vlastita.json"
            vlastita.record(["release.json", "android.json", "android.json"], path, today="2026-10-05")
            vlastita.record(["release.json", "VideoDownload-Setup-1.0.0.exe"], path, today="2026-10-06")
            self.assertEqual(vlastita.load_days(path),
                             {"2026-10-05": {"windows": 1, "mac": 0, "linux": 0, "android": 2},
                              "2026-10-06": {"windows": 1, "mac": 0, "linux": 0, "android": 0}})
            self.assertEqual(vlastita.load(path)["checks"]["android"], 2)

    def test_my_devices_are_subtracted_for_every_day_of_a_longer_period(self):
        # Alat pokrenut 5.10. pa tek 23.10.: tvoji uređaji su se javili 18 puta, ne jednom.
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import statistika
        snap = lambda time, w, a: {"time": time, "checks": {"windows": w, "mac": 0, "android": a}}  # noqa: E731
        days = statistika.per_day([snap("2026-10-05T08:00", 10, 10), snap("2026-10-23T08:00", 38, 71)])
        self.assertEqual(days[0][1]["_days"], 18)
        page = statistika.render({"checks": {"windows": 0, "mac": 0, "android": 0}, "releases": [], "time": "2026-10-23T08:00",
                                  "downloads": {"windows": 0, "mac": 0, "android": 0}}, days,
                                 devices={"windows": 1, "mac": 0, "android": 1},
                                 own_days={"2026-10-20": {"windows": 2, "mac": 0, "android": 4}})
        self.assertIn("2026-10-06 – 2026-10-23 (18 dana)", page)
        self.assertIn("<td>8</td>", page)   # Windows: 28 − 18 uređaj − 2 naše
        self.assertIn("<td>39</td>", page)  # Android: 61 − 18 − 4

    def test_tests_never_write_the_real_file(self):
        import vlastita

        with patch.object(vlastita.Path, "write_text", side_effect=AssertionError("pravi fajl")):
            vlastita.record(["VideoDownload-Setup-1.0.0.exe"])  # bez putanje u testu: ništa se ne upisuje


    def test_tools_folder_found_above_worktree(self):
        import tempfile

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Alati" / "jdk-21").mkdir(parents=True)
            worktree = root / "Projekat" / ".claude" / "worktrees" / "proba"
            worktree.mkdir(parents=True)
            self.assertEqual(publish_release.tools_folder(worktree), root / "Alati")
            self.assertEqual(publish_release.tools_folder(root / "Projekat"), root / "Alati")

    def test_tools_folder_falls_back_next_to_project(self):
        import tempfile

        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp) / "nema" / "Projekat"
            project.mkdir(parents=True)
            found = publish_release.tools_folder(project)
            self.assertTrue(found == project.parent / "Alati" or found.is_dir())

    def test_android_publish_uses_the_same_tools_and_build_folder(self):
        # 8.12.2026: publish_android iz worktreeja u Build\ tražio je Build\Alati (pogrešan JAVA_HOME).
        import publish_android

        self.assertEqual(publish_android.TOOLS, publish_release.tools_folder(publish_android.PROJECT))
        self.assertEqual(publish_android.OUT, publish_android.TOOLS.parent / "Build" / "android")


class RetirePreviousTest(unittest.TestCase):
    """ABNP 6.12.2026, Ahmed „kreni": prethodno izdanje ide u nacrt tek kad javni sajt nudi fajlove novog."""

    def setUp(self):
        import release_files

        self.data = release_files.load()
        self.tag = self.data["tag"]

    def retire(self, latest=None, live=(), release=()):
        calls = []

        def fake_run(*args, **kwargs):
            calls.append(args)
            if args[1:3] == ("release", "view"):
                return (latest or self.tag) + "\n"
            if args[1:3] == ("release", "list"):
                return json.dumps([{"tagName": self.tag, "isDraft": False}, {"tagName": "v0.0.1", "isDraft": False},
                                   {"tagName": "v0.0.0", "isDraft": True}])
            return ""

        # u pravom toku lokalna verzija i spisak sajta već su na istom izdanju (README, koraci 6b i 6c)
        with patch.object(publish_release, "run", side_effect=fake_run), patch("sys.stdout", io.StringIO()),                 patch.object(publish_release, "__version__", self.tag.removeprefix("v")):
            result = publish_release.retire_previous(self.tag, live_check=lambda base, files: list(live),
                                                     release_check=lambda data: list(release))
        return result, [call for call in calls if call[1:3] == ("release", "edit")]

    def test_previous_public_release_goes_to_draft_after_the_live_site_check(self):
        old, edits = self.retire()
        self.assertEqual(old, ["v0.0.1"])
        self.assertEqual(edits, [("gh", "release", "edit", "v0.0.1", "--repo", publish_release.REPO, "--draft=true")])

    def test_nothing_goes_to_draft_while_the_site_still_offers_the_old_files(self):
        for kwargs in ({"live": ["index.html: link na /latest/"]}, {"release": ["mac: .sha256 ne odgovara"]},
                       {"latest": "v0.0.2"}):
            with self.subTest(**kwargs):
                with self.assertRaises(publish_release.ReleaseError):
                    self.retire(**kwargs)
        with patch.object(publish_release, "run") as run:
            with self.assertRaises(publish_release.ReleaseError):  # spisak je za drugo izdanje
                publish_release.retire_previous("v0.0.2", live_check=lambda *a: [], release_check=lambda d: [])
        run.assert_not_called()

    def test_command_line_reports_a_refusal_without_claiming_anything_was_published(self):
        stderr = io.StringIO()
        with patch.object(publish_release, "retire_previous", side_effect=publish_release.ReleaseError("sajt kasni")), \
                patch.object(sys, "argv", ["publish_release.py", "--tag", self.tag, "--retire-previous"]), \
                patch("sys.stderr", stderr):
            self.assertEqual(publish_release.main(), 1)
        self.assertIn("nije vraćeno u nacrt", stderr.getvalue())
        with patch.object(sys, "argv", ["publish_release.py", "--tag", self.tag, "--publish", "--retire-previous"]), \
                patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
            publish_release.main()


if __name__ == "__main__":
    unittest.main()
