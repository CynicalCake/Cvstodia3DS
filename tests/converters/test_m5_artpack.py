"""Unit and integration tests for M5 interchangeable external art packager."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from converters.cvstodia_conv.cli import main as cli_main
from converters.cvstodia_conv.m3_clips import CVAN_M4_POSES
from converters.cvstodia_conv.m5_artpack import (
    CVAN_CLIP_COUNT,
    generate_m5_art_sources,
    pack_cvan,
    pack_m5_sd,
    read_cvan,
    validate_m5_pack_manifest,
)


def _fake_tex3ds_runner(png_paths: list[Path], out_t3x: Path, header_path: Path) -> dict[str, int]:
    """Deterministic stub for tex3ds --atlas used in fast unit tests."""
    payload_parts = [b"T3XS"]
    mapping: dict[str, int] = {}
    hdr_lines: list[str] = []
    for idx, png in enumerate(png_paths):
        raw = png.read_bytes()
        digest = hashlib.sha256(raw).digest()
        payload_parts.append(digest)
        mapping[png.stem] = idx
        hdr_lines.append(f"#define {header_path.stem}_{png.stem}_idx {idx}")
    out_t3x.parent.mkdir(parents=True, exist_ok=True)
    out_t3x.write_bytes(b"".join(payload_parts))
    header_path.parent.mkdir(parents=True, exist_ok=True)
    header_path.write_text("\n".join(hdr_lines) + "\n", encoding="utf-8")
    return mapping


def test_cvan_binary_roundtrip_and_corruption_rejection():
    clips = [{"id": 0, "loop": True, "first": 0, "count": 2}, {"id": 5, "loop": False, "first": 2, "count": 1}]
    frames = [
        {"subtexture": 0, "width": 20, "height": 32, "offset_x": -10.0, "offset_y": -32.0, "duration_us": 100_000},
        {"subtexture": 1, "width": 22, "height": 32, "offset_x": -11.0, "offset_y": -32.0, "duration_us": 100_000},
        {"subtexture": 2, "width": 30, "height": 34, "offset_x": -10.0, "offset_y": -34.0, "duration_us": 66_667},
    ]
    blob = pack_cvan(clips, frames)
    assert len(blob) == 16 + 2 * 8 + 3 * 28

    parsed = read_cvan(blob, subtex_count=3)
    assert parsed["clip_count"] == 2
    assert parsed["frame_count"] == 3
    assert parsed["clips"][0]["pose"] == "idle"
    assert parsed["clips"][0]["duration_us"] == 200_000
    assert parsed["clips"][1]["pose"] == "windup"

    with pytest.raises(ValueError, match="Missing required M4 poses"):
        read_cvan(blob, require_all_m4_poses=True)

    with pytest.raises(ValueError, match="subtexture"):
        read_cvan(blob, subtex_count=2)

    with pytest.raises(ValueError, match="magic"):
        read_cvan(b"BAD!" + blob[4:])

    with pytest.raises(ValueError, match="size mismatch"):
        read_cvan(blob[:-1])

    bad_ppu = [{**frames[0], "ppu": 16.0}]
    with pytest.raises(ValueError, match="ppu"):
        pack_cvan([{"id": 0, "loop": True, "first": 0, "count": 1}], bad_ppu)


def test_minimal_art_pack_determinism_and_zip(tmp_path: Path):
    src_dir = tmp_path / "src"
    gen = generate_m5_art_sources(src_dir, variant="minimal")
    assert gen["pose_count"] == CVAN_CLIP_COUNT
    assert gen["room_pieces"] == 4

    fake_boot = tmp_path / "boot.3dsx"
    fake_boot.write_bytes(b"3DSX" + b"\x00" * 60)

    out_a = tmp_path / "run_a"
    out_b = tmp_path / "run_b"
    res_a = pack_m5_sd(
        src_dir / "pack_manifest.json",
        out_a,
        executable=fake_boot,
        sd_subdir="3ds/cvstodia-m5",
        tex3ds_atlas_runner=_fake_tex3ds_runner,
    )
    res_b = pack_m5_sd(
        src_dir / "pack_manifest.json",
        out_b,
        executable=fake_boot,
        sd_subdir="3ds/cvstodia-m5",
        tex3ds_atlas_runner=_fake_tex3ds_runner,
    )

    assert res_a["zip_sha256"] == res_b["zip_sha256"]
    assert res_a["cvan"]["clips"] == CVAN_CLIP_COUNT
    assert res_a["cvan"]["frames"] == CVAN_CLIP_COUNT
    assert res_a["room"] == {"pages": 1, "pieces": 4}
    assert set(res_a["files"].keys()) == {
        "boot.3dsx",
        "page-0.t3x",
        "player.cvan",
        "player.t3x",
        "room.cvco",
        "room.cvly",
    }
    for name in res_a["files"]:
        assert res_a["files"][name]["sha256"] == res_b["files"][name]["sha256"]

    with ZipFile(res_a["zip_path"], "r") as zf:
        assert zf.testzip() is None
        assert sorted(zf.namelist()) == sorted(f"3ds/cvstodia-m5/{name}" for name in res_a["files"])


def test_validation_rejects_missing_files_and_poses(tmp_path: Path):
    src_dir = tmp_path / "src"
    generate_m5_art_sources(src_dir, variant="minimal")
    pack_path = src_dir / "pack_manifest.json"
    base_pack = json.loads(pack_path.read_text(encoding="utf-8"))

    # Missing pose
    missing_pose = json.loads(json.dumps(base_pack))
    del missing_pose["clips"]["target_hit"]
    mp_path = src_dir / "pack_missing_pose.json"
    mp_path.write_text(json.dumps(missing_pose), encoding="utf-8")
    with pytest.raises(ValueError, match="target_hit"):
        validate_m5_pack_manifest(mp_path)

    # Bad executable header
    bad_exe = tmp_path / "bad.3dsx"
    bad_exe.write_bytes(b"NOT3")
    with pytest.raises(ValueError, match="3DSX"):
        validate_m5_pack_manifest(pack_path, executable=bad_exe)

    # Missing executable
    with pytest.raises(FileNotFoundError, match="boot.3dsx"):
        validate_m5_pack_manifest(pack_path, executable=tmp_path / "missing.3dsx")

    # Missing room PNG
    tile_path = src_dir / "room" / "cloister_q0_0.png"
    tile_backup = tile_path.read_bytes()
    tile_path.unlink()
    try:
        with pytest.raises(FileNotFoundError, match="cloister_q0_0.png"):
            validate_m5_pack_manifest(pack_path)
    finally:
        tile_path.write_bytes(tile_backup)

    # Missing clip sheet PNG
    sheet_path = src_dir / "clips" / "active" / "sheet.png"
    sheet_backup = sheet_path.read_bytes()
    sheet_path.unlink()
    try:
        with pytest.raises(FileNotFoundError, match="active"):
            validate_m5_pack_manifest(pack_path)
    finally:
        sheet_path.write_bytes(sheet_backup)


def test_validation_rejects_bad_foot_pivots_and_m4_phases(tmp_path: Path):
    src_dir = tmp_path / "src"
    generate_m5_art_sources(src_dir, variant="minimal")
    pack_path = src_dir / "pack_manifest.json"

    # Tamper grounded foot pivot in idle clip (consistent with pivot_unity_norm so only foot check trips)
    idle_manifest_p = src_dir / "clips" / "idle" / "clip_manifest.json"
    orig_idle = idle_manifest_p.read_text(encoding="utf-8")
    bad_pivot = json.loads(orig_idle)
    fr0 = bad_pivot["frames"][0]
    orig_w, orig_h = fr0["orig_size"]
    # Move pivot Y up by 10 px -> bottom offset becomes +10 px > 2 px
    new_py = (1.0 - fr0["pivot_unity_norm"][1]) * orig_h - 10.0
    fr0["pivot_unity_norm"][1] = round(1.0 - new_py / orig_h, 8)
    px_r = fr0["pivot_unity_norm"][0] * orig_w
    py_r = (1.0 - fr0["pivot_unity_norm"][1]) * orig_h
    fr0["pivot_top_left_px"] = [round(px_r, 6), round(py_r, 6)]
    fr0["draw_offset_px"] = [round(fr0["crop"][0] - px_r, 6), round(fr0["crop"][1] - py_r, 6)]
    idle_manifest_p.write_text(json.dumps(bad_pivot), encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="grounded foot bottom"):
            validate_m5_pack_manifest(pack_path)
    finally:
        idle_manifest_p.write_text(orig_idle, encoding="utf-8")

    # Tamper horizontal pivot outside crop width
    bad_horiz = json.loads(orig_idle)
    fr0 = bad_horiz["frames"][0]
    orig_w, orig_h = fr0["orig_size"]
    fr0["pivot_unity_norm"][0] = 0.0
    px_r = 0.0
    py_r = (1.0 - fr0["pivot_unity_norm"][1]) * orig_h
    fr0["pivot_top_left_px"] = [round(px_r, 6), round(py_r, 6)]
    fr0["draw_offset_px"] = [round(fr0["crop"][0] - px_r, 6), round(fr0["crop"][1] - py_r, 6)]
    idle_manifest_p.write_text(json.dumps(bad_horiz), encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="horizontal foot pivot"):
            validate_m5_pack_manifest(pack_path)
    finally:
        idle_manifest_p.write_text(orig_idle, encoding="utf-8")

    # Tamper M4 combat phase duration (target_windup != 400 ms)
    tw_manifest_p = src_dir / "clips" / "target_windup" / "clip_manifest.json"
    orig_tw = tw_manifest_p.read_text(encoding="utf-8")
    bad_tw = json.loads(orig_tw)
    bad_tw["frames"][0]["duration_s"] = 0.1
    bad_tw["duration_s"] = 0.1
    tw_manifest_p.write_text(json.dumps(bad_tw), encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="M4 60 Hz budget"):
            validate_m5_pack_manifest(pack_path)
    finally:
        tw_manifest_p.write_text(orig_tw, encoding="utf-8")

    # Tamper loop flag
    bad_loop = json.loads(orig_tw)
    bad_loop["loop"] = True
    tw_manifest_p.write_text(json.dumps(bad_loop), encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="loop=False"):
            validate_m5_pack_manifest(pack_path)
    finally:
        tw_manifest_p.write_text(orig_tw, encoding="utf-8")


def test_cli_inspect_cvan(tmp_path: Path, capsys):
    cvan_path = tmp_path / "player.cvan"
    cvan_path.write_bytes(
        pack_cvan(
            [{"id": p, "loop": (p in (0, 1, 3, 9)), "first": p, "count": 1} for p in range(CVAN_CLIP_COUNT)],
            [
                {"subtexture": p, "width": 20, "height": 32, "offset_x": -10.0, "offset_y": -32.0, "duration_us": 100_000}
                for p in range(CVAN_CLIP_COUNT)
            ],
        )
    )
    assert cli_main(["inspect", str(cvan_path)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["magic"] == "CVAN"
    assert out["clip_count"] == CVAN_CLIP_COUNT
    assert out["frame_count"] == CVAN_CLIP_COUNT


def test_complete_variant_all_poses_frames_and_determinism(tmp_path: Path):
    src_dir = tmp_path / "complete_src"
    gen = generate_m5_art_sources(src_dir, variant="complete")
    assert gen["variant"] == "complete"
    assert gen["pose_count"] == CVAN_CLIP_COUNT

    expected_counts = {
        "idle": 4,
        "run": 6,
        "jump": 3,
        "fall": 3,
        "dash": 4,
        "windup": 2,
        "active": 3,
        "recovery": 3,
        "down": 1,
        "target_idle": 2,
        "target_windup": 6,
        "target_active": 3,
        "target_recovery": 4,
        "target_hit": 2,
        "target_down": 1,
    }
    assert set(expected_counts.keys()) == set(CVAN_M4_POSES.keys())

    validated = validate_m5_pack_manifest(src_dir / "pack_manifest.json")
    for clip_info in validated["clips_ordered"]:
        assert clip_info["manifest"]["frame_count"] == expected_counts[clip_info["pose"]]

    fake_boot = tmp_path / "boot.3dsx"
    fake_boot.write_bytes(b"3DSX" + b"\x01" * 60)

    res_1 = pack_m5_sd(
        src_dir / "pack_manifest.json",
        tmp_path / "out1",
        executable=fake_boot,
        tex3ds_atlas_runner=_fake_tex3ds_runner,
    )
    res_2 = pack_m5_sd(
        src_dir / "pack_manifest.json",
        tmp_path / "out2",
        executable=fake_boot,
        tex3ds_atlas_runner=_fake_tex3ds_runner,
    )
    assert res_1["cvan"]["clips"] == 15
    assert res_1["cvan"]["frames"] == sum(expected_counts.values())
    assert res_1["zip_sha256"] == res_2["zip_sha256"]
    for name in res_1["files"]:
        assert res_1["files"][name]["sha256"] == res_2["files"][name]["sha256"]

