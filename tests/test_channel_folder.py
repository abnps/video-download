"""Postavke → „Folder po kanalu": ime kanala iz čitanja linka i pamćenje u redu čekanja."""

import json
import tempfile
import unittest
from pathlib import Path

from videodl import store
from videodl.jobs import DownloadQueue
from videodl.presets import PRESETS, build_ydl_options
from videodl.probe import _channel, probe


class ChannelNameTest(unittest.TestCase):
    def test_channel_then_uploader_then_nothing(self):
        self.assertEqual(_channel({"channel": " Kanal X ", "uploader": "Neko"}), "Kanal X")
        self.assertEqual(_channel({"channel": "", "uploader": "Autor"}), "Autor")
        self.assertEqual(_channel({"creator": "Kreator"}), "Kreator")
        self.assertIsNone(_channel({"channel": None, "uploader": 5}))
        self.assertIsNone(_channel({}))

    def test_single_video_entry_carries_channel(self):
        info = {"_type": "video", "id": "1", "title": "Prvi", "channel": "Kanal X",
                "webpage_url": "https://www.v/watch?v=1"}
        result = probe("https://v/1", lambda url: info)
        self.assertEqual(result.entries[0].channel, "Kanal X")


class ChannelFolderQueueTest(unittest.TestCase):
    def test_queue_remembers_channel_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "queue.json"
            queue = DownloadQueue()
            item = queue.add("https://v/1", "Prvi", "1080p", "C:/Videi", "Kanal X")
            item.channel_folder = True
            store.save_queue(queue.items(), path)
            row = store.load_queue(path)[0]
            self.assertEqual((row["subfolder"], row["channel_folder"]), ("Kanal X", True))
            data = json.loads(path.read_text(encoding="utf-8"))
            data["items"][0]["channel_folder"] = "da"  # loš tip se izostavi, red ostaje
            path.write_text(json.dumps(data), encoding="utf-8")
            row = store.load_queue(path)[0]
            self.assertNotIn("channel_folder", row)
            self.assertEqual(row["subfolder"], "Kanal X")

    def test_channel_name_is_safe_folder(self):
        opts = build_ydl_options(PRESETS[0], "C:/Videi", "Kanal: A/B?")
        template = opts["outtmpl"] if isinstance(opts["outtmpl"], str) else opts["outtmpl"]["default"]
        folder = Path(template).parent.name
        self.assertNotIn("/", folder)
        for bad in ':?"<>|*':
            self.assertNotIn(bad, folder)


if __name__ == "__main__":
    unittest.main()
