# Changelog

## 0.3.0

### Reliability and resilience
- Replaced `_EMAIL_RE` with a bounded linear pattern plus `@` guard in `extract.py` to eliminate quadratic backtracking on long OCR strings.
- Stripped NUL bytes (`%00`) in search/filter inputs (`db.py`, `server.py`) and caught SQLite query errors cleanly (`400`) instead of dropping request threads.
- Switched HTTP SQLite connections in `AppState` to a bounded reusable idle pool released on every request completion instead of leaking one connection per request.
- Updated `indexer.index()` to preserve existing text/dimensions during transient OCR errors and retry failed images on subsequent scans.
- Guarded mid-scan vanished files (`stat()` / `is_file()`) so a deleted screenshot no longer aborts the whole index pass.
- Skipped `delete_missing()` for temporarily offline/unmounted folders so their indexed entries stay intact.
- Made `config.save()` atomic and raised an explicit `ConfigError` on corrupted/truncated `config.json` instead of silently resetting configured folders.

## 0.2.0

### Server and reliability
- Validate `Host` headers against the bound loopback port on every request to block DNS rebinding.
- Enforce same-origin `Origin`, `Referer`, and `Sec-Fetch-Site` checks on all `POST` actions (`/api/open`, `/api/reveal`, `/api/reindex`, `/api/copy-image`).
- Reuse thread-local SQLite connections with `busy_timeout=5000` and clean teardown on shutdown.
- Cache static web assets in memory with `ETag` and `304 Not Modified` responses.
- Generate thumbnails asynchronously on a bounded 2-worker pool with single-flight deduplication and atomic temp-file writes.
- Handle `/favicon.ico` cleanly (`204 No Content`) and expose `version` in `/api/status`.

### Features and UI
- Three-zone studio web UI with Midnight Slate and Glacier Blue Dark theme, 1-click Light/Dark theme toggle (`#theme-btn`) with theme-adaptive brand icon and favicon, and locally bundled offline `Geist` and `Geist Mono` fonts.
- Left sidebar `Time` (`All screenshots`, `Today`, `Past 7 days`, `Past 30 days`) and `Folders` navigation synced with the URL, date-grouped gallery with `Comfortable` / `Compact` density, docked right inspector, and full-screen lightbox with zoom toggle and slide counter.
- Added `Copy image` button in the inspector, lightbox, and card hover actions (`POST /api/copy-image`) writing both `CF_DIB` and `PNG` to the Windows clipboard.
- Added `Quick copy` chips for extracted links, emails, Windows paths, ticket/invoice IDs, UUIDs, and `IP:port` strings.
- Added background Windows system tray mode (`snapfind tray` and `snapfind-tray.bat`) with no terminal window, plus CLI aliases (`web`, `serve`, `start`, `server`) and bare query search (`snapfind <query>`).
- Added pagination (`24`, `60`, `120` per page, `[` / `]` shortcuts), live folder watching pushed over Server-Sent Events (`/api/events`), and an in-app `0.2.0` changelog and shortcuts modal (`?` or `v0.2.0` pill).
- Updated synthetic preview generator (`scripts/generate_preview.py`) and `docs/preview.png`.

## 0.1.0

- Initial offline Windows screenshot OCR indexer (`Windows.Media.Ocr`), SQLite FTS5 `trigram` search, CLI, and local browser UI.
