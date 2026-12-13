"""Unit and integration tests for M7 generic local asset packager, validator, and auditor (synthetic only)."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from converters.cvstodia_conv.cli import main as cli_main
from converters.cvstodia_conv.m1_sprite import convert_m1_sprite, pack_cvsm
from converters.cvstodia_conv.m5_artpack import _write_single_pose_clip, _render_target_clip_complete
from converters.cvstodia_conv.m6_two_room import T3X_HEADER_STRUCT
from converters.cvstodia_conv.m7_local import (
    audit_local_package,
    pack_local_cvan,
    pack_local_package,
    validate_local_clip_pivots,
    validate_local_encounter,
)


def _fake_tex3ds_runner(png_paths: list[Path], out_t3x: Path, header_path: Path) -> dict[str, int]:
    """Deterministic stub for tex3ds --atlas emitting a valid 5-byte RGBA8 2D T3X header (256x256)."""
    header = T3X_HEADER_STRUCT.pack(len(png_paths), (5 << 3) | 5, 0, 0)
    payload = [header]
    mapping: dict[str, int] = {}
    hdr_lines: list[str] = []
    for idx, png in enumerate(png_paths):
        payload.append(hashlib.sha256(png.read_bytes()).digest())
        mapping[png.stem] = idx
        hdr_lines.append(f"#define {header_path.stem}_{png.stem}_idx {idx}")
    out_t3x.parent.mkdir(parents=True, exist_ok=True)
    out_t3x.write_bytes(b"".join(payload))
    header_path.parent.mkdir(parents=True, exist_ok=True)
    header_path.write_text("\n".join(hdr_lines) + "\n", encoding="utf-8")
    return mapping


def _make_synthetic_clip(
    out_dir: Path,
    pose_name: str,
    pose_id: int,
    *,
    loop: bool = True,
    foot_lift_px: int = 0,
    durations_us: list[int] | None = None,
) -> tuple[Path, Path]:
    """Create a synthetic clip_manifest.json + sheet.png with configurable mid-stride foot lift."""
    w, h = 48, 56
    px, py = 24, 48
    durs = durations_us or [40_000, 40_000]
    frames: list[tuple[Image.Image, tuple[float, float]]] = []
    for i in range(len(durs)):
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(im)
        lift = foot_lift_px if i % 2 == 1 else 0
        draw.rectangle((16, 12 - lift, 32, py - 1 - lift), fill=(180, 70, 90, 255))
        frames.append((im, (float(px), float(py))))
    res = _write_single_pose_clip(out_dir, pose_name, pose_id, loop, durs, frames)
    return res["manifest"], res["sheet"]


def test_local_pivot_validation_allows_stride_lift_and_rejects_broken_pivots():
    # Mid-stride lift of 5 px (bottom_offset = -5.0) is valid for real run frames
    ok_frames = [
        {"draw_offset_px": [-20.0, -64.0], "crop": [0, 0, 44, 64]},
        {"draw_offset_px": [-20.0, -69.0], "crop": [0, 0, 44, 64]},
    ]
    res = validate_local_clip_pivots("run", ok_frames)
    assert res["bottom_offset_range_px"] == [-5.0, 0.0]

    # Sunken foot > 2.0 px rejected
    sunken = [{"draw_offset_px": [-20.0, -58.0], "crop": [0, 0, 44, 64]}]
    with pytest.raises(ValueError, match="sinks below"):
        validate_local_clip_pivots("run", sunken)

    # Horizontal pivot outside crop rejected
    bad_x = [{"draw_offset_px": [0.0, -64.0], "crop": [0, 0, 44, 64]}]
    with pytest.raises(ValueError, match="horizontal foot pivot"):
        validate_local_clip_pivots("run", bad_x)


def test_pack_local_cvan_partial_and_separate_enemy_determinism(tmp_path: Path):
    run_m, run_s = _make_synthetic_clip(tmp_path / "clips" / "run", "run", 1, foot_lift_px=5)
    idle_m, idle_s = _make_synthetic_clip(tmp_path / "clips" / "idle", "idle", 0, durations_us=[120_000, 120_000])

    # Single-pose run atlas (like M3 real)
    out_1 = tmp_path / "cvan_run_1"
    out_2 = tmp_path / "cvan_run_2"
    r1 = pack_local_cvan([(run_m, run_s)], out_1, tex3ds_atlas_runner=_fake_tex3ds_runner)
    r2 = pack_local_cvan([(run_m, None)], out_2, tex3ds_atlas_runner=_fake_tex3ds_runner)
    assert r1["cvan_sha256"] == r2["cvan_sha256"]
    assert r1["t3x"]["sha256"] == r2["t3x"]["sha256"]
    assert r1["scope"] == "player_only"
    assert r1["present_poses"] == ["run"]
    assert "idle" in r1["missing_movement_poses"]

    # Multi-pose partial player atlas
    out_p = tmp_path / "cvan_player_partial"
    rp = pack_local_cvan([(idle_m, idle_s), (run_m, run_s)], out_p, tex3ds_atlas_runner=_fake_tex3ds_runner)
    assert rp["clip_count"] == 2
    assert rp["present_poses"] == ["idle", "run"]
    assert rp["scope"] == "player_only"

    # Separate enemy atlas (--stem enemy)
    e_durs, e_frames = _render_target_clip_complete("target_idle")
    e_res = _write_single_pose_clip(tmp_path / "clips" / "target_idle", "target_idle", 9, True, e_durs, e_frames)
    out_e = tmp_path / "cvan_enemy"
    re_res = pack_local_cvan(
        [(e_res["manifest"], e_res["sheet"])],
        out_e,
        output_stem="enemy",
        tex3ds_atlas_runner=_fake_tex3ds_runner,
    )
    assert re_res["stem"] == "enemy"
    assert re_res["scope"] == "enemy_only"
    assert re_res["present_poses"] == ["target_idle"]
    assert (out_e / "enemy.cvan").is_file()
    assert (out_e / "enemy.t3x").is_file()


def test_pack_local_package_custom_geometry_encounter_and_audit(tmp_path: Path):
    src = tmp_path / "src"
    src.mkdir()

    # Non-M4 room geometry (spawn at (576, 896), east flat floor at y=1280)
    col = {
        "name": "Custom_Local_Room",
        "spawn": [576.0, 896.0],
        "shapes": [
            {"type": 0, "x0": 0.0, "y0": 0.0, "x1": 64.0, "y1": 1280.0},
            {"type": 0, "x0": 512.0, "y0": 896.0, "x1": 640.0, "y1": 1024.0},
            {"type": 2, "x0": 640.0, "y0": 896.0, "x1": 1408.0, "y1": 1280.0},
            {"type": 0, "x0": 0.0, "y0": 1280.0, "x1": 1920.0, "y1": 1408.0},
            {"type": 0, "x0": 1728.0, "y0": 0.0, "x1": 1792.0, "y1": 1152.0},
            {"type": 1, "x0": 1536.0, "y0": 512.0, "x1": 1728.0, "y1": 512.0},
        ],
    }
    col_p = src / "collision_manifest.json"
    col_p.write_text(json.dumps(col), encoding="utf-8")

    # Simple 256x256 synthetic room piece
    room_png = src / "room_tile.png"
    Image.new("RGBA", (256, 256), (40, 60, 80, 255)).save(room_png, format="PNG")
    room_manifest = {
        "schema_version": 1,
        "ref_camera": [576.0, 1024.0],
        "camera_bounds": [320.0, 308.0, 1472.0, 1184.0],
        "layers": [
            {
                "name": "Main",
                "parallax_x": 1.0,
                "parallax_y": 1.0,
                "pieces": [{"image": "room_tile.png", "x": 448.0, "y": 896.0}],
            }
        ],
    }
    room_p = src / "room_manifest.json"
    room_p.write_text(json.dumps(room_manifest), encoding="utf-8")

    # Fallback M1 sprite
    fb_dir = src / "fallback"
    fb_dir.mkdir()
    fb_png = src / "fb.png"
    Image.new("RGBA", (32, 48), (200, 120, 80, 255)).save(fb_png, format="PNG")
    fb_meta = src / "fb_meta.json"
    fb_meta.write_text(
        json.dumps({"auto_crop": True, "pivot": [0.5, 0.0], "pivot_space": "unity_normalized", "ppu": 32.0}),
        encoding="utf-8",
    )
    # Write synthetic CVSM + T3X directly using pack_cvsm + stub T3X
    (fb_dir / "sprite.cvsm").write_bytes(pack_cvsm(32, 48, 0, 0, 32, 48, 16.0, 48.0, 32.0))
    (fb_dir / "sprite.t3x").write_bytes(T3X_HEADER_STRUCT.pack(1, (2 << 3) | 3, 0, 0) + b"\x00" * 8)

    run_m, run_s = _make_synthetic_clip(src / "clips" / "run", "run", 1, foot_lift_px=4)
    e_durs, e_frames = _render_target_clip_complete("target_idle")
    e_res = _write_single_pose_clip(src / "clips" / "target_idle", "target_idle", 9, True, e_durs, e_frames)

    encounter = {
        "schema_version": 1,
        "enemy_id": "test_sentinel",
        "start_feet": [1580.0, 1280.0],
        "initial_facing": -1,
        "patrol_bounds_x": [1480.0, 1680.0],
        "floor_y": 1280.0,
        "max_hp": 3,
    }
    local_manifest = {
        "schema_version": 1,
        "collision_manifest": "collision_manifest.json",
        "room_manifest": "room_manifest.json",
        "fallback_sprite_dir": "fallback",
        "player_clips": [{"manifest": str(run_m), "sheet": str(run_s)}],
        "enemy_clips": [{"manifest": str(e_res["manifest"]), "sheet": str(e_res["sheet"])}],
        "encounter": encounter,
    }
    cfg_p = src / "local_pack.json"
    cfg_p.write_text(json.dumps(local_manifest), encoding="utf-8")

    pkg_dir = tmp_path / "pkg"
    audit = pack_local_package(cfg_p, pkg_dir, tex3ds_atlas_runner=_fake_tex3ds_runner)
    assert audit["valid"] is True
    assert audit["room"]["cvco"]["spawn"] == [576.0, 896.0]
    assert audit["atlases"]["player"]["present_poses"] == ["run"]
    assert audit["atlases"]["enemy"]["present_poses"] == ["target_idle"]
    assert audit["encounter"]["start_feet"] == [1580.0, 1280.0]
    assert audit["pose_status"]["run"]["in_player_cvan"] is True
    assert audit["pose_status"]["idle"]["in_player_cvan"] is False
    assert "pack_into_player_cvan_t3x" in audit["pose_status"]["attack"]["pending"]

    # Unsupported encounter rejected
    bad_enc = {**encounter, "patrol_bounds_x": [1480.0, 1980.0]}
    with pytest.raises(ValueError, match="continuous solid CVCO floor"):
        validate_local_encounter(bad_enc, {"shapes": col["shapes"]})

    # Corrupt page-0.t3x -> audit rejects
    p0 = pkg_dir / "page-0.t3x"
    orig_p0 = p0.read_bytes()
    p0.write_bytes(b"BAD")
    try:
        with pytest.raises(ValueError, match="too small"):
            audit_local_package(pkg_dir)
    finally:
        p0.write_bytes(orig_p0)


def test_m7_cli_audit_and_pack_cvan(tmp_path: Path, capsys):
    src = tmp_path / "src"
    run_m, run_s = _make_synthetic_clip(src / "run", "run", 1)
    # Build minimal valid package via pack_local_package stubbed, then call m7-audit-local via CLI
    src.mkdir(parents=True, exist_ok=True)
    col = {"spawn": [64.0, 192.0], "shapes": [{"type": 0, "x0": 0.0, "y0": 192.0, "x1": 256.0, "y1": 224.0}]}
    (src / "col.json").write_text(json.dumps(col), encoding="utf-8")
    Image.new("RGBA", (128, 128), (10, 20, 30, 255)).save(src / "bg.png", format="PNG")
    rm = {
        "schema_version": 1,
        "ref_camera": [128.0, 112.0],
        "camera_bounds": [128.0, 112.0, 128.0, 112.0],
        "layers": [{"name": "bg", "parallax_x": 1.0, "parallax_y": 1.0, "pieces": [{"image": "bg.png", "x": 0.0, "y": 0.0}]}],
    }
    (src / "room.json").write_text(json.dumps(rm), encoding="utf-8")
    cfg = {
        "schema_version": 1,
        "collision_manifest": "col.json",
        "room_manifest": "room.json",
        "player_clips": [{"manifest": str(run_m), "sheet": str(run_s)}],
    }
    (src / "cfg.json").write_text(json.dumps(cfg), encoding="utf-8")
    pkg = tmp_path / "pkg"
    pack_local_package(src / "cfg.json", pkg, tex3ds_atlas_runner=_fake_tex3ds_runner)

    assert cli_main(["m7-audit-local", str(pkg), "--clip-manifest", str(run_m)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["valid"] is True
    assert out["pose_status"]["run"]["has_clip_manifest"] is True
    assert out["pose_status"]["run"]["in_player_cvan"] is True
