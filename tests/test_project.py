"""Tests hors ligne du contenu, du journal et du client Pinterest."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from dedup import Journal, canonical_url
from pinterest_client import PinterestError, publish_pin
from travel_content import DEMO, build_payload, generate_text


class ProjectTests(unittest.TestCase):
    def test_payload(self):
        title, description = generate_text(DEMO, "travel")
        payload = build_payload("board", title, description, DEMO.link, DEMO.image_url)
        self.assertEqual(payload["media_source"]["source_type"], "image_url")
        self.assertEqual(payload["board_id"], "board")

    def test_dedup(self):
        with tempfile.TemporaryDirectory() as folder:
            journal = Journal(str(Path(folder) / "state.db"))
            try:
                url = "https://example.com/article?utm_source=test#section"
                self.assertEqual(canonical_url(url), "https://example.com/article")
                self.assertTrue(journal.reserve("board", url))
                self.assertFalse(journal.reserve("board", "https://example.com/article"))
                journal.finish("board", url, "123")
                self.assertTrue(journal.seen("board", url))
                self.assertFalse(journal.seen("other", url))
            finally:
                journal.close()

    @patch("pinterest_client.time.sleep")
    @patch("pinterest_client.requests.post")
    def test_retry_429(self, post, sleep):
        limited = Mock(status_code=429, headers={"Retry-After": "1"})
        success = Mock(status_code=201)
        success.json.return_value = {"id": "123"}
        post.side_effect = [limited, success]
        self.assertEqual(publish_pin({"board_id": "board"}, access_token="token", board_id="board"), "123")
        sleep.assert_called_once_with(1.0)

    @patch("pinterest_client.requests.post")
    def test_401_not_retried(self, post):
        post.return_value = Mock(status_code=401)
        with self.assertRaises(PinterestError) as caught:
            publish_pin({"board_id": "board"}, access_token="token", board_id="board")
        self.assertFalse(caught.exception.uncertain)
        self.assertEqual(post.call_count, 1)


if __name__ == "__main__":
    unittest.main()
