import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from PIL import Image

from snapfind import config, server
from snapfind.watcher import FolderWatcher, scan_snapshot


class TestWatcher(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.home = self.root / "home"
        self.shots = self.root / "shots"
        self.shots.mkdir(parents=True)
        self._old_home = os.environ.get("SNAPFIND_HOME")
        os.environ["SNAPFIND_HOME"] = str(self.home)
        config.save({"folders": [str(self.shots)]})

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("SNAPFIND_HOME", None)
        else:
            os.environ["SNAPFIND_HOME"] = self._old_home
        self.tmp.cleanup()

    def test_snapshot_walks_a_junction_cycle_once(self) -> None:
        if os.name != "nt":
            self.skipTest("junctions are Windows-only")
        img = self.shots / "sub" / "one.png"
        img.parent.mkdir()
        img.write_bytes(b"png")
        link = self.shots / "sub" / "back"
        made = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(self.shots)],
            capture_output=True,
        )
        if made.returncode != 0:
            self.skipTest("cannot create a junction here")
        snapshot = scan_snapshot([str(self.shots)])
        self.assertEqual(len(snapshot), 1)

    def test_folder_watcher_detects_add_modify_delete(self) -> None:
        events: list[float] = []
        hit = threading.Event()

        def on_change() -> bool:
            events.append(time.monotonic())
            hit.set()
            return True

        watcher = FolderWatcher(
            on_change=on_change,
            poll_interval=0.05,
            debounce=0.08,
        )
        watcher.start()
        try:
            img = self.shots / "added.png"
            Image.new("RGB", (32, 32), "black").save(img)
            self.assertTrue(hit.wait(timeout=3.0), "watcher did not detect added image")

            hit.clear()
            time.sleep(0.05)
            Image.new("RGB", (64, 64), "white").save(img)
            self.assertTrue(hit.wait(timeout=3.0), "watcher did not detect modified image")

            hit.clear()
            img.unlink()
            self.assertTrue(hit.wait(timeout=3.0), "watcher did not detect deleted image")
            self.assertGreaterEqual(len(events), 3)
        finally:
            watcher.stop(timeout=2.0)

    def test_server_watch_indexes_new_file_and_updates_revision(self) -> None:
        def fake_ocr(path: str) -> tuple[str, int, int]:
            return f"synthetic ocr {Path(path).name}", 120, 80

        with mock.patch("snapfind.indexer.default_recognize", fake_ocr):
            httpd = server.create_server(
                port=0,
                start_index=False,
                watch=True,
                poll_interval=0.05,
                debounce=0.08,
            )
            port = httpd.server_address[1]
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status") as resp:
                    st0 = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(st0["watching"])
                self.assertEqual(st0["revision"], 0)

                img = self.shots / "live_shot.png"
                Image.new("RGB", (120, 80), "navy").save(img)

                deadline = time.monotonic() + 5.0
                st_now = st0
                while time.monotonic() < deadline:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status") as resp:
                        st_now = json.loads(resp.read().decode("utf-8"))
                    if st_now["revision"] >= 1 and not st_now["indexing"] and st_now["total"] == 1:
                        break
                    time.sleep(0.08)

                self.assertGreaterEqual(st_now["revision"], 1)
                self.assertEqual(st_now["total"], 1)

                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/search?q=live_shot") as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(res["match_total"], 1)
                self.assertEqual(res["results"][0]["name"], "live_shot.png")
            finally:
                httpd.shutdown()
                httpd.server_close()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
