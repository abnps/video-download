import os
import tempfile
import threading
import unittest
from unittest import mock
from pathlib import Path

from yt_dlp.postprocessor import FFmpegExtractAudioPP, FFmpegMergerPP
from yt_dlp.utils import DownloadCancelled

from videodl.download import (
    DOWNLOADING, PROCESSING, PartsProgress, _Attempt, _PartsRecorderPP, download,
)
from videodl.jobs import ItemStatus
from videodl.presets import get_preset


class PartsProgressTest(unittest.TestCase):
    def test_parts_are_weighted_by_size(self):
        parts = PartsProgress()
        parts.set_parts([{"format_id": "137", "filesize": 900}, {"format_id": "140", "filesize_approx": 100}])
        self.assertAlmostEqual(parts.update("137", 450, 900), 0.45)
        self.assertAlmostEqual(parts.update("137", 900, 900), 0.9)
        self.assertAlmostEqual(parts.update("140", 50, 100), 0.95)
        self.assertAlmostEqual(parts.update("140", 100, 100), 1.0)

    def test_bitrate_is_used_when_size_is_missing(self):
        parts = PartsProgress()
        parts.set_parts([{"format_id": "v", "tbr": 3000}, {"format_id": "a", "filesize": 10, "tbr": 1000}])
        self.assertAlmostEqual(parts.update("v", 1, 1), 0.75)

    def test_equal_weights_without_any_hint(self):
        parts = PartsProgress()
        parts.set_parts([{"format_id": "v"}, {"format_id": "a", "tbr": 128}])
        self.assertAlmostEqual(parts.update("v", 1, 1), 0.5)

    def test_unknown_total_keeps_last_value_and_unknown_part_reports_itself(self):
        parts = PartsProgress()
        parts.set_parts([{"format_id": "v", "filesize": 1}, {"format_id": "a", "filesize": 1}])
        parts.update("v", 1, 2)
        self.assertAlmostEqual(parts.update("v", 5, None), 0.25)
        self.assertAlmostEqual(parts.update("drugi", 1, 4), 0.25)
        self.assertIsNone(PartsProgress().update("x", 10, None))


