from __future__ import annotations

import os
import threading
import time
from typing import Any, Callable

from . import config
from .indexer import IMAGE_EXTS


def scan_snapshot(folders: list[str]) -> dict[str, tuple[int, int]]:
    """Return {norm_real_path: (mtime_ns, size)} for all images in folders."""
    snapshot: dict[str, tuple[int, int]] = {}
    for folder in folders:
        if not folder or not os.path.isdir(folder):
            continue
        stack = [folder]
        while stack:
            current_dir = stack.pop()
            try:
                with os.scandir(current_dir) as it:
                    for entry in it:
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                stack.append(entry.path)
                            elif entry.is_file(follow_symlinks=True):
                                ext = os.path.splitext(entry.name)[1].lower()
                                if ext not in IMAGE_EXTS:
                                    continue
                                st = entry.stat()
                                norm = os.path.normcase(os.path.realpath(entry.path))
                                snapshot[norm] = (int(st.st_mtime_ns), int(st.st_size))
                        except OSError:
                            continue
            except OSError:
                continue
    return snapshot


class FolderWatcher:
    def __init__(
        self,
        on_change: Callable[[], Any],
        folders_fn: Callable[[], list[str]] | None = None,
        poll_interval: float = 1.5,
        debounce: float = 0.5,
        stop_event: threading.Event | None = None,
    ) -> None:
        self.on_change = on_change
        self.folders_fn = folders_fn or (lambda: config.load()["folders"])
        self.poll_interval = max(0.05, float(poll_interval))
        self.debounce = max(0.0, float(debounce))
        self.stop_event = stop_event or threading.Event()
        self._thread: threading.Thread | None = None
        self._snapshot: dict[str, tuple[int, int]] | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.running:
            return
        self._snapshot = scan_snapshot(self.folders_fn())
        self._thread = threading.Thread(
            target=self._run,
            daemon=True,
            name="snapfind-watcher",
        )
        self._thread.start()

    def _run(self) -> None:
        if self._snapshot is None:
            self._snapshot = scan_snapshot(self.folders_fn())

        pending_since: float | None = None
        pending_snap: dict[str, tuple[int, int]] | None = None

        while not self.stop_event.is_set():
            wait_for = (
                min(self.poll_interval, max(0.05, self.debounce))
                if pending_since is not None
                else self.poll_interval
            )
            if self.stop_event.wait(wait_for):
                break

            try:
                current = scan_snapshot(self.folders_fn())
            except Exception:
                continue

            if current != self._snapshot:
                now = time.monotonic()
                if pending_since is None or current != pending_snap:
                    pending_since = now
                    pending_snap = current
                if now - pending_since >= self.debounce:
                    try:
                        accepted = self.on_change()
                    except Exception:
                        accepted = True
                    if accepted is not False:
                        self._snapshot = current
                        pending_since = None
                        pending_snap = None
            else:
                pending_since = None
                pending_snap = None

    def stop(self, timeout: float = 2.0) -> None:
        self.stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout)
