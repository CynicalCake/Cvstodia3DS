"""Unit tests for M1 CVSM v1 descriptor and Tex3DS sprite conversion."""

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
from converters.cvstodia_conv.m1_sprite import (
    CVSM_MAGIC,
    CVSM_STRUCT,
    compute_draw_offset,
    convert_m1_sprite,
    generate_synthetic_m1_fixture,
    pack_cvsm,
    read_cvsm,
    unity_pivot_to_top_left_px,
)


def _has_wsl_tex3ds() -> bool:
    if shutil.which("tex3ds"):
        return True
    try:
        r = subprocess.run(
            ["wsl", "-d", "Ubuntu", "--", "bash", "-lc", "test -x /opt/devkitpro/tools/bin/tex3ds"],
            capture_output=True,
            timeout=5,
        )
        return r.returncode == 0
    except Exception:
        return False


def test_synthetic_fixture_cvsm_bytes_and_pixels(tmp_path: Path):
    png_path, meta_path = generate_synthetic_m1_fixture(tmp_path / "in")
    assert png_path.exists()
    assert meta_path.exists()

    with Image.open(png_path) as im:
        assert im.size == (16, 24)
        arr = np.asarray(im.convert("RGBA"))
        # Alpha bounding box must strictly match (3, 5, 3+9, 5+13) = (3, 5, 12, 18)
        assert im.getchannel("A").getbbox() == (3, 5, 12, 18)
        # Verify translucent zone exists (0 < alpha < 255)
        assert np.any((arr[..., 3] > 0) & (arr[..., 3] < 255))

    def fake_tex3ds(frame_png: Path, out_t3x: Path) -> None:
        assert frame_png.exists()
        with Image.open(frame_png) as cropped:
            assert cropped.size == (9, 13)
        out_t3x.write_bytes(b"TEX3DS_SYN_PLACEHOLDER")

    out_dir = tmp_path / "out"
    res = convert_m1_sprite(png_path, meta_path, out_dir, tex3ds_runner=fake_tex3ds)

    cvsm_bytes = (out_dir / "sprite.cvsm").read_bytes()
    assert len(cvsm_bytes) == 32
    expected_bytes = struct.pack(
        "<4sHHHHHHHHfff",
        b"CVSM",
        1,
        0,
        16,
        24,
        3,
        5,
        9,
        13,
        7.5,
        22.0,
        32.0,
    )
    assert cvsm_bytes == expected_bytes

    desc = res["cvsm"]
    assert desc["orig_w"] == 16 and desc["orig_h"] == 24
    assert (desc["crop_x"], desc["crop_y"], desc["crop_w"], desc["crop_h"]) == (3, 5, 9, 13)
    assert (desc["pivot_x"], desc["pivot_y"]) == (7.5, 22.0)
    assert desc["ppu"] == 32.0
    assert compute_draw_offset(desc) == pytest.approx((-4.5, -17.0))

    # Cropped PNG preserves asymmetric corner colors and translucent alpha band
    with Image.open(out_dir / "frame.png") as crop_im:
        assert crop_im.size == (9, 13)
        c_arr = np.asarray(crop_im)
        assert tuple(c_arr[0, 0]) == (255, 32, 32, 255)    # top-left red
        assert tuple(c_arr[0, 8]) == (32, 255, 64, 255)    # top-right green
        assert tuple(c_arr[12, 0]) == (48, 96, 255, 255)   # bottom-left blue
        assert tuple(c_arr[12, 8]) == (255, 240, 32, 255)  # bottom-right yellow
        assert c_arr[5, 4, 3] == 128                       # translucent interior strip


def test_unity_normalized_pivot_conversion(tmp_path: Path):
    # Unity normalized pivot (0.5, 0.0) on 100x80 => top-left px (50.0, 80.0)
    px, py = unity_pivot_to_top_left_px(0.5, 0.0, 100, 80)
    assert (px, py) == pytest.approx((50.0, 80.0))

    im = Image.new("RGBA", (20, 40), (0, 0, 0, 0))
    for y in range(10, 30):
        for x in range(4, 14):
            im.putpixel((x, y), (10, 200, 50, 255))
    img_p = tmp_path / "u.png"
    meta_p = tmp_path / "u.json"
    im.save(img_p)
    meta_p.write_text(
        json.dumps({
            "orig_w": 20,
            "orig_h": 40,
            "auto_crop": True,
            "pivot": [0.5, 0.25],
            "pivot_space": "unity_normalized",
            "ppu": 32.0,
        }),
        encoding="utf-8",
    )

    out_dir = tmp_path / "out"
    res = convert_m1_sprite(img_p, meta_p, out_dir, tex3ds_runner=lambda s, d: d.write_bytes(b"T3X"))
    desc = res["cvsm"]
    assert (desc["crop_x"], desc["crop_y"], desc["crop_w"], desc["crop_h"]) == (4, 10, 10, 20)
    assert desc["pivot_x"] == pytest.approx(10.0)
    assert desc["pivot_y"] == pytest.approx(30.0)
    assert compute_draw_offset(desc) == pytest.approx((-6.0, -20.0))


