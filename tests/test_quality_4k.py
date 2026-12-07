"""Izbor 4K (2160p) i 1440p (D10): pravi yt-dlp bira tačnu visinu, a ime fajla dobija oznaku kvaliteta."""

import unittest

from videodl.i18n import LANGUAGES, set_language, tr
from videodl.presets import PRESETS, build_ydl_options, get_preset
from videodl.sizes import estimate_sizes


def video(format_id, height, vcodec, ext):
    # Veličina = visina × 1000, pa se iz procjene vidi koja je visina izabrana (zvuk dodaje samo 1 ili 2 bajta).
    return {"format_id": format_id, "height": height, "width": height * 16 // 9, "vcodec": vcodec, "acodec": "none",
            "ext": ext, "filesize": height * 1000, "fps": 30, "protocol": "https", "url": f"https://x/{format_id}"}


def audio(format_id, acodec, ext, size):
    return {"format_id": format_id, "vcodec": "none", "acodec": acodec, "ext": ext, "filesize": size, "abr": 128,
            "protocol": "https", "url": f"https://x/{format_id}"}


# Kao YouTube: H.264 samo do 1080p, iznad toga VP9 i AV1.
FORMATS = [
    audio("140", "mp4a.40.2", "m4a", 1), audio("251", "opus", "webm", 2),
    video("136", 720, "avc1.4d401f", "mp4"), video("137", 1080, "avc1.640028", "mp4"),
    video("248", 1080, "vp9", "webm"), video("271", 1440, "vp9", "webm"), video("400", 1440, "av01.0.12M.08", "mp4"),
    video("313", 2160, "vp9", "webm"), video("401", 2160, "av01.0.12M.08", "mp4"),
    video("571", 4320, "av01.0.16M.08", "mp4"),
]


class QualityTest(unittest.TestCase):
    def heights(self, formats):
        return {key: size // 1000 for key, size in estimate_sizes({"formats": formats, "duration": 10}).items()
                if not get_preset(key).is_audio}

    def test_4k_and_1440p_pick_their_height_and_never_more(self):
        heights = self.heights(FORMATS)
        self.assertEqual(heights["best"], 4320)
        self.assertEqual(heights["2160p"], 2160)
        self.assertEqual(heights["1440p"], 1440)
        self.assertEqual(heights["1080p"], 1080)

    def test_lower_source_falls_back_to_the_best_available(self):
        only_1080 = [f for f in FORMATS if (f.get("height") or 0) <= 1080]
        heights = self.heights(only_1080)
        self.assertEqual((heights["2160p"], heights["1440p"]), (1080, 1080))

    def test_at_1080p_h264_is_still_preferred(self):
        estimate = estimate_sizes({"formats": [f for f in FORMATS if (f.get("height") or 0) <= 1080],
                                   "duration": 10})
        self.assertEqual(estimate["2160p"], 1080 * 1000 + 1)  # H.264 (137) + AAC (140), ne VP9 + Opus

    def test_file_name_gets_the_quality_tag(self):
        for key in ("2160p", "1440p"):
            with self.subTest(key=key):
                opts = build_ydl_options(get_preset(key), r"C:\Preuzimanja")
                self.assertIn(f" [{key}].%(ext)s", opts["outtmpl"])
                self.assertEqual(opts["merge_output_format"], "mp4")

    def test_order_and_labels_in_every_language(self):
        keys = [preset.key for preset in PRESETS]
        self.assertEqual(keys[:6], ["best", "2160p", "1440p", "1080p", "720p", "480p"])
        try:
            for language in LANGUAGES:
                set_language(language)
                for key in ("2160p", "1440p"):
                    self.assertNotEqual(tr(f"preset.{key}"), f"preset.{key}")
                    self.assertIn("4K" if key == "2160p" else "1440p", tr(f"preset.{key}.short"))
        finally:
            set_language("bs")


if __name__ == "__main__":
    unittest.main()
