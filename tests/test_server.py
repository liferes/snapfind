import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import closing
from pathlib import Path

from PIL import Image

from snapfind import db, server


class TestServer(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._old_home = os.environ.get("SNAPFIND_HOME")
        os.environ["SNAPFIND_HOME"] = str(self.root / "home")

        self.img_path = self.root / "sample.png"
        Image.new("RGB", (64, 48), "black").save(self.img_path)
        with closing(db.connect()) as conn:
            self.item_id = db.upsert(
                conn,
                path=str(self.img_path),
                mtime=1000.0,
                size=100,
                width=64,
                height=48,
                text="RX6600 invoice RM888",
            )

        self.httpd = server.create_server(port=0, start_index=False)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        if self._old_home is None:
            os.environ.pop("SNAPFIND_HOME", None)
        else:
            os.environ["SNAPFIND_HOME"] = self._old_home
        self.tmp.cleanup()

    def test_search_and_id_only_image_lookup(self) -> None:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/search?q=6600") as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["id"], self.item_id)

        with self.assertRaises(urllib.error.HTTPError) as ctx_missing:
            urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/image?id=999")
        self.assertEqual(ctx_missing.exception.code, 404)

        with self.assertRaises(urllib.error.HTTPError) as ctx_path:
            urllib.request.urlopen(
                f"http://127.0.0.1:{self.port}/api/image?path=C:%5CWindows%5Cwin.ini"
            )
        self.assertEqual(ctx_path.exception.code, 404)

        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/image?id={self.item_id}") as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.read(), self.img_path.read_bytes())


if __name__ == "__main__":
    unittest.main()
