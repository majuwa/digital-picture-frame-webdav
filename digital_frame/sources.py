import hashlib
import io
import os
import re
from collections.abc import Container, Iterator
from typing import Any, Protocol

from digital_frame.image_utils import is_image_file


class ImageSource(Protocol):
    def iter_images(self) -> Iterator[tuple[str | io.BytesIO, str]]:
        """Yields (path or buffer, label) tuples."""
        ...


class LocalFolderSource:
    """Yields images from a local directory."""

    def __init__(self, folder_path: str) -> None:
        self.folder_path = folder_path

    def iter_images(self) -> Iterator[tuple[str | io.BytesIO, str]]:
        files = sorted(f for f in os.listdir(self.folder_path) if is_image_file(f))
        for filename in files:
            yield os.path.join(self.folder_path, filename), filename


def _unescape_mount_field(field: str) -> str:
    """Decodes the octal escapes of /proc/mounts, such as \\040 for a space."""
    return re.sub(r"\\([0-7]{3})", lambda match: chr(int(match[1], 8)), field)


class UsbMountSource:
    """Mounts a USB device if needed, then yields images from it."""

    def __init__(self, device_path: str, mount_point: str) -> None:
        self.device_path = device_path
        self.mount_point = mount_point

    def _is_mounted(self) -> bool:
        device = os.path.realpath(self.device_path)
        mount_point = os.path.realpath(self.mount_point)
        try:
            with open("/proc/mounts", "r") as f:
                for line in f:
                    parts = [_unescape_mount_field(part) for part in line.split()[:2]]
                    if (
                        len(parts) == 2
                        and os.path.normpath(parts[1]) == mount_point
                        and os.path.realpath(parts[0]) == device
                    ):
                        return True
            return False
        except FileNotFoundError:
            print("Error: /proc/mounts not found. USB mount check requires Linux.")
            return False

    def _ensure_mounted(self) -> None:
        if self._is_mounted():
            print("Device already mounted, skipping")
            return
        import subprocess

        print(f"Mounting {self.device_path} to {self.mount_point}")
        subprocess.run(["mount", self.device_path, self.mount_point], check=True)

    def iter_images(self) -> Iterator[tuple[str | io.BytesIO, str]]:
        self._ensure_mounted()
        files = sorted(f for f in os.listdir(self.mount_point) if is_image_file(f))
        for filename in files:
            yield os.path.join(self.mount_point, filename), filename


# Cached files are named "<stem>~<version><ext>"; nothing else in the folder is touched
CACHE_NAME = re.compile(r"^(?P<stem>.+)~[0-9a-f]{12}(?P<ext>\.[^.]+)$")