class AttemptTest(unittest.TestCase):
    def setUp(self):
        self.cancel = threading.Event()
        self.events = []
        self.now = 0.0
        self.attempt = _Attempt(self.cancel, self.events.append, clock=lambda: self.now)

    def hook(self, **d):
        d.setdefault("info_dict", {"format_id": "18"})
        self.attempt.progress_hook(d)

    def test_progress_is_throttled_but_processing_is_always_reported(self):
        self.hook(status="downloading", downloaded_bytes=10, total_bytes=100, filename="a.mp4")
        self.now = 0.1
        self.hook(status="downloading", downloaded_bytes=20, total_bytes=100, filename="a.mp4")
        self.now = 0.3
        self.hook(status="downloading", downloaded_bytes=30, total_bytes=100, filename="a.mp4",
                  speed=2048, eta=5)
        self.attempt.postprocessor_hook({"status": "started", "postprocessor": "Merger"})
        self.assertEqual([e.phase for e in self.events], [DOWNLOADING, DOWNLOADING, PROCESSING])
        self.assertAlmostEqual(self.events[1].fraction, 0.3)
        self.assertEqual(self.events[1].speed, 2048)
        self.assertEqual(self.events[2].label, "pp.merge")

    def test_recorder_and_non_start_events_are_ignored(self):
        self.attempt.postprocessor_hook({"status": "started", "postprocessor": _PartsRecorderPP.pp_key()})
        self.attempt.postprocessor_hook({"status": "finished", "postprocessor": "Merger"})
        self.assertEqual(self.events, [])

    def test_ffmpeg_step_keys_match_yt_dlp(self):
        # yt-dlp javlja skraćeno ime koraka; pogrešan ključ tiho gasi natpis i prekid.
        self.assertEqual(FFmpegMergerPP.pp_key(), "Merger")
        self.assertEqual(FFmpegExtractAudioPP.pp_key(), "ExtractAudio")

    def test_part_label_marks_audio_and_video(self):
        self.attempt.record_parts({"requested_formats": [
            {"format_id": "137", "vcodec": "avc1", "acodec": "none", "filesize": 3},
            {"format_id": "140", "vcodec": "none", "acodec": "mp4a", "filesize": 1},
        ]})
        self.hook(status="downloading", downloaded_bytes=1, total_bytes=1,
                  info_dict={"format_id": "140", "vcodec": "none", "acodec": "mp4a"})
        self.assertEqual(self.events[-1].label, "progress.audio")
        self.assertAlmostEqual(self.events[-1].fraction, 0.25)

    def test_finished_with_elapsed_is_a_new_download(self):
        # Isječak preko ffmpeg-a javlja samo „finished" s trajanjem (Astrina proba 7.12.2026).
        self.hook(status="finished", filename="Isjecak [x].mp4", elapsed=1.5, downloaded_bytes=9, total_bytes=9)
        self.assertTrue(self.attempt.real_download)

    def test_finished_without_elapsed_means_the_file_already_existed(self):
        self.hook(status="finished", filename="Stari [x].mp4", total_bytes=9)
        self.assertFalse(self.attempt.real_download)

    def test_finished_subtitle_is_not_a_new_video(self):
        self.hook(status="finished", filename="Stari [x].en.vtt", elapsed=0.2, downloaded_bytes=9, total_bytes=9)
        self.assertFalse(self.attempt.real_download)

    def test_cancel_raises_in_hooks(self):
        self.cancel.set()
        with self.assertRaises(DownloadCancelled):
            self.hook(status="downloading", downloaded_bytes=1, total_bytes=2)
        with self.assertRaises(DownloadCancelled):
            self.attempt.postprocessor_hook({"status": "started", "postprocessor": "ExtractAudio"})
        # Kratki završni koraci (npr. premještanje) se ne prekidaju.
        self.attempt.postprocessor_hook({"status": "started", "postprocessor": "MoveFiles"})

    def test_cleanup_removes_only_files_of_this_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            earlier = folder / "Stari [x].mp4"  # ranije preuzet, yt-dlp ga samo prijavi
            part = folder / "Novi [y].f137.mp4.part"
            finished_part = folder / "Novi [y].f140.m4a"
            for path in (earlier, part, Path(f"{part}.ytdl"), Path(f"{part}-Frag3"), finished_part):
                path.write_bytes(b"x")

            self.hook(status="finished", filename=str(earlier), total_bytes=1)
            self.hook(status="downloading", filename=str(finished_part), tmpfilename=f"{finished_part}.part",
                      downloaded_bytes=1, total_bytes=1)
            self.hook(status="finished", filename=str(finished_part))
            self.hook(status="downloading", filename=str(folder / "Novi [y].f137.mp4"),
                      tmpfilename=str(part), downloaded_bytes=1, total_bytes=2)
            self.attempt.cleanup()

            self.assertEqual(sorted(os.listdir(folder)), ["Stari [x].mp4"])
            self.assertTrue(self.attempt.real_download)


class ErrorMessageTest(unittest.TestCase):
    def test_drm_error_becomes_short_message(self):
        from videodl.i18n import MESSAGE_DRM
        from videodl.ytdl import error_message

        drm = RuntimeError("ERROR: [DRM] The requested site is known to use DRM protection. "
                           "It will NOT be supported.\n Please DO NOT open an issue, unless ...")
        self.assertEqual(error_message(drm), MESSAGE_DRM)
        self.assertEqual(error_message(RuntimeError("ERROR: prvi red\n  drugi red")), "prvi red drugi red")


class NetworkErrorTest(unittest.TestCase):
    def test_only_connection_problems_are_worth_repeating(self):
        from videodl.i18n import MESSAGE_DRM, MESSAGE_LIVE
        from videodl.ytdl import is_network_error

        for message in ("Unable to download video data: Connection reset by peer",
                        "[Errno 10054] An existing connection was forcibly closed",
                        "The read operation timed out", "HTTP Error 503: Service Unavailable"):
            self.assertTrue(is_network_error(message), message)
        for message in (MESSAGE_DRM, MESSAGE_LIVE, "Unsupported URL: https://x", "HTTP Error 404: Not Found",
                        "Private video. Sign in if you've been granted access", ""):
            self.assertFalse(is_network_error(message), message)


