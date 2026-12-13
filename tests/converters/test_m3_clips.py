"""Unit and integration tests for M3 synthetic animation clips and manifest validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from converters.cvstodia_conv.cli import main as cli_main
from converters.cvstodia_conv.m3_clips import (
    CVAN_POSES,
    SYNTHETIC_CLIP_POSES,
    generate_synthetic_m3_clip,
    generate_synthetic_m3_clips,
    validate_clip_manifest,
)


def test_synthetic_clips_determinism_and_loop_variants(tmp_path: Path):
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    res_a = generate_synthetic_m3_clips(dir_a)
    res_b = generate_synthetic_m3_clips(dir_b)

    assert set(res_a["clips"].keys()) == set(SYNTHETIC_CLIP_POSES)
    assert res_a["index_sha256"] == res_b["index_sha256"]

    for pose in SYNTHETIC_CLIP_POSES:
        info_a = res_a["clips"][pose]
        info_b = res_b["clips"][pose]
        assert info_a["manifest_sha256"] == info_b["manifest_sha256"]
        assert info_a["sheet_sha256"] == info_b["sheet_sha256"]
        assert info_a["clip_id"] == CVAN_POSES[pose]

        manifest = json.loads((dir_a / pose / "clip_manifest.json").read_text(encoding="utf-8"))
        val = validate_clip_manifest(manifest, dir_a / pose / "sheet.png")
        assert val["frame_count"] == manifest["frame_count"]

    # Loop vs non-loop coverage
    idle_m = json.loads((dir_a / "idle" / "clip_manifest.json").read_text(encoding="utf-8"))
    jump_m = json.loads((dir_a / "jump" / "clip_manifest.json").read_text(encoding="utf-8"))
    fall_m = json.loads((dir_a / "fall" / "clip_manifest.json").read_text(encoding="utf-8"))
    dash_m = json.loads((dir_a / "dash" / "clip_manifest.json").read_text(encoding="utf-8"))

    assert idle_m["loop"] is True and idle_m["frame_count"] == 4
    assert fall_m["loop"] is True and fall_m["frame_count"] == 3
    assert jump_m["loop"] is False and jump_m["frame_count"] == 4
    assert dash_m["loop"] is False and dash_m["frame_count"] == 5

    # Verify non-zero alpha crops and lifted airborne pivots
    assert all(f["crop"][0] > 0 and f["crop"][1] > 0 for f in idle_m["frames"])
    assert any(f["pivot_unity_norm"][1] < 0.0 for f in jump_m["frames"])
    assert all(f["pivot_unity_norm"][1] > 0.0 for f in fall_m["frames"])


def test_validate_clip_manifest_rejects_tampering(tmp_path: Path):
    res = generate_synthetic_m3_clip("idle", tmp_path / "idle")
    manifest_path = Path(res["manifest_path"])
    sheet_path = Path(res["sheet_path"])
    base_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # Bad hash
    bad_hash = json.loads(json.dumps(base_manifest))
    bad_hash["source_sheet"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="sha256 mismatch"):
        validate_clip_manifest(bad_hash, sheet_path)

    # Bad crop bbox
    bad_crop = json.loads(json.dumps(base_manifest))
    bad_crop["frames"][0]["crop"][2] -= 1
    with pytest.raises(ValueError, match="alpha bbox"):
        validate_clip_manifest(bad_crop, sheet_path)

    # Bad draw offset
    bad_off = json.loads(json.dumps(base_manifest))
    bad_off["frames"][0]["draw_offset_px"][0] += 0.25
    with pytest.raises(ValueError, match="draw_offset_px"):
        validate_clip_manifest(bad_off, sheet_path)

    # Bad PPU
    bad_ppu = json.loads(json.dumps(base_manifest))
    bad_ppu["frames"][0]["ppu"] = 16.0
    with pytest.raises(ValueError, match="ppu"):
        validate_clip_manifest(bad_ppu, sheet_path)

    # Bad cumulative duration
    bad_dur = json.loads(json.dumps(base_manifest))
    bad_dur["duration_s"] += 0.04
    with pytest.raises(ValueError, match="clip duration"):
        validate_clip_manifest(bad_dur, sheet_path)


def test_cli_m3_synthetic_clips_single_and_all(tmp_path: Path, capsys):
    single_dir = tmp_path / "single"
    assert cli_main(["m3-synthetic-clips", str(single_dir), "--pose", "idle"]) == 0
    single_out = json.loads(capsys.readouterr().out)
    assert list(single_out["clips"].keys()) == ["idle"]
    assert (single_dir / "idle" / "clip_manifest.json").exists()
    assert not (single_dir / "clips_index.json").exists()

    all_dir = tmp_path / "all"
    assert cli_main(["m3-synthetic-clips", str(all_dir), "--pose", "all"]) == 0
    all_out = json.loads(capsys.readouterr().out)
    assert set(all_out["clips"].keys()) == set(SYNTHETIC_CLIP_POSES)
    assert (all_dir / "clips_index.json").exists()
    assert all_out["clips"]["idle"]["manifest_sha256"] == single_out["clips"]["idle"]["manifest_sha256"]
