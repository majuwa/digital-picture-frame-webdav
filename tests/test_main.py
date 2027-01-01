from unittest.mock import MagicMock, patch

import pytest

from digital_frame.display import QuitRequested
from digital_frame.main import run_slideshow


def test_slideshow_reports_empty_source():
    source = MagicMock()
    source.iter_images.return_value = []
    with (
        patch("digital_frame.main.show_message") as show_message,
        patch("digital_frame.main.wait", side_effect=QuitRequested),
        pytest.raises(QuitRequested),
    ):
        run_slideshow(None, None, {}, source)
    assert show_message.call_args.args[-1] == "No images found"
