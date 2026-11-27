import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from snapfind import db, indexer


class TestIndexer(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.home = self.root / "home"
        self.shots = self.root / "shots"
        self.shots.mkdir(parents=True)
        self._old_home = os.environ.get("SNAPFIND_HOME")
        os.environ["SNAPFIND_HOME"] = str(self.home)

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("SNAPFIND_HOME", None)
        else:
            os.environ["SNAPFIND_HOME"] = self._old_home
        self.tmp.cleanup()

    def test_incremental_update_delete_and_error_skip(self) -> None:
        img1 = self.shots / "one.png"
        img2 = self.shots / "bad.png"
        img1.write_bytes(b"v1")
        img2.write_bytes(b"corrupt")

        calls: list[str] = []

        def fake_ocr(path: str) -> tuple[str, int, int]:
            name = Path(path).name
            calls.append(name)
            if name == "bad.png":
                raise RuntimeError("decode failed")
            return Path(path).read_text(encoding="utf-8") + " receipt", 1280, 720

        s1 = indexer.index(folders=[str(self.shots)], ocr=fake_ocr)
        self.assertEqual(s1["added"], 1)
        self.assertEqual(s1["failed"], 1)
        self.assertEqual(s1["skipped"], 0)
        self.assertEqual(sorted(calls), ["bad.png", "one.png"])

        # Second run with unchanged files skips both (including failed one)
        calls.clear()
        s2 = indexer.index(folders=[str(self.shots)], ocr=fake_ocr)
        self.assertEqual(s2["skipped"], 2)
        self.assertEqual(s2["failed"], 0)
        self.assertEqual(calls, [])

        # Modify img1 (size + mtime change) and delete img2
        img1.write_bytes(b"v2-updated-content")
        img2.unlink()
        calls.clear()
        s3 = indexer.index(folders=[str(self.shots)], ocr=fake_ocr)
        self.assertEqual(s3["updated"], 1)
        self.assertEqual(s3["removed"], 1)
        self.assertEqual(calls, ["one.png"])

        with closing(db.connect()) as conn:
            hits = db.search(conn, "v2-updated-content")
            self.assertEqual(len(hits), 1)
            self.assertEqual(db.stats(conn)["total"], 1)


if __name__ == "__main__":
    unittest.main()
