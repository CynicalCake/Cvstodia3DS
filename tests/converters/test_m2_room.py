"""Unit and integration tests for M2 room.cvly v1 and Tex3DS atlas conversion."""

from __future__ import annotations

import json
import math
import shutil
import struct
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from converters.cvstodia_conv.cli import main as cli_main
from converters.cvstodia_conv.m2_room import (
    CVLY_HEADER_STRUCT,
    CVLY_LAYER_STRUCT,
    CVLY_MAGIC,
    CVLY_PIECE_STRUCT,
    clamp_camera,
    convert_m2_room,
    generate_synthetic_m2_fixture,
    pack_cvly,
    parse_tex3ds_header,
    project_piece_screen,
    read_cvly,
)


def _has_wsl_tex3ds() -> bool:
    if shutil.which("tex3ds"):
        return True
    try:
        r = subprocess.run(
            ["wsl", "-d", "Ubuntu", "--", "test", "-x", "/opt/devkitpro/tools/bin/tex3ds"],
            capture_output=True,
            timeout=5,
        )
        return r.returncode == 0
    except Exception:
        return False


def _fake_atlas_runner(png_paths: list[Path], out_t3x: Path, header_path: Path) -> dict[str, int]:
    assert len(png_paths) > 0
    lines = ["/* fake tex3ds */", "#pragma once"]
    mapping: dict[str, int] = {}
    for idx, p in enumerate(png_paths):
        assert p.exists()
        with Image.open(p) as im:
            assert im.width <= 1024 and im.height <= 1024
        lines.append(f"#define {header_path.stem}_{p.stem}_idx {idx}")
        mapping[p.stem] = idx
    header_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out_t3x.write_bytes(b"T3X_FAKE_" + str(len(png_paths)).encode("ascii"))
    return mapping


def test_cvly_binary_layout_and_roundtrip():
    layers = [
        {"parallax_x": 0.5, "parallax_y": 1.0, "first_piece": 0, "piece_count": 1},
        {"parallax_x": 1.0, "parallax_y": 1.0, "first_piece": 1, "piece_count": 2},
    ]
    pieces = [
        {"x": 10.0, "y": 20.0, "page": 0, "subtexture": 0},
        {"x": 30.0, "y": 40.0, "page": 0, "subtexture": 1},
        {"x": 50.0, "y": 60.0, "page": 1, "subtexture": 0},
    ]
    blob = pack_cvly(320.0, 180.0, 320.0, 180.0, 960.0, 180.0, 2, layers, pieces)
    assert CVLY_HEADER_STRUCT.size == 40
    assert CVLY_LAYER_STRUCT.size == 16
    assert CVLY_PIECE_STRUCT.size == 12
    assert len(blob) == 40 + 2 * 16 + 3 * 12

    parsed = read_cvly(blob, page_subtex_counts=[2, 1])
    assert parsed["magic"] == "CVLY"
    assert parsed["version"] == 1
    assert parsed["layer_count"] == 2
    assert parsed["page_count"] == 2
    assert parsed["piece_count"] == 3
    assert (parsed["ref_x"], parsed["ref_y"]) == (320.0, 180.0)
    assert (parsed["min_x"], parsed["min_y"], parsed["max_x"], parsed["max_y"]) == (320.0, 180.0, 960.0, 180.0)
    assert parsed["layers"] == layers
    assert parsed["pieces"] == pieces


