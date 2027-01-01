from typing import ClassVar
from unittest.mock import mock_open, patch

import pytest

from digital_frame.sources import (
    LocalFolderSource,
    UsbMountSource,
    WebDavSource,
    create_source,
)

# --- create_source factory ---


def test_create_source_webdav():
    options = {
        "source": "webdav",
        "webdav_hostname": "https://example.com",
        "webdav_login": "u",
        "webdav_password": "p",
    }
    assert isinstance(create_source(options), WebDavSource)


def test_create_source_usb_mount():
    options = {"source": "usb_mount", "usb_device": "/dev/sda1", "usb_mount_point": "/mnt/stick"}
    assert isinstance(create_source(options), UsbMountSource)


def test_create_source_local_folder():
    options = {"source": "local_folder", "image_folder": "/tmp/photos"}
    assert isinstance(create_source(options), LocalFolderSource)


def test_create_source_default_is_local_folder():
    options = {"image_folder": "/tmp/photos"}
    assert isinstance(create_source(options), LocalFolderSource)


# --- LocalFolderSource.iter_images ---


def test_local_folder_yields_only_images(tmp_path):
    (tmp_path / "photo.jpg").write_bytes(b"")
    (tmp_path / "photo.PNG").write_bytes(b"")
    (tmp_path / ".hidden.jpg").write_bytes(b"")
    (tmp_path / "document.pdf").write_bytes(b"")
    (tmp_path / "subdir").mkdir()

    source = LocalFolderSource(str(tmp_path))
    results = list(source.iter_images())
    labels = [label for _, label in results]

    assert sorted(labels) == ["photo.PNG", "photo.jpg"]


def test_local_folder_yields_full_paths(tmp_path):
    (tmp_path / "a.jpg").write_bytes(b"")
    source = LocalFolderSource(str(tmp_path))
    paths = [path for path, _ in source.iter_images()]
    assert paths[0] == str(tmp_path / "a.jpg")


def test_local_folder_yields_sorted(tmp_path):
    (tmp_path / "b.jpg").write_bytes(b"")
    (tmp_path / "a.jpg").write_bytes(b"")
    source = LocalFolderSource(str(tmp_path))
    labels = [label for _, label in source.iter_images()]
    assert labels == ["a.jpg", "b.jpg"]


# --- UsbMountSource._is_mounted ---

PROC_MOUNTS_CONTENT = "/dev/sda1 /mnt/stick vfat rw 0 0\n/dev/sda2 /mnt/other ext4 rw 0 0\n"


def test_usb_is_mounted_correct_device_and_point():
    source = UsbMountSource("/dev/sda1", "/mnt/stick")
    with patch("builtins.open", mock_open(read_data=PROC_MOUNTS_CONTENT)):
        assert source._is_mounted() is True


def test_usb_is_mounted_wrong_mount_point():
    source = UsbMountSource("/dev/sda1", "/mnt/other_point")
    with patch("builtins.open", mock_open(read_data=PROC_MOUNTS_CONTENT)):
        assert source._is_mounted() is False


def test_usb_is_mounted_device_not_present():
    source = UsbMountSource("/dev/sdb1", "/mnt/stick")
    with patch("builtins.open", mock_open(read_data=PROC_MOUNTS_CONTENT)):
        assert source._is_mounted() is False


def test_usb_is_mounted_no_proc_mounts():
    source = UsbMountSource("/dev/sda1", "/mnt/stick")
    with patch("builtins.open", side_effect=FileNotFoundError):
        assert source._is_mounted() is False


# --- WebDavSource ---


class FakeClient:
    files: ClassVar[dict] = {}
    offline = False
    downloads: ClassVar[list] = []

    def __init__(self, options):
        pass

    def list(self, get_info=False):
        if self.offline:
            raise OSError("no connection")
        return [
            {
                "path": f"/dav/{name}",
                "isdir": False,
                "etag": data.decode(),
                "modified": None,
                "size": str(len(data)),
            }
            for name, data in self.files.items()
        ]

    def resource(self, name):
        client = self

        class Resource:
            def write_to(self, buffer):
                if client.offline:
                    raise OSError("no connection")
                client.downloads.append(name)
                buffer.write(client.files[name])

        return Resource()


@pytest.fixture
def server():
    FakeClient.files = {"a.jpg": b"one", "b.jpg": b"two"}
    FakeClient.offline = False
    FakeClient.downloads = []
    with patch("webdav3.client.Client", FakeClient):
        yield FakeClient


def show(source):
    shown = {}
    for image, label in source.iter_images():
        if isinstance(image, str):
            with open(image, "rb") as f:
                shown[label] = f.read()
        else:
            shown[label] = image.read()
    return shown


def test_cache_serves_images_when_offline(server, tmp_path):
    options = {"cache_dir": str(tmp_path / "cache")}
    show(WebDavSource(options))
    server.offline = True
    # A new instance, as after a reboot
    assert show(WebDavSource(options)) == {"a.jpg": b"one", "b.jpg": b"two"}


def test_cache_downloads_only_new_or_changed(server, tmp_path):
    source = WebDavSource({"cache_dir": str(tmp_path)})
    show(source)
    server.downloads.clear()
    server.files["b.jpg"] = b"changed"
    assert show(source) == {"a.jpg": b"one", "b.jpg": b"changed"}
    assert server.downloads == ["b.jpg"]
    assert len(list(tmp_path.iterdir())) == 2


def test_cache_removes_deleted_images_but_not_other_files(server, tmp_path):
    (tmp_path / "own.jpg").write_bytes(b"mine")
    source = WebDavSource({"cache_dir": str(tmp_path)})
    show(source)
    del server.files["a.jpg"]
    show(source)
    assert [name for _, name in source.cache.entries()] == ["b.jpg"]
    assert (tmp_path / "own.jpg").exists()


def test_cache_is_kept_on_empty_listing(server, tmp_path):
    source = WebDavSource({"cache_dir": str(tmp_path)})
    show(source)
    server.files = {}
    assert sorted(show(source)) == ["a.jpg", "b.jpg"]


def test_cache_shows_old_version_if_download_fails(server, tmp_path):
    source = WebDavSource({"cache_dir": str(tmp_path)})
    show(source)
    server.files["a.jpg"] = b"changed"
    with patch.object(server, "resource", side_effect=OSError("dropped")):
        assert show(source) == {"a.jpg": b"one", "b.jpg": b"two"}


def test_offline_without_cache_raises(server, tmp_path):
    server.offline = True
    with pytest.raises(OSError):
        show(WebDavSource({"cache_dir": str(tmp_path)}))


def test_webdav_without_cache_streams_only_images(server):
    server.files["notes.txt"] = b"text"
    with patch.object(server, "list", return_value=["a.jpg", "notes.txt", "sub/"]):
        assert show(WebDavSource({})) == {"a.jpg": b"one"}
