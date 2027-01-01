from unittest.mock import patch
from urllib.error import URLError

import pygame
import pytest
from PIL import Image

from digital_frame.display import display_image, internet_on

URL = "http://192.0.2.1"


def test_internet_on_returns_true_when_reachable():
    with patch("digital_frame.display.request.urlopen") as urlopen:
        assert internet_on(URL) is True
    # A slow router needs about a second to answer, so allow well beyond that
    assert urlopen.call_args.kwargs["timeout"] >= 5


@pytest.mark.parametrize(
    "error",
    [TimeoutError("timed out"), URLError("unreachable"), ConnectionResetError("reset")],
)
def test_internet_on_returns_false_on_network_error(error):
    with patch("digital_frame.display.request.urlopen", side_effect=error):
        assert internet_on(URL) is False


def test_display_image_is_centered(tmp_path):
    path = tmp_path / "photo.png"
    Image.new("RGB", (100, 200), "white").save(path)
    screen = pygame.Surface((400, 300))
    screen.fill("red")
    options = {"width": 400, "height": 300, "image_duration": 0}
    with (
        patch("digital_frame.display.pygame.event.get", return_value=[]),
        patch("digital_frame.display.pygame.display.flip"),
    ):
        display_image(screen, options, str(path), "photo.png")
    assert screen.get_at((0, 0)) == pygame.Color("black")
    white = [x for x in range(400) if screen.get_at((x, 150)) == pygame.Color("white")]
    assert (white[0], white[-1]) == (125, 274)
