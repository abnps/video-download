"""Procjena veličine prije preuzimanja (sizes.py): isti izbor formata kao preuzimanje, bez pada na čudnim podacima."""

import json
import tempfile
import unittest
from pathlib import Path

from videodl import store
from videodl.jobs import DownloadQueue, QueueItem
from videodl.sizes import MP3_KBPS, estimate_sizes
from videodl.widgets import estimated_size

MB = 1024 * 1024


def _video(fid, height, vcodec, size=None, tbr=None, ext="mp4"):
    return {"format_id": fid, "height": height, "width": height * 16 // 9, "vcodec": vcodec, "acodec": "none",
            "ext": ext, "filesize": size, "tbr": tbr, "fps": 30, "protocol": "https", "url": f"https://v/{fid}"}


def _audio(fid, acodec, size, ext="m4a", abr=128):
    return {"format_id": fid, "vcodec": "none", "acodec": acodec, "ext": ext, "filesize": size, "abr": abr,
            "tbr": abr, "protocol": "https", "url": f"https://v/{fid}"}


INFO = {
    "id": "abc", "title": "Probni", "duration": 600, "extractor": "generic", "extractor_key": "Generic",
    "formats": [
        _audio("140", "mp4a.40.2", 10 * MB),
        _audio("251", "opus", 9 * MB, ext="webm", abr=130),
        _video("136", 720, "avc1.4d401f", 40 * MB),
        _video("247", 720, "vp9", 35 * MB, ext="webm"),
        _video("137", 1080, "avc1.640028", 90 * MB),
        _video("248", 1080, "vp9", 70 * MB, ext="webm"),
        _video("313", 2160, "vp9", 500 * MB, ext="webm"),
    ],
}


class EstimateTest(unittest.TestCase):
    def setUp(self):
        self.sizes = estimate_sizes(json.loads(json.dumps(INFO)))  # kopija: procjena ne smije mijenjati podatke

    def test_video_formats_prefer_h264_and_aac_like_the_download(self):
        self.assertEqual(self.sizes["1080p"], 100 * MB)  # H.264 1080p + AAC, ne manji VP9
        self.assertEqual(self.sizes["720p"], 50 * MB)
        self.assertEqual(self.sizes["best"], 510 * MB)  # najveća rezolucija ima samo VP9

    def test_original_keeps_site_codecs(self):
        self.assertEqual(self.sizes["original"], 509 * MB)  # VP9 4K + Opus, bez prednosti za H.264/AAC

    def test_mp3_is_computed_from_duration(self):
        self.assertEqual(self.sizes["mp3"], 600 * MP3_KBPS * 1000 // 8)
        self.assertEqual(self.sizes["mp3car"], self.sizes["mp3"])

    def test_car_avi_has_no_estimate(self):
        self.assertNotIn("car", self.sizes)

    def test_bitrate_is_used_when_site_gives_no_size(self):
        info = {"id": "x", "title": "x", "duration": 100, "extractor": "generic", "extractor_key": "Generic",
                "formats": [_video("v", 720, "avc1", tbr=800), _audio("a", "mp4a.40.2", None, abr=128)]}
        info["formats"][1]["filesize"] = None
        sizes = estimate_sizes(info)
        self.assertEqual(sizes["720p"], int(800 * 1000 / 8 * 100 + 128 * 1000 / 8 * 100))

    def test_no_formats_or_odd_data_gives_no_estimate(self):
        self.assertEqual(estimate_sizes({"title": "x"}), {})
        self.assertEqual(estimate_sizes({"title": "x", "formats": ["nije rječnik", None]}), {})
        odd = {"title": "x", "duration": "dugo", "formats": [{"format_id": "1", "height": "visoko"}]}
        self.assertIsInstance(estimate_sizes(odd), dict)  # ne pada


class RowEstimateTest(unittest.TestCase):
    def _item(self, **kw):
        return QueueItem(1, "https://v/1", "Probni", kw.pop("preset_key", "1080p"), "C:/Videi",
                         size_estimates={"1080p": 100 * MB, "mp3": 14 * MB}, duration=600.0, **kw)

    def test_estimate_follows_chosen_format(self):
        item = self._item()
        self.assertEqual(estimated_size(item), 100 * MB)
        item.preset_key = "mp3"
        self.assertEqual(estimated_size(item), 14 * MB)
        item.preset_key = "car"
        self.assertIsNone(estimated_size(item))

    def test_clip_scales_estimate(self):
        self.assertEqual(estimated_size(self._item(section=(60.0, 120.0))), 10 * MB)


class QueueFileEstimateTest(unittest.TestCase):
    def test_estimates_survive_restart_and_bad_values_are_dropped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = store.queue_path(Path(tmp))
            queue = DownloadQueue()
            queue.add("https://v/1", "Prvi", "1080p", "C:/Videi", size_estimates={"1080p": 5 * MB})
            store.save_queue(queue.items(), path)
            self.assertEqual(store.load_queue(path)[0]["size_estimates"], {"1080p": 5 * MB})

            data = json.loads(path.read_text(encoding="utf-8"))
            data["items"][0]["size_estimates"] = {"1080p": -1, "mp3": True, "720p": "mnogo", "best": 7}
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(store.load_queue(path)[0]["size_estimates"], {"best": 7})


if __name__ == "__main__":
    unittest.main()
