from __future__ import annotations

import os
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from . import config

# Largest value SQLite can bind as an INTEGER; larger Python ints raise OverflowError.
SQLITE_MAX_INT = 2**63 - 1


def connect(
    path: Path | None = None,
    *,
    init: bool = True,
    timeout: float = 10.0,
) -> sqlite3.Connection:
    db_file = path or config.db_path()
    db_file.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_file), timeout=timeout, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=5000")
    if init:
        init_schema(conn)
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT UNIQUE NOT NULL,
            mtime REAL NOT NULL,
            size INTEGER NOT NULL,
            width INTEGER NOT NULL DEFAULT 0,
            height INTEGER NOT NULL DEFAULT 0,
            text TEXT NOT NULL DEFAULT '',
            error TEXT,
            indexed_at REAL NOT NULL
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS images_fts USING fts5(
            text,
            tokenize='trigram'
        );
        """
    )
    conn.commit()


def get(conn: sqlite3.Connection, image_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone()
    return dict(row) if row is not None else None


def get_by_path(conn: sqlite3.Connection, path: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM images WHERE path = ?", (path,)).fetchone()
    return dict(row) if row is not None else None


def upsert(
    conn: sqlite3.Connection,
    path: str,
    mtime: float,
    size: int,
    width: int,
    height: int,
    text: str,
    error: str | None = None,
    indexed_at: float | None = None,
) -> int:
    now = time.time() if indexed_at is None else indexed_at
    existing = conn.execute("SELECT id FROM images WHERE path = ?", (path,)).fetchone()
    if existing is not None:
        image_id = int(existing["id"])
        conn.execute(
            """
            UPDATE images
               SET mtime = ?, size = ?, width = ?, height = ?,
                   text = ?, error = ?, indexed_at = ?
             WHERE id = ?
            """,
            (mtime, size, width, height, text, error, now, image_id),
        )
        conn.execute("DELETE FROM images_fts WHERE rowid = ?", (image_id,))
        conn.execute("INSERT INTO images_fts(rowid, text) VALUES (?, ?)", (image_id, text))
    else:
        cur = conn.execute(
            """
            INSERT INTO images (path, mtime, size, width, height, text, error, indexed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (path, mtime, size, width, height, text, error, now),
        )
        image_id = int(cur.lastrowid)
        conn.execute("INSERT INTO images_fts(rowid, text) VALUES (?, ?)", (image_id, text))
    conn.commit()
    return image_id


def _norm_real(p: str) -> str:
    return os.path.normcase(os.path.realpath(p))


def _is_under(file_path: str, folder: str) -> bool:
    fp = _norm_real(file_path)
    fd = _norm_real(folder)
    try:
        return os.path.commonpath([fp, fd]) == fd
    except ValueError:
        return False


def delete_missing(
    conn: sqlite3.Connection,
    existing_paths: set[str],
    folders: list[str],
) -> int:
    if not folders:
        return 0
    existing_norm = {_norm_real(p) for p in existing_paths}
    rows = conn.execute("SELECT id, path FROM images").fetchall()
    to_delete: list[int] = []
    for row in rows:
        p = str(row["path"])
        if any(_is_under(p, f) for f in folders):
            if _norm_real(p) not in existing_norm:
                to_delete.append(int(row["id"]))
    if not to_delete:
        return 0
    for image_id in to_delete:
        conn.execute("DELETE FROM images_fts WHERE rowid = ?", (image_id,))
        conn.execute("DELETE FROM images WHERE id = ?", (image_id,))
    conn.commit()
    return len(to_delete)


