import http.client
import json
import os
import socket
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest import mock

from PIL import Image

from snapfind import config, db, server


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

        self.httpd = server.create_server(port=0, start_index=False, watch=False)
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

    def _raw_request(self, method: str, path: str, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.putrequest(method, path, skip_host=True)
            for k, v in (headers or {}).items():
                conn.putheader(k, v)
            conn.endheaders()
            resp = conn.getresponse()
            body = resp.read()
            resp_headers = {k.lower(): v for k, v in resp.getheaders()}
            return resp.status, resp_headers, body
        finally:
            conn.close()

    def test_search_and_id_only_image_lookup(self) -> None:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/search?q=6600") as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["id"], self.item_id)
        self.assertEqual(data["match_total"], 1)
        self.assertEqual(data["limit"], 60)
        self.assertEqual(data["offset"], 0)
        self.assertFalse(data["has_more"])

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

        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/status") as resp:
            st = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(st["version"], "0.3.0")

        st_fav, _, _ = self._raw_request("GET", "/favicon.ico", {"Host": f"127.0.0.1:{self.port}"})
        self.assertEqual(st_fav, 204)

    def test_host_header_validation_rejects_dns_rebinding(self) -> None:
        status, _, _ = self._raw_request("GET", "/api/search?q=6600", {"Host": f"evil.example:{self.port}"})
        self.assertEqual(status, 403)

        status_missing, _, _ = self._raw_request("GET", "/api/status", {})
        self.assertEqual(status_missing, 403)

        status_post, _, _ = self._raw_request(
            "POST",
            "/api/reindex",
            {"Host": f"evil.example:{self.port}", "Origin": f"http://127.0.0.1:{self.port}"},
        )
        self.assertEqual(status_post, 403)

        for valid_host in (f"127.0.0.1:{self.port}", f"localhost:{self.port}", f"[::1]:{self.port}"):
            status_ok, _, _ = self._raw_request("GET", "/api/status", {"Host": valid_host})
            self.assertEqual(status_ok, 200)

    def test_post_csrf_protection_and_valid_same_origin_actions(self) -> None:
        endpoints = [
            f"/api/open?id={self.item_id}",
            f"/api/reveal?id={self.item_id}",
            "/api/reindex",
        ]
        bad_header_sets = [
            {"Host": f"127.0.0.1:{self.port}"},
            {"Host": f"127.0.0.1:{self.port}", "Origin": "null"},
            {"Host": f"127.0.0.1:{self.port}", "Origin": "http://evil.example"},
            {"Host": f"127.0.0.1:{self.port}", "Referer": "http://evil.example/attack"},
            {
                "Host": f"127.0.0.1:{self.port}",
                "Origin": f"http://127.0.0.1:{self.port}",
                "Sec-Fetch-Site": "cross-site",
            },
        ]
        for ep in endpoints:
            for hdrs in bad_header_sets:
                status, _, _ = self._raw_request("POST", ep, hdrs)
                self.assertEqual(status, 403, f"expected 403 for {ep} with {hdrs}")

        with mock.patch("snapfind.server.os.startfile", create=True) as mock_start:
            st_open, _, body_open = self._raw_request(
                "POST",
                f"/api/open?id={self.item_id}",
                {
                    "Host": f"127.0.0.1:{self.port}",
                    "Origin": f"http://127.0.0.1:{self.port}",
                    "Sec-Fetch-Site": "same-origin",
                },
            )
            self.assertEqual(st_open, 200)
            self.assertEqual(json.loads(body_open)["ok"], True)
            mock_start.assert_called_once_with(str(self.img_path))

        with mock.patch("snapfind.server.subprocess.Popen") as mock_popen:
            st_rev, _, body_rev = self._raw_request(
                "POST",
                f"/api/reveal?id={self.item_id}",
                {
                    "Host": f"localhost:{self.port}",
                    "Referer": f"http://localhost:{self.port}/",
                },
            )
            self.assertEqual(st_rev, 200)
            self.assertEqual(json.loads(body_rev)["ok"], True)
            mock_popen.assert_called_once_with(
                ["explorer", "/select,", os.path.normpath(str(self.img_path))]
            )

        with mock.patch.object(self.httpd.app_state, "start_reindex", return_value=True) as mock_reidx:
            st_idx, _, body_idx = self._raw_request(
                "POST",
                "/api/reindex",
                {
                    "Host": f"127.0.0.1:{self.port}",
                    "Origin": f"http://127.0.0.1:{self.port}",
                },
            )
            self.assertEqual(st_idx, 200)
            self.assertEqual(json.loads(body_idx)["started"], True)
            mock_reidx.assert_called_once_with(full=False)

    def test_sqlite_connection_reuse_on_keepalive_and_close(self) -> None:
        fresh_server = server.create_server(port=0, start_index=False, watch=False)
        fresh_port = fresh_server.server_address[1]
        fresh_thread = threading.Thread(target=fresh_server.serve_forever, daemon=True)
        fresh_thread.start()
        try:
            with mock.patch("snapfind.server.db.connect", wraps=db.connect) as spy_connect:
                conn = http.client.HTTPConnection("127.0.0.1", fresh_port, timeout=5)
                try:
                    for path in (
                        "/api/status",
                        "/api/search?q=6600",
                        f"/api/item?id={self.item_id}",
                        "/api/search?q=",
                        "/api/status",
                    ):
                        conn.request("GET", path)
                        resp = conn.getresponse()
                        self.assertEqual(resp.status, 200)
                        resp.read()
                finally:
                    conn.close()
                self.assertEqual(spy_connect.call_count, 1)
                self.assertEqual(len(fresh_server.app_state._conns), 1)
        finally:
            fresh_server.shutdown()
            fresh_server.server_close()
            fresh_thread.join(timeout=2)
            self.assertEqual(len(fresh_server.app_state._conns), 0)

    def test_static_asset_caching_and_etag_304(self) -> None:
        orig_read_bytes = Path.read_bytes
        read_calls: list[str] = []

        def tracked_read_bytes(p: Path) -> bytes:
            if server.WEB_DIR in p.parents:
                read_calls.append(p.name)
            return orig_read_bytes(p)

        with mock.patch.object(Path, "read_bytes", tracked_read_bytes):
            for route, expected_name in (
                ("/", "index.html"),
                ("/app.css", "app.css"),
                ("/app.js", "app.js"),
                ("/fonts/geist.woff2", "geist.woff2"),
                ("/fonts/geist-mono.woff2", "geist-mono.woff2"),
            ):
                st1, hdrs1, body1 = self._raw_request("GET", route, {"Host": f"127.0.0.1:{self.port}"})
                self.assertEqual(st1, 200)
                self.assertTrue(body1)
                self.assertIn("etag", hdrs1)
                self.assertEqual(hdrs1.get("cache-control"), "no-cache")
                if route.endswith(".woff2"):
                    self.assertEqual(hdrs1.get("content-type"), "font/woff2")
                    self.assertTrue(body1.startswith(b"wOF2"))

                st2, hdrs2, body2 = self._raw_request("GET", route, {"Host": f"127.0.0.1:{self.port}"})
                self.assertEqual(st2, 200)
                self.assertEqual(body2, body1)
                self.assertEqual(hdrs2.get("etag"), hdrs1["etag"])

                st3, _, body3 = self._raw_request(
                    "GET",
                    route,
                    {"Host": f"127.0.0.1:{self.port}", "If-None-Match": hdrs1["etag"]},
                )
                self.assertEqual(st3, 304)
                self.assertEqual(body3, b"")
                self.assertEqual(read_calls.count(expected_name), 1)

    def test_concurrent_thumbs_single_flight_without_races(self) -> None:
        def fetch_thumb() -> tuple[int, bytes]:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{self.port}/api/thumb?id={self.item_id}",
                timeout=5,
            ) as resp:
                return resp.status, resp.read()

        with mock.patch("snapfind.server._build_thumb", wraps=server._build_thumb) as spy_thumb:
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda _: fetch_thumb(), range(8)))

        self.assertEqual(len(results), 8)
        first_bytes = results[0][1]
        self.assertTrue(first_bytes.startswith(b"\xff\xd8"))
        for status, payload in results:
            self.assertEqual(status, 200)
            self.assertEqual(payload, first_bytes)
        self.assertEqual(spy_thumb.call_count, 1)
        leftover_tmps = list(config.thumbs_dir().glob("*.tmp.jpg"))
        self.assertEqual(leftover_tmps, [])

    def test_thumb_future_finished_before_callback_is_registered_does_not_deadlock(self) -> None:
        state = server.AppState(db_path=None)
        finished: Future[Path] = Future()
        finished.set_result(self.root / "thumb.jpg")
        state._thumb_executor = mock.Mock(submit=mock.Mock(return_value=finished))

        result: list[Path] = []

        def call() -> None:
            result.append(
                state.get_or_build_thumb({"id": 1, "path": str(self.img_path), "mtime": 1.0})
            )

        worker = threading.Thread(target=call, daemon=True)
        worker.start()
        worker.join(timeout=5)
        self.assertFalse(worker.is_alive(), "get_or_build_thumb deadlocked on a finished future")
        self.assertEqual(result, [self.root / "thumb.jpg"])

    def test_paginated_search_and_sse_events_clean_shutdown(self) -> None:
        with closing(db.connect()) as conn:
            for i in range(2, 6):
                p = self.root / f"shot_{i}.png"
                Image.new("RGB", (32, 32), "black").save(p)
                db.upsert(conn, str(p), 1000.0 + i, 50, 32, 32, f"page item {i}")

        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/search?q=&limit=2&offset=0") as resp:
            page1 = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(page1["total"], 5)
        self.assertEqual(page1["match_total"], 5)
        self.assertEqual(page1["limit"], 2)
        self.assertEqual(page1["offset"], 0)
        self.assertTrue(page1["has_more"])
        self.assertEqual(len(page1["results"]), 2)

        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/search?q=&limit=2&offset=4") as resp:
            page3 = json.loads(resp.read().decode("utf-8"))
        self.assertFalse(page3["has_more"])
        self.assertEqual(len(page3["results"]), 1)

        sse_sock = socket.create_connection(("127.0.0.1", self.port), timeout=3)
        try:
            req = f"GET /api/events HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\n\r\n".encode("ascii")
            sse_sock.sendall(req)
            buf = b""
            while b"\n\n" not in buf:
                chunk = sse_sock.recv(4096)
                self.assertTrue(chunk)
                buf += chunk
            text = buf.decode("utf-8")
            self.assertIn("text/event-stream", text)
            self.assertIn("event: status", text)
            self.assertIn('"revision": 0', text)
        finally:
            sse_sock.close()

    def test_date_folder_filters_entities_and_copy_image(self) -> None:
        import time

        f1 = self.root / "folder_a"
        f2 = self.root / "folder_a2"
        f1.mkdir()
        f2.mkdir()
        p_today = f1 / "today.png"
        p_old = f1 / "old.png"
        p_other = f2 / "other.png"
        for p in (p_today, p_old, p_other):
            Image.new("RGB", (32, 32), "black").save(p)

        now = time.time()
        with closing(db.connect()) as conn:
            id_today = db.upsert(
                conn,
                str(p_today),
                now - 60,
                50,
                32,
                32,
                "Invoice INV-2026-0419 at https://acme.test/pay",
            )
            db.upsert(conn, str(p_old), now - 40 * 86400, 50, 32, 32, "Invoice INV-2026-0100")
            db.upsert(conn, str(p_other), now - 60, 50, 32, 32, "Invoice INV-2026-0999")

        url = f"http://127.0.0.1:{self.port}/api/search?q=Invoice&days=today&folder={urllib.request.quote(str(f1))}"
        with urllib.request.urlopen(url) as resp:
            filtered = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(filtered["match_total"], 1)
        self.assertEqual(filtered["results"][0]["id"], id_today)

        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/item?id={id_today}") as resp:
            detail = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(
            detail["entities"],
            [
                {"kind": "url", "value": "https://acme.test/pay"},
                {"kind": "code", "value": "INV-2026-0419"},
            ],
        )

        st_bad, _, _ = self._raw_request(
            "POST",
            f"/api/copy-image?id={id_today}",
            {"Host": f"127.0.0.1:{self.port}"},
        )
        self.assertEqual(st_bad, 403)

        st_missing, _, _ = self._raw_request(
            "POST",
            "/api/copy-image?id=9999",
            {
                "Host": f"127.0.0.1:{self.port}",
                "Origin": f"http://127.0.0.1:{self.port}",
            },
        )
        self.assertEqual(st_missing, 404)

        with mock.patch("snapfind.server.clipboard.copy_image") as mock_copy:
            st_ok, _, body_ok = self._raw_request(
                "POST",
                f"/api/copy-image?id={id_today}",
                {
                    "Host": f"127.0.0.1:{self.port}",
                    "Origin": f"http://127.0.0.1:{self.port}",
                },
            )
        self.assertEqual(st_ok, 200)
        self.assertEqual(json.loads(body_ok)["ok"], True)
        mock_copy.assert_called_once_with(str(p_today))

    def test_out_of_range_integer_params_do_not_kill_the_connection(self) -> None:
        too_big = 2**63
        host = f"127.0.0.1:{self.port}"
        for path in (
            f"/api/item?id={too_big}",
            f"/api/image?id={too_big}",
            f"/api/thumb?id={too_big}",
        ):
            status, _, body = self._raw_request("GET", path, {"Host": host})
            self.assertEqual(status, 404, path)
            self.assertEqual(json.loads(body)["error"], "not found")

        for query in ("", "6600", "88"):
            status, _, body = self._raw_request(
                "GET", f"/api/search?q={query}&offset={too_big}", {"Host": host}
            )
            self.assertEqual(status, 200, query)
            data = json.loads(body)
            self.assertEqual(data["results"], [])
            self.assertFalse(data["has_more"])

        status, _, _ = self._raw_request("GET", f"/api/item?id={too_big - 1}", {"Host": host})
        self.assertEqual(status, 404)

    def test_post_body_is_drained_so_keepalive_stays_in_sync(self) -> None:
        host = f"127.0.0.1:{self.port}"
        body = b'{"note": "x"}'

        with mock.patch.object(self.httpd.app_state, "start_reindex", return_value=True):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            try:
                conn.putrequest("POST", "/api/reindex", skip_host=True)
                conn.putheader("Host", host)
                conn.putheader("Origin", f"http://127.0.0.1:{self.port}")
                conn.putheader("Content-Length", str(len(body)))
                conn.endheaders()
                conn.send(body)
                first = conn.getresponse()
                self.assertEqual(first.status, 200)
                first.read()

                conn.request("GET", "/api/status", headers={"Host": host})
                second = conn.getresponse()
                self.assertEqual(second.status, 200)
                self.assertEqual(json.loads(second.read())["version"], "0.3.0")
            finally:
                conn.close()

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.putrequest("POST", "/api/reindex", skip_host=True)
            conn.putheader("Host", host)
            conn.putheader("Content-Length", str(len(body)))
            conn.endheaders()
            conn.send(body)
            rejected = conn.getresponse()
            self.assertEqual(rejected.status, 403)
            rejected.read()

            conn.request("GET", "/api/status", headers={"Host": host})
            after_reject = conn.getresponse()
            self.assertEqual(after_reject.status, 200)
            after_reject.read()
        finally:
            conn.close()

    def test_nul_byte_in_query_does_not_drop_connection(self) -> None:
        st, _, body = self._raw_request(
            "GET",
            "/api/search?q=test%00drop",
            {"Host": f"127.0.0.1:{self.port}"},
        )
        self.assertEqual(st, 200)
        data = json.loads(body)
        self.assertIn("results", data)

    def test_short_lived_requests_do_not_leak_sqlite_connections(self) -> None:
        fresh_server = server.create_server(port=0, start_index=False, watch=False)
        fresh_port = fresh_server.server_address[1]
        fresh_thread = threading.Thread(target=fresh_server.serve_forever, daemon=True)
        fresh_thread.start()
        try:
            for i in range(25):
                conn = http.client.HTTPConnection("127.0.0.1", fresh_port, timeout=5)
                try:
                    conn.request("GET", f"/api/search?q=6600&n={i}", headers={"Connection": "close"})
                    resp = conn.getresponse()
                    self.assertEqual(resp.status, 200)
                    resp.read()
                finally:
                    conn.close()
            self.assertLessEqual(len(fresh_server.app_state._conns), fresh_server.app_state._max_idle)
        finally:
            fresh_server.shutdown()
            fresh_server.server_close()
            fresh_thread.join(timeout=2)
            self.assertEqual(len(fresh_server.app_state._conns), 0)


if __name__ == "__main__":
    unittest.main()