def test_cvly_validation_rejects_corrupt_inputs():
    layers = [{"parallax_x": 1.0, "parallax_y": 1.0, "first_piece": 0, "piece_count": 1}]
    pieces = [{"x": 0.0, "y": 0.0, "page": 0, "subtexture": 0}]
    valid = pack_cvly(320.0, 180.0, 320.0, 180.0, 960.0, 180.0, 1, layers, pieces)

    # Truncated header
    with pytest.raises(ValueError, match="too small"):
        read_cvly(valid[:39])

    # Truncated payload
    with pytest.raises(ValueError, match="exact size mismatch"):
        read_cvly(valid[:-1])

    # Extra trailing byte
    with pytest.raises(ValueError, match="exact size mismatch"):
        read_cvly(valid + b"\x00")

    # Bad magic
    with pytest.raises(ValueError, match="magic"):
        read_cvly(b"BAD!" + valid[4:])

    # Bad version
    bad_ver = CVLY_HEADER_STRUCT.pack(CVLY_MAGIC, 2, 1, 1, 0, 1, 320, 180, 320, 180, 960, 180) + valid[40:]
    with pytest.raises(ValueError, match="version"):
        read_cvly(bad_ver)

    # Non-zero reserved
    bad_res = CVLY_HEADER_STRUCT.pack(CVLY_MAGIC, 1, 1, 1, 7, 1, 320, 180, 320, 180, 960, 180) + valid[40:]
    with pytest.raises(ValueError, match="reserved"):
        read_cvly(bad_res)

    # Zero counts
    zero_layers = CVLY_HEADER_STRUCT.pack(CVLY_MAGIC, 1, 0, 1, 0, 0, 320, 180, 320, 180, 960, 180)
    with pytest.raises(ValueError, match="layer_count"):
        read_cvly(zero_layers)

    # Non-finite float
    nan_hdr = CVLY_HEADER_STRUCT.pack(CVLY_MAGIC, 1, 1, 1, 0, 1, math.nan, 180, 320, 180, 960, 180) + valid[40:]
    with pytest.raises(ValueError, match="finite"):
        read_cvly(nan_hdr)

    # Bounds inverted & ref outside bounds
    with pytest.raises(ValueError, match="bounds order"):
        pack_cvly(320.0, 180.0, 960.0, 180.0, 320.0, 180.0, 1, layers, pieces)
    with pytest.raises(ValueError, match="outside bounds"):
        pack_cvly(100.0, 180.0, 320.0, 180.0, 960.0, 180.0, 1, layers, pieces)

    # Non-contiguous / overlapping layers
    bad_layers = [
        {"parallax_x": 0.5, "parallax_y": 1.0, "first_piece": 0, "piece_count": 2},
        {"parallax_x": 1.0, "parallax_y": 1.0, "first_piece": 1, "piece_count": 1},
    ]
    two_pieces = [
        {"x": 0.0, "y": 0.0, "page": 0, "subtexture": 0},
        {"x": 1.0, "y": 0.0, "page": 0, "subtexture": 0},
    ]
    with pytest.raises(ValueError, match="contiguous"):
        pack_cvly(320.0, 180.0, 320.0, 180.0, 960.0, 180.0, 1, bad_layers, two_pieces)

    # Page out of range
    with pytest.raises(ValueError, match=">= page_count"):
        pack_cvly(320.0, 180.0, 320.0, 180.0, 960.0, 180.0, 1, layers, [{"x": 0, "y": 0, "page": 1, "subtexture": 0}])

    # Subtexture out of range when page_subtex_counts is checked
    with pytest.raises(ValueError, match="subtexture"):
        read_cvly(valid, page_subtex_counts=[0])


def test_parse_tex3ds_header():
    hdr = """/* Generated by tex3ds */
#pragma once

#define page_0_s0000_idx 0
#define page_0_s0001_idx 1
#define page_0_s0002_idx 2
"""
    parsed = parse_tex3ds_header(hdr, header_stem="page_0")
    assert parsed == {"s0000": 0, "s0001": 1, "s0002": 2}


