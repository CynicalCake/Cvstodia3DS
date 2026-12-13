"""Unit and integration tests for M8 3-room art, 2-atlas conversion, determinism, and PC register."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image

from converters.cvstodia_conv.cli import main as cli_main
from converters.cvstodia_conv.m6_two_room import T3X_HEADER_STRUCT
from converters.cvstodia_conv.m8_assets import (
    generate_m8_art_sources,
    generate_m8_pc_register,
    pack_m8_zone,
)


def _fake_tex3ds_runner(png_paths: list[Path], out_t3x: Path, header_path: Path) -> dict[str, int]:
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


def test_m8_art_generation_previews_and_active_contact_alignment(tmp_path: Path):
    src_dir = tmp_path / "src"
    prev_dir = tmp_path / "preview"
    gen = generate_m8_art_sources(src_dir, preview_dir=prev_dir)

    assert gen["rooms"] == ["atrio", "galeria", "refugio"]
    assert gen["player_total_frames"] == 29
    assert gen["enemy_total_frames"] == 18
    for name in ("atrio_preview.png", "galeria_preview.png", "refugio_preview.png", "player_attack_review.png", "enemy_combat_review.png"):
        assert (prev_dir / name).is_file()

    # Verify player active frames visually extend into hitbox [8..44] and change visibly from windup
    p_windup = json.loads((src_dir / "clips" / "player" / "windup" / "clip_manifest.json").read_text(encoding="utf-8"))
    p_active = json.loads((src_dir / "clips" / "player" / "active" / "clip_manifest.json").read_text(encoding="utf-8"))
    for fr in p_active["frames"]:
        ox = float(fr["draw_offset_px"][0])
        cw = int(fr["crop"][2])
        assert ox + cw >= 42.0  # reaches right side of player hitbox [8, 44]
    assert p_windup["frames"][0]["crop"] != p_active["frames"][1]["crop"]

    # Verify enemy windup lifts visibly on frame 0 and enemy active covers [0..48]
    e_idle = json.loads((src_dir / "clips" / "enemy" / "target_idle" / "clip_manifest.json").read_text(encoding="utf-8"))
    e_windup = json.loads((src_dir / "clips" / "enemy" / "target_windup" / "clip_manifest.json").read_text(encoding="utf-8"))
    e_active = json.loads((src_dir / "clips" / "enemy" / "target_active" / "clip_manifest.json").read_text(encoding="utf-8"))
    assert e_windup["frames"][0]["crop"][3] > e_idle["frames"][0]["crop"][3]
    for fr in e_active["frames"]:
        ox = float(fr["draw_offset_px"][0])
        cw = int(fr["crop"][2])
        assert ox + cw >= 46.0  # reaches right edge of enemy hitbox [0, 48]


def test_m8_pack_zone_determinism_across_two_runs(tmp_path: Path):
    src_dir = tmp_path / "src"
    generate_m8_art_sources(src_dir)

    d1 = tmp_path / "run1" / "data"
    d2 = tmp_path / "run2" / "data"
    res1 = pack_m8_zone(src_dir, d1, tex3ds_atlas_runner=_fake_tex3ds_runner)
    res2 = pack_m8_zone(src_dir, d2, tex3ds_atlas_runner=_fake_tex3ds_runner)

    assert res1["valid"] is True
    assert res1["files"] == res2["files"]
    assert res1["reachability"]["round_trip_confirmed"] is True
    assert res1["atlases"]["player"]["frame_count"] == 29
    assert res1["atlases"]["enemy"]["frame_count"] == 18


def test_m8_pc_register_and_cli(tmp_path: Path, capsys):
    reg_p = tmp_path / "pc_register.json"
    assert cli_main(["m8-pc-register", str(reg_p)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["case_count"] == 7
    data = json.loads(reg_p.read_text(encoding="utf-8"))
    evidence_types = {c["evidence_type"] for c in data["cases"]}
    assert evidence_types == {"bytecode_model", "data_read", "test_fixture"}
    dash_case = next(c for c in data["cases"] if c["id"] == "pc_movement_dash_from_rest")
    assert len(dash_case["open_differences"]) == 2