def stats(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN error IS NOT NULL AND error != '' THEN 1 ELSE 0 END) AS failed,
               SUM(LENGTH(text)) AS chars,
               MAX(indexed_at) AS last_indexed_at
          FROM images
        """
    ).fetchone()
    return {
        "total": int(row["total"] or 0),
        "failed": int(row["failed"] or 0),
        "chars": int(row["chars"] or 0),
        "last_indexed_at": float(row["last_indexed_at"]) if row["last_indexed_at"] is not None else None,
    }


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def find_match_ranges(text: str, terms: list[str]) -> list[list[int]]:
    if not text or not terms:
        return []
    pattern = re.compile("|".join(re.escape(t) for t in terms), re.IGNORECASE)
    raw = [[m.start(), m.end()] for m in pattern.finditer(text)]
    if not raw:
        return []
    merged: list[list[int]] = [raw[0]]
    for start, end in raw[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def build_snippet(text: str, terms: list[str], max_len: int = 80) -> tuple[str, list[list[int]]]:
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return "", []
    if not terms:
        snippet = clean[:max_len] + ("..." if len(clean) > max_len else "")
        return snippet, []

    ranges = find_match_ranges(clean, terms)
    if not ranges:
        snippet = clean[:max_len] + ("..." if len(clean) > max_len else "")
        return snippet, []

    first_start = ranges[0][0]
    win_start = max(0, first_start - 24)
    win_end = min(len(clean), win_start + max_len)
    if win_end - win_start < max_len and win_start > 0:
        win_start = max(0, win_end - max_len)

    prefix = "..." if win_start > 0 else ""
    suffix = "..." if win_end < len(clean) else ""
    body = clean[win_start:win_end]
    snippet = f"{prefix}{body}{suffix}"

    offset = len(prefix) - win_start
    rel_ranges: list[list[int]] = []
    for s, e in ranges:
        cs = max(s, win_start)
        ce = min(e, win_end)
        if cs < ce:
            rel_ranges.append([cs + offset, ce + offset])
    return snippet, rel_ranges


def _folder_prefixes(folder: str) -> list[str]:
    candidates = [os.path.abspath(folder)]
    if os.path.exists(folder):
        real = os.path.realpath(folder)
        if os.path.normcase(real) != os.path.normcase(candidates[0]):
            candidates.append(real)
    prefixes: list[str] = []
    for cand in candidates:
        cleaned = cand.rstrip("\\/")
        prefixes.append((cleaned + os.sep) if cleaned else os.sep)
    return prefixes


def search_page(
    conn: sqlite3.Connection,
    q: str,
    limit: int = 60,
    offset: int = 0,
    since: float | None = None,
    folder: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    limit = min(max(1, int(limit)), SQLITE_MAX_INT)
    offset = min(max(0, int(offset)), SQLITE_MAX_INT)
    q = q.replace("\x00", "")
    if folder:
        folder = folder.replace("\x00", "")
    # Drop repeats: every term is ANDed into the FTS expression, and a long run
    # of identical terms makes bm25 ordering take seconds per request.
    terms = list(dict.fromkeys(t for t in q.strip().split() if t))

    extra_clauses: list[str] = []
    extra_params: list[Any] = []
    if since is not None:
        extra_clauses.append("i.mtime >= ?")
        extra_params.append(float(since))
    if folder:
        prefixes = _folder_prefixes(folder)
        if len(prefixes) == 1:
            extra_clauses.append("LOWER(i.path) LIKE LOWER(?) ESCAPE '\\'")
            extra_params.append(f"{_escape_like(prefixes[0])}%")
        else:
            extra_clauses.append(
                "(" + " OR ".join("LOWER(i.path) LIKE LOWER(?) ESCAPE '\\'" for _ in prefixes) + ")"
            )
            extra_params.extend(f"{_escape_like(p)}%" for p in prefixes)

    if not terms:
        where_sql = f"WHERE {' AND '.join(extra_clauses)}" if extra_clauses else ""
        match_total = int(
            conn.execute(f"SELECT COUNT(*) FROM images i {where_sql}", extra_params).fetchone()[0] or 0
        )
        rows = conn.execute(
            f"""
            SELECT i.id, i.path, i.mtime, i.width, i.height, i.text
              FROM images i
              {where_sql}
             ORDER BY i.mtime DESC
             LIMIT ? OFFSET ?
            """,
            [*extra_params, limit, offset],
        ).fetchall()
        results: list[dict[str, Any]] = []
        for row in rows:
            snippet, matches = build_snippet(str(row["text"] or ""), [])
            results.append(
                {
                    "id": int(row["id"]),
                    "path": str(row["path"]),
                    "name": os.path.basename(str(row["path"])),
                    "mtime": float(row["mtime"]),
                    "width": int(row["width"]),
                    "height": int(row["height"]),
                    "snippet": snippet,
                    "matches": matches,
                }
            )
        return results, match_total

    fts_terms = [t for t in terms if len(t) >= 3]
    short_terms = [t for t in terms if len(t) < 3]

    params: list[Any] = []
    if fts_terms:
        fts_query = " AND ".join('"' + t.replace('"', '""') + '"' for t in fts_terms)
        where_parts = ["images_fts MATCH ?"]
        params.append(fts_query)
        for st in short_terms:
            where_parts.append("i.text LIKE ? ESCAPE '\\'")
            params.append(f"%{_escape_like(st)}%")
        where_parts.extend(extra_clauses)
        params.extend(extra_params)
        where_sql = f"FROM images_fts f JOIN images i ON i.id = f.rowid WHERE {' AND '.join(where_parts)}"
        count_sql = f"SELECT COUNT(*) {where_sql}"
        match_total = int(conn.execute(count_sql, params).fetchone()[0] or 0)
        sql = (
            f"SELECT i.id, i.path, i.mtime, i.width, i.height, i.text {where_sql} "
            "ORDER BY bm25(images_fts), i.mtime DESC LIMIT ? OFFSET ?"
        )
    else:
        clauses = ["i.text LIKE ? ESCAPE '\\'" for _ in short_terms]
        params.extend(f"%{_escape_like(st)}%" for st in short_terms)
        clauses.extend(extra_clauses)
        params.extend(extra_params)
        where_sql = f"FROM images i WHERE {' AND '.join(clauses)}"
        count_sql = f"SELECT COUNT(*) {where_sql}"
        match_total = int(conn.execute(count_sql, params).fetchone()[0] or 0)
        sql = (
            f"SELECT i.id, i.path, i.mtime, i.width, i.height, i.text {where_sql} "
            "ORDER BY i.mtime DESC LIMIT ? OFFSET ?"
        )

    rows = conn.execute(sql, [*params, limit, offset]).fetchall()
    results = []
    for row in rows:
        text = str(row["text"] or "")
        snippet, matches = build_snippet(text, terms)
        results.append(
            {
                "id": int(row["id"]),
                "path": str(row["path"]),
                "name": os.path.basename(str(row["path"])),
                "mtime": float(row["mtime"]),
                "width": int(row["width"]),
                "height": int(row["height"]),
                "snippet": snippet,
                "matches": matches,
            }
        )
    return results, match_total


def search(
    conn: sqlite3.Connection,
    q: str,
    limit: int = 50,
    offset: int = 0,
    since: float | None = None,
    folder: str | None = None,
) -> list[dict[str, Any]]:
    results, _ = search_page(conn, q, limit=limit, offset=offset, since=since, folder=folder)
    return results