def test_synthetic_m2_fixture_contract_projection_and_clamping(tmp_path: Path):
    fixture_dir = tmp_path / "fixture"
    out_dir = tmp_path / "pkg"
    manifest_p = generate_synthetic_m2_fixture(fixture_dir)
    assert manifest_p.exists()

    # Check asymmetric corner colors and translucency in generated PNGs
    with Image.open(fixture_dir / "fg_frame.png") as fg_im:
        arr = np.asarray(fg_im.convert("RGBA"))
        assert tuple(arr[0, 0]) == (255, 32, 32, 255)
        assert tuple(arr[0, -1]) == (32, 240, 64, 255)
        assert tuple(arr[-1, 0]) == (48, 96, 255, 255)
        assert tuple(arr[-1, -1]) == (255, 232, 32, 255)
        assert np.any((arr[..., 3] > 0) & (arr[..., 3] < 255))

    report = convert_m2_room(manifest_p, out_dir, tex3ds_atlas_runner=_fake_atlas_runner)
    cvly = report["cvly"]

    assert cvly["layer_count"] == 3
    assert cvly["page_count"] >= 2
    assert (cvly["ref_x"], cvly["ref_y"]) == (320.0, 180.0)
    assert (cvly["min_x"], cvly["min_y"], cvly["max_x"], cvly["max_y"]) == (320.0, 180.0, 960.0, 180.0)

    # Verify non-zero page and non-zero subtexture index both occur
    assert any(p["page"] >= 1 for p in cvly["pieces"])
    assert any(p["subtexture"] >= 1 for p in cvly["pieces"])

    # Verify parallax factors and displacements when camera moves X 320 -> 480
    expected_px = [0.5, 1.0, 1.25]
    expected_dx = [-50.0, -100.0, -125.0]
    bounds = (cvly["min_x"], cvly["min_y"], cvly["max_x"], cvly["max_y"])

    for idx, layer in enumerate(cvly["layers"]):
        assert layer["parallax_x"] == pytest.approx(expected_px[idx])
        assert layer["parallax_y"] == pytest.approx(1.0)
        piece = cvly["pieces"][layer["first_piece"]]
        x0, y0 = project_piece_screen(
            piece["x"], piece["y"], layer["parallax_x"], layer["parallax_y"],
            cvly["ref_x"], cvly["ref_y"], 320.0, 180.0, bounds
        )
        x1, y1 = project_piece_screen(
            piece["x"], piece["y"], layer["parallax_x"], layer["parallax_y"],
            cvly["ref_x"], cvly["ref_y"], 480.0, 180.0, bounds
        )
        assert (x1 - x0) == pytest.approx(expected_dx[idx])
        assert (y1 - y0) == pytest.approx(0.0)

        # Clamping checks at left and right extremes
        assert clamp_camera(0.0, 50.0, *bounds) == (320.0, 180.0)
        assert clamp_camera(2000.0, 500.0, *bounds) == (960.0, 180.0)
        x_under, _ = project_piece_screen(
            piece["x"], piece["y"], layer["parallax_x"], layer["parallax_y"],
            cvly["ref_x"], cvly["ref_y"], 0.0, 180.0, bounds
        )
        assert x_under == pytest.approx(x0)

        x_max, _ = project_piece_screen(
            piece["x"], piece["y"], layer["parallax_x"], layer["parallax_y"],
            cvly["ref_x"], cvly["ref_y"], 960.0, 180.0, bounds
        )
        x_over, _ = project_piece_screen(
            piece["x"], piece["y"], layer["parallax_x"], layer["parallax_y"],
            cvly["ref_x"], cvly["ref_y"], 2000.0, 180.0, bounds
        )
        assert x_over == pytest.approx(x_max)


