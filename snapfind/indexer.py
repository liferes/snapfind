from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path
from typing import Any, Callable

from . import config, db
from .ocr import recognize as default_recognize

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp"}


def walk_images(folders: list[str]) -> list[Path]:
    found: list[Path] = []
    seen: set[str] = set()
    for folder in folders:
        root = Path(folder)
        if not root.is_dir():
            continue
        for dirpath, _, filenames in os.walk(root):
            for fname in filenames:
                p = Path(dirpath) / fname
                if p.suffix.lower() not in IMAGE_EXTS:
                    continue
                resolved = p.resolve()
                norm = os.path.normcase(str(resolved))
                if norm not in seen:
                    seen.add(norm)
                    found.append(resolved)
    found.sort(key=lambda p: str(p).lower())
    return found


def index(
    folders: list[str] | None = None,
    full: bool = False,
    ocr: Callable[[str], tuple[str, int, int]] | None = None,
    progress: Callable[[int, int, str], None] | None = None,
    conn: sqlite3.Connection | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    target_folders = folders if folders is not None else config.load()["folders"]
    ocr_fn = ocr or default_recognize
    owns_conn = conn is None
    active_conn = conn or db.connect()

    try:
        files = walk_images(target_folders)
        existing_rows = active_conn.execute("SELECT path, mtime, size FROM images").fetchall()
        existing_map = {
            os.path.normcase(os.path.realpath(str(r["path"]))): (
                str(r["path"]),
                float(r["mtime"]),
                int(r["size"]),
            )
            for r in existing_rows
        }

        added = 0
        updated = 0
        skipped = 0
        failed = 0
        total = len(files)
        existing_paths: set[str] = set()

        for idx, file_path in enumerate(files, start=1):
            path_str = str(file_path)
            existing_paths.add(path_str)
            norm = os.path.normcase(os.path.realpath(path_str))
            stat = file_path.stat()
            mtime = float(stat.st_mtime)
            size = int(stat.st_size)

            prev = existing_map.get(norm)
            if (
                not full
                and prev is not None
                and abs(prev[1] - mtime) < 1e-6
                and prev[2] == size
            ):
                skipped += 1
                if progress is not None:
                    progress(idx, total, file_path.name)
                continue

            if progress is not None:
                progress(idx, total, file_path.name)

            try:
                text, width, height = ocr_fn(path_str)
                db.upsert(
                    active_conn,
                    path=path_str,
                    mtime=mtime,
                    size=size,
                    width=int(width),
                    height=int(height),
                    text=text,
                    error=None,
                )
                if prev is None:
                    added += 1
                else:
                    updated += 1
            except Exception as exc:
                failed += 1
                db.upsert(
                    active_conn,
                    path=path_str,
                    mtime=mtime,
                    size=size,
                    width=0,
                    height=0,
                    text="",
                    error=str(exc) or exc.__class__.__name__,
                )

        removed = db.delete_missing(active_conn, existing_paths, target_folders)
        return {
            "scanned": total,
            "added": added,
            "updated": updated,
            "skipped": skipped,
            "removed": removed,
            "failed": failed,
            "seconds": round(time.perf_counter() - t0, 2),
        }
    finally:
        if owns_conn:
            active_conn.close()
