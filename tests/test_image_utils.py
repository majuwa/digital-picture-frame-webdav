from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

from digital_frame.image_utils import (
    aspect_scale,
    is_image_file,
    load_image_with_orientation,
)

# --- is_image_file ---


@pytest.mark.parametrize(
    "filename", ["photo.jpg", "photo.JPG", "photo.jpeg", "photo.JPEG", "photo.png", "photo.PNG"]
)
def test_is_image_file_valid(filename):
    assert is_image_file(filename) is True


@pytest.mark.parametrize("filename", [".hidden.jpg", "document.pdf", "noextension", "folder/"])
def test_is_image_file_invalid(filename):
    assert is_image_file(filename) is False


# --- aspect_scale ---


def make_img(w, h):
    img = MagicMock()
    img.get_size.return_value = (w, h)
    return img


def test_aspect_scale_landscape_fits_width():
    # 200x100 image, 400x300 screen → scale_factor=2.0, sy=200 < 300 → sx=400, sy=200
    img = make_img(200, 100)
    with patch("digital_frame.image_utils.pygame.transform.scale") as mock_scale:
        mock_scale.return_value = MagicMock()
        aspect_scale(img, 400, 300)
        mock_scale.assert_called_once_with(img, (400, 200))


def test_aspect_scale_landscape_overflows_height():
    # 400x300 image, 200x100 screen → fit to width: scale=0.5, sy=150 > 100 → fit to height: scale=100/300≈0.333, sx≈133
    img = make_img(400, 300)
    with patch("digital_frame.image_utils.pygame.transform.scale") as mock_scale:
        mock_scale.return_value = MagicMock()
        aspect_scale(img, 200, 100)
        args = mock_scale.call_args[0]
        assert args[1] == (133, 100)


def test_aspect_scale_portrait_fits_height():
    # 100x200 image, 300x400 screen → scale_factor=2.0, sx=200 < 300 → sx=200, sy=400
    img = make_img(100, 200)
    with patch("digital_frame.image_utils.pygame.transform.scale") as mock_scale:
        mock_scale.return_value = MagicMock()
        aspect_scale(img, 300, 400)
        mock_scale.assert_called_once_with(img, (200, 400))


def test_aspect_scale_portrait_overflows_width():
    # 300x400 image, 100x200 screen → fit to height: scale=0.5, sx=150 > 100 → fit to width: scale=100/300≈0.333, sy≈133
    img = make_img(300, 400)
    with patch("digital_frame.image_utils.pygame.transform.scale") as mock_scale:
        mock_scale.return_value = MagicMock()
        aspect_scale(img, 100, 200)
        args = mock_scale.call_args[0]
        assert args[1] == (100, 133)


# --- load_image_with_orientation ---


def test_load_reduces_rotated_photo_to_screen(tmp_path):
    exif = Image.Exif()
    exif[0x0112] = 6  # stored as landscape, shown as portrait
    path = tmp_path / "photo.jpg"
    Image.new("RGB", (4000, 3000)).save(path, exif=exif)
    assert load_image_with_orientation(str(path), (1024, 600)).get_size() == (450, 600)