def test_piece_baking_transforms_autocrop_and_deduplication(tmp_path: Path):
    # Create a 16x16 sheet with an asymmetric 8x8 Unity sprite rect at bottom-left (2, 4, 8, 8)
    # Inside that 8x8 frame, paint an asymmetric 4x4 block at local x=[1..5), y=[1..5)
    sheet = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    for ly in range(1, 5):
        for lx in range(1, 5):
            # Unity rect (2, 4, 8, 8) => top-left y0 = 16 - (4 + 8) = 4, x0 = 2
            color = (10, 250, 30, 255) if (lx == 1 and ly == 1) else (200, 80, 40, 255)
            sheet.putpixel((2 + lx, 4 + ly), color)
    sheet_p = tmp_path / "sheet.png"
    sheet.save(sheet_p)

    manifest = {
        "ref_camera": [100.0, 100.0],
        "camera_bounds": [0.0, 0.0, 200.0, 200.0],
        "layers": [
            {
                "name": "test",
                "parallax_x": 1.0,
                "parallax_y": 1.0,
                "pieces": [
                    {
                        "image": str(sheet_p),
                        "unity_sprite_rect": [2.0, 4.0, 8.0, 8.0],
                        "pivot_unity_norm": [0.5, 0.0],  # top-left px (4.0, 8.0)
                        "anchor_x": 100.0,
                        "anchor_y": 120.0,
                        "auto_crop": True,
                    },
                    {
                        # Flipped X twice -> deduplicates piece 1 & 2 into 1 subtexture distinct from piece 0
                        "image": str(sheet_p),
                        "unity_sprite_rect": [2.0, 4.0, 8.0, 8.0],
                        "pivot_unity_norm": [0.5, 0.0],
                        "anchor_x": 150.0,
                        "anchor_y": 120.0,
                        "flip_x": True,
                        "auto_crop": True,
                    },
                    {
                        "image": str(sheet_p),
                        "unity_sprite_rect": [2.0, 4.0, 8.0, 8.0],
                        "pivot_unity_norm": [0.5, 0.0],
                        "anchor_x": 180.0,
                        "anchor_y": 120.0,
                        "scale_x": -1.0,
                        "auto_crop": True,
                    },
                ],
            }
        ],
    }
    manifest_p = tmp_path / "manifest.json"
    manifest_p.write_text(json.dumps(manifest), encoding="utf-8")

    out_dir = tmp_path / "out"
    report = convert_m2_room(manifest_p, out_dir, tex3ds_atlas_runner=_fake_atlas_runner)
    cvly = report["cvly"]
    # 3 pieces, piece 1 (flip_x=True) and piece 2 (scale_x=-1.0) are identical -> 2 unique subtextures
    assert cvly["piece_count"] == 3
    assert report["unique_subtextures"] == 2
    assert cvly["pieces"][0]["subtexture"] != cvly["pieces"][1]["subtexture"]
    assert cvly["pieces"][1]["subtexture"] == cvly["pieces"][2]["subtexture"]

    # Piece 0: unflipped frame TL = (100 - 4, 120 - 8) = (96, 112), auto_crop (+1, +1) => (97, 113)
    assert (cvly["pieces"][0]["x"], cvly["pieces"][0]["y"]) == pytest.approx((97.0, 113.0))
    # Piece 1: flipped X: pivot stays at 4.0, pixels move from x=[1..5) to x=[3..7), auto_crop (+3, +1) => (149, 113)
    assert (cvly["pieces"][1]["x"], cvly["pieces"][1]["y"]) == pytest.approx((149.0, 113.0))
    assert (cvly["pieces"][2]["x"], cvly["pieces"][2]["y"]) == pytest.approx((179.0, 113.0))


@pytest.mark.skipif(not _has_wsl_tex3ds(), reason="tex3ds not available locally or in WSL Ubuntu")
def test_cli_m2_synthetic_end_to_end_with_tex3ds(tmp_path: Path):
    src_dir = tmp_path / "src"
    out_dir = tmp_path / "pkg"
    assert cli_main(["m2-synthetic", str(out_dir), "--fixture-dir", str(src_dir)]) == 0

    cvly_p = out_dir / "room.cvly"
    p0 = out_dir / "page-0.t3x"
    p1 = out_dir / "page-1.t3x"
    assert cvly_p.exists() and cvly_p.stat().st_size > 40
    assert p0.exists() and p0.stat().st_size > 0
    assert p1.exists() and p1.stat().st_size > 0

    parsed = read_cvly(cvly_p)
    assert parsed["page_count"] == 2
    assert parsed["layer_count"] == 3
    assert any(p["page"] == 1 for p in parsed["pieces"])
    assert any(p["subtexture"] > 0 for p in parsed["pieces"])
    assert cli_main(["inspect", str(cvly_p)]) == 0


