# snapfind

Search text inside your Windows screenshots from the terminal or a local browser tab. It runs Windows' built-in OCR engine (`Windows.Media.Ocr`) over your screenshot folders and stores the extracted text in a SQLite FTS5 `trigram` index; if you type 1 or 2 characters, it drops down to a `LIKE` filter automatically.

Nothing goes over the network. No API keys, and nothing leaves your PC.

![snapfind UI preview](docs/preview.png)

## What's in it

Windows handles the OCR locally for PNG, JPEG, BMP, GIF, TIFF, and WebP files. Once indexed, you get a paginated contact-sheet UI that watches your folders for added or deleted screenshots and pushes updates over Server-Sent Events (`/api/events`). Click any card to open the full image next to its extracted text, copy what you need, or jump straight to the file in Explorer.

Because the UI exposes actions that open files on your PC, the server binds strictly to `127.0.0.1`. Every request must match the bound loopback `Host` header, and `POST` routes (`/api/open`, `/api/reveal`, `/api/reindex`) reject cross-site or missing `Origin`/`Referer` headers with `403`.

## Requirements

You need Windows 10 or 11 with a Windows OCR language pack installed (`en-US` is already there on most setups) and Python 3.10 or newer (tested on Python 3.12).

## Install

```cmd
git clone https://github.com/liferes/snapfind.git
cd snapfind
py -3.12 -m pip install --user -e .
```

If Python's `Scripts` folder isn't on your `PATH`, use `snapfind.bat` from the repo root instead of `snapfind`.

## Commands

Run an initial scan, then search or open the web UI:

```cmd
snapfind.bat index
snapfind.bat search timeout
snapfind.bat search 502 -n 5 --open 1
snapfind.bat ui
```

Pass `--full` to `index` if you want to re-OCR files that haven't changed. Other commands:

- `snapfind.bat folders` lists watched folders; `add-folder <PATH>` and `remove-folder <PATH>` change them.
- `snapfind.bat stats` prints indexed file counts, character total, and where your database lives.

### Web UI shortcuts

| Key | Action |
| --- | --- |
| `/` | Focus search box |
| `ArrowLeft` / `ArrowRight` / `ArrowUp` / `ArrowDown` | Move across cards |
| `Enter` | Open selected screenshot |
| `ArrowLeft` / `ArrowRight` (in lightbox) | Step to previous or next hit |
| `[` / `]` | Previous or next page |
| `Esc` | Close lightbox, or clear/blur search |

## Where your data stays

Your index (`index.db`), folder config (`config.json`), and thumbnails (`thumbs/`) sit in `%LOCALAPPDATA%\snapfind` so OneDrive doesn't sync or lock them. Override that path anytime with the `SNAPFIND_HOME` environment variable. By default, `snapfind` picks `%OneDrive%\Pictures\Screenshots` or `%USERPROFILE%\Pictures\Screenshots`.

## License

MIT
