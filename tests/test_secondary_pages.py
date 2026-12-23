"""Tests du ciblage des tableaux secondaires."""
import importlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modules.common import Settings

secondary = importlib.import_module("modules.06_publish_other_pinterest_boards")


class SecondaryBoardsTests(unittest.TestCase):
    def run_boards(self, boards, settings, targets=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "boards.json"
            path.write_text(json.dumps(boards), encoding="utf-8")
            with patch.object(secondary, "BOARDS_FILE", path):
                return secondary.publish_other_pinterest_boards(
                    "Texte", "https://example.com/article", {"file_name": "photo.jpg", "data": b"image"},
                    settings=settings, mock=True, target_board_ids=targets, title="Titre",
                )

    def test_target_limits_publication(self):
        boards = [{"id": "main"}, {"id": "a"}, {"id": "b"}]
        settings = Settings(pinterest_board_id="main", pinterest_other_boards_delay_seconds=0)
        result = self.run_boards(boards, settings, "a")
        self.assertEqual(result["excluded"], 1)
        self.assertEqual(result["not_targeted"], 1)
        self.assertEqual([b["id"] for b in result["succeeded"]], ["a"])
        self.assertEqual(result["failed"], [])

    def test_invalid_board_does_not_stop_others(self):
        result = self.run_boards([{}, {"id": "working"}], Settings())
        self.assertEqual(len(result["failed"]), 1)
        self.assertEqual([b["id"] for b in result["succeeded"]], ["working"])

    def test_configured_targets(self):
        result = self.run_boards([{"id": "a"}, {"id": "b"}],
                                 Settings(pinterest_target_board_ids="b"))
        self.assertEqual([b["id"] for b in result["succeeded"]], ["b"])

class PinterestPublicationTests(unittest.TestCase):
    def test_binary_payload_and_link(self):
        publisher = importlib.import_module("modules.05_publish_pinterest_photo_post")
        with patch("requests.post") as post:
            post.return_value.status_code = 201
            post.return_value.json.return_value = {"id": "123"}
            result = publisher.publish_pinterest_photo_post(
                "Description SEO", "https://example.com/article",
                {"file_name": "photo.jpg", "data": b"\xff\xd8\xffimage"},
                Settings(pinterest_board_id="board", pinterest_access_token="token"),
                title="Titre",
            )
        self.assertEqual(result["id"], "123")
        args, kwargs = post.call_args
        self.assertEqual(args[0], "https://api.pinterest.com/v5/pins")
        self.assertEqual(kwargs["json"]["board_id"], "board")
        self.assertEqual(kwargs["json"]["title"], "Titre")
        self.assertEqual(kwargs["json"]["media_source"]["source_type"], "image_base64")
        self.assertEqual(kwargs["json"]["media_source"]["data"], "/9j/aW1hZ2U=")

    def test_http_failure_is_not_success(self):
        publisher = importlib.import_module("modules.05_publish_pinterest_photo_post")
        with patch("requests.post") as post:
            post.return_value.status_code = 401
            with self.assertRaisesRegex(RuntimeError, "401"):
                publisher.publish_pinterest_photo_post(
                    "Description", "https://example.com/article",
                    {"file_name": "photo.jpg", "data": b"\xff\xd8\xffimage"},
                    Settings(pinterest_board_id="board", pinterest_access_token="token"),
                    title="Titre",
                )

    def test_missing_target_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "boards.json"
            path.write_text("[]", encoding="utf-8")
            with patch.object(secondary, "BOARDS_FILE", path):
                result = secondary.publish_other_pinterest_boards(
                    "Description", "https://example.com/article",
                    {"file_name": "photo.jpg", "data": b"image"},
                    Settings(), mock=True, target_board_ids="missing",
                )
        self.assertEqual(result["missing_targets"], ["missing"])
        self.assertTrue(result["failed"])

if __name__ == "__main__":
    unittest.main()
