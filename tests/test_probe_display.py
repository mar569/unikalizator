from __future__ import annotations

from app.video_engine.probe import display_dimensions, _parse_rotation_degrees


def test_display_dimensions_swaps_on_portrait_metadata() -> None:
    assert display_dimensions(1920, 1080, 90) == (1080, 1920)
    assert display_dimensions(1920, 1080, -90) == (1080, 1920)


def test_display_dimensions_unchanged_when_no_rotation() -> None:
    assert display_dimensions(1080, 1920, 0) == (1080, 1920)


def test_parse_rotation_from_tags() -> None:
    stream = {"tags": {"rotate": "90"}}
    assert _parse_rotation_degrees(stream) == 90


def test_parse_rotation_from_display_matrix() -> None:
    stream = {
        "side_data_list": [{"side_data_type": "Display Matrix", "rotation": -90.0}]
    }
    assert _parse_rotation_degrees(stream) == -90