from __future__ import annotations

import json
import mimetypes
import os
import subprocess
import threading
import webbrowser
from contextlib import closing
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from PIL import Image, ImageOps

from . import config, db, indexer

WEB_DIR = Path(__file__).resolve().parent / "web"


class AppState:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path
        self.lock = threading.Lock()
        self.indexing = False
        self.progress: dict[str, Any] | None = None
        self.last_summary: dict[str, Any] | None = None

    def start_reindex(self, full: bool = False) -> bool:
        with self.lock:
            if self.indexing:
                return False
            self.indexing = True
            self.progress = {"done": 0, "total": 0, "name": ""}

        def _worker() -> None:
            def _on_progress(done: int, total: int, name: str) -> None:
                with self.lock:
                    self.progress = {"done": done, "total": total, "name": name}

            try:
                with closing(db.connect(self.db_path)) as conn:
                    summary = indexer.index(full=full, progress=_on_progress, conn=conn)
                with self.lock:
                    self.last_summary = summary
            except Exception as exc:
                with self.lock:
                    self.last_summary = {"error": str(exc)}
            finally:
                with self.lock:
                    self.indexing = False

        t = threading.Thread(target=_worker, daemon=True, name="snapfind-indexer")
        t.start()
        return True


def _build_thumb(src: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode != "RGB":
            im = im.convert("RGB")
        im.thumbnail((480, 480), Image.Resampling.LANCZOS)
        tmp = dest.with_suffix(".tmp.jpg")
        im.save(tmp, format="JPEG", quality=82)
        tmp.replace(dest)
    return dest


def _make_handler(state: AppState):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, status: int, payload: Any) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, path: Path, content_type: str, cache_control: str = "no-store") -> None:
            try:
                data = path.read_bytes()
            except OSError:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "file not found"})
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", cache_control)
            self.end_headers()
            self.wfile.write(data)

        def _parse_id(self, query: dict[str, list[str]]) -> int | None:
            raw = query.get("id", [None])[0]
            if raw is None:
                return None
            try:
                val = int(raw)
                return val if val > 0 else None
            except ValueError:
                return None

        def _lookup_item(self, image_id: int | None) -> dict[str, Any] | None:
            if image_id is None:
                return None
            with closing(db.connect(state.db_path)) as conn:
                return db.get(conn, image_id)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if path == "/":
                self._send_file(WEB_DIR / "index.html", "text/html; charset=utf-8")
                return
            if path == "/app.css":
                self._send_file(WEB_DIR / "app.css", "text/css; charset=utf-8")
                return
            if path == "/app.js":
                self._send_file(WEB_DIR / "app.js", "application/javascript; charset=utf-8")
                return

            if path == "/api/search":
                q = qs.get("q", [""])[0]
                try:
                    limit = max(1, min(200, int(qs.get("limit", ["60"])[0])))
                except ValueError:
                    limit = 60
                with closing(db.connect(state.db_path)) as conn:
                    results = db.search(conn, q, limit=limit)
                    st = db.stats(conn)
                self._send_json(
                    HTTPStatus.OK,
                    {"query": q, "results": results, "total": st["total"]},
                )
                return

            if path == "/api/status":
                with closing(db.connect(state.db_path)) as conn:
                    st = db.stats(conn)
                cfg = config.load()
                with state.lock:
                    payload = {
                        "indexing": state.indexing,
                        "progress": state.progress,
                        "last_summary": state.last_summary,
                        "total": st["total"],
                        "failed": st["failed"],
                        "last_indexed_at": st["last_indexed_at"],
                        "folders": cfg["folders"],
                    }
                self._send_json(HTTPStatus.OK, payload)
                return

            if path == "/api/item":
                item = self._lookup_item(self._parse_id(qs))
                if item is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                    return
                item["name"] = os.path.basename(item["path"])
                self._send_json(HTTPStatus.OK, item)
                return

            if path == "/api/image":
                item = self._lookup_item(self._parse_id(qs))
                if item is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                    return
                img_path = Path(item["path"])
                if not img_path.is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "file missing"})
                    return
                ctype, _ = mimetypes.guess_type(str(img_path))
                self._send_file(
                    img_path,
                    ctype or "application/octet-stream",
                    cache_control="private, max-age=60",
                )
                return

            if path == "/api/thumb":
                item = self._lookup_item(self._parse_id(qs))
                if item is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                    return
                src = Path(item["path"])
                if not src.is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "file missing"})
                    return
                thumb_file = config.thumbs_dir() / f"{item['id']}-{int(item['mtime'])}.jpg"
                try:
                    if not thumb_file.is_file():
                        _build_thumb(src, thumb_file)
                    self._send_file(thumb_file, "image/jpeg", cache_control="private, max-age=3600")
                except Exception:
                    ctype, _ = mimetypes.guess_type(str(src))
                    self._send_file(src, ctype or "application/octet-stream")
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "unknown route"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if path == "/api/reindex":
                full = qs.get("full", ["0"])[0] in ("1", "true", "yes")
                started = state.start_reindex(full=full)
                self._send_json(HTTPStatus.OK, {"started": started})
                return

            if path == "/api/open":
                item = self._lookup_item(self._parse_id(qs))
                if item is None or not Path(item["path"]).is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                    return
                os.startfile(item["path"])
                self._send_json(HTTPStatus.OK, {"ok": True})
                return

            if path == "/api/reveal":
                item = self._lookup_item(self._parse_id(qs))
                if item is None or not Path(item["path"]).is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                    return
                subprocess.Popen(["explorer", "/select,", os.path.normpath(item["path"])])
                self._send_json(HTTPStatus.OK, {"ok": True})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "unknown route"})

    return Handler


def create_server(
    port: int = 8765,
    start_index: bool = False,
    db_path: Path | None = None,
) -> ThreadingHTTPServer:
    state = AppState(db_path=db_path)
    if start_index:
        state.start_reindex(full=False)
    return ThreadingHTTPServer(("127.0.0.1", port), _make_handler(state))


def serve(port: int = 8765, open_browser: bool = True) -> None:
    server = create_server(port=port, start_index=True)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"
    print(f"snapfind ui listening on {url} (Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
