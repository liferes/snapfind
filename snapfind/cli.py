from __future__ import annotations

import argparse
import os
import sys
from contextlib import closing
from datetime import datetime
from typing import Sequence

from . import __version__, config, db, indexer, server, tray


def _highlight_ansi(snippet: str, matches: list[list[int]], use_color: bool) -> str:
    if not use_color or not matches:
        return snippet
    out: list[str] = []
    pos = 0
    for start, end in matches:
        if start > pos:
            out.append(snippet[pos:start])
        out.append("\033[1;33m" + snippet[start:end] + "\033[0m")
        pos = end
    if pos < len(snippet):
        out.append(snippet[pos:])
    return "".join(out)


def _fmt_time(ts: float | None) -> str:
    if ts is None:
        return "never"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def _cmd_index(args: argparse.Namespace) -> int:
    folders = [args.folder] if args.folder else None
    is_tty = sys.stdout.isatty()

    def _progress(done: int, total: int, name: str) -> None:
        if is_tty:
            line = f"\r[{done}/{total}] {name[:48]:<48}"
            sys.stdout.write(line)
            sys.stdout.flush()

    summary = indexer.index(folders=folders, full=args.full, progress=_progress if is_tty else None)
    if is_tty and summary["scanned"] > 0:
        sys.stdout.write("\r" + (" " * 70) + "\r")
        sys.stdout.flush()

    print(
        f"indexed {summary['scanned']} files in {summary['seconds']}s "
        f"(+{summary['added']} added, {summary['updated']} updated, "
        f"{summary['skipped']} skipped, {summary['removed']} removed, "
        f"{summary['failed']} failed)"
    )
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    query = " ".join(args.query).strip()
    if not query:
        print("Provide a search query.", file=sys.stderr)
        return 1

    with closing(db.connect()) as conn:
        results = db.search(conn, query, limit=args.limit)

    if not results:
        print(f'No matches for "{query}".')
        return 0

    use_color = sys.stdout.isatty()
    for idx, item in enumerate(results, start=1):
        date_str = _fmt_time(item["mtime"])
        path_str = f"\033[2m{item['path']}\033[0m" if use_color else item["path"]
        print(f"{idx}. {item['name']}  ({date_str})")
        print(f"   {path_str}")
        if item["snippet"]:
            hl = _highlight_ansi(item["snippet"], item["matches"], use_color)
            print(f"   {hl}")

    if args.open is not None:
        if args.open < 1 or args.open > len(results):
            print(f"--open must be between 1 and {len(results)}.", file=sys.stderr)
            return 1
        os.startfile(results[args.open - 1]["path"])
    return 0


def _cmd_ui(args: argparse.Namespace) -> int:
    server.serve(port=args.port, open_browser=not args.no_browser)
    return 0


def _cmd_tray(args: argparse.Namespace) -> int:
    return tray.run_tray(port=args.port, open_browser=args.open)


def _cmd_folders(_args: argparse.Namespace) -> int:
    cfg = config.load()
    if not cfg["folders"]:
        print("No folders configured. Run: snapfind add-folder <PATH>")
        return 0
    for folder in cfg["folders"]:
        exists = "ok" if os.path.isdir(folder) else "missing"
        print(f"- {folder} [{exists}]")
    return 0


def _cmd_add_folder(args: argparse.Namespace) -> int:
    try:
        cfg, added = config.add_folder(args.path)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if added:
        print(f"Added: {cfg['folders'][-1]}")
    else:
        print("Folder already configured.")
    return 0


def _cmd_remove_folder(args: argparse.Namespace) -> int:
    _, removed = config.remove_folder(args.path)
    if removed:
        print(f"Removed: {args.path}")
        return 0
    print(f"Folder not found in config: {args.path}", file=sys.stderr)
    return 1


def _cmd_stats(_args: argparse.Namespace) -> int:
    with closing(db.connect()) as conn:
        st = db.stats(conn)
    cfg = config.load()
    print(f"screenshots: {st['total']} ({st['failed']} failed)")
    print(f"text chars:  {st['chars']}")
    print(f"last index:  {_fmt_time(st['last_indexed_at'])}")
    print(f"data dir:    {config.data_dir()}")
    print("folders:")
    for folder in cfg["folders"]:
        print(f"  - {folder}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="snapfind",
        description="Search text inside your Windows screenshots offline.",
    )
    parser.add_argument("--version", action="version", version=f"snapfind {__version__}")

    sub = parser.add_subparsers(dest="command")

    p_index = sub.add_parser("index", help="Scan folders and OCR new or changed screenshots")
    p_index.add_argument("--full", action="store_true", help="Re-OCR all files even if unchanged")
    p_index.add_argument("--folder", help="Index a specific folder path")
    p_index.set_defaults(func=_cmd_index)

    p_search = sub.add_parser("search", help="Search indexed screenshot text")
    p_search.add_argument("query", nargs="+", help="Search terms")
    p_search.add_argument("-n", "--limit", type=int, default=10, help="Max results (default 10)")
    p_search.add_argument("--open", type=int, metavar="N", help="Open result #N with default viewer")
    p_search.set_defaults(func=_cmd_search)

    p_ui = sub.add_parser(
        "ui",
        aliases=["web", "serve", "start", "server"],
        help="Start the local web UI",
    )
    p_ui.add_argument("--port", type=int, default=8765, help="Port to bind on 127.0.0.1 (default 8765)")
    p_ui.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    p_ui.set_defaults(func=_cmd_ui)

    p_tray = sub.add_parser("tray", help="Run background watcher and UI in the system tray")
    p_tray.add_argument("--port", type=int, default=8765, help="Port to bind on 127.0.0.1 (default 8765)")
    p_tray.add_argument("--open", action="store_true", help="Open browser on launch")
    p_tray.set_defaults(func=_cmd_tray)

    p_folders = sub.add_parser("folders", help="List indexed folders")
    p_folders.set_defaults(func=_cmd_folders)

    p_add = sub.add_parser("add-folder", help="Add a folder to watch and index")
    p_add.add_argument("path", help="Folder path")
    p_add.set_defaults(func=_cmd_add_folder)

    p_rm = sub.add_parser("remove-folder", help="Remove a folder from config")
    p_rm.add_argument("path", help="Folder path")
    p_rm.set_defaults(func=_cmd_remove_folder)

    p_stats = sub.add_parser("stats", help="Show index stats and data directory")
    p_stats.set_defaults(func=_cmd_stats)

    return parser


_KNOWN_COMMANDS = {
    "index",
    "search",
    "ui",
    "web",
    "serve",
    "start",
    "server",
    "tray",
    "folders",
    "add-folder",
    "remove-folder",
    "stats",
}


def main(argv: Sequence[str] | None = None) -> int:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    if raw_args and not raw_args[0].startswith("-") and raw_args[0] not in _KNOWN_COMMANDS:
        raw_args = ["search", *raw_args]
    parser = build_parser()
    args = parser.parse_args(raw_args)
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    try:
        return int(args.func(args))
    except config.ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
