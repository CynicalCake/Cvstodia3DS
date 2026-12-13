"""M4 combat test target manifest, 60 Hz reference simulator, and validator."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

M4_COMBAT_SCHEMA_VERSION = 1
SIMULATION_HZ = 60
DEFAULT_PPU = 32.0
M3_SYNTHETIC_CVCO_SHA256 = (
    "7481FD3FC7F14D8764A3BF8B7757C1C472CB581ED50B6325929BC89883E66547"
)

TARGET_STATES = (
    "idle",
    "hit_reaction",
    "telegraph",
    "active",
    "recovery",
    "defeated",
)
PLAYER_ATTACK_STATES = ("idle", "startup", "active", "recovery")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _require_finite(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric, got {value!r}")
    fval = float(value)
    if not math.isfinite(fval):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return fval


def _require_int(name: str, value: Any, *, minimum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")
    return value


def _require_facing(name: str, value: Any) -> int:
    ival = _require_int(name, value)
    if ival not in (-1, 1):
        raise ValueError(f"{name} must be -1 or 1, got {ival}")
    return ival


def _require_point(name: str, value: Any) -> list[float]:
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"{name} must be a 2-element [x, y] list, got {value!r}")
    return [_require_finite(f"{name}[0]", value[0]), _require_finite(f"{name}[1]", value[1])]


def _require_box(name: str, value: Any) -> list[float]:
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f"{name} must be a 4-element [x0, y0, x1, y1] list, got {value!r}")
    x0 = _require_finite(f"{name}[0]", value[0])
    y0 = _require_finite(f"{name}[1]", value[1])
    x1 = _require_finite(f"{name}[2]", value[2])
    y1 = _require_finite(f"{name}[3]", value[3])
    if x0 >= x1 or y0 >= y1:
        raise ValueError(f"{name} requires x0 < x1 and y0 < y1, got {[x0, y0, x1, y1]}")
    return [x0, y0, x1, y1]


def resolve_box(
    feet_x: float,
    feet_y: float,
    rel_box: list[float],
    facing: int,
) -> list[float]:
    """Resolve a facing-relative box [rx0, ry0, rx1, ry1] into world space (+Y down)."""
    fx = _require_finite("feet_x", feet_x)
    fy = _require_finite("feet_y", feet_y)
    rx0, ry0, rx1, ry1 = _require_box("rel_box", rel_box)
    dir_sign = _require_facing("facing", facing)
    if dir_sign == 1:
        return [fx + rx0, fy + ry0, fx + rx1, fy + ry1]
    return [fx - rx1, fy + ry0, fx - rx0, fy + ry1]


def boxes_overlap(a: list[float], b: list[float]) -> bool:
    """Return True if two AABBs share a positive-area open interior (edge touch = False)."""
    ax0, ay0, ax1, ay1 = _require_box("a", a)
    bx0, by0, bx1, by1 = _require_box("b", b)
    return ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1


def _boxes_close(a: list[float], b: list[float], tol: float = 1e-6) -> bool:
    return all(math.isclose(av, bv, abs_tol=tol) for av, bv in zip(a, b))


def _build_expected_cases() -> list[dict[str, Any]]:
    return [
        {
            "id": "hit_from_left_and_counterattack_once",
            "description": (
                "Attack from the left overlaps target across steps 4..9 (damage once on step 4), "
                "telegraphs during steps 10..33, counterattacks across steps 34..41 (damage once on step 34), "
                "and returns to idle on step 58."
            ),
            "initial_player": {"feet": [156.0, 192.0], "facing": 1, "grounded": True},
            "duration_steps": 60,
            "events": [{"step": 0, "press_y": True}],
            "expected": {
                "player_hit_steps": [4],
                "target_hit_steps": [34],
                "final_player_hp": 4,
                "final_target_hp": 2,
                "final_target_state": "idle",
                "final_target_facing": -1,
                "final_last_hit_result": "target_hit_player",
                "checkpoints": [
                    {"step": 3, "player_attack": "startup", "target_state": "idle", "target_hp": 3},
                    {"step": 4, "player_attack": "active", "target_state": "hit_reaction", "target_hp": 2, "target_facing": -1},
                    {"step": 9, "player_attack": "active", "target_state": "hit_reaction", "target_hp": 2},
                    {"step": 10, "player_attack": "recovery", "target_state": "telegraph", "player_hp": 5},
                    {"step": 33, "target_state": "telegraph", "player_hp": 5},
                    {"step": 34, "target_state": "active", "player_hp": 4},
                    {"step": 41, "target_state": "active", "player_hp": 4},
                    {"step": 42, "target_state": "recovery", "player_hp": 4},
                    {"step": 58, "target_state": "idle", "player_hp": 4},
                ],
            },
        },
        {
            "id": "hit_from_right_and_counterattack_once",
            "description": (
                "Symmetric attack from the right turns target to +1, hits once on step 4, "
                "telegraphs, and counterattacks rightward once on step 34."
            ),
            "initial_player": {"feet": [228.0, 192.0], "facing": -1, "grounded": True},
            "duration_steps": 60,
            "events": [{"step": 0, "press_y": True}],
            "expected": {
                "player_hit_steps": [4],
                "target_hit_steps": [34],
                "final_player_hp": 4,
                "final_target_hp": 2,
                "final_target_state": "idle",
                "final_target_facing": 1,
                "final_last_hit_result": "target_hit_player",
                "checkpoints": [
                    {"step": 4, "target_state": "hit_reaction", "target_facing": 1, "target_hp": 2},
                    {"step": 33, "target_state": "telegraph", "player_hp": 5},
                    {"step": 34, "target_state": "active", "player_hp": 4},
                    {"step": 58, "target_state": "idle", "player_hp": 4},
                ],
            },
        },
        {
            "id": "miss_out_of_range_spawn",
            "description": "Swinging at spawn (64, 192) stays well short of the target hurtbox.",
            "initial_player": {"feet": [64.0, 192.0], "facing": 1, "grounded": True},
            "duration_steps": 25,
            "events": [{"step": 0, "press_y": True}],
            "expected": {
                "player_hit_steps": [],
                "target_hit_steps": [],
                "final_player_hp": 5,
                "final_target_hp": 3,
                "final_target_state": "idle",
                "final_target_facing": -1,
                "final_last_hit_result": "none",
            },
        },
        {
            "id": "miss_out_of_range_left",
            "description": "Swinging from (124, 192) facing right leaves a 12 px gap before x0 = 180.",
            "initial_player": {"feet": [124.0, 192.0], "facing": 1, "grounded": True},
            "duration_steps": 25,
            "events": [{"step": 0, "press_y": True}],
            "expected": {
                "player_hit_steps": [],
                "target_hit_steps": [],
                "final_player_hp": 5,
                "final_target_hp": 3,
                "final_target_state": "idle",
                "final_target_facing": -1,
                "final_last_hit_result": "none",
            },
        },
        {
            "id": "miss_out_of_range_right",
            "description": "Swinging from (260, 192) facing left leaves a 12 px gap beyond x1 = 204 on flat floor.",
            "initial_player": {"feet": [260.0, 192.0], "facing": -1, "grounded": True},
            "duration_steps": 25,
            "events": [{"step": 0, "press_y": True}],
            "expected": {
                "player_hit_steps": [],
                "target_hit_steps": [],
                "final_player_hp": 5,
                "final_target_hp": 3,
                "final_target_state": "idle",
                "final_target_facing": -1,
                "final_last_hit_result": "none",
            },
        },
        {
            "id": "counterattack_evade_during_telegraph",
            "description": (
                "Player hits target at step 4, then retreats to (124, 192) on step 25 during the "
                "telegraph window so the counterattack at steps 34..41 whiffs cleanly."
            ),
            "initial_player": {"feet": [156.0, 192.0], "facing": 1, "grounded": True},
            "duration_steps": 60,
            "events": [
                {"step": 0, "press_y": True},
                {"step": 25, "move_to": [124.0, 192.0]},
            ],
            "expected": {
                "player_hit_steps": [4],
                "target_hit_steps": [],
                "final_player_hp": 5,
                "final_target_hp": 2,
                "final_target_state": "idle",
                "final_target_facing": -1,
                "final_last_hit_result": "player_hit_target",
                "checkpoints": [
                    {"step": 25, "target_state": "telegraph", "player_hp": 5},
                    {"step": 34, "target_state": "active", "player_hp": 5},
                ],
            },
        },
        {
            "id": "target_defeat_cancels_counterattack",
            "description": (
                "Third lethal hit on step 84 while target is telegraphing reduces HP to 0, "
                "transitions immediately to defeated, cancels the pending counterattack, and "
                "ignores a subsequent swing on step 104."
            ),
            "initial_player": {"feet": [156.0, 192.0], "facing": 1, "grounded": True},
            "duration_steps": 120,
            "events": [
                {"step": 0, "press_y": True},
                {"step": 60, "press_y": True},
                {"step": 80, "press_y": True},
                {"step": 100, "press_y": True},
            ],
            "expected": {
                "player_hit_steps": [4, 64, 84],
                "target_hit_steps": [34],
                "final_player_hp": 4,
                "final_target_hp": 0,
                "final_target_state": "defeated",
                "final_target_facing": -1,
                "final_last_hit_result": "player_hit_target",
                "checkpoints": [
                    {"step": 64, "target_state": "hit_reaction", "target_hp": 1},
                    {"step": 70, "target_state": "telegraph", "target_hp": 1},
                    {"step": 84, "target_state": "defeated", "target_hp": 0},
                    {"step": 94, "target_state": "defeated", "player_hp": 4},
                    {"step": 109, "target_state": "defeated", "target_hp": 0},
                ],
            },
        },
        {
            "id": "reset_select_restores_initial_state",
            "description": (
                "Pressing SELECT at step 36 during active counterattack and player invulnerability "
                "restores player spawn/facing/HP, target HP/state/facing, and clears last hit result."
            ),
            "initial_player": {"feet": [228.0, 192.0], "facing": -1, "grounded": True},
            "duration_steps": 45,
            "events": [
                {"step": 0, "press_y": True},
                {"step": 36, "press_select": True},
            ],
            "expected": {
                "player_hit_steps": [4],
                "target_hit_steps": [34],
                "final_player_feet": [64.0, 192.0],
                "final_player_facing": 1,
                "final_player_hp": 5,
                "final_target_hp": 3,
                "final_target_state": "idle",
                "final_target_facing": -1,
                "final_last_hit_result": "none",
                "checkpoints": [
                    {
                        "step": 36,
                        "player_hp": 5,
                        "target_hp": 3,
                        "target_state": "idle",
                        "target_facing": -1,
                        "last_hit_result": "none",
                    }
                ],
            },
        },
    ]


def build_m4_target_manifest() -> dict[str, Any]:
    """Build the canonical M4 combat test target and counterattack manifest."""
    return {
        "schema_version": M4_COMBAT_SCHEMA_VERSION,
        "name": "M4_Combat_Target_Fixture",
        "coordinates": {
            "units": "reference_px",
            "ppu": DEFAULT_PPU,
            "x_axis": "right",
            "y_axis": "down",
            "box_format": "x0_y0_x1_y1",
            "overlap_rule": "strict_open_interior",
        },
        "simulation": {
            "hz": SIMULATION_HZ,
            "step_ms_approx": round(1000.0 / SIMULATION_HZ, 6),
        },
        "room_reference": {
            "name": "M3_Synthetic_Fixture",
            "cvco_path": "artifacts/m3-synthetic/room.cvco",
            "cvco_sha256": M3_SYNTHETIC_CVCO_SHA256,
            "player_spawn_feet": [64.0, 192.0],
            "flat_floor_y": 192.0,
            "flat_floor_x_range": [0.0, 272.0],
        },
        "player_reference": {
            "spawn_feet": [64.0, 192.0],
            "initial_facing": 1,
            "max_hp": 5,
            "hurtbox_rel": [-8.0, -32.0, 8.0, 0.0],
            "invulnerability_steps": 18,
            "ground_attack": {
                "button": "Y",
                "requires_grounded": True,
                "damage": 1,
                "max_hits_per_swing": 1,
                "hitbox_rel_right": [8.0, -30.0, 44.0, -6.0],
                "phase_steps": {
                    "startup": 4,
                    "active": 6,
                    "recovery": 10,
                },
                "total_steps": 20,
            },
        },
        "target": {
            "id": "m4_training_dummy",
            "position_feet": [192.0, 192.0],
            "initial_facing": -1,
            "solid_collision": False,
            "max_hp": 3,
            "contact_damage": 0,
            "hurtbox_rel": [-12.0, -40.0, 12.0, 0.0],
            "hurtbox_world": [180.0, 152.0, 204.0, 192.0],
            "counterattack": {
                "trigger": "on_nonlethal_hit_while_idle",
                "face_attacker_on_trigger": True,
                "rehit_while_busy": "apply_damage_keep_phase_cancel_if_defeated",
                "damage": 1,
                "max_hits_per_activation": 1,
                "hitbox_rel_right": [0.0, -32.0, 48.0, -4.0],
                "hitbox_world_right": [192.0, 160.0, 240.0, 188.0],
                "hitbox_world_left": [144.0, 160.0, 192.0, 188.0],
                "phase_steps": {
                    "hit_reaction": 6,
                    "telegraph": 24,
                    "active": 8,
                    "recovery": 16,
                },
                "total_cycle_steps": 54,
            },
            "planned_clips": {
                "idle": {"loop": True, "budget_steps": None},
                "hit_reaction": {"loop": False, "budget_steps": 6},
                "telegraph": {"loop": False, "budget_steps": 24},
                "active": {"loop": False, "budget_steps": 8},
                "recovery": {"loop": False, "budget_steps": 16},
                "defeated": {"loop": False, "budget_steps": None},
            },
        },
        "expected_cases": _build_expected_cases(),
    }


def _face_towards(origin_x: float, target_x: float, current_facing: int) -> int:
    if target_x < origin_x:
        return -1
    if target_x > origin_x:
        return 1
    return current_facing


def _assert_expected_case(
    case_id: str,
    expected: dict[str, Any],
    trace: list[dict[str, Any]],
    player_hit_steps: list[int],
    target_hit_steps: list[int],
) -> None:
    if "player_hit_steps" in expected and player_hit_steps != expected["player_hit_steps"]:
        raise ValueError(
            f"Case {case_id}: player_hit_steps {player_hit_steps} != {expected['player_hit_steps']}"
        )
    if "target_hit_steps" in expected and target_hit_steps != expected["target_hit_steps"]:
        raise ValueError(
            f"Case {case_id}: target_hit_steps {target_hit_steps} != {expected['target_hit_steps']}"
        )

    final_row = trace[-1]
    final_map = {
        "final_player_hp": "player_hp",
        "final_target_hp": "target_hp",
        "final_target_state": "target_state",
        "final_target_facing": "target_facing",
        "final_player_feet": "player_feet",
        "final_player_facing": "player_facing",
        "final_last_hit_result": "last_hit_result",
    }
    for exp_key, row_key in final_map.items():
        if exp_key in expected and final_row[row_key] != expected[exp_key]:
            raise ValueError(
                f"Case {case_id}: {exp_key} {final_row[row_key]!r} != {expected[exp_key]!r}"
            )

    for cp in expected.get("checkpoints", []):
        step = _require_int(f"Case {case_id} checkpoint.step", cp["step"], minimum=0)
        if step >= len(trace):
            raise ValueError(f"Case {case_id}: checkpoint step {step} >= duration {len(trace)}")
        row = trace[step]
        for key, want in cp.items():
            if key == "step":
                continue
            if row.get(key) != want:
                raise ValueError(
                    f"Case {case_id} step {step}: {key}={row.get(key)!r} != {want!r}"
                )


def simulate_m4_case(
    manifest: dict[str, Any],
    case: dict[str, Any],
) -> dict[str, Any]:
    """Run the deterministic 60 Hz M4 combat reference simulation for one case."""
    case_id = str(case.get("id", "<unnamed>"))
    duration_steps = _require_int(f"Case {case_id} duration_steps", case["duration_steps"], minimum=1)

    player_ref = manifest["player_reference"]
    attack_ref = player_ref["ground_attack"]
    atk_phases = attack_ref["phase_steps"]
    target_ref = manifest["target"]
    counter_ref = target_ref["counterattack"]
    cnt_phases = counter_ref["phase_steps"]

    spawn_feet = _require_point("player_reference.spawn_feet", player_ref["spawn_feet"])
    spawn_facing = _require_facing("player_reference.initial_facing", player_ref["initial_facing"])
    player_max_hp = _require_int("player_reference.max_hp", player_ref["max_hp"], minimum=1)
    player_hurtbox_rel = _require_box("player_reference.hurtbox_rel", player_ref["hurtbox_rel"])
    invuln_steps_cfg = _require_int(
        "player_reference.invulnerability_steps", player_ref["invulnerability_steps"], minimum=0
    )

    atk_hitbox_rel = _require_box("ground_attack.hitbox_rel_right", attack_ref["hitbox_rel_right"])
    atk_damage = _require_int("ground_attack.damage", attack_ref["damage"], minimum=1)
    atk_startup = _require_int("ground_attack.phase_steps.startup", atk_phases["startup"], minimum=1)
    atk_active = _require_int("ground_attack.phase_steps.active", atk_phases["active"], minimum=1)
    atk_recovery = _require_int("ground_attack.phase_steps.recovery", atk_phases["recovery"], minimum=1)

    target_feet = _require_point("target.position_feet", target_ref["position_feet"])
    target_init_facing = _require_facing("target.initial_facing", target_ref["initial_facing"])
    target_max_hp = _require_int("target.max_hp", target_ref["max_hp"], minimum=1)
    target_hurtbox_rel = _require_box("target.hurtbox_rel", target_ref["hurtbox_rel"])

    cnt_hitbox_rel = _require_box("counterattack.hitbox_rel_right", counter_ref["hitbox_rel_right"])
    cnt_damage = _require_int("counterattack.damage", counter_ref["damage"], minimum=1)
    cnt_hit_react = _require_int("counterattack.phase_steps.hit_reaction", cnt_phases["hit_reaction"], minimum=1)
    cnt_telegraph = _require_int("counterattack.phase_steps.telegraph", cnt_phases["telegraph"], minimum=1)
    cnt_active = _require_int("counterattack.phase_steps.active", cnt_phases["active"], minimum=1)
    cnt_recovery = _require_int("counterattack.phase_steps.recovery", cnt_phases["recovery"], minimum=1)
    face_attacker = bool(counter_ref["face_attacker_on_trigger"])

    init_p = case.get("initial_player", {})
    p_feet = _require_point(
        f"Case {case_id} initial_player.feet", init_p.get("feet", spawn_feet)
    )
    p_facing = _require_facing(
        f"Case {case_id} initial_player.facing", init_p.get("facing", spawn_facing)
    )
    p_grounded = bool(init_p.get("grounded", True))
    p_hp = player_max_hp
    p_invuln = 0
    p_atk_state = "idle"
    p_atk_step = 0
    p_atk_hit = False

    t_facing = target_init_facing
    t_hp = target_max_hp
    t_state = "idle"
    t_state_step = 0
    t_counter_hit = False
    last_hit_result = "none"

    events_by_step: dict[int, list[dict[str, Any]]] = {}
    for ev in case.get("events", []):
        ev_step = _require_int(f"Case {case_id} event.step", ev["step"], minimum=0)
        if ev_step >= duration_steps:
            raise ValueError(f"Case {case_id}: event step {ev_step} >= duration_steps {duration_steps}")
        events_by_step.setdefault(ev_step, []).append(ev)

    player_hit_steps: list[int] = []
    target_hit_steps: list[int] = []
    trace: list[dict[str, Any]] = []

    for step in range(duration_steps):
        press_y = False
        did_reset = False
        for ev in events_by_step.get(step, []):
            if "move_to" in ev:
                p_feet = _require_point(f"Case {case_id} move_to", ev["move_to"])
            if "set_facing" in ev:
                p_facing = _require_facing(f"Case {case_id} set_facing", ev["set_facing"])
            if "set_grounded" in ev:
                p_grounded = bool(ev["set_grounded"])
            if ev.get("press_select"):
                p_feet = list(spawn_feet)
                p_facing = spawn_facing
                p_grounded = True
                p_hp = player_max_hp
                p_invuln = 0
                p_atk_state = "idle"
                p_atk_step = 0
                p_atk_hit = False

                t_facing = target_init_facing
                t_hp = target_max_hp
                t_state = "idle"
                t_state_step = 0
                t_counter_hit = False
                last_hit_result = "none"
                did_reset = True
            if ev.get("press_y"):
                press_y = True

        if not did_reset:
            if p_invuln > 0:
                p_invuln -= 1

            if p_atk_state != "idle":
                p_atk_step += 1
                if p_atk_state == "startup" and p_atk_step >= atk_startup:
                    p_atk_state = "active"
                    p_atk_step = 0
                elif p_atk_state == "active" and p_atk_step >= atk_active:
                    p_atk_state = "recovery"
                    p_atk_step = 0
                elif p_atk_state == "recovery" and p_atk_step >= atk_recovery:
                    p_atk_state = "idle"
                    p_atk_step = 0
                    p_atk_hit = False

            if t_state in ("hit_reaction", "telegraph", "active", "recovery"):
                t_state_step += 1
                if t_state == "hit_reaction" and t_state_step >= cnt_hit_react:
                    t_state = "telegraph"
                    t_state_step = 0
                elif t_state == "telegraph" and t_state_step >= cnt_telegraph:
                    t_state = "active"
                    t_state_step = 0
                    t_counter_hit = False
                elif t_state == "active" and t_state_step >= cnt_active:
                    t_state = "recovery"
                    t_state_step = 0
                elif t_state == "recovery" and t_state_step >= cnt_recovery:
                    t_state = "idle"
                    t_state_step = 0
                    t_counter_hit = False

        if press_y and p_grounded and p_atk_state == "idle":
            p_atk_state = "startup"
            p_atk_step = 0
            p_atk_hit = False

        t_hurtbox = resolve_box(target_feet[0], target_feet[1], target_hurtbox_rel, t_facing)
        p_hurtbox = resolve_box(p_feet[0], p_feet[1], player_hurtbox_rel, p_facing)

        if (
            p_atk_state == "active"
            and not p_atk_hit
            and t_state != "defeated"
            and t_hp > 0
        ):
            atk_box = resolve_box(p_feet[0], p_feet[1], atk_hitbox_rel, p_facing)
            if boxes_overlap(atk_box, t_hurtbox):
                p_atk_hit = True
                t_hp = max(0, t_hp - atk_damage)
                last_hit_result = "player_hit_target"
                player_hit_steps.append(step)
                if t_hp == 0:
                    t_state = "defeated"
                    t_state_step = 0
                    t_counter_hit = False
                elif t_state == "idle":
                    if face_attacker:
                        t_facing = _face_towards(target_feet[0], p_feet[0], t_facing)
                    t_state = "hit_reaction"
                    t_state_step = 0
                    t_counter_hit = False

        if (
            t_state == "active"
            and not t_counter_hit
            and p_invuln == 0
            and p_hp > 0
        ):
            cnt_box = resolve_box(target_feet[0], target_feet[1], cnt_hitbox_rel, t_facing)
            if boxes_overlap(cnt_box, p_hurtbox):
                t_counter_hit = True
                p_hp = max(0, p_hp - cnt_damage)
                p_invuln = invuln_steps_cfg
                last_hit_result = "target_hit_player"
                target_hit_steps.append(step)

        trace.append(
            {
                "step": step,
                "player_feet": [p_feet[0], p_feet[1]],
                "player_facing": p_facing,
                "player_hp": p_hp,
                "player_attack": p_atk_state,
                "target_hp": t_hp,
                "target_state": t_state,
                "target_facing": t_facing,
                "last_hit_result": last_hit_result,
            }
        )

    expected = case.get("expected")
    if expected is not None:
        _assert_expected_case(case_id, expected, trace, player_hit_steps, target_hit_steps)

    return {
        "id": case_id,
        "duration_steps": duration_steps,
        "player_hit_steps": player_hit_steps,
        "target_hit_steps": target_hit_steps,
        "final": trace[-1],
        "trace": trace,
    }


def validate_m4_target_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    """Validate structural, geometric, timing, and simulation invariants of an M4 manifest."""
    if manifest.get("schema_version") != M4_COMBAT_SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported M4 schema_version: {manifest.get('schema_version')!r}"
        )

    coords = manifest["coordinates"]
    if coords.get("units") != "reference_px" or float(coords["ppu"]) != DEFAULT_PPU:
        raise ValueError(f"Expected reference_px at {DEFAULT_PPU} PPU, got {coords!r}")
    if coords.get("x_axis") != "right" or coords.get("y_axis") != "down":
        raise ValueError(f"Expected +X right / +Y down coordinates, got {coords!r}")
    if coords.get("overlap_rule") != "strict_open_interior":
        raise ValueError(f"Expected strict_open_interior overlap_rule, got {coords!r}")

    sim = manifest["simulation"]
    if _require_int("simulation.hz", sim["hz"], minimum=1) != SIMULATION_HZ:
        raise ValueError(f"Expected simulation.hz == {SIMULATION_HZ}, got {sim['hz']}")

    room = manifest["room_reference"]
    spawn = _require_point("room_reference.player_spawn_feet", room["player_spawn_feet"])
    floor_y = _require_finite("room_reference.flat_floor_y", room["flat_floor_y"])
    floor_x0, floor_x1 = _require_point(
        "room_reference.flat_floor_x_range", room["flat_floor_x_range"]
    )
    if floor_x0 >= floor_x1:
        raise ValueError(f"Invalid flat_floor_x_range: {[floor_x0, floor_x1]}")

    player = manifest["player_reference"]
    p_spawn = _require_point("player_reference.spawn_feet", player["spawn_feet"])
    if p_spawn != spawn:
        raise ValueError(f"player_reference.spawn_feet {p_spawn} != room spawn {spawn}")
    _require_facing("player_reference.initial_facing", player["initial_facing"])
    _require_int("player_reference.max_hp", player["max_hp"], minimum=1)
    _require_box("player_reference.hurtbox_rel", player["hurtbox_rel"])
    _require_int("player_reference.invulnerability_steps", player["invulnerability_steps"], minimum=0)

    atk = player["ground_attack"]
    _require_int("ground_attack.damage", atk["damage"], minimum=1)
    if _require_int("ground_attack.max_hits_per_swing", atk["max_hits_per_swing"], minimum=1) != 1:
        raise ValueError("ground_attack.max_hits_per_swing must be 1")
    _require_box("ground_attack.hitbox_rel_right", atk["hitbox_rel_right"])
    atk_phases = atk["phase_steps"]
    atk_sum = (
        _require_int("ground_attack.phase_steps.startup", atk_phases["startup"], minimum=1)
        + _require_int("ground_attack.phase_steps.active", atk_phases["active"], minimum=1)
        + _require_int("ground_attack.phase_steps.recovery", atk_phases["recovery"], minimum=1)
    )
    if _require_int("ground_attack.total_steps", atk["total_steps"], minimum=1) != atk_sum:
        raise ValueError(f"ground_attack.total_steps {atk['total_steps']} != sum {atk_sum}")

    target = manifest["target"]
    t_feet = _require_point("target.position_feet", target["position_feet"])
    if not math.isclose(t_feet[1], floor_y, abs_tol=1e-6) or not (floor_x0 < t_feet[0] < floor_x1):
        raise ValueError(
            f"target.position_feet {t_feet} must stand inside flat floor x in ({floor_x0}, {floor_x1}), y={floor_y}"
        )
    if target.get("solid_collision") is not False:
        raise ValueError("target.solid_collision must be False (independent of CVCO)")
    _require_facing("target.initial_facing", target["initial_facing"])
    _require_int("target.max_hp", target["max_hp"], minimum=1)
    _require_int("target.contact_damage", target["contact_damage"], minimum=0)

    hurtbox_rel = _require_box("target.hurtbox_rel", target["hurtbox_rel"])
    hurtbox_world = _require_box("target.hurtbox_world", target["hurtbox_world"])
    expected_hb_right = resolve_box(t_feet[0], t_feet[1], hurtbox_rel, 1)
    expected_hb_left = resolve_box(t_feet[0], t_feet[1], hurtbox_rel, -1)
    if not (_boxes_close(hurtbox_world, expected_hb_right) and _boxes_close(hurtbox_world, expected_hb_left)):
        raise ValueError(
            f"target.hurtbox_world {hurtbox_world} must match symmetric hurtbox_rel at {t_feet}"
        )

    counter = target["counterattack"]
    _require_int("counterattack.damage", counter["damage"], minimum=1)
    if _require_int("counterattack.max_hits_per_activation", counter["max_hits_per_activation"], minimum=1) != 1:
        raise ValueError("counterattack.max_hits_per_activation must be 1")
    cnt_rel = _require_box("counterattack.hitbox_rel_right", counter["hitbox_rel_right"])
    cnt_right = _require_box("counterattack.hitbox_world_right", counter["hitbox_world_right"])
    cnt_left = _require_box("counterattack.hitbox_world_left", counter["hitbox_world_left"])
    if not _boxes_close(cnt_right, resolve_box(t_feet[0], t_feet[1], cnt_rel, 1)):
        raise ValueError("counterattack.hitbox_world_right does not match hitbox_rel_right")
    if not _boxes_close(cnt_left, resolve_box(t_feet[0], t_feet[1], cnt_rel, -1)):
        raise ValueError("counterattack.hitbox_world_left does not match hitbox_rel_right mirrored")

    cnt_phases = counter["phase_steps"]
    cnt_sum = (
        _require_int("counterattack.phase_steps.hit_reaction", cnt_phases["hit_reaction"], minimum=1)
        + _require_int("counterattack.phase_steps.telegraph", cnt_phases["telegraph"], minimum=1)
        + _require_int("counterattack.phase_steps.active", cnt_phases["active"], minimum=1)
        + _require_int("counterattack.phase_steps.recovery", cnt_phases["recovery"], minimum=1)
    )
    if _require_int("counterattack.total_cycle_steps", counter["total_cycle_steps"], minimum=1) != cnt_sum:
        raise ValueError(
            f"counterattack.total_cycle_steps {counter['total_cycle_steps']} != sum {cnt_sum}"
        )

    planned = target["planned_clips"]
    if set(planned.keys()) != set(TARGET_STATES):
        raise ValueError(f"target.planned_clips keys {sorted(planned)} != {sorted(TARGET_STATES)}")
    for timed_phase in ("hit_reaction", "telegraph", "active", "recovery"):
        if planned[timed_phase]["budget_steps"] != cnt_phases[timed_phase]:
            raise ValueError(
                f"planned_clips.{timed_phase}.budget_steps != counterattack.phase_steps.{timed_phase}"
            )

    cases = manifest["expected_cases"]
    if not isinstance(cases, list) or not cases:
        raise ValueError("expected_cases must be a non-empty list")
    seen_ids: set[str] = set()
    case_summaries: list[dict[str, Any]] = []
    for case in cases:
        sim_res = simulate_m4_case(manifest, case)
        cid = sim_res["id"]
        if cid in seen_ids:
            raise ValueError(f"Duplicate expected_cases id: {cid}")
        seen_ids.add(cid)
        case_summaries.append(
            {
                "id": cid,
                "player_hit_steps": sim_res["player_hit_steps"],
                "target_hit_steps": sim_res["target_hit_steps"],
            }
        )

    return {
        "valid": True,
        "schema_version": manifest["schema_version"],
        "target_id": target["id"],
        "case_count": len(case_summaries),
        "cases": case_summaries,
    }


def generate_m4_combat_manifest(out_dir: str | Path) -> dict[str, Any]:
    """Generate, validate, and deterministically write <out_dir>/target_manifest.json."""
    manifest = build_m4_target_manifest()
    validation = validate_m4_target_manifest(manifest)

    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    manifest_path = out_p / "target_manifest.json"
    manifest_path.write_bytes(manifest_bytes)

    return {
        "manifest_path": str(manifest_path),
        "size_bytes": len(manifest_bytes),
        "sha256": _sha256_bytes(manifest_bytes),
        "case_count": validation["case_count"],
        "target_id": validation["target_id"],
    }