class ImageCache:
    """Keeps copies of remote images on disk."""

    def __init__(self, folder: str) -> None:
        self.folder = os.path.expanduser(folder)

    def path_for(self, name: str, version: str) -> str:
        stem, ext = os.path.splitext(name)
        digest = hashlib.sha1(version.encode()).hexdigest()[:12]
        return os.path.join(self.folder, f"{stem}~{digest}{ext}")

    def entries(self) -> list[tuple[str, str]]:
        """Returns sorted (path, original name) tuples of all cached images."""
        if not os.path.isdir(self.folder):
            return []
        found: list[tuple[str, str]] = []
        for filename in os.listdir(self.folder):
            match = CACHE_NAME.match(filename)
            if match and is_image_file(filename):
                name = match["stem"] + match["ext"]
                found.append((os.path.join(self.folder, filename), name))
        return sorted(found, key=lambda entry: entry[1])

    def find(self, name: str) -> str | None:
        """Returns the path of any cached version of an image, or None."""
        return next((path for path, cached in self.entries() if cached == name), None)

    def store(self, path: str, data: bytes) -> None:
        """Writes an image and drops older versions of it."""
        os.makedirs(self.folder, exist_ok=True)
        partial = os.path.join(self.folder, ".download.part")
        with open(partial, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        # Atomic, so a power cut cannot leave a half written image behind
        os.replace(partial, path)
        name = next(cached for entry, cached in self.entries() if entry == path)
        for entry, cached in self.entries():
            if cached == name and entry != path:
                os.remove(entry)

    def prune(self, names: Container[str]) -> None:
        """Removes images which are not in names."""
        for path, name in self.entries():
            if name not in names:
                try:
                    os.remove(path)
                except OSError as e:
                    print(f"Could not remove {path} from the cache: {e}")


class WebDavSource:
    """Streams images from a WebDAV server (e.g. Nextcloud) into memory.

    With "cache_dir" set, images are also kept on disk and shown from there,
    so the slideshow continues while the server is unreachable.
    """

    def __init__(self, options: dict[str, Any]) -> None:
        self.options = options
        cache_dir = options.get("cache_dir")
        self.cache = ImageCache(cache_dir) if cache_dir else None

    def has_cached_images(self) -> bool:
        return bool(self.cache and self.cache.entries())

    def _client(self) -> Any:
        from webdav3.client import Client

        client = Client(self.options)
        # Before each download the library asks whether the path is a folder and matches
        # the reply against the configured URL as text. That fails if the server encodes
        # e.g. spaces or "@" differently, and only files are downloaded here anyway.
        client.is_dir = lambda remote_path: False
        return client

    def iter_images(self) -> Iterator[tuple[str | io.BytesIO, str]]:
        if self.cache:
            yield from self._iter_cached(self.cache)
            return
        from webdav3.exceptions import ConnectionException, NoConnection

        client = self._client()
        for filename in client.list():
            if filename.endswith("/") or not is_image_file(filename):
                continue
            try:
                buffer = _download(client, filename)
            except (NoConnection, ConnectionException):
                raise
            except Exception as e:  # noqa: BLE001 - skip this file
                print(f"Download of {filename} failed, skipping: {e}")
                continue
            yield buffer, filename

    def _iter_cached(self, cache: ImageCache) -> Iterator[tuple[str | io.BytesIO, str]]:
        from webdav3.exceptions import ConnectionException, NoConnection

        try:
            client = self._client()
            remote = {}
            for info in client.list(get_info=True):
                name = os.path.basename(info["path"].rstrip("/"))
                if not info["isdir"] and is_image_file(name):
                    remote[name] = info
        except Exception as e:
            if not self.has_cached_images():
                raise
            print(f"Server unreachable, showing cached images: {e}")
            yield from cache.entries()
            return

        # An empty listing can also be a broken response, so keep the cache then
        if not remote:
            yield from cache.entries()
            return

        cache.prune(remote)
        online = True
        for name, info in remote.items():
            path = cache.path_for(name, f"{info['etag']}|{info['modified']}|{info['size']}")
            size = _parse_size(info["size"])
            if os.path.exists(path) and size in (None, os.path.getsize(path)):
                yield path, name
                continue
            if online:
                try:
                    buffer = _download(client, name)
                    data = buffer.getvalue()
                    if size is not None and len(data) != size:
                        raise OSError(f"Incomplete download of {name}")
                except (NoConnection, ConnectionException) as e:
                    print(f"Connection lost, continuing with cached images: {e}")
                    online = False
                except Exception as e:  # noqa: BLE001 - skip this file
                    print(f"Download of {name} failed, skipping: {e}")
                else:
                    try:
                        cache.store(path, data)
                    except OSError as e:
                        print(f"Could not cache {name}: {e}")
                    yield buffer, name
                    continue
            stale = cache.find(name)
            if stale:
                yield stale, name


def _download(client: Any, name: str) -> io.BytesIO:
    buffer = io.BytesIO()
    client.resource(name).write_to(buffer)
    buffer.seek(0)
    return buffer


def _parse_size(size: Any) -> int | None:
    """Returns the size reported by the server, or None if it is missing or invalid."""
    try:
        return int(size)
    except (TypeError, ValueError):
        return None


def create_source(options: dict[str, Any]) -> ImageSource:
    source_type = options.get("source", "local_folder")
    if source_type == "usb_mount":
        return UsbMountSource(
            device_path=options["usb_device"],
            mount_point=options["usb_mount_point"],
        )
    if source_type == "webdav":
        return WebDavSource(options)
    return LocalFolderSource(folder_path=options["image_folder"])
