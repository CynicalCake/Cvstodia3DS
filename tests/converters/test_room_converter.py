"""Synthetic tests for CVRM v1 room conversion and coordinate normalization."""

from __future__ import annotations

import json
import pytest

from converters.cvstodia_conv.formats import COLLIDER_KINDS, convert_room_manifest, read_cvrm


def test_room_roundtrip_with_origin_normalization(tmp_path):
    """Verify synthetic multi-layer room mimicking Blasphemous's offset world origin and colliders."""
    manifest = {
        "room_id": "SYN_ROOM_01",
        "origin": [-1000.0, 10.0],
        "normalize_from_origin": True,
        "width_units": 60.0,
        "height_units": 44.0,
        "ppu": 32.0,
        "camera_bounds": [-1000.0, 10.0, -940.0, 54.0],
        "default_spawn": [-990.0, 16.0],
        "layers": [
            {"name": "BgParallax4", "parallax_x": 0.4, "parallax_y": 0.4, "sort_order": -40, "blend": "alpha"},
            {"name": "Midground", "parallax_x": 1.0, "parallax_y": 1.0, "sort_order": -10, "blend": "alpha"},
            {"name": "FgMist", "parallax_x": 1.25, "parallax_y": 1.1, "sort_order": 20, "blend": "additive"},
        ],
        "colliders": [
            {"kind": "SOLID_AABB", "unity_layer": 19, "is_trigger": False, "x": -980.0, "y": 12.0, "w": 8.0, "h": 4.0, "tag": "Material:Stone"},
            {"kind": "ONEWAY_UP", "unity_layer": 13, "is_trigger": False, "x": -960.0, "y": 24.0, "w": 4.0, "h": 1.0},
            {"kind": "SLOPE_RIGHT", "unity_layer": 19, "is_trigger": False, "x": -970.0, "y": 15.0, "w": 4.0, "h": 2.0, "param0": 0.0, "param1": 2.0},
            {"kind": "CLIFF_LEDGE", "unity_layer": 14, "is_trigger": True, "x": -955.0, "y": 28.0, "w": 1.0, "h": 1.0, "param0": -0.16, "param1": -2.09},
        ],
        "doors": [
            {
                "id": "SYN_DOOR_E",
                "target_room": "SYN_ROOM_02",
                "trig_x": -942.0,
                "trig_y": 14.0,
                "trig_w": 1.0,
                "trig_h": 2.5,
                "spawn_x": -945.0,
                "spawn_y": 14.3,
            }
        ],
        "entities": [
            {"name": "SYN_SAVE_SHRINE", "kind": "PrieDieu", "x": -972.0, "y": 14.0, "flags": 1},
        ],
    }

    mpath = tmp_path / "syn_room.json"
    out_path = tmp_path / "syn_room.cvrm"
    mpath.write_text(json.dumps(manifest), encoding="utf-8")

    blob = convert_room_manifest(mpath, out_path=out_path)
    assert blob[:4] == b"CVRM"

    parsed = read_cvrm(out_path)
    assert parsed["room_id"] == "SYN_ROOM_01"
    assert parsed["origin"] == (-1000.0, 10.0)
    assert (parsed["width_units"], parsed["height_units"]) == (60.0, 44.0)
    assert parsed["camera_bounds"] == (0.0, 0.0, 60.0, 44.0)
    assert parsed["default_spawn"] == (10.0, 6.0)

    assert len(parsed["layers"]) == 3
    assert parsed["layers"][2]["blend"] == 1  # additive

    assert len(parsed["colliders"]) == 4
    assert parsed["colliders"][0]["kind"] == COLLIDER_KINDS["SOLID_AABB"]
    assert (parsed["colliders"][0]["x"], parsed["colliders"][0]["y"]) == (20.0, 2.0)
    assert parsed["colliders"][2]["kind"] == COLLIDER_KINDS["SLOPE_RIGHT"]
    assert parsed["colliders"][3]["param1"] == pytest.approx(-2.09)

    assert len(parsed["doors"]) == 1
    assert parsed["doors"][0]["target_room"] == "SYN_ROOM_02"
    assert parsed["doors"][0]["trig_x"] == pytest.approx(58.0)

    assert len(parsed["entities"]) == 1
    assert (parsed["entities"][0]["x"], parsed["entities"][0]["y"]) == (28.0, 4.0)


def test_room_validation_errors():
    with pytest.raises(ValueError, match="positive"):
        convert_room_manifest({"room_id": "BAD", "width_units": 0, "height_units": 10})

    with pytest.raises(ValueError, match="Unknown collider kind"):
        convert_room_manifest({
            "room_id": "BAD_COL",
            "width_units": 10,
            "height_units": 10,
            "colliders": [{"kind": "INVALID_SHAPE", "x": 1, "y": 1, "w": 1, "h": 1}],
        })
