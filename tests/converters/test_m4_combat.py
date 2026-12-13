"""Unit and integration tests for M4 combat target manifest, simulator, and validator."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from converters.cvstodia_conv.cli import main as cli_main
from converters.cvstodia_conv.m3_collision import synthetic_m3_manifest
from converters.cvstodia_conv.m4_combat import (
    boxes_overlap,
    build_m4_target_manifest,
    generate_m4_combat_manifest,
    simulate_m4_case,
    validate_m4_target_manifest,
)


def test_m4_manifest_determinism_and_expected_cases(tmp_path: Path):
    res_a = generate_m4_combat_manifest(tmp_path / "a")
    res_b = generate_m4_combat_manifest(tmp_path / "b")

    assert res_a["size_bytes"] == res_b["size_bytes"]
    assert res_a["sha256"] == res_b["sha256"]
    assert res_a["case_count"] == 8
    assert res_a["target_id"] == "m4_training_dummy"

    manifest = json.loads(Path(res_a["manifest_path"]).read_text(encoding="utf-8"))
    val = validate_m4_target_manifest(manifest)
    assert val["valid"] is True
    assert val["case_count"] == 8


def test_m4_target_geometry_fits_m3_synthetic_room():
    manifest = build_m4_target_manifest()
    room = synthetic_m3_manifest()
    target = manifest["target"]
    tx, ty = target["position_feet"]
    hurtbox = target["hurtbox_world"]

    # Target feet stand on the solid flat floor (0..448, y=192) before the ramp at x=272.
    solid_floor = room["shapes"][0]
    assert solid_floor["label"] == "solid_floor"
    assert solid_floor["x0"] < tx < room["shapes"][3]["x0"]  # left of ramp (272.0)
    assert ty == solid_floor["y0"]

    # Target hurtbox [180, 152, 204, 192] clears the upper platform [96, 136, 176, 136] and ramp [272, 160, 336, 192].
    upper_plat = room["shapes"][2]
    ramp = room["shapes"][3]
    assert upper_plat["x1"] < hurtbox[0]
    assert hurtbox[2] < ramp["x0"]


def test_boxes_overlap_strict_open_interior():
    base = [10.0, 20.0, 30.0, 40.0]
    # Shared edges only -> False
    assert boxes_overlap(base, [30.0, 20.0, 50.0, 40.0]) is False
    assert boxes_overlap(base, [10.0, 40.0, 30.0, 60.0]) is False
    # Positive overlap -> True
    assert boxes_overlap(base, [29.0, 39.0, 50.0, 60.0]) is True


def test_rehit_while_busy_nonlethal_keeps_phase():
    manifest = build_m4_target_manifest()
    custom_case = {
        "id": "rehit_during_telegraph_nonlethal",
        "initial_player": {"feet": [156.0, 192.0], "facing": 1, "grounded": True},
        "duration_steps": 60,
        "events": [
            {"step": 0, "press_y": True},
            # Attack 1 finishes recovery at step 20; target is in telegraph across steps 10..33.
            # Attack 2 pressed at step 20 hits at step 24 while target is still telegraphing.
            {"step": 20, "press_y": True},
        ],
        "expected": {
            "player_hit_steps": [4, 24],
            "target_hit_steps": [34],
            "final_target_hp": 1,
            "final_target_state": "idle",
            "final_player_hp": 4,
            "checkpoints": [
                {"step": 24, "target_state": "telegraph", "target_hp": 1},
                {"step": 34, "target_state": "active", "player_hp": 4},
            ],
        },
    }
    sim_res = simulate_m4_case(manifest, custom_case)
    assert sim_res["player_hit_steps"] == [4, 24]
    assert sim_res["target_hit_steps"] == [34]


def test_validate_m4_manifest_rejects_tampering():
    base = build_m4_target_manifest()

    bad_hurtbox = copy.deepcopy(base)
    bad_hurtbox["target"]["hurtbox_world"][0] -= 1.0
    with pytest.raises(ValueError, match="hurtbox_world"):
        validate_m4_target_manifest(bad_hurtbox)

    bad_left_cnt = copy.deepcopy(base)
    bad_left_cnt["target"]["counterattack"]["hitbox_world_left"][0] += 2.0
    with pytest.raises(ValueError, match="hitbox_world_left"):
        validate_m4_target_manifest(bad_left_cnt)

    bad_solid = copy.deepcopy(base)
    bad_solid["target"]["solid_collision"] = True
    with pytest.raises(ValueError, match="solid_collision"):
        validate_m4_target_manifest(bad_solid)

    bad_total = copy.deepcopy(base)
    bad_total["target"]["counterattack"]["total_cycle_steps"] += 1
    with pytest.raises(ValueError, match="total_cycle_steps"):
        validate_m4_target_manifest(bad_total)

    bad_phase = copy.deepcopy(base)
    bad_phase["target"]["counterattack"]["phase_steps"]["telegraph"] = 0
    with pytest.raises(ValueError, match="telegraph"):
        validate_m4_target_manifest(bad_phase)

    bad_box = copy.deepcopy(base)
    bad_box["target"]["hurtbox_rel"] = [12.0, -40.0, -12.0, 0.0]
    with pytest.raises(ValueError, match="x0 < x1"):
        validate_m4_target_manifest(bad_box)

    bad_expected = copy.deepcopy(base)
    bad_expected["expected_cases"][0]["expected"]["final_target_hp"] = 0
    with pytest.raises(ValueError, match="final_target_hp"):
        validate_m4_target_manifest(bad_expected)


def test_cli_m4_target_manifest_and_validate(tmp_path: Path, capsys):
    out_dir = tmp_path / "m4-out"
    assert cli_main(["m4-target-manifest", str(out_dir)]) == 0
    gen_out = json.loads(capsys.readouterr().out)
    manifest_path = Path(gen_out["manifest_path"])
    assert manifest_path.exists()
    assert gen_out["case_count"] == 8

    assert cli_main(["m4-validate-manifest", str(manifest_path)]) == 0
    val_out = json.loads(capsys.readouterr().out)
    assert val_out["valid"] is True
    assert val_out["case_count"] == 8
