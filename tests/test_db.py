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

    def test_search_page_pagination_across_branches(self) -> None:
        for i in range(1, 8):
            tag = "timeout" if i <= 5 else "other"
            code = "42" if i in (1, 2, 3, 6) else "99"
            db.upsert(
                self.conn,
                rf"C:\shots\shot_{i}.png",
                float(i * 100),
                100 + i,
                1280,
                720,
                f"Service {tag} code {code} item_{i}",
            )

        p1, total1 = db.search_page(self.conn, "", limit=3, offset=0)
        p2, total2 = db.search_page(self.conn, "", limit=3, offset=3)
        p3, total3 = db.search_page(self.conn, "", limit=3, offset=6)
        p4, total4 = db.search_page(self.conn, "", limit=3, offset=9)
        self.assertEqual((total1, total2, total3, total4), (7, 7, 7, 7))
        self.assertEqual([h["name"] for h in p1], ["shot_7.png", "shot_6.png", "shot_5.png"])
        self.assertEqual([h["name"] for h in p2], ["shot_4.png", "shot_3.png", "shot_2.png"])
        self.assertEqual([h["name"] for h in p3], ["shot_1.png"])
        self.assertEqual(p4, [])

        fts_p1, fts_total = db.search_page(self.conn, "timeout", limit=2, offset=0)
        fts_p2, fts_total2 = db.search_page(self.conn, "timeout", limit=2, offset=2)
        fts_p3, _ = db.search_page(self.conn, "timeout", limit=2, offset=4)
        self.assertEqual((fts_total, fts_total2), (5, 5))
        self.assertEqual(len(fts_p1) + len(fts_p2) + len(fts_p3), 5)

        short_p1, short_total = db.search_page(self.conn, "42", limit=2, offset=0)
        short_p2, _ = db.search_page(self.conn, "42", limit=2, offset=2)
        self.assertEqual(short_total, 4)
        self.assertEqual([h["name"] for h in short_p1 + short_p2], ["shot_6.png", "shot_3.png", "shot_2.png", "shot_1.png"])

        mix_p1, mix_total = db.search_page(self.conn, "timeout 42", limit=2, offset=0)
        mix_p2, _ = db.search_page(self.conn, "timeout 42", limit=2, offset=2)
        self.assertEqual(mix_total, 3)
        self.assertEqual(len(mix_p1) + len(mix_p2), 3)

        compat = db.search(self.conn, "", limit=2, offset=2)
        self.assertEqual([h["name"] for h in compat], ["shot_5.png", "shot_4.png"])

    def test_since_and_folder_filters_across_all_branches(self) -> None:
        db.upsert(self.conn, r"C:\shots\today.png", 1000.0, 10, 100, 100, "timeout 42 recent")
        db.upsert(self.conn, r"C:\shots\old.png", 100.0, 10, 100, 100, "timeout 42 archive")
        db.upsert(self.conn, r"C:\shots2\sibling.png", 1000.0, 10, 100, 100, "timeout 42 sibling")

        for query in ("", "timeout", "42", "timeout 42"):
            hits, total = db.search_page(
                self.conn,
                query,
                since=500.0,
                folder=r"C:\shots",
            )
            self.assertEqual(total, 1, f"failed for query={query!r}")
            self.assertEqual([h["name"] for h in hits], ["today.png"])

    def test_repeated_query_terms_are_deduplicated_before_matching(self) -> None:
        db.upsert(self.conn, r"C:\shots\dup.png", 100.0, 10, 100, 100, "timeout code 42")

        seen: list[tuple[str, list[object]]] = []

        class SpyConn:
            def __init__(self, real):
                self._real = real

            def execute(self, sql, params=()):
                seen.append((sql, list(params)))
                return self._real.execute(sql, params)

        hits, total = db.search_page(SpyConn(self.conn), "timeout " * 500, limit=10)

        self.assertEqual(total, 1)
        self.assertEqual([h["name"] for h in hits], ["dup.png"])
        fts_params = [params[0] for sql, params in seen if "images_fts MATCH" in sql]
        self.assertEqual(len(fts_params), 2)  # count query + page query
        self.assertEqual(set(fts_params), {'"timeout"'})


if __name__ == "__main__":
    unittest.main()
