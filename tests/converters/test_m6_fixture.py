"""Unit and integration tests for M6 two-room gameplay fixture manifest and CVCO cross-checks."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from converters.cvstodia_conv.cli import main as cli_main
from converters.cvstodia_conv.m3_collision import pack_cvco
from converters.cvstodia_conv.m6_fixture import (
    ROOM_A_CVCO_SHA256,
    build_m6_fixture_manifest,
    canonical_room_a_collision_manifest,
    canonical_room_b_collision_manifest,
    generate_m6_fixture_manifest,
    simulate_m6_case,
    validate_m6_fixture_manifest,
)


def test_m6_fixture_determinism_and_all_expected_cases(tmp_path: Path):
    res_a = generate_m6_fixture_manifest(tmp_path / "run_a")
    res_b = generate_m6_fixture_manifest(tmp_path / "run_b")

    assert res_a["size_bytes"] == res_b["size_bytes"]
    assert res_a["sha256"] == res_b["sha256"]
    assert res_a["room_a_cvco_sha256"] == ROOM_A_CVCO_SHA256
    assert res_a["case_count"] == 11

    manifest = json.loads(Path(res_a["manifest_path"]).read_text(encoding="utf-8"))
    val = validate_m6_fixture_manifest(manifest)
    assert val["valid"] is True
    assert val["case_count"] == 11


def test_m6_fixture_cvco_crosscheck_valid_and_rejections():
    manifest = build_m6_fixture_manifest()
    room_a_col = canonical_room_a_collision_manifest()
    room_b_col = canonical_room_b_collision_manifest()
    cvco_a = pack_cvco(room_a_col["spawn"][0], room_a_col["spawn"][1], room_a_col["shapes"])
    cvco_b = pack_cvco(room_b_col["spawn"][0], room_b_col["spawn"][1], room_b_col["shapes"])

    val = validate_m6_fixture_manifest(manifest, room_a_cvco=cvco_a, room_b_cvco=cvco_b)
    assert val["valid"] is True

    # Door A zone shifted off landing (y=160 ends at x=400) -> rejected
    bad_door = copy.deepcopy(manifest)
    bad_door["rooms"]["room-a"]["door"]["zone_x"] = [396.0, 420.0]
    with pytest.raises(ValueError, match="lacks solid CVCO floor"):
        validate_m6_fixture_manifest(bad_door, room_a_cvco=cvco_a, room_b_cvco=cvco_b)

    # Destination entry inside Room B door zone [32, 56] -> rejected
    bad_entry = copy.deepcopy(manifest)
    bad_entry["rooms"]["room-a"]["door"]["destination_entry_feet"] = [50.0, 192.0]
    with pytest.raises(ValueError, match="outside room-b door zone"):
        validate_m6_fixture_manifest(bad_entry, room_a_cvco=cvco_a, room_b_cvco=cvco_b)

    # Unsupported patrol bounds -> rejected
    bad_patrol = copy.deepcopy(manifest)
    bad_patrol["sentinel"]["patrol_bounds_x"] = [160.0, 460.0]
    with pytest.raises(ValueError, match="patrol range"):
        validate_m6_fixture_manifest(bad_patrol, room_a_cvco=cvco_a, room_b_cvco=cvco_b)

    # Tampered expected case -> rejected
    bad_case = copy.deepcopy(manifest)
    bad_case["expected_cases"][0]["expected"]["final_player_hp"] = 0
    with pytest.raises(ValueError, match="final_player_hp"):
        validate_m6_fixture_manifest(bad_case)


def test_m6_tie_x_preserves_rightward_facing():
    manifest = build_m6_fixture_manifest()
    case = {
        "id": "tie_x_preserves_right_facing",
        "initial_state": {
            "room": "room-a",
            "player": {"feet": [231.0, 192.0], "facing": -1, "grounded": True},
        },
        "duration_steps": 15,
        "events": [{"step": 5, "move_to": [198.25, 192.0]}],
        "expected": {
            "checkpoints": [
                {"step": 0, "sentinel_state": "chase", "sentinel_facing": 1, "sentinel_feet": [193.25, 192.0]},
                {"step": 4, "sentinel_state": "chase", "sentinel_facing": 1, "sentinel_feet": [198.25, 192.0]},
                {"step": 5, "sentinel_state": "windup", "sentinel_facing": 1, "sentinel_feet": [198.25, 192.0]},
            ],
        },
    }
    res = simulate_m6_case(manifest, case)
    assert res["final"]["sentinel_facing"] == 1


def test_m6_cli_fixture_manifest_and_validate(tmp_path: Path, capsys):
    room_a_col = canonical_room_a_collision_manifest()
    cvco_a_path = tmp_path / "room_a.cvco"
    cvco_a_path.write_bytes(pack_cvco(room_a_col["spawn"][0], room_a_col["spawn"][1], room_a_col["shapes"]))

    out_dir = tmp_path / "m6-out"
    assert cli_main(["m6-fixture-manifest", str(out_dir), "--room-a-cvco", str(cvco_a_path)]) == 0
    gen_out = json.loads(capsys.readouterr().out)
    manifest_path = Path(gen_out["manifest_path"])
    assert manifest_path.exists()
    assert gen_out["case_count"] == 11
    assert gen_out["room_a_cvco_sha256"] == ROOM_A_CVCO_SHA256

    assert cli_main(["m6-validate-manifest", str(manifest_path), "--room-a-cvco", str(cvco_a_path)]) == 0
    val_out = json.loads(capsys.readouterr().out)
    assert val_out["valid"] is True
    assert val_out["case_count"] == 11