def test_cvsm_validation_rejects_corrupt_and_incoherent_descriptors():
    valid = pack_cvsm(16, 24, 3, 5, 9, 13, 7.5, 22.0, 32.0)
    assert len(valid) == 32

    # Truncated
    with pytest.raises(ValueError, match="32 bytes"):
        read_cvsm(valid[:31])

    # Bad magic
    with pytest.raises(ValueError, match="magic"):
        read_cvsm(b"BAD!" + valid[4:])

    # Bad version
    bad_ver = CVSM_STRUCT.pack(CVSM_MAGIC, 2, 0, 16, 24, 3, 5, 9, 13, 7.5, 22.0, 32.0)
    with pytest.raises(ValueError, match="version"):
        read_cvsm(bad_ver)

    # Non-zero reserved
    bad_res = CVSM_STRUCT.pack(CVSM_MAGIC, 1, 1, 16, 24, 3, 5, 9, 13, 7.5, 22.0, 32.0)
    with pytest.raises(ValueError, match="reserved"):
        read_cvsm(bad_res)

    # Non-finite float
    bad_nan = CVSM_STRUCT.pack(CVSM_MAGIC, 1, 0, 16, 24, 3, 5, 9, 13, math.nan, 22.0, 32.0)
    with pytest.raises(ValueError, match="finite"):
        read_cvsm(bad_nan)

    # Non-positive PPU
    bad_ppu = CVSM_STRUCT.pack(CVSM_MAGIC, 1, 0, 16, 24, 3, 5, 9, 13, 7.5, 22.0, 0.0)
    with pytest.raises(ValueError, match="ppu"):
        read_cvsm(bad_ppu)

    # Crop exceeds original frame
    bad_crop = CVSM_STRUCT.pack(CVSM_MAGIC, 1, 0, 16, 24, 10, 5, 9, 13, 7.5, 22.0, 32.0)
    with pytest.raises(ValueError, match="exceeds"):
        read_cvsm(bad_crop)


def test_unity_sprite_rect_sheet_slice_and_autocrop(tmp_path: Path):
    """Verify slicing a single frame from a synthetic Texture2D sheet via bottom-left m_Rect."""
    sheet = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    # Target m_Rect: bottom-left (x=10, y=20, w=12, h=16) => top-left (10, 64-(20+16)=28, 22, 44)
    # Paint opaque pixels at local (2..10, 3..14) => 8x11 alpha bbox inside 12x16 frame
    for ly in range(3, 14):
        for lx in range(2, 10):
            sheet.putpixel((10 + lx, 28 + ly), (180, 60, 40, 255))

    sheet_p = tmp_path / "sheet.png"
    meta_p = tmp_path / "meta.json"
    sheet.save(sheet_p)
    meta_p.write_text(
        json.dumps({
            "unity_sprite_rect": [10.0, 20.0, 12.0, 16.0],
            "auto_crop": True,
            "pivot": [0.5, 0.25],
            "pivot_space": "unity_normalized",
            "ppu": 32.0,
        }),
        encoding="utf-8",
    )

    out_dir = tmp_path / "out_sheet"
    res = convert_m1_sprite(sheet_p, meta_p, out_dir, tex3ds_runner=lambda s, d: d.write_bytes(b"T3X"))
    desc = res["cvsm"]
    assert (desc["orig_w"], desc["orig_h"]) == (12, 16)
    assert (desc["crop_x"], desc["crop_y"], desc["crop_w"], desc["crop_h"]) == (2, 3, 8, 11)
    assert desc["pivot_x"] == pytest.approx(6.0)
    assert desc["pivot_y"] == pytest.approx(12.0)
    assert compute_draw_offset(desc) == pytest.approx((-4.0, -9.0))


@pytest.mark.skipif(not _has_wsl_tex3ds(), reason="tex3ds not available locally or in WSL Ubuntu")
def test_cli_synthetic_end_to_end_with_tex3ds(tmp_path: Path):
    in_dir = tmp_path / "fixture"
    out_dir = tmp_path / "pkg"
    assert cli_main(["m1-synthetic", str(in_dir)]) == 0
    assert cli_main([
        "m1-sprite",
        str(in_dir / "synthetic_frame.png"),
        str(in_dir / "synthetic_meta.json"),
        str(out_dir),
    ]) == 0
    assert (out_dir / "sprite.cvsm").stat().st_size == 32
    t3x_data = (out_dir / "sprite.t3x").read_bytes()
    assert len(t3x_data) > 0
    assert cli_main(["inspect", str(out_dir / "sprite.cvsm")]) == 0
