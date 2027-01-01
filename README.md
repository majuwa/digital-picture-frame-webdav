# Python Script for a Digital Frame

A Python script that displays images on a screen in a continuous slideshow. It supports multiple image sources: a WebDAV server (e.g. Nextcloud), a local folder, or a USB stick. Images are automatically rotated based on their EXIF orientation. It runs on a Raspberry Pi Zero 2W using Pygame to write directly to the screen buffer without requiring a desktop environment.

**Attention:** The script is a bit rough and makes many assumptions. For my use case it works, but there is no guarantee. Use with caution.

## Requirements
* *Pygame* - to display the images
* *Pillow* - for EXIF-based image rotation
* *webdavclient3* - to download images from a WebDAV server (only needed for the `webdav` source)

Python 3.11 or newer is required. The pinned packages and versions are listed in `pyproject.toml`.

## Installation

```bash
# Install OS dependencies (Debian/Raspberry Pi OS)
sudo apt install libsdl2-2.0-0 libsdl2-ttf-2.0-0

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate

# Install the package
pip install -e .
```

## Usage

```bash
digital-frame [path/to/config.json]
```

The config path defaults to `config.json` in the current working directory. Copy `config.example.json` as a starting point.

The program exits on `SIGTERM` (e.g. `systemctl stop`) or when its window is closed.

## Configuration

The image source and display settings are configured via a JSON file. The `source` field selects which image source to use.

### WebDAV (e.g. Nextcloud)

```json
{
    "source": "webdav",
    "webdav_hostname": "https://your-nextcloud/remote.php/dav/files/user/diashow",
    "webdav_login":    "user",
    "webdav_password": "password",
    "webdav_timeout":  60,
    "cache_dir": "~/.cache/digital-frame",
    "online_check_address": "http://192.168.178.1",
    "image_duration": 30,
    "width": 1024,
    "height": 600
}
```

With `cache_dir` set, downloaded images are kept in that folder. If the server is unreachable, the slideshow continues with the cached images, also after a reboot. Only new or changed images are downloaded, and images deleted on the server are removed from the cache. The cache needs as much disk space as the images on the server.

### Local Folder

```json
{
    "source": "local_folder",
    "image_folder": "/path/to/images",
    "image_duration": 30,
    "width": 1024,
    "height": 600
}
```

### USB Stick

```json
{
    "source": "usb_mount",
    "usb_device": "/dev/sda1",
    "usb_mount_point": "/mnt/stick",
    "image_duration": 30,
    "width": 1024,
    "height": 600
}
```

### Configuration Fields

| **Field** | **Description** |
|---|---|
| `source` | Image source: `webdav`, `local_folder`, or `usb_mount` |
| `webdav_hostname` | Full URL to the WebDAV folder. Spaces and `@` in the path may be written as they are or percent-encoded (`%20`, `%40`) |
| `webdav_login` | WebDAV username |
| `webdav_password` | WebDAV password |
| `webdav_timeout` | Timeout in seconds for the WebDAV connection |
| `cache_dir` | Folder to cache WebDAV images in (optional, `webdav` source) |
| `online_check_address` | Full URL including `http://` or `https://`, polled until the host answers before starting; skipped if cached images exist (optional) |
| `image_folder` | Path to the local image folder (`local_folder` source) |
| `usb_device` | Device path of the USB stick, e.g. `/dev/sda1` (`usb_mount` source) |
| `usb_mount_point` | Mount point for the USB stick (`usb_mount` source) |
| `image_duration` | Time in seconds each image is shown |
| `width` | Screen width in pixels |
| `height` | Screen height in pixels |
