import os
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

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

    def test_junction_cycle_is_walked_once(self) -> None:
        if os.name != "nt":
            self.skipTest("junctions are Windows-only")
        img = self.shots / "sub" / "one.png"
        img.parent.mkdir()
        img.write_bytes(b"png")
        (self.shots / "two.png").write_bytes(b"png")
        link = self.shots / "sub" / "back"
        made = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(self.shots)],
            capture_output=True,
        )
        if made.returncode != 0:
            self.skipTest("cannot create a junction here")
        found = indexer.walk_images([str(self.shots)])
        self.assertEqual(sorted(p.name for p in found), ["one.png", "two.png"])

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

        calls.clear()
        s2 = indexer.index(folders=[str(self.shots)], ocr=fake_ocr)
        self.assertEqual(s2["skipped"], 1)
        self.assertEqual(s2["failed"], 1)
        self.assertEqual(calls, ["bad.png"])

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

    def test_transient_ocr_failure_preserves_text_and_recovers(self) -> None:
        img = self.shots / "keep.png"
        img.write_bytes(b"v1")
        indexer.index(folders=[str(self.shots)], ocr=lambda p: ("important invoice", 400, 300))

        img.write_bytes(b"v2-transient")
        s_fail = indexer.index(
            folders=[str(self.shots)],
            ocr=lambda p: (_ for _ in ()).throw(RuntimeError("transient error")),
        )
        self.assertEqual(s_fail["failed"], 1)
        with closing(db.connect()) as conn:
            self.assertEqual(len(db.search(conn, "invoice")), 1)
            self.assertEqual(db.stats(conn)["failed"], 1)

        s_ok = indexer.index(folders=[str(self.shots)], ocr=lambda p: ("updated invoice", 400, 300))
        self.assertEqual(s_ok["updated"], 1)
        self.assertEqual(s_ok["failed"], 0)
        with closing(db.connect()) as conn:
            self.assertEqual(len(db.search(conn, "updated invoice")), 1)
            self.assertEqual(db.stats(conn)["failed"], 0)

    def test_stat_failure_keeps_existing_row(self) -> None:
        good = self.shots / "good.png"
        locked = self.shots / "locked.png"
        good.write_bytes(b"good")
        locked.write_bytes(b"locked")
        indexer.index(folders=[str(self.shots)], ocr=lambda p: ("invoice text", 10, 10))

        real_stat = Path.stat

        def flaky_stat(path: Path, *args, **kwargs):
            if path.name == "locked.png":
                raise PermissionError(13, "Access is denied", str(path))
            return real_stat(path, *args, **kwargs)

        with mock.patch.object(Path, "stat", flaky_stat):
            summary = indexer.index(folders=[str(self.shots)], ocr=lambda p: ("invoice text", 10, 10))

        self.assertEqual(summary["removed"], 0)
        with closing(db.connect()) as conn:
            self.assertEqual(db.stats(conn)["total"], 2)
            self.assertEqual(len(db.search(conn, "invoice")), 2)

    def test_vanished_file_and_unavailable_folder_are_safe(self) -> None:
        vanish = self.shots / "vanish.png"
        stay = self.shots / "stay.png"
        vanish.write_bytes(b"temp")
        stay.write_bytes(b"stay")

        def ocr_with_vanish(path: str) -> tuple[str, int, int]:
            p = Path(path)
            if p.name == "vanish.png":
                p.unlink()
                raise FileNotFoundError(path)
            return "stay text", 100, 100

        summary = indexer.index(folders=[str(self.shots)], ocr=ocr_with_vanish)
        self.assertEqual(summary["added"], 1)
        self.assertEqual(summary["failed"], 0)

        missing_folder = str(self.root / "unplugged-drive")
        summary2 = indexer.index(folders=[missing_folder], ocr=lambda p: ("x", 1, 1))
        self.assertEqual(summary2["removed"], 0)
        with closing(db.connect()) as conn:
            self.assertEqual(len(db.search(conn, "stay text")), 1)


if __name__ == "__main__":
    unittest.main()
