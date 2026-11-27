from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def data_dir() -> Path:
    """Return the snapfind local data directory (outside OneDrive)."""
    override = os.environ.get("SNAPFIND_HOME")
    if override:
        return Path(override).expanduser().resolve()
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "snapfind"
    return Path.home() / "AppData" / "Local" / "snapfind"


def config_path() -> Path:
    return data_dir() / "config.json"


def thumbs_dir() -> Path:
    return data_dir() / "thumbs"


def db_path() -> Path:
    return data_dir() / "index.db"


def default_folders() -> list[str]:
    """Return the first existing Windows Screenshots folder."""
    candidates: list[Path] = []
    onedrive = os.environ.get("OneDrive")
    if onedrive:
        candidates.append(Path(onedrive) / "Pictures" / "Screenshots")
    userprofile = os.environ.get("USERPROFILE")
    if userprofile:
        candidates.append(Path(userprofile) / "Pictures" / "Screenshots")
    candidates.append(Path.home() / "OneDrive" / "Pictures" / "Screenshots")
    candidates.append(Path.home() / "Pictures" / "Screenshots")

    seen: set[str] = set()
    for cand in candidates:
        key = os.path.normcase(os.path.abspath(str(cand)))
        if key in seen:
            continue
        seen.add(key)
        if cand.is_dir():
            return [str(cand.resolve())]
    return []


def load() -> dict[str, Any]:
    path = config_path()
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            folders = raw.get("folders")
            if isinstance(folders, list):
                return {"folders": [str(f) for f in folders if isinstance(f, str)]}
        except (OSError, json.JSONDecodeError):
            pass
    return {"folders": default_folders()}


def save(cfg: dict[str, Any]) -> None:
    d = data_dir()
    d.mkdir(parents=True, exist_ok=True)
    payload = {"folders": [str(f) for f in cfg.get("folders", [])]}
    config_path().write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def add_folder(folder: str) -> tuple[dict[str, Any], bool]:
    resolved = Path(folder).expanduser().resolve()
    if not resolved.is_dir():
        raise FileNotFoundError(f"Folder not found: {resolved}")
    cfg = load()
    folders: list[str] = cfg["folders"]
    target_norm = os.path.normcase(str(resolved))
    if any(os.path.normcase(os.path.abspath(f)) == target_norm for f in folders):
        return cfg, False
    folders.append(str(resolved))
    save(cfg)
    return cfg, True


def remove_folder(folder: str) -> tuple[dict[str, Any], bool]:
    resolved = Path(folder).expanduser().resolve()
    target_norm = os.path.normcase(str(resolved))
    raw_norm = os.path.normcase(folder)
    cfg = load()
    before = cfg["folders"]
    after = [
        f
        for f in before
        if os.path.normcase(os.path.abspath(f)) != target_norm
        and os.path.normcase(f) != raw_norm
    ]
    if len(after) == len(before):
        return cfg, False
    cfg["folders"] = after
    save(cfg)
    return cfg, True
