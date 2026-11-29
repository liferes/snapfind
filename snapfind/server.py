from __future__ import annotations

import json
import mimetypes
import os
import sqlite3
import subprocess
import tempfile
import threading
import time
import urllib.request
import webbrowser
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from PIL import Image, ImageOps

from . import __version__, clipboard, config, db, extract, indexer
from .watcher import FolderWatcher

WEB_DIR = Path(__file__).resolve().parent / "web"
STATIC_ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/fonts/geist.woff2": ("fonts/geist.woff2", "font/woff2"),
    "/fonts/geist-mono.woff2": ("fonts/geist-mono.woff2", "font/woff2"),
}


class AppState:
    def __init__(self, db_path: Path | None = None, port: int = 0) -> None:
        self.db_path = db_path
        self.port = port
        self.lock = threading.Lock()
        self.cond = threading.Condition(self.lock)
        self.stop_event = threading.Event()
        self.indexing = False
        self.watching = False
        self.revision = 0
        self.progress: dict[str, Any] | None = None
        self.last_summary: dict[str, Any] | None = None

        self._local = threading.local()
        self._conns: set[sqlite3.Connection] = set()
        self._idle: list[sqlite3.Connection] = []
        self._max_idle = 4
        self._schema_initialized = False
        self._asset_cache: dict[Path, tuple[int, int, bytes, str]] = {}
        self._thumb_executor = ThreadPoolExecutor(
            max_workers=2,
            thread_name_prefix="snapfind-thumb",
        )
        self._thumb_futures: dict[str, Future[Path]] = {}
        self._watcher: FolderWatcher | None = None
        self._indexer_thread: threading.Thread | None = None
        self._closed = False

    def _ensure_schema_locked(self) -> bool:
        need_init = not self._schema_initialized
        if need_init:
            self._schema_initialized = True
        return need_init

    def get_conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            with self.lock:
                if conn in self._conns and not self._closed:
                    return conn
        with self.lock:
            if self._closed:
                raise RuntimeError("AppState is closed")
            if self._idle:
                conn = self._idle.pop()
            else:
                need_init = self._ensure_schema_locked()
                conn = db.connect(self.db_path, init=need_init)
                self._conns.add(conn)
        self._local.conn = conn
        return conn

    def release_conn(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            return
        self._local.conn = None
        close_now = False
        with self.lock:
            if conn in self._conns:
                if not self._closed and len(self._idle) < self._max_idle:
                    self._idle.append(conn)
                else:
                    self._conns.discard(conn)
                    close_now = True
        if close_now:
            try:
                conn.close()
            except Exception:
                pass

    def get_static_asset(self, filename: str) -> tuple[bytes, str] | None:
        path = WEB_DIR / filename
        try:
            st = path.stat()
        except OSError:
            return None
        key_meta = (int(st.st_mtime_ns), int(st.st_size))
        with self.lock:
            cached = self._asset_cache.get(path)
            if cached is not None and (cached[0], cached[1]) == key_meta:
                return cached[2], cached[3]
        try:
            data = path.read_bytes()
        except OSError:
            return None
        etag = f'"{key_meta[0]:x}-{key_meta[1]:x}"'
        with self.lock:
            self._asset_cache[path] = (key_meta[0], key_meta[1], data, etag)
        return data, etag

    def _clear_thumb_future(self, key: str, fut: Future[Path]) -> None:
        with self.lock:
            if self._thumb_futures.get(key) is fut:
                self._thumb_futures.pop(key, None)

    def get_or_build_thumb(self, item: dict[str, Any]) -> Path:
        src = Path(item["path"])
        key = f"{item['id']}-{int(item['mtime'])}"
        thumb_file = config.thumbs_dir() / f"{key}.jpg"
        if thumb_file.is_file():
            return thumb_file

        created = False
        with self.lock:
            if thumb_file.is_file():
                return thumb_file
            if self._closed:
                raise RuntimeError("AppState is closed")
            fut = self._thumb_futures.get(key)
            if fut is None:
                fut = self._thumb_executor.submit(_build_thumb, src, thumb_file)
                self._thumb_futures[key] = fut
                created = True

        if created:
            # Outside the lock: add_done_callback runs the callback inline when
            # the future has already finished, and the callback takes self.lock.
            fut.add_done_callback(lambda done_fut: self._clear_thumb_future(key, done_fut))

        return fut.result()

    def start_watching(
        self,
        poll_interval: float = 1.5,
        debounce: float = 0.5,
    ) -> None:
        with self.lock:
            if self._closed or self._watcher is not None:
                return
            watcher = FolderWatcher(
                on_change=lambda: self.start_reindex(full=False),
                poll_interval=poll_interval,
                debounce=debounce,
                stop_event=self.stop_event,
            )
            self._watcher = watcher
            self.watching = True
            self.cond.notify_all()
        watcher.start()

    def start_reindex(self, full: bool = False) -> bool:
        with self.lock:
            if self._closed or self.indexing:
                return False
            self.indexing = True
            self.progress = {"done": 0, "total": 0, "name": ""}
            self.cond.notify_all()

        def _worker() -> None:
            def _on_progress(done: int, total: int, name: str) -> None:
                with self.lock:
                    self.progress = {"done": done, "total": total, "name": name}
                    self.cond.notify_all()

            conn: sqlite3.Connection | None = None
            try:
                with self.lock:
                    if self._closed:
                        return
                    need_init = self._ensure_schema_locked()
                    conn = db.connect(self.db_path, init=need_init)
                    self._conns.add(conn)
                summary = indexer.index(full=full, progress=_on_progress, conn=conn)
                with self.lock:
                    self.last_summary = summary
                    self.revision += 1
            except Exception as exc:
                with self.lock:
                    self.last_summary = {"error": str(exc)}
            finally:
                if conn is not None:
                    with self.lock:
                        self._conns.discard(conn)
                    try:
                        conn.close()
                    except Exception:
                        pass
                with self.lock:
                    self.indexing = False
                    self.cond.notify_all()

        t = threading.Thread(target=_worker, daemon=True, name="snapfind-indexer")
        with self.lock:
            self._indexer_thread = t
        t.start()
        return True

    def status_snapshot(self, include_folders: bool = True) -> dict[str, Any]:
        conn = self.get_conn()
        st = db.stats(conn)
        folders: list[str] | None = None
        config_error: str | None = None
        if include_folders:
            try:
                folders = config.load()["folders"]
            except config.ConfigError as exc:
                folders = []
                config_error = str(exc)
        with self.lock:
            payload: dict[str, Any] = {
                "version": __version__,
                "indexing": self.indexing,
                "progress": self.progress,
                "last_summary": self.last_summary,
                "total": st["total"],
                "failed": st["failed"],
                "last_indexed_at": st["last_indexed_at"],
                "revision": self.revision,
                "watching": self.watching,
            }
        if folders is not None:
            payload["folders"] = folders
        if config_error is not None:
            payload["config_error"] = config_error
        return payload

    def close(self) -> None:
        with self.lock:
            if self._closed:
                return
            self._closed = True
            self.watching = False
            self.stop_event.set()
            watcher = self._watcher
            self._watcher = None
            indexer_thread = self._indexer_thread
            self.cond.notify_all()

        if watcher is not None:
            watcher.stop(timeout=2.0)

        self._thumb_executor.shutdown(wait=True, cancel_futures=True)

        if indexer_thread is not None and indexer_thread.is_alive():
            indexer_thread.join(timeout=2.0)

        with self.lock:
            conns = list(self._conns)
            self._conns.clear()
            self._idle.clear()

        for conn in conns:
            try:
                conn.close()
            except Exception:
                pass


def _build_thumb(src: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(dest.parent),
        prefix=f"{dest.stem}-",
        suffix=".tmp.jpg",
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode != "RGB":
                im = im.convert("RGB")
            im.thumbnail((480, 480), Image.Resampling.LANCZOS)
            im.save(tmp_path, format="JPEG", quality=82)
        tmp_path.replace(dest)
        return dest
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _allowed_hosts(port: int) -> set[str]:
    hosts = {
        f"127.0.0.1:{port}",
        f"localhost:{port}",
        f"[::1]:{port}",
    }
    if port == 80:
        hosts.update({"127.0.0.1", "localhost", "[::1]"})
    return hosts


def _allowed_origins(port: int) -> set[str]:
    origins = {
        f"http://127.0.0.1:{port}",
        f"http://localhost:{port}",
        f"http://[::1]:{port}",
    }
    if port == 80:
        origins.update({"http://127.0.0.1", "http://localhost", "http://[::1]"})
    return origins


def _resolve_since(days: str, raw_since: str) -> float | None:
    if raw_since:
        try:
            val = float(raw_since)
            if val > 0:
                return val
        except ValueError:
            pass
    if days == "today":
        return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    if days in ("7", "30"):
        return time.time() - int(days) * 86400
    return None


def _etag_matches(header_value: str | None, etag: str) -> bool:
    if not header_value:
        return False
    for raw_token in header_value.split(","):
        token = raw_token.strip()
        if token == "*" or token == etag or token == f"W/{etag}":
            return True
    return False


def _make_handler(state: AppState):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def finish(self) -> None:
            try:
                state.release_conn()
            finally:
                super().finish()

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _validate_host(self) -> bool:
            host = (self.headers.get("Host") or "").strip().lower()
            if host not in _allowed_hosts(state.port):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden host"})
                return False
            return True

        def _validate_csrf_post(self) -> bool:
            sec_fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
            if sec_fetch_site and sec_fetch_site not in {"same-origin", "none"}:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "cross-site request rejected"})
                return False

            allowed = _allowed_origins(state.port)
            origin = self.headers.get("Origin")
            if origin is not None:
                norm_origin = origin.strip().lower()
                if norm_origin == "null" or norm_origin not in allowed:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden origin"})
                    return False
                return True

            referer = (self.headers.get("Referer") or "").strip()
            if not referer:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "missing origin or referer"})
                return False
            parsed = urlparse(referer)
            ref_origin = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"
            if ref_origin not in allowed:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden referer"})
                return False
            return True

        def _send_json(self, status: int, payload: Any) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_static(self, filename: str, content_type: str) -> None:
            asset = state.get_static_asset(filename)
            if asset is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "file not found"})
                return
            data, etag = asset
            if _etag_matches(self.headers.get("If-None-Match"), etag):
                self.send_response(HTTPStatus.NOT_MODIFIED)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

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
            except ValueError:
                return None
            return val if 0 < val <= db.SQLITE_MAX_INT else None

        def _lookup_item(self, image_id: int | None) -> dict[str, Any] | None:
            if image_id is None:
                return None
            return db.get(state.get_conn(), image_id)

        def _handle_events(self) -> None:
            self.close_connection = True
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()

            try:
                initial = state.status_snapshot(include_folders=False)
                last_rev = int(initial["revision"])
                last_indexing = bool(initial["indexing"])
                last_progress = initial["progress"]
                last_watching = bool(initial["watching"])

                self.wfile.write(
                    f"event: status\ndata: {json.dumps(initial)}\n\n".encode("utf-8")
                )
                self.wfile.flush()

                while not state.stop_event.is_set():
                    with state.cond:
                        changed = state.cond.wait_for(
                            lambda: (
                                state.stop_event.is_set()
                                or state.revision != last_rev
                                or state.indexing != last_indexing
                                or state.progress != last_progress
                                or state.watching != last_watching
                            ),
                            timeout=15.0,
                        )
                    if state.stop_event.is_set():
                        break
                    if changed:
                        snap = state.status_snapshot(include_folders=False)
                        event_name = "update" if snap["revision"] != last_rev else "status"
                        last_rev = int(snap["revision"])
                        last_indexing = bool(snap["indexing"])
                        last_progress = snap["progress"]
                        last_watching = bool(snap["watching"])
                        self.wfile.write(
                            f"event: {event_name}\ndata: {json.dumps(snap)}\n\n".encode("utf-8")
                        )
                        self.wfile.flush()
                    else:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                return

        def do_GET(self) -> None:
            if not self._validate_host():
                return

            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            static_entry = STATIC_ASSETS.get(path)
            if static_entry is not None:
                self._send_static(static_entry[0], static_entry[1])
                return

            if path == "/favicon.ico":
                self.send_response(HTTPStatus.NO_CONTENT)
                self.send_header("Content-Length", "0")
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                return

            if path == "/api/search":
                q = qs.get("q", [""])[0].replace("\x00", "")
                days = qs.get("days", [""])[0].replace("\x00", "").strip().lower()
                raw_since = qs.get("since", [""])[0].replace("\x00", "").strip()
                folder = qs.get("folder", [""])[0].replace("\x00", "").strip()
                since = _resolve_since(days, raw_since)
                try:
                    limit = max(1, min(200, int(qs.get("limit", ["60"])[0])))
                except ValueError:
                    limit = 60
                try:
                    offset = max(0, int(qs.get("offset", ["0"])[0]))
                except ValueError:
                    offset = 0
                conn = state.get_conn()
                try:
                    results, match_total = db.search_page(
                        conn,
                        q,
                        limit=limit,
                        offset=offset,
                        since=since,
                        folder=folder or None,
                    )
                    st = db.stats(conn)
                except (ValueError, sqlite3.Error):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid query"})
                    return
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "query": q,
                        "days": days,
                        "folder": folder,
                        "results": results,
                        "total": st["total"],
                        "match_total": match_total,
                        "limit": limit,
                        "offset": offset,
                        "has_more": (offset + len(results)) < match_total,
                    },
                )
                return

            if path == "/api/status":
                self._send_json(HTTPStatus.OK, state.status_snapshot(include_folders=True))
                return

            if path == "/api/events":
                self._handle_events()
                return

            if path == "/api/item":
                item = self._lookup_item(self._parse_id(qs))
                if item is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                    return
                item["name"] = os.path.basename(item["path"])
                item["entities"] = extract.extract_entities(str(item.get("text") or ""))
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
                try:
                    thumb_file = state.get_or_build_thumb(item)
                    self._send_file(thumb_file, "image/jpeg", cache_control="private, max-age=3600")
                except Exception:
                    ctype, _ = mimetypes.guess_type(str(src))
                    self._send_file(src, ctype or "application/octet-stream")
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "unknown route"})

        def _discard_body(self) -> None:
            """Consume the request body so a kept-alive connection stays in sync."""
            raw_length = self.headers.get("Content-Length")
            try:
                length = int(raw_length) if raw_length else 0
            except ValueError:
                self.close_connection = True
                return
            if self.headers.get("Transfer-Encoding"):
                self.close_connection = True
                return
            if length <= 0:
                return
            if length > 65536:
                self.close_connection = True
                return
            remaining = length
            while remaining > 0:
                chunk = self.rfile.read(min(remaining, 8192))
                if not chunk:
                    self.close_connection = True
                    return
                remaining -= len(chunk)

        def do_POST(self) -> None:
            self._discard_body()
            if not self._validate_host():
                return
            if not self._validate_csrf_post():
                return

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
                try:
                    os.startfile(item["path"])
                except OSError as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, {"ok": True})
                return

            if path == "/api/reveal":
                item = self._lookup_item(self._parse_id(qs))
                if item is None or not Path(item["path"]).is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                    return
                try:
                    subprocess.Popen(["explorer", "/select,", os.path.normpath(item["path"])])
                except OSError as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, {"ok": True})
                return

            if path == "/api/copy-image":
                item = self._lookup_item(self._parse_id(qs))
                if item is None or not Path(item["path"]).is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                    return
                try:
                    clipboard.copy_image(item["path"])
                except Exception as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, {"ok": True})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "unknown route"})

    return Handler


class SnapfindHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, server_address: tuple[str, int], handler_cls: type[BaseHTTPRequestHandler], state: AppState) -> None:
        self.app_state = state
        super().__init__(server_address, handler_cls)

    def server_close(self) -> None:
        try:
            self.app_state.close()
        finally:
            super().server_close()


def create_server(
    port: int = 8765,
    start_index: bool = False,
    db_path: Path | None = None,
    watch: bool = False,
    poll_interval: float = 1.5,
    debounce: float = 0.5,
) -> SnapfindHTTPServer:
    state = AppState(db_path=db_path)
    httpd = SnapfindHTTPServer(("127.0.0.1", port), _make_handler(state), state)
    state.port = httpd.server_address[1]
    if watch:
        state.start_watching(poll_interval=poll_interval, debounce=debounce)
    if start_index:
        state.start_reindex(full=False)
    return httpd


def is_running_on_port(port: int, timeout: float = 0.6) -> bool:
    if port <= 0:
        return False
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/status",
        headers={"Host": f"127.0.0.1:{port}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8"))
            return "total" in data and "revision" in data
    except Exception:
        return False


def serve(port: int = 8765, open_browser: bool = True, watch: bool = True) -> None:
    if port > 0 and is_running_on_port(port):
        url = f"http://127.0.0.1:{port}"
        print(f"snapfind ui is already running on {url}")
        if open_browser:
            webbrowser.open(url)
        return

    server = create_server(port=port, start_index=True, watch=watch)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"
    print(f"snapfind ui listening on {url} (Ctrl+C to stop)")
    timer: threading.Timer | None = None
    if open_browser:
        timer = threading.Timer(0.2, webbrowser.open, args=(url,))
        timer.daemon = True
        timer.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if timer is not None:
            timer.cancel()
        server.shutdown()
        server.server_close()