class DownloadErrorsTest(unittest.TestCase):
    def test_cancel_before_start(self):
        cancel = threading.Event()
        cancel.set()
        result = download("https://example.invalid/v", get_preset("best"), tempfile.gettempdir(),
                          cancel_event=cancel)
        self.assertEqual(result.status, ItemStatus.CANCELLED)

    def test_invalid_url_becomes_failed_status_with_clean_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = download("ovo-nije-link", get_preset("best"), tmp)
        self.assertEqual(result.status, ItemStatus.FAILED)
        self.assertFalse(result.message.startswith("ERROR"))
        self.assertTrue(result.message)


if __name__ == "__main__":
    unittest.main()


class RateBudgetTest(unittest.TestCase):
    """Limit brzine se dijeli na preuzimanja koja stvarno rade, i to uživo."""

    def test_share_follows_running_downloads(self):
        from videodl.download import RateBudget

        budget = RateBudget(4_000_000)
        self.assertEqual(budget.share(), 4_000_000)
        budget.join()
        self.assertEqual(budget.share(), 4_000_000)  # jedno preuzimanje: cijeli limit
        budget.join()
        self.assertEqual(budget.share(), 2_000_000)  # dva: pola-pola
        budget.leave()
        self.assertEqual(budget.share(), 4_000_000)  # drugo završilo: prvo opet dobija sve
        budget.leave()
        budget.leave()  # višak odjava ne ide ispod nule
        self.assertEqual(budget.share(), 4_000_000)

    def test_download_updates_its_limit_while_running(self):
        from videodl import download as module
        from videodl.download import RateBudget

        budget = RateBudget(4_000_000)
        seen = []

        class FakeYDL:
            def __init__(self, params):
                self.params = params

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def add_post_processor(self, *args, **kwargs):
                pass

            def extract_info(self, url, download=True):
                seen.append(self.params["ratelimit"])  # na početku: sam, cijeli limit
                budget.join()  # usred preuzimanja krene još jedno
                for hook in self.params["progress_hooks"]:
                    hook({"status": "downloading", "info_dict": {}, "downloaded_bytes": 1})
                seen.append(self.params["ratelimit"])
                budget.leave()
                return {"filepath": __file__}

        with tempfile.TemporaryDirectory() as out, mock.patch.object(module, "YoutubeDL", FakeYDL):
            result = module.download("https://v/1", get_preset("best"), out, ratelimit=budget)
        self.assertEqual(result.status, ItemStatus.DONE)
        self.assertEqual(seen, [4_000_000, 2_000_000])
        self.assertEqual(budget.share(), 4_000_000)  # preuzimanje se odjavilo


class OutputCheckTest(unittest.TestCase):
    """„Završeno" samo kad gotov fajl postoji, nije prazan i ima audio ili video tok."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def probe(self, kinds, code=0):
        class Result:
            returncode = code
            stdout = "\n".join(kinds)
        return lambda *args, **kwargs: Result()

    def test_missing_empty_or_streamless_file_is_not_usable(self):
        from videodl.download import output_is_usable

        video = Path(self.tmp.name) / "v.mp4"
        self.assertFalse(output_is_usable(None))
        self.assertFalse(output_is_usable(str(video)))  # ne postoji
        video.write_bytes(b"")
        self.assertFalse(output_is_usable(str(video), ffprobe="ffprobe", run=self.probe(["video"])))  # prazan
        video.write_bytes(b"x" * 10)
        self.assertTrue(output_is_usable(str(video), ffprobe="ffprobe", run=self.probe(["video", "audio"])))
        self.assertTrue(output_is_usable(str(video), ffprobe="ffprobe", run=self.probe(["audio"])))
        self.assertFalse(output_is_usable(str(video), ffprobe="ffprobe", run=self.probe(["data"])))
        self.assertFalse(output_is_usable(str(video), ffprobe="ffprobe", run=self.probe([], code=1)))

    def test_download_reports_failure_instead_of_done_without_file(self):
        from videodl import download as module
        from videodl.i18n import MESSAGE_NO_OUTPUT

        class FakeYDL:
            def __init__(self, params):
                self.params = params

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def add_post_processor(self, *args, **kwargs):
                pass

            def extract_info(self, url, download=True):
                return {"filepath": str(Path(tempfile.gettempdir()) / "nepostojeci-video.mp4")}

        with tempfile.TemporaryDirectory() as out, mock.patch.object(module, "YoutubeDL", FakeYDL):
            result = module.download("https://v/1", get_preset("best"), out)
        self.assertEqual((result.status, result.message), (ItemStatus.FAILED, MESSAGE_NO_OUTPUT))
