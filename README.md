# snapfind

Offline screenshot search for Windows. Runs Windows' built-in OCR over your screenshots, indexes the text in SQLite FTS5, and lets you search from the terminal or a local browser UI.

100% offline. No API keys, no cloud, nothing leaves your PC.

## Requirements

- Windows 10 or 11 with a Windows OCR language pack installed (`en-US` is the default)
- Python 3.10+ (tested on Python 3.12)

## Install

```cmd
py -3.12 -m pip install --user -e .
```

Or just run `snapfind.bat` from this folder (works even if your Python Scripts directory isn't on `PATH`).

## Usage

```cmd
snapfind.bat index                  # scan and OCR new or changed screenshots
snapfind.bat index --full           # re-OCR everything
snapfind.bat search rx 6600         # search indexed text
snapfind.bat search error -n 5 --open 1
snapfind.bat ui                     # start local web UI on http://127.0.0.1:8765
snapfind.bat folders                # list watched folders
snapfind.bat add-folder D:\Shots    # add another folder
snapfind.bat remove-folder D:\Shots # remove a folder
snapfind.bat stats                  # show index count and data dir
```

## Where data lives

- Index (`index.db`), config (`config.json`), and thumbnails live in `%LOCALAPPDATA%\snapfind` (kept out of OneDrive).
- By default it watches `%OneDrive%\Pictures\Screenshots` (or `%USERPROFILE%\Pictures\Screenshots`).
- The web UI binds to `127.0.0.1` only.
- On 134 real screenshots, initial indexing took ~48s with 0 failures; after that, unchanged files are skipped.