def test_2d_vertical_bounds_and_y_parallax_clamping(tmp_path: Path):
    """Verify full-room 2D camera bounds (min_y < max_y) and per-layer Y parallax + clamping."""
    tile = Image.new("RGBA", (32, 32), (120, 80, 160, 255))
    tile_p = tmp_path / "tile.png"
    tile.save(tile_p)

    bounds = (320.0, 308.0, 1472.0, 1184.0)
    manifest = {
        "ref_camera": [576.0, 1024.0],
        "camera_bounds": list(bounds),
        "layers": [
            {"name": "bg_static", "parallax_x": 0.0, "parallax_y": 0.5, "pieces": [{"image": str(tile_p), "x": 576.0, "y": 500.0}]},
            {"name": "bg_mid", "parallax_x": 0.5, "parallax_y": 0.75, "pieces": [{"image": str(tile_p), "x": 576.0, "y": 500.0}]},
            {"name": "mg", "parallax_x": 1.0, "parallax_y": 1.0, "pieces": [{"image": str(tile_p), "x": 576.0, "y": 500.0}]},
        ],
    }
    manifest_p = tmp_path / "m2_2d.json"
    manifest_p.write_text(json.dumps(manifest), encoding="utf-8")

    report = convert_m2_room(manifest_p, tmp_path / "out", tex3ds_atlas_runner=_fake_atlas_runner)
    cvly = report["cvly"]
    assert (cvly["min_x"], cvly["min_y"], cvly["max_x"], cvly["max_y"]) == bounds

    # Moving Y from ref 1024 -> 308 (delta = -716) shifts screen Y by -parallax_y * (-716) * 5/8 = +447.5 * parallax_y
    expected_dy = [447.5 * 0.5, 447.5 * 0.75, 447.5 * 1.0]
    for idx, layer in enumerate(cvly["layers"]):
        piece = cvly["pieces"][layer["first_piece"]]
        _, y_ref = project_piece_screen(
            piece["x"], piece["y"], layer["parallax_x"], layer["parallax_y"],
            cvly["ref_x"], cvly["ref_y"], 576.0, 1024.0, bounds
        )
        _, y_top = project_piece_screen(
            piece["x"], piece["y"], layer["parallax_x"], layer["parallax_y"],
            cvly["ref_x"], cvly["ref_y"], 576.0, 308.0, bounds
        )
        assert (y_top - y_ref) == pytest.approx(expected_dy[idx])

        # Clamping at top (min_y = 308) and bottom (max_y = 1184)
        assert clamp_camera(100.0, 0.0, *bounds) == (320.0, 308.0)
        assert clamp_camera(2000.0, 2000.0, *bounds) == (1472.0, 1184.0)
        _, y_under = project_piece_screen(
            piece["x"], piece["y"], layer["parallax_x"], layer["parallax_y"],
            cvly["ref_x"], cvly["ref_y"], 576.0, -500.0, bounds
        )
        assert y_under == pytest.approx(y_top)
        _, y_bot = project_piece_screen(
            piece["x"], piece["y"], layer["parallax_x"], layer["parallax_y"],
            cvly["ref_x"], cvly["ref_y"], 576.0, 1184.0, bounds
        )
        _, y_over = project_piece_screen(
            piece["x"], piece["y"], layer["parallax_x"], layer["parallax_y"],
            cvly["ref_x"], cvly["ref_y"], 576.0, 2500.0, bounds
        )
        assert y_over == pytest.approx(y_bot)

