"""SignPath (besplatni potpis): „Code signing policy" se ne objavljuje prije odobrenja; podaci o verziji u .exe."""

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import build_release  # noqa: E402
import build_site  # noqa: E402
import site_codesigning  # noqa: E402


class CodeSigningPolicyTest(unittest.TestCase):
    def test_policy_is_not_published_before_signpath_approves(self):
        # Prije odobrenja rečenica „certificate by SignPath Foundation" ne bi bila tačna.
        self.assertFalse(site_codesigning.ACTIVE)
        pages = build_site.build()
        self.assertNotIn(site_codesigning.PAGE, pages)
        self.assertFalse(any("Code signing policy" in text for text in pages.values()))

    def test_policy_page_has_what_signpath_requires_on_every_language(self):
        with patch.object(site_codesigning, "ACTIVE", True):
            pages = build_site.build()
        for prefix in ("", "bs/", "de/", "es/", "fr/"):
            with self.subTest(prefix=prefix):
                page = pages[f"{prefix}{site_codesigning.PAGE}"]
                self.assertIn("Code signing policy", page)
                self.assertIn("Free code signing provided by", page)
                self.assertIn("certificate by", page)
                self.assertIn("github.com/orgs/abnps/people", page)
                self.assertIn('href="privacy.html"', page)
                # Izraz mora biti i na početnoj (link u podnožju).
                self.assertIn(f'href="{site_codesigning.PAGE}">Code signing policy', pages[f"{prefix}index.html"])


class VersionInfoTest(unittest.TestCase):
    def test_exe_version_info_names_the_product_and_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = build_release.write_version_file(Path(tmp) / "v.txt", "VideoDownload.exe", "Video Download", "1.2.3")
            text = path.read_text(encoding="utf-8")
            # PyInstaller ga mora moći pročitati; njegov čitač traži pefile, koji postoji samo uz Windows build
            # (Mac i Linux paket na GitHubu ga nemaju, 3.12.2026).
            if importlib.util.find_spec("pefile") is not None:
                from PyInstaller.utils.win32.versioninfo import load_version_info_from_text_file

                load_version_info_from_text_file(str(path))
        self.assertIn("StringStruct('ProductName', 'Video Download')", text)
        self.assertIn("StringStruct('ProductVersion', '1.2.3')", text)
        self.assertIn("filevers=(1, 2, 3, 0)", text)


if __name__ == "__main__":
    unittest.main()
