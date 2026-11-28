# snapfind

Search text inside your Windows screenshots from the terminal or a local browser tab. It runs Windows' built-in OCR engine (`Windows.Media.Ocr`) over your screenshot folders and stores the extracted text in a SQLite FTS5 `trigram` index; if you type 1 or 2 characters, it drops down to a `LIKE` filter automatically.

Nothing goes over the network. No API keys, and nothing leaves your PC. All fonts (`Geist` and `Geist Mono`) are bundled locally in `snapfind/web/fonts/`.

![snapfind UI preview](docs/preview.png)

[Watch the 21s walkthrough demo (MP4)](docs/demo.mp4)

## What's in it

Windows handles the OCR locally for PNG, JPEG, BMP, GIF, TIFF, and WebP files. Once indexed, you get a 3-zone offline web UI (left Time and Folders sidebar, date-grouped contact sheet with Dark/Light themes and Comfortable/Compact density, and a docked right inspector plus full-screen lightbox) that watches your folders and pushes updates over Server-Sent Events (`/api/events`). Click any card to inspect extracted text, one-click `Copy image`, `Quick copy` extracted links, emails, paths, codes, UUIDs, or `IP:port` values, or jump straight to the file in Explorer.

For zero-terminal background use, launch the Windows system tray mode (`snapfind-tray.bat` or `snapfind tray`).

Because the UI exposes actions that open files or write to your clipboard, the server binds strictly to `127.0.0.1`. Every request must match the bound loopback `Host` header, and `POST` routes (`/api/open`, `/api/reveal`, `/api/reindex`, `/api/copy-image`) reject cross-site or missing `Origin`/`Referer` headers with `403`.

## Requirements

You need Windows 10 or 11 with a Windows OCR language pack installed (`en-US` is already there on most setups) and Python 3.10 or newer (tested on Python 3.12).

## Install

```cmd
git clone https://github.com/liferes/snapfind.git
cd snapfind
py -3.12 -m pip install --user -e .
```

If Python's `Scripts` folder isn't on your `PATH`, use `snapfind.bat` or `snapfind-tray.bat` from the repo root instead of `snapfind`.

## Commands

Run an initial scan, then search, open the web UI, or start the tray app:

```cmd
snapfind.bat index
snapfind.bat timeout
snapfind.bat search 502 -n 5 --open 1
snapfind.bat ui
snapfind-tray.bat
```

Pass `--full` to `index` if you want to re-OCR files that haven't changed. Other commands:

- `snapfind.bat ui` (aliases: `web`, `serve`, `start`, `server`) starts or opens the local web UI on `127.0.0.1:8765`.
- `snapfind.bat tray` runs the background folder watcher and server in the Windows system tray.
- `snapfind.bat folders` lists watched folders; `add-folder <PATH>` and `remove-folder <PATH>` change them.
- `snapfind.bat stats` prints indexed file counts, character total, and where your database lives.

### Web UI shortcuts

| Key | Action |
| --- | --- |
| `/` | Focus search box |
| `?` | Open 0.2.0 changelog and shortcuts |
| `ArrowLeft` / `ArrowRight` / `ArrowUp` / `ArrowDown` | Move across cards |
| `Enter` | Open selected screenshot full screen |
| `ArrowLeft` / `ArrowRight` (in lightbox) | Step to previous or next hit |
| `[` / `]` | Previous or next page |
| `Esc` | Close modal or inspector, or clear/blur search |

See [CHANGELOG.md](CHANGELOG.md) for the full list of `0.2.0` changes.

## Where your data stays

Your index (`index.db`), folder config (`config.json`), and thumbnails (`thumbs/`) sit in `%LOCALAPPDATA%\snapfind` so OneDrive doesn't sync or lock them. Override that path anytime with the `SNAPFIND_HOME` environment variable. By default, `snapfind` picks `%OneDrive%\Pictures\Screenshots` or `%USERPROFILE%\Pictures\Screenshots`.

## License

MIT
