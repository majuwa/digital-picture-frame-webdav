# Claude Code Instructions

## Project
Digital picture frame — displays images in a slideshow via Pygame. Runs on a Raspberry Pi Zero 2W. Single entry point: the `digital-frame` command (`digital_frame/main.py`). Requires Python 3.11+.

## Running
Always use the project virtual environment. Install the package first, then use the entry point:
```bash
.venv/bin/pip install -e ".[dev]"
.venv/bin/digital-frame [config.json]
```

## Testing & Lint
```bash
.venv/bin/pytest
.venv/bin/ruff check digital_frame/ tests/
.venv/bin/ruff format --check digital_frame/ tests/
.venv/bin/mypy
```

## Architecture
See the diagram under "Architecture" in `README.md`; update it when modules change.

## Image Sources
Configured via the `"source"` field in `config.json`:
- `"webdav"` — streams from a WebDAV server (e.g. Nextcloud) using in-memory BytesIO buffers; with `cache_dir` set, images are also cached on disk
- `"local_folder"` — reads from a local directory
- `"usb_mount"` — mounts a USB device (Linux only, uses `/proc/mounts`) then reads from it

## Key Conventions
- All sources implement `iter_images()` yielding `(source, label)` tuples
- `source` is a file path (local/USB, cached WebDAV) or `BytesIO` buffer (WebDAV downloads)
- `load_image_with_orientation(source, screen_size)` accepts both — PIL's `Image.open()` handles either
- EXIF auto-rotation is applied via `ImageOps.exif_transpose()` for all sources
- `online_check_address` in config is optional — if present, the script waits for it to be reachable before starting, unless cached images exist
- `QuitRequested` subclasses `BaseException` so the catch-all handlers don't swallow it; pause with `wait()`, not `time.sleep()`, once the slideshow runs
- A bad image or an unreachable server must not end the slideshow
- A failed or empty WebDAV listing must not wipe the cache
- Memory is tight on the Pi Zero 2W: images are shrunk while loading, before EXIF rotation
