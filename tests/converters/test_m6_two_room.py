"""Unit and integration tests for M6 two-room art generation, reproducible packing, and validation."""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

import pytest

from converters.cvstodia_conv.cli import main as cli_main
from converters.cvstodia_conv.m3_collision import convert_m3_collision
from converters.cvstodia_conv.m6_fixture import generate_m6_fixture_manifest
from converters.cvstodia_conv.m6_two_room import (
    T3X_HEADER_STRUCT,
    generate_m6_art_sources,
    inspect_t3x_header,
    pack_m6_data,
    validate_m6_data,
)


def _fake_tex3ds_runner(png_paths: list[Path], out_t3x: Path, header_path: Path) -> dict[str, int]:
    """Deterministic stub for tex3ds --atlas emitting a valid 5-byte RGBA8 2D T3X header (256x256)."""
    header = T3X_HEADER_STRUCT.pack(len(png_paths), (5 << 3) | 5, 0, 0)
    payload_parts = [header]
    mapping: dict[str, int] = {}
    hdr_lines: list[str] = []
    for idx, png in enumerate(png_paths):
        raw = png.read_bytes()
        payload_parts.append(hashlib.sha256(raw).digest())
        mapping[png.stem] = idx
        hdr_lines.append(f"#define {header_path.stem}_{png.stem}_idx {idx}")
    out_t3x.parent.mkdir(parents=True, exist_ok=True)
    out_t3x.write_bytes(b"".join(payload_parts))
    header_path.parent.mkdir(parents=True, exist_ok=True)
    header_path.write_text("\n".join(hdr_lines) + "\n", encoding="utf-8")
    return mapping


def test_t3x_header_parser_and_rejections(tmp_path: Path):
    good = tmp_path / "good.t3x"
    good.write_bytes(T3X_HEADER_STRUCT.pack(4, (7 << 3) | 6, 0, 0) + b"\x00" * 16)
    info = inspect_t3x_header(good)
    assert info["subtexture_count"] == 4
    assert info["width"] == 512
    assert info["height"] == 1024
    assert info["gpu_texture_bytes"] == 512 * 1024 * 4

    bad_fmt = tmp_path / "bad_fmt.t3x"
    bad_fmt.write_bytes(T3X_HEADER_STRUCT.pack(1, (5 << 3) | 5, 1, 0))
    with pytest.raises(ValueError, match="RGBA8"):
        inspect_t3x_header(bad_fmt)

    bad_empty = tmp_path / "bad_empty.t3x"
    bad_empty.write_bytes(T3X_HEADER_STRUCT.pack(0, (5 << 3) | 5, 0, 0))
    with pytest.raises(ValueError, match="0 subtextures"):
        inspect_t3x_header(bad_empty)


def test_m6_two_room_determinism_and_validation(tmp_path: Path):
    src_dir = tmp_path / "src"
    preview_dir = tmp_path / "preview"
    gen = generate_m6_art_sources(src_dir, preview_dir=preview_dir)
    assert gen["pose_count"] == 15
    assert (preview_dir / "room_a_preview.png").is_file()
    assert (preview_dir / "room_b_preview.png").is_file()
    assert (preview_dir / "sentinel_facing_review.png").is_file()

    # Check refined target_windup frame 0 already lifts above py-40 (crop_h > 40)
    tw_manifest = json.loads(
        (src_dir / "room-a" / "clips" / "target_windup" / "clip_manifest.json").read_text(encoding="utf-8")
    )
    assert tw_manifest["frame_count"] == 6
    assert tw_manifest["frames"][0]["crop"][3] > 40

    fixture_res = generate_m6_fixture_manifest(tmp_path / "fixture")
    fixture_path = Path(fixture_res["manifest_path"])

    data_1 = tmp_path / "run1" / "data"
    data_2 = tmp_path / "run2" / "data"
    res_1 = pack_m6_data(src_dir, data_1, tex3ds_atlas_runner=_fake_tex3ds_runner)
    res_2 = pack_m6_data(src_dir, data_2, tex3ds_atlas_runner=_fake_tex3ds_runner)

    expected_rel = {
        "player.cvan",
        "player.t3x",
        "room-a/room.cvco",
        "room-a/room.cvly",
        "room-a/page-0.t3x",
        "room-b/room.cvco",
        "room-b/room.cvly",
        "room-b/page-0.t3x",
    }
    assert set(res_1["files"].keys()) == expected_rel
    assert res_1["files"] == res_2["files"]

    val = validate_m6_data(data_1, fixture_path)
    assert val["valid"] is True
    assert val["shared_actor"]["clips"] == 15
    assert val["shared_actor"]["frames"] == 47
    assert val["rooms"]["room-a"]["cvly_pieces"] == 4
    assert val["rooms"]["room-b"]["cvly_pieces"] == 4


def test_m6_validate_data_rejects_corrupt_or_mismatched_files(tmp_path: Path):
    src_dir = tmp_path / "src"
    generate_m6_art_sources(src_dir)
    fixture_path = Path(generate_m6_fixture_manifest(tmp_path / "fixture")["manifest_path"])
    data_dir = tmp_path / "data"
    pack_m6_data(src_dir, data_dir, tex3ds_atlas_runner=_fake_tex3ds_runner)

    # Corrupt Room B CVCO spawn -> rejected
    bad_col = {
        "spawn": [99.0, 192.0],
        "shapes": [{"type": 0, "x0": 0.0, "y0": 192.0, "x1": 320.0, "y1": 224.0}],
    }
    cvco_b_path = data_dir / "room-b" / "room.cvco"
    orig_cvco_b = cvco_b_path.read_bytes()
    convert_m3_collision(bad_col, out_path=cvco_b_path)
    try:
        with pytest.raises(ValueError, match="spawn_feet"):
            validate_m6_data(data_dir, fixture_path)
    finally:
        cvco_b_path.write_bytes(orig_cvco_b)

    # Truncate Room A page-0.t3x -> rejected
    page_a = data_dir / "room-a" / "page-0.t3x"
    orig_page = page_a.read_bytes()
    page_a.write_bytes(b"BAD")
    try:
        with pytest.raises(ValueError, match="too small"):
            validate_m6_data(data_dir, fixture_path)
    finally:
        page_a.write_bytes(orig_page)

    # Missing player.cvan -> rejected
    cvan_path = data_dir / "player.cvan"
    orig_cvan = cvan_path.read_bytes()
    cvan_path.unlink()
    try:
        with pytest.raises(FileNotFoundError, match="player.cvan"):
            validate_m6_data(data_dir, fixture_path)
    finally:
        cvan_path.write_bytes(orig_cvan)


def test_m6_cli_generate_art_subcommand(tmp_path: Path, capsys):
    src_dir = tmp_path / "cli_src"
    assert cli_main(["m6-generate-art", str(src_dir)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["pose_count"] == 15
    assert Path(out["room_a_pack_manifest"]).is_file()
    assert Path(out["room_b_room_manifest"]).is_file()
