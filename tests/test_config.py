import json

from digital_frame.config import load_config


def test_load_config_valid(tmp_path):
    config = {"source": "local_folder", "image_folder": "/tmp", "width": 1024, "height": 600}
    f = tmp_path / "config.json"
    f.write_text(json.dumps(config))
    assert load_config(str(f)) == config


def test_load_config_file_not_found():
    assert load_config("/nonexistent/config.json") is None


def test_load_config_invalid_json(tmp_path):
    f = tmp_path / "bad.json"
    f.write_text("{ not valid json }")
    assert load_config(str(f)) is None
