import os
import tempfile
import unittest
from pathlib import Path

from snapfind import db


class TestDb(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self._old_home = os.environ.get("SNAPFIND_HOME")
        os.environ["SNAPFIND_HOME"] = self.tmp.name
        self.conn = db.connect()

    def tearDown(self) -> None:
        self.conn.close()
        if self._old_home is None:
            os.environ.pop("SNAPFIND_HOME", None)
        else:
            os.environ["SNAPFIND_HOME"] = self._old_home
        self.tmp.cleanup()

    def test_trigram_substring_match(self) -> None:
        db.upsert(self.conn, r"C:\shots\gpu.png", 100.0, 123, 800, 600, "Sapphire Pulse RX6600 RM888")
        db.upsert(self.conn, r"C:\shots\other.png", 101.0, 123, 800, 600, "Unrelated desktop note")

        hits = db.search(self.conn, "6600")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["name"], "gpu.png")
        self.assertIn("6600", hits[0]["snippet"])
        self.assertTrue(hits[0]["matches"])

    def test_short_term_like_fallback_and_mixed(self) -> None:
        db.upsert(self.conn, r"C:\shots\a.png", 100.0, 10, 100, 100, "Error 42 on line 5")
        db.upsert(self.conn, r"C:\shots\b.png", 101.0, 10, 100, 100, "Error 99 on line 5")

        only_short = db.search(self.conn, "42")
        self.assertEqual([h["name"] for h in only_short], ["a.png"])

        mixed = db.search(self.conn, "Error 42")
        self.assertEqual([h["name"] for h in mixed], ["a.png"])

    def test_quote_escaping(self) -> None:
        db.upsert(self.conn, r"C:\shots\q.png", 100.0, 10, 100, 100, 'He said "hello" today')
        hits = db.search(self.conn, '"hello"')
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["name"], "q.png")

    def test_empty_query_returns_newest_first(self) -> None:
        db.upsert(self.conn, r"C:\shots\old.png", 100.0, 10, 100, 100, "old")
        db.upsert(self.conn, r"C:\shots\new.png", 300.0, 10, 100, 100, "new")
        db.upsert(self.conn, r"C:\shots\mid.png", 200.0, 10, 100, 100, "mid")

        hits = db.search(self.conn, "")
        self.assertEqual([h["name"] for h in hits], ["new.png", "mid.png", "old.png"])


if __name__ == "__main__":
    unittest.main()
