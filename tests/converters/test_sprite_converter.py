"""Synthetic tests for CVSP sprite/animation packing and PICA200 Morton pixel encoding."""

from __future__ import annotations

import json
import numpy as np
import pytest
from PIL import Image

from converters.cvstodia_conv.formats import (
    TEX_FMT_RGBA5551,
    TEX_FMT_RGBA8,
    convert_sprite_manifest,
    decode_pixels,
    read_cvsp,
)


def _make_synthetic_sprite(path, size=(24, 36), color=(200, 40, 64, 255)) -> None:
    """Create a synthetic pixel-art character frame with transparent background and crisp silhouette."""
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    px = im.load()
    for y in range(2, size[1] - 2):
        for x in range(4, size[0] - 4):
            px[x, y] = color if (x + y) % 5 else (240, 220, 180, 255)
    im.save(path)


def test_sprite_roundtrip_rgba5551_morton(tmp_path):
    f0 = tmp_path / "syn_idle_0.png"
    f1 = tmp_path / "syn_idle_1.png"
    _make_synthetic_sprite(f0, size=(24, 40), color=(208, 32, 48, 255))
    _make_synthetic_sprite(f1, size=(26, 40), color=(160, 24, 40, 255))

    manifest = {
        "ppu": 32.0,
        "format": "RGBA5551",
        "morton": True,
        "frames": [
            {"name": "idle_0", "image": "syn_idle_0.png", "pivot": [0.5, 0.0]},
            {"name": "idle_1", "image": "syn_idle_1.png", "pivot": [0.5, 0.0]},
        ],
        "animations": [
            {
                "name": "Idle",
                "fps": 10.0,
                "wrap": "LOOP",
                "loop_start": 0,
                "steps": [
                    {"frame": "idle_0", "duration_ms": 120, "event_id": 0},
                    {"frame": "idle_1", "duration_ms": 80, "event_id": 1},
                ],
            }
        ],
    }

    out_file = tmp_path / "syn_hero.cvsp"
    blob = convert_sprite_manifest(manifest, base_dir=tmp_path, out_path=out_file)
    assert blob[:4] == b"CVSP"
    assert out_file.exists()

    parsed = read_cvsp(out_file)
    assert parsed["version"] == 1
    assert parsed["morton"] is True
    assert parsed["ppu"] == pytest.approx(32.0)
    assert len(parsed["pages"]) == 1
    assert len(parsed["frames"]) == 2
    assert len(parsed["anims"]) == 1
    assert parsed["anims"][0]["name"] == "Idle"
    assert parsed["steps"][0]["duration_ms"] == 120
    assert parsed["steps"][1]["event_id"] == 1

    # Verify pivot -> top-left offset conversion (Y down)
    fr0 = parsed["frames"][0]
    assert (fr0["w"], fr0["h"]) == (24, 40)
    assert (fr0["ox"], fr0["oy"]) == (-12, -40)

    # Verify PICA200 Morton + RGBA5551 pixel decode matches original frame region
    pg = parsed["pages"][0]
    assert pg["format"] == TEX_FMT_RGBA5551
    decoded = decode_pixels(pg["data"], pg["width"], pg["height"], pg["format"], morton=True)
    src0 = np.asarray(Image.open(f0).convert("RGBA"))
    crop0 = decoded[fr0["y"] : fr0["y"] + fr0["h"], fr0["x"] : fr0["x"] + fr0["w"]]
    # Transparent pixels stay alpha=0; opaque pixels keep quantized 5-bit RGB within <= 8 levels
    assert np.array_equal(crop0[..., 3] > 0, src0[..., 3] > 0)
    opaque = src0[..., 3] > 0
    assert np.max(np.abs(crop0[opaque, :3].astype(int) - src0[opaque, :3].astype(int))) <= 8


def test_sprite_rgba8_and_palette_roundtrip(tmp_path):
    f0 = tmp_path / "fx_0.png"
    _make_synthetic_sprite(f0, size=(16, 16), color=(100, 150, 200, 128))
    manifest = {
        "ppu": 32.0,
        "format": "RGBA8",
        "morton": False,
        "palettes": [
            {"name": "PAL_SYN_TEST", "colors": [0xFF000000 + i for i in range(256)]}
        ],
        "frames": [{"name": "fx_0", "image": "fx_0.png", "pivot": [0.5, 0.5]}],
        "animations": [],
    }
    mpath = tmp_path / "manifest.json"
    mpath.write_text(json.dumps(manifest), encoding="utf-8")

    parsed = read_cvsp(convert_sprite_manifest(mpath))
    assert parsed["morton"] is False
    assert len(parsed["palettes"]) == 1
    assert parsed["palettes"][0]["name"] == "PAL_SYN_TEST"
    assert parsed["palettes"][0]["colors"][42] == 0xFF000000 + 42

    pg = parsed["pages"][0]
    assert pg["format"] == TEX_FMT_RGBA8
    decoded = decode_pixels(pg["data"], pg["width"], pg["height"], pg["format"], morton=False)
    fr0 = parsed["frames"][0]
    assert (fr0["ox"], fr0["oy"]) == (-8, -8)
    src0 = np.asarray(Image.open(f0).convert("RGBA"))
    crop0 = decoded[fr0["y"] : fr0["y"] + fr0["h"], fr0["x"] : fr0["x"] + fr0["w"]]
    assert np.array_equal(crop0, src0)


def test_sprite_invalid_inputs_raise(tmp_path):
    with pytest.raises(ValueError, match="at least one"):
        convert_sprite_manifest({"frames": []})

    f0 = tmp_path / "a.png"
    _make_synthetic_sprite(f0, size=(8, 8))
    with pytest.raises(ValueError, match="unknown frame"):
        convert_sprite_manifest(
            {
                "frames": [{"name": "a", "image": "a.png"}],
                "animations": [{"name": "Bad", "steps": [{"frame": "missing"}]}],
            },
            base_dir=tmp_path,
        )
