"""M6 shared two-room gameplay fixture manifest, 60 Hz reference simulator, and CVCO validator."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

from .m3_collision import (
    CVCO_TYPE_ONEWAY_PLATFORM,
    CVCO_TYPE_SLOPE,
    CVCO_TYPE_SOLID_BOX,
    pack_cvco,
    read_cvco,
    synthetic_m3_manifest,
)
from .m4_combat import boxes_overlap, resolve_box
from .m5_artpack import M4_FIXTURE_EXTRA_LEFT_WALL

M6_SCHEMA_VERSION = 1
SIMULATION_HZ = 60
DEFAULT_PPU = 32.0
PLAYER_HALF_WIDTH = 8.0
DOOR_VERTICAL_TOLERANCE_PX = 2.0

SENTINEL_STATES = ("patrol", "chase", "windup", "active", "recovery", "defeated")
ROOM_IDS = ("room-a", "room-b")

ROOM_A_CVCO_SHA256 = "E455DF217CEF33B162186118B7A81F379C8D5951300C4012113A4E6D5F7FE60C"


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


def _require_range(name: str, value: Any) -> list[float]:
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"{name} must be a 2-element [min, max] list, got {value!r}")
    lo = _require_finite(f"{name}[0]", value[0])
    hi = _require_finite(f"{name}[1]", value[1])
    if lo >= hi:
        raise ValueError(f"{name} requires min < max, got {[lo, hi]}")
    return [lo, hi]


def canonical_room_a_collision_manifest() -> dict[str, Any]:
    """Return Room A (Claustro de Ceniza y Laton) collision manifest identical to M5."""
    col = synthetic_m3_manifest()
    col["name"] = "M5_Cloister_Fixture"
    col["shapes"] = [*col["shapes"], dict(M4_FIXTURE_EXTRA_LEFT_WALL)]
    return col


def canonical_room_b_collision_manifest() -> dict[str, Any]:
    """Return Room B (Vestibule) collision manifest per docs/M6.md."""
    return {
        "name": "M6_Vestibule_RoomB",
        "spawn": [72.0, 192.0],
        "body_size_px": [16.0, 32.0],
        "shapes": [
            {
                "type": CVCO_TYPE_SOLID_BOX,
                "x0": 0.0,
                "y0": 192.0,
                "x1": 320.0,
                "y1": 224.0,
                "label": "solid_floor",
            },
            {
                "type": CVCO_TYPE_SOLID_BOX,
                "x0": -16.0,
                "y0": 80.0,
                "x1": 0.0,
                "y1": 224.0,
                "label": "solid_left_wall",
            },
            {
                "type": CVCO_TYPE_SOLID_BOX,
                "x0": 320.0,
                "y0": 80.0,
                "x1": 336.0,
                "y1": 224.0,
                "label": "solid_right_wall",
            },
        ],
    }


def _canonical_cvco_bytes(col_manifest: dict[str, Any]) -> bytes:
    return pack_cvco(
        float(col_manifest["spawn"][0]),
        float(col_manifest["spawn"][1]),
        col_manifest["shapes"],
    )


def _face_towards(origin_x: float, target_x: float, current_facing: int) -> int:
    if target_x < origin_x:
        return -1
    if target_x > origin_x:
        return 1
    return current_facing


def _support_y_at_x(shapes: list[dict[str, Any]], x: float, y: float, tol: float = 1e-6) -> float | None:
    """Return matching solid/platform/slope surface Y at (x, y) if supported within tol."""
    for sh in shapes:
        stype = int(sh["type"])
        x0, y0, x1, y1 = float(sh["x0"]), float(sh["y0"]), float(sh["x1"]), float(sh["y1"])
        if stype == CVCO_TYPE_SOLID_BOX:
            if x0 <= x <= x1 and abs(y - y0) <= tol:
                return y0
        elif stype == CVCO_TYPE_ONEWAY_PLATFORM:
            if x0 <= x <= x1 and abs(y - y0) <= tol:
                return y0
        elif stype == CVCO_TYPE_SLOPE:
            if x0 <= x <= x1:
                t = (x - x0) / (x1 - x0)
                sy = y0 + t * (y1 - y0)
                if abs(y - sy) <= tol:
                    return sy
    return None


def _solid_floor_spans_segment(
    shapes: list[dict[str, Any]],
    x_min: float,
    x_max: float,
    floor_y: float,
    tol: float = 1e-6,
) -> bool:
    """Return True if a single solid box top surface covers [x_min, x_max] at floor_y."""
    for sh in shapes:
        if int(sh["type"]) != CVCO_TYPE_SOLID_BOX:
            continue
        if (
            float(sh["x0"]) <= x_min + tol
            and float(sh["x1"]) >= x_max - tol
            and abs(float(sh["y0"]) - floor_y) <= tol
            and float(sh["y1"]) > floor_y
        ):
            return True
    return False


def _body_clear_of_solids(
    shapes: list[dict[str, Any]],
    feet_x: float,
    feet_y: float,
    half_width: float = PLAYER_HALF_WIDTH,
    body_height: float = 32.0,
    tol: float = 1e-6,
) -> bool:
    """Return True if standing body [feet_x - hw, feet_y - h, feet_x + hw, feet_y] does not overlap solid interior."""
    bx0, by0, bx1, by1 = feet_x - half_width, feet_y - body_height, feet_x + half_width, feet_y
    for sh in shapes:
        if int(sh["type"]) != CVCO_TYPE_SOLID_BOX:
            continue
        sx0, sy0, sx1, sy1 = float(sh["x0"]), float(sh["y0"]), float(sh["x1"]), float(sh["y1"])
        if bx0 + tol < sx1 and sx0 + tol < bx1 and by0 + tol < sy1 and sy0 + tol < by1:
            return False
    return True


def _build_expected_cases() -> list[dict[str, Any]]:
    return [
        {
            "id": "patrol_from_spawn_turns_at_bounds",
            "description": (
                "With player idle at spawn (64, 192), the sentinel patrols left from 192.0 at 0.75 px/step, "
                "reaches x=160.0 and turns right on step 42, and reaches x=240.0 turning left on step 149."
            ),
            "initial_state": {
                "room": "room-a",
                "player": {"feet": [64.0, 192.0], "facing": 1, "grounded": True},
            },
            "duration_steps": 160,
            "events": [],
            "expected": {
                "player_hit_steps": [],
                "sentinel_hit_steps": [],
                "final_room": "room-a",
                "final_player_hp": 5,
                "final_sentinel_hp": 3,
                "final_sentinel_state": "patrol",
                "final_sentinel_facing": -1,
                "final_door_a_open": False,
                "checkpoints": [
                    {"step": 0, "sentinel_state": "patrol", "sentinel_facing": -1, "sentinel_feet": [191.25, 192.0]},
                    {"step": 41, "sentinel_state": "patrol", "sentinel_facing": -1, "sentinel_feet": [160.5, 192.0]},
                    {"step": 42, "sentinel_state": "patrol", "sentinel_facing": 1, "sentinel_feet": [160.0, 192.0]},
                    {"step": 148, "sentinel_state": "patrol", "sentinel_facing": 1, "sentinel_feet": [239.5, 192.0]},
                    {"step": 149, "sentinel_state": "patrol", "sentinel_facing": -1, "sentinel_feet": [240.0, 192.0]},
                    {"step": 159, "sentinel_state": "patrol", "sentinel_facing": -1, "sentinel_feet": [232.5, 192.0]},
                ],
            },
        },
        {
            "id": "chase_clamps_to_bounds_and_tie_facing",
            "description": (
                "Player at (120, 192) triggers chase leftward at 1.25 px/step until clamping at x=160.0 on step 25; "
                "moving player to exact X tie (160, 192) triggers windup while preserving facing=-1."
            ),
            "initial_state": {
                "room": "room-a",
                "player": {"feet": [120.0, 192.0], "facing": 1, "grounded": True},
            },
            "duration_steps": 35,
            "events": [{"step": 30, "move_to": [160.0, 192.0]}],
            "expected": {
                "player_hit_steps": [],
                "sentinel_hit_steps": [],
                "final_sentinel_state": "windup",
                "final_sentinel_facing": -1,
                "final_sentinel_feet": [160.0, 192.0],
                "checkpoints": [
                    {"step": 0, "sentinel_state": "chase", "sentinel_facing": -1, "sentinel_feet": [190.75, 192.0]},
                    {"step": 25, "sentinel_state": "chase", "sentinel_facing": -1, "sentinel_feet": [160.0, 192.0]},
                    {"step": 29, "sentinel_state": "chase", "sentinel_facing": -1, "sentinel_feet": [160.0, 192.0]},
                    {"step": 30, "sentinel_state": "windup", "sentinel_facing": -1, "sentinel_feet": [160.0, 192.0]},
                ],
            },
        },
        {
            "id": "windup_and_single_hit_from_left",
            "description": (
                "Player within 32 px on the left at (168, 192) triggers 24-step windup (steps 0..23), "
                "8-step active hitbox (24..31) hitting once at step 24 (HP 5->4), and 16-step recovery (32..47)."
            ),
            "initial_state": {
                "room": "room-a",
                "player": {"feet": [168.0, 192.0], "facing": 1, "grounded": True},
            },
            "duration_steps": 50,
            "events": [],
            "expected": {
                "player_hit_steps": [],
                "sentinel_hit_steps": [24],
                "final_player_hp": 4,
                "final_sentinel_hp": 3,
                "final_sentinel_facing": -1,
                "checkpoints": [
                    {"step": 0, "sentinel_state": "windup", "sentinel_facing": -1, "sentinel_feet": [192.0, 192.0]},
                    {"step": 23, "sentinel_state": "windup", "player_hp": 5},
                    {"step": 24, "sentinel_state": "active", "player_hp": 4, "last_hit_result": "sentinel_hit_player"},
                    {"step": 31, "sentinel_state": "active", "player_hp": 4},
                    {"step": 32, "sentinel_state": "recovery", "player_hp": 4},
                    {"step": 47, "sentinel_state": "recovery", "player_hp": 4},
                    {"step": 48, "sentinel_state": "windup", "sentinel_facing": -1, "player_hp": 4},
                ],
            },
        },
        {
            "id": "windup_and_single_hit_from_right",
            "description": (
                "Symmetric trigger from the right at (216, 192) locks sentinel facing=+1, "
                "hits once at step 24 (HP 5->4), and completes the 48-step attack cycle."
            ),
            "initial_state": {
                "room": "room-a",
                "player": {"feet": [216.0, 192.0], "facing": -1, "grounded": True},
            },
            "duration_steps": 50,
            "events": [],
            "expected": {
                "player_hit_steps": [],
                "sentinel_hit_steps": [24],
                "final_player_hp": 4,
                "final_sentinel_hp": 3,
                "final_sentinel_facing": 1,
                "checkpoints": [
                    {"step": 0, "sentinel_state": "windup", "sentinel_facing": 1, "sentinel_feet": [192.0, 192.0]},
                    {"step": 24, "sentinel_state": "active", "sentinel_facing": 1, "player_hp": 4},
                    {"step": 32, "sentinel_state": "recovery", "sentinel_facing": 1, "player_hp": 4},
                    {"step": 48, "sentinel_state": "windup", "sentinel_facing": 1, "player_hp": 4},
                ],
            },
        },
        {
            "id": "whiff_on_retreat_during_windup",
            "description": (
                "Player retreats to (120, 192) at step 12 during windup; sentinel finishes active and recovery "
                "with 0 hits and re-evaluates into chase at step 48."
            ),
            "initial_state": {
                "room": "room-a",
                "player": {"feet": [168.0, 192.0], "facing": 1, "grounded": True},
            },
            "duration_steps": 52,
            "events": [{"step": 12, "move_to": [120.0, 192.0]}],
            "expected": {
                "player_hit_steps": [],
                "sentinel_hit_steps": [],
                "final_player_hp": 5,
                "final_sentinel_state": "chase",
                "final_sentinel_facing": -1,
                "checkpoints": [
                    {"step": 24, "sentinel_state": "active", "player_hp": 5},
                    {"step": 32, "sentinel_state": "recovery", "player_hp": 5},
                    {"step": 48, "sentinel_state": "chase", "sentinel_feet": [190.75, 192.0]},
                ],
            },
        },
        {
            "id": "whiff_on_cross_behind_during_windup",
            "description": (
                "Player crosses behind sentinel to (216, 192) at step 12 during windup; sentinel keeps facing=-1 "
                "until end of recovery at step 47 (0 hits), then flips to +1 and starts a new windup at step 48."
            ),
            "initial_state": {
                "room": "room-a",
                "player": {"feet": [168.0, 192.0], "facing": 1, "grounded": True},
            },
            "duration_steps": 52,
            "events": [{"step": 12, "move_to": [216.0, 192.0]}],
            "expected": {
                "player_hit_steps": [],
                "sentinel_hit_steps": [],
                "final_player_hp": 5,
                "final_sentinel_state": "windup",
                "final_sentinel_facing": 1,
                "checkpoints": [
                    {"step": 24, "sentinel_state": "active", "sentinel_facing": -1, "player_hp": 5},
                    {"step": 32, "sentinel_state": "recovery", "sentinel_facing": -1, "player_hp": 5},
                    {"step": 47, "sentinel_state": "recovery", "sentinel_facing": -1, "player_hp": 5},
                    {"step": 48, "sentinel_state": "windup", "sentinel_facing": 1, "player_hp": 5},
                ],
            },
        },
        {
            "id": "nonlethal_hit_keeps_phase_and_defeat_opens_door",
            "description": (
                "Non-lethal hits during windup (step 4) and active (step 24) subtract sentinel HP without "
                "resetting its attack phase; third lethal hit at step 44 cancels recovery, enters defeated, "
                "and opens Room A door."
            ),
            "initial_state": {
                "room": "room-a",
                "player": {"feet": [168.0, 192.0], "facing": 1, "grounded": True},
            },
            "duration_steps": 55,
            "events": [
                {"step": 0, "press_y": True},
                {"step": 20, "press_y": True},
                {"step": 40, "press_y": True},
            ],
            "expected": {
                "player_hit_steps": [4, 24, 44],
                "sentinel_hit_steps": [24],
                "final_player_hp": 4,
                "final_sentinel_hp": 0,
                "final_sentinel_state": "defeated",
                "final_door_a_open": True,
                "checkpoints": [
                    {"step": 4, "sentinel_state": "windup", "sentinel_hp": 2, "door_a_open": False},
                    {"step": 24, "sentinel_state": "active", "sentinel_hp": 1, "player_hp": 4, "door_a_open": False},
                    {"step": 44, "sentinel_state": "defeated", "sentinel_hp": 0, "door_a_open": True},
                ],
            },
        },
        {
            "id": "door_locked_while_sentinel_alive",
            "description": (
                "Pressing DPAD_UP on Room A door zone (380, 160) while sentinel is alive keeps player in room-a "
                "and sets HUD message 'Puerta cerrada'."
            ),
            "initial_state": {
                "room": "room-a",
                "player": {"feet": [380.0, 160.0], "facing": 1, "grounded": True},
            },
            "duration_steps": 5,
            "events": [{"step": 1, "press_up": True}],
            "expected": {
                "final_room": "room-a",
                "final_player_feet": [380.0, 160.0],
                "final_door_a_open": False,
                "final_hud_message": "Puerta cerrada",
                "transitions": [],
            },
        },
        {
            "id": "round_trip_preserves_reduced_hp_and_defeat",
            "description": (
                "Player takes 1 hit (HP 5->4), defeats sentinel at a chased position, opens Room A door, "
                "crosses A->B to (72, 192) facing +1 with cleared combat timers and 4 HP, then returns B->A "
                "to (352, 160) facing -1 with 4 HP and sentinel still defeated at its final position."
            ),
            "initial_state": {
                "room": "room-a",
                "player": {"feet": [120.0, 192.0], "facing": 1, "grounded": True},
            },
            "duration_steps": 95,
            "events": [
                {"step": 5, "move_to": [156.0, 192.0]},
                {"step": 10, "press_y": True},
                {"step": 30, "press_y": True},
                {"step": 50, "press_y": True},
                {"step": 60, "move_to": [380.0, 160.0]},
                {"step": 62, "press_up": True},
                {"step": 70, "move_to": [44.0, 192.0], "press_y": True},
                {"step": 72, "press_up": True},
            ],
            "expected": {
                "final_room": "room-a",
                "final_player_feet": [352.0, 160.0],
                "final_player_facing": -1,
                "final_player_hp": 4,
                "final_player_attack": "idle",
                "final_player_invulnerability": 0,
                "final_sentinel_hp": 0,
                "final_sentinel_state": "defeated",
                "final_sentinel_feet": [185.75, 192.0],
                "final_door_a_open": True,
                "transitions": [
                    {"step": 62, "from": "room-a", "to": "room-b", "entry_feet": [72.0, 192.0], "facing": 1, "player_hp": 4},
                    {"step": 72, "from": "room-b", "to": "room-a", "entry_feet": [352.0, 160.0], "facing": -1, "player_hp": 4},
                ],
                "checkpoints": [
                    {"step": 62, "room": "room-b", "player_feet": [72.0, 192.0], "player_facing": 1, "player_hp": 4, "player_invulnerability": 0},
                    {"step": 72, "room": "room-a", "player_feet": [352.0, 160.0], "player_facing": -1, "player_hp": 4, "player_attack": "idle", "sentinel_state": "defeated", "sentinel_feet": [185.75, 192.0]},
                ],
            },
        },
        {
            "id": "reset_select_from_room_b_restores_initial_state",
            "description": (
                "Pressing SELECT from Room B returns to Room A spawn (64, 192) facing +1, restores 5/5 and 3/3 HP, "
                "resets sentinel to (192, 192) patrol facing -1, and locks Door A again."
            ),
            "initial_state": {
                "room": "room-b",
                "player": {"feet": [160.0, 192.0], "facing": -1, "hp": 3, "grounded": True},
                "sentinel": {"feet": [175.0, 192.0], "facing": 1, "hp": 0, "state": "defeated"},
            },
            "duration_steps": 10,
            "events": [{"step": 3, "press_select": True}],
            "expected": {
                "final_room": "room-a",
                "final_player_feet": [64.0, 192.0],
                "final_player_facing": 1,
                "final_player_hp": 5,
                "final_sentinel_hp": 3,
                "final_sentinel_state": "patrol",
                "final_sentinel_facing": -1,
                "final_sentinel_feet": [187.5, 192.0],
                "final_door_a_open": False,
                "checkpoints": [
                    {"step": 3, "room": "room-a", "player_feet": [64.0, 192.0], "player_hp": 5, "sentinel_hp": 3, "sentinel_state": "patrol", "sentinel_feet": [192.0, 192.0], "door_a_open": False},
                ],
            },
        },
        {
            "id": "reset_select_from_player_defeat_in_room_a",
            "description": (
                "Pressing SELECT after player reaches 0 HP restores Room A, 5/5 player HP, 3/3 sentinel HP, "
                "and closes Door A."
            ),
            "initial_state": {
                "room": "room-a",
                "player": {"feet": [168.0, 192.0], "facing": 1, "hp": 1, "grounded": True},
            },
            "duration_steps": 35,
            "events": [{"step": 30, "press_select": True}],
            "expected": {
                "sentinel_hit_steps": [24],
                "final_room": "room-a",
                "final_player_feet": [64.0, 192.0],
                "final_player_hp": 5,
                "final_sentinel_hp": 3,
                "final_sentinel_state": "patrol",
                "final_door_a_open": False,
                "checkpoints": [
                    {"step": 24, "player_hp": 0},
                    {"step": 29, "player_hp": 0},
                    {"step": 30, "player_hp": 5, "sentinel_hp": 3, "sentinel_state": "patrol", "sentinel_feet": [192.0, 192.0]},
                ],
            },
        },
    ]


def build_m6_fixture_manifest(
    *,
    room_a_cvco: dict[str, Any] | None = None,
    room_b_cvco: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the canonical M6 two-room gameplay fixture manifest per docs/M6.md."""
    room_a_manifest = canonical_room_a_collision_manifest()
    room_b_manifest = canonical_room_b_collision_manifest()
    room_a_bytes = _canonical_cvco_bytes(room_a_manifest)
    room_b_bytes = _canonical_cvco_bytes(room_b_manifest)

    room_a_sha = _sha256_bytes(room_a_bytes)
    room_b_sha = _sha256_bytes(room_b_bytes)
    if room_a_cvco is not None and room_a_cvco.get("sha256"):
        room_a_sha = str(room_a_cvco["sha256"])
    if room_b_cvco is not None and room_b_cvco.get("sha256"):
        room_b_sha = str(room_b_cvco["sha256"])

    return {
        "schema_version": M6_SCHEMA_VERSION,
        "name": "M6_Two_Room_Gameplay_Fixture",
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
        "player": {
            "spawn_room": "room-a",
            "spawn_feet": [64.0, 192.0],
            "initial_facing": 1,
            "max_hp": 5,
            "body_size_px": [16.0, 32.0],
            "hurtbox_rel": [-8.0, -32.0, 8.0, 0.0],
            "reduced_hurtbox_rel": [-8.0, -15.0, 8.0, 0.0],
            "invulnerability_steps": 18,
            "ground_attack": {
                "button": "Y",
                "requires_grounded": True,
                "damage": 1,
                "max_hits_per_swing": 1,
                "hitbox_rel_right": [8.0, -30.0, 44.0, -6.0],
                "phase_steps": {"startup": 4, "active": 6, "recovery": 10},
                "total_steps": 20,
            },
        },
        "sentinel": {
            "id": "m6_reliquary_sentinel",
            "room": "room-a",
            "start_feet": [192.0, 192.0],
            "initial_facing": -1,
            "initial_state": "patrol",
            "max_hp": 3,
            "solid_collision": False,
            "contact_damage": 0,
            "hurtbox_rel": [-12.0, -40.0, 12.0, 0.0],
            "patrol_bounds_x": [160.0, 240.0],
            "floor_y": 192.0,
            "speeds_px_per_step": {
                "patrol": 0.75,
                "chase": 1.25,
            },
            "detection_range_abs": {"dx": 88.0, "dy": 24.0},
            "attack_trigger_range_abs": {"dx": 32.0, "dy": 24.0},
            "attack": {
                "hitbox_rel_right": [0.0, -32.0, 48.0, -4.0],
                "damage": 1,
                "max_hits_per_activation": 1,
                "phase_steps": {"windup": 24, "active": 8, "recovery": 16},
                "total_cycle_steps": 48,
            },
            "rules": {
                "x_tie_facing": "keep_current",
                "lock_facing_on_windup_until_recovery_end": True,
                "stop_moving_during_attack": True,
                "complete_attack_if_out_of_range_or_crossed": True,
                "nonlethal_hit_keeps_phase": True,
                "lethal_hit_cancels_attack_and_opens_door": True,
            },
        },
        "rooms": {
            "room-a": {
                "name": "Claustro_Ceniza_Laton",
                "cvco_name": room_a_manifest["name"],
                "cvco_sha256": room_a_sha,
                "cvco_size_bytes": len(room_a_bytes),
                "spawn_feet": [64.0, 192.0],
                "flat_floor_x_range": [0.0, 448.0],
                "flat_floor_y": 192.0,
                "landing_x_range": [336.0, 400.0],
                "landing_y": 160.0,
                "door": {
                    "zone_x": [368.0, 392.0],
                    "floor_y": 160.0,
                    "vertical_tolerance_px": DOOR_VERTICAL_TOLERANCE_PX,
                    "trigger_button": "DPAD_UP",
                    "requires_new_press": True,
                    "requires_grounded": True,
                    "condition": "sentinel_defeated",
                    "locked_hud_message": "Puerta cerrada",
                    "destination_room": "room-b",
                    "destination_entry_feet": [72.0, 192.0],
                    "destination_facing": 1,
                },
            },
            "room-b": {
                "name": "Vestibulo_Caliza_Verdigris",
                "cvco_name": room_b_manifest["name"],
                "cvco_sha256": room_b_sha,
                "cvco_size_bytes": len(room_b_bytes),
                "spawn_feet": [72.0, 192.0],
                "flat_floor_x_range": [0.0, 320.0],
                "flat_floor_y": 192.0,
                "door": {
                    "zone_x": [32.0, 56.0],
                    "floor_y": 192.0,
                    "vertical_tolerance_px": DOOR_VERTICAL_TOLERANCE_PX,
                    "trigger_button": "DPAD_UP",
                    "requires_new_press": True,
                    "requires_grounded": True,
                    "condition": "always_open",
                    "locked_hud_message": None,
                    "destination_room": "room-a",
                    "destination_entry_feet": [352.0, 160.0],
                    "destination_facing": -1,
                },
            },
        },
        "controls": {
            "move": "Circle Pad",
            "jump": "A",
            "slide": "B",
            "attack": "Y",
            "debug_boxes": "X",
            "door_enter": "DPAD_UP",
            "global_reset": {
                "button": "SELECT",
                "works_from_any_room_and_zero_hp": True,
                "resets_to_room": "room-a",
                "resets_player_hp": 5,
                "resets_sentinel_hp": 3,
                "closes_room_a_door": True,
            },
            "exit_to_hbl": "START",
        },
        "expected_cases": _build_expected_cases(),
    }


def _assert_expected_case(
    case_id: str,
    expected: dict[str, Any],
    trace: list[dict[str, Any]],
    player_hit_steps: list[int],
    sentinel_hit_steps: list[int],
    transitions: list[dict[str, Any]],
) -> None:
    if "player_hit_steps" in expected and player_hit_steps != expected["player_hit_steps"]:
        raise ValueError(
            f"Case {case_id}: player_hit_steps {player_hit_steps} != {expected['player_hit_steps']}"
        )
    if "sentinel_hit_steps" in expected and sentinel_hit_steps != expected["sentinel_hit_steps"]:
        raise ValueError(
            f"Case {case_id}: sentinel_hit_steps {sentinel_hit_steps} != {expected['sentinel_hit_steps']}"
        )
    if "transitions" in expected and transitions != expected["transitions"]:
        raise ValueError(
            f"Case {case_id}: transitions {transitions} != {expected['transitions']}"
        )

    final_row = trace[-1]
    final_map = {
        "final_room": "room",
        "final_player_feet": "player_feet",
        "final_player_facing": "player_facing",
        "final_player_hp": "player_hp",
        "final_player_attack": "player_attack",
        "final_player_invulnerability": "player_invulnerability",
        "final_sentinel_feet": "sentinel_feet",
        "final_sentinel_facing": "sentinel_facing",
        "final_sentinel_hp": "sentinel_hp",
        "final_sentinel_state": "sentinel_state",
        "final_door_a_open": "door_a_open",
        "final_hud_message": "hud_message",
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


def simulate_m6_case(
    manifest: dict[str, Any],
    case: dict[str, Any],
) -> dict[str, Any]:
    """Run the deterministic 60 Hz M6 two-room sentinel & transition reference simulation."""
    case_id = str(case.get("id", "<unnamed>"))
    duration_steps = _require_int(f"Case {case_id} duration_steps", case["duration_steps"], minimum=1)

    p_cfg = manifest["player"]
    atk_cfg = p_cfg["ground_attack"]
    atk_phases = atk_cfg["phase_steps"]

    s_cfg = manifest["sentinel"]
    s_atk_cfg = s_cfg["attack"]
    s_phases = s_atk_cfg["phase_steps"]

    rooms_cfg = manifest["rooms"]

    spawn_room = str(p_cfg["spawn_room"])
    spawn_feet = _require_point("player.spawn_feet", p_cfg["spawn_feet"])
    spawn_facing = _require_facing("player.initial_facing", p_cfg["initial_facing"])
    p_max_hp = _require_int("player.max_hp", p_cfg["max_hp"], minimum=1)
    p_hurt_rel = _require_box("player.hurtbox_rel", p_cfg["hurtbox_rel"])
    invuln_cfg = _require_int("player.invulnerability_steps", p_cfg["invulnerability_steps"], minimum=0)

    atk_box_rel = _require_box("player.ground_attack.hitbox_rel_right", atk_cfg["hitbox_rel_right"])
    atk_dmg = _require_int("player.ground_attack.damage", atk_cfg["damage"], minimum=1)
    atk_startup = _require_int("player.ground_attack.phase_steps.startup", atk_phases["startup"], minimum=1)
    atk_active = _require_int("player.ground_attack.phase_steps.active", atk_phases["active"], minimum=1)
    atk_recovery = _require_int("player.ground_attack.phase_steps.recovery", atk_phases["recovery"], minimum=1)

    s_start_feet = _require_point("sentinel.start_feet", s_cfg["start_feet"])
    s_init_facing = _require_facing("sentinel.initial_facing", s_cfg["initial_facing"])
    s_max_hp = _require_int("sentinel.max_hp", s_cfg["max_hp"], minimum=1)
    s_hurt_rel = _require_box("sentinel.hurtbox_rel", s_cfg["hurtbox_rel"])
    bound_lo, bound_hi = _require_range("sentinel.patrol_bounds_x", s_cfg["patrol_bounds_x"])
    patrol_spd = _require_finite("sentinel.speeds_px_per_step.patrol", s_cfg["speeds_px_per_step"]["patrol"])
    chase_spd = _require_finite("sentinel.speeds_px_per_step.chase", s_cfg["speeds_px_per_step"]["chase"])
    det_dx = _require_finite("sentinel.detection_range_abs.dx", s_cfg["detection_range_abs"]["dx"])
    det_dy = _require_finite("sentinel.detection_range_abs.dy", s_cfg["detection_range_abs"]["dy"])
    trig_dx = _require_finite("sentinel.attack_trigger_range_abs.dx", s_cfg["attack_trigger_range_abs"]["dx"])
    trig_dy = _require_finite("sentinel.attack_trigger_range_abs.dy", s_cfg["attack_trigger_range_abs"]["dy"])

    s_box_rel = _require_box("sentinel.attack.hitbox_rel_right", s_atk_cfg["hitbox_rel_right"])
    s_dmg = _require_int("sentinel.attack.damage", s_atk_cfg["damage"], minimum=1)
    s_windup = _require_int("sentinel.attack.phase_steps.windup", s_phases["windup"], minimum=1)
    s_active = _require_int("sentinel.attack.phase_steps.active", s_phases["active"], minimum=1)
    s_recovery = _require_int("sentinel.attack.phase_steps.recovery", s_phases["recovery"], minimum=1)

    init = case.get("initial_state", {})
    init_p = init.get("player", {})
    init_s = init.get("sentinel", {})

    cur_room = str(init.get("room", spawn_room))
    p_feet = _require_point(f"Case {case_id} init.player.feet", init_p.get("feet", spawn_feet))
    p_facing = _require_facing(f"Case {case_id} init.player.facing", init_p.get("facing", spawn_facing))
    p_hp = _require_int(f"Case {case_id} init.player.hp", init_p.get("hp", p_max_hp), minimum=0)
    p_grounded = bool(init_p.get("grounded", True))
    p_invuln = _require_int(f"Case {case_id} init.player.invulnerability", init_p.get("invulnerability", 0), minimum=0)
    p_atk_state = "idle"
    p_atk_step = 0
    p_atk_hit = False

    s_feet = _require_point(f"Case {case_id} init.sentinel.feet", init_s.get("feet", s_start_feet))
    s_facing = _require_facing(f"Case {case_id} init.sentinel.facing", init_s.get("facing", s_init_facing))
    s_hp = _require_int(f"Case {case_id} init.sentinel.hp", init_s.get("hp", s_max_hp), minimum=0)
    s_state = str(init_s.get("state", "defeated" if s_hp == 0 else "patrol"))
    s_phase_step = 0
    s_atk_hit = False
    door_a_open = s_hp == 0
    hud_msg = ""
    last_hit_result = "none"

    events_by_step: dict[int, list[dict[str, Any]]] = {}
    for ev in case.get("events", []):
        ev_step = _require_int(f"Case {case_id} event.step", ev["step"], minimum=0)
        if ev_step >= duration_steps:
            raise ValueError(f"Case {case_id}: event step {ev_step} >= duration_steps {duration_steps}")
        events_by_step.setdefault(ev_step, []).append(ev)

    player_hit_steps: list[int] = []
    sentinel_hit_steps: list[int] = []
    transitions: list[dict[str, Any]] = []
    trace: list[dict[str, Any]] = []

    for step in range(duration_steps):
        press_y = False
        press_up = False
        did_reset = False
        did_transition = False

        for ev in events_by_step.get(step, []):
            if "move_to" in ev:
                p_feet = _require_point(f"Case {case_id} move_to", ev["move_to"])
            if "set_facing" in ev:
                p_facing = _require_facing(f"Case {case_id} set_facing", ev["set_facing"])
            if "set_grounded" in ev:
                p_grounded = bool(ev["set_grounded"])
            if ev.get("press_y"):
                press_y = True
            if ev.get("press_up"):
                press_up = True
            if ev.get("press_select"):
                cur_room = spawn_room
                p_feet = list(spawn_feet)
                p_facing = spawn_facing
                p_hp = p_max_hp
                p_grounded = True
                p_invuln = 0
                p_atk_state = "idle"
                p_atk_step = 0
                p_atk_hit = False

                s_feet = list(s_start_feet)
                s_facing = s_init_facing
                s_hp = s_max_hp
                s_state = "patrol"
                s_phase_step = 0
                s_atk_hit = False
                door_a_open = False
                hud_msg = ""
                last_hit_result = "none"
                did_reset = True

        if not did_reset and press_up and p_hp > 0:
            door = rooms_cfg[cur_room]["door"]
            zx0, zx1 = float(door["zone_x"][0]), float(door["zone_x"][1])
            dy_door = abs(p_feet[1] - float(door["floor_y"]))
            tol_door = float(door["vertical_tolerance_px"])
            if p_grounded and zx0 <= p_feet[0] <= zx1 and dy_door <= tol_door:
                if door["condition"] == "sentinel_defeated" and not door_a_open:
                    hud_msg = str(door["locked_hud_message"])
                else:
                    dest_room = str(door["destination_room"])
                    entry_feet = list(door["destination_entry_feet"])
                    entry_facing = int(door["destination_facing"])
                    transitions.append(
                        {
                            "step": step,
                            "from": cur_room,
                            "to": dest_room,
                            "entry_feet": entry_feet,
                            "facing": entry_facing,
                            "player_hp": p_hp,
                        }
                    )
                    cur_room = dest_room
                    p_feet = entry_feet
                    p_facing = entry_facing
                    p_grounded = True
                    p_invuln = 0
                    p_atk_state = "idle"
                    p_atk_step = 0
                    p_atk_hit = False
                    hud_msg = ""
                    did_transition = True

        if not did_reset and not did_transition:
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

            if press_y and p_grounded and p_atk_state == "idle" and p_hp > 0:
                p_atk_state = "startup"
                p_atk_step = 0
                p_atk_hit = False

            if cur_room == "room-a" and s_hp > 0:
                if s_state in ("windup", "active", "recovery"):
                    if s_state == "windup" and s_phase_step >= s_windup:
                        s_state = "active"
                        s_phase_step = 0
                        s_atk_hit = False
                    elif s_state == "active" and s_phase_step >= s_active:
                        s_state = "recovery"
                        s_phase_step = 0
                    elif s_state == "recovery" and s_phase_step >= s_recovery:
                        s_state = "patrol"
                        s_phase_step = 0
                        s_atk_hit = False

                if s_state in ("patrol", "chase"):
                    dx = p_feet[0] - s_feet[0]
                    dy = p_feet[1] - s_feet[1]
                    in_trigger = p_hp > 0 and abs(dx) <= trig_dx and abs(dy) <= trig_dy
                    in_detect = p_hp > 0 and abs(dx) <= det_dx and abs(dy) <= det_dy
                    if in_trigger:
                        s_facing = _face_towards(s_feet[0], p_feet[0], s_facing)
                        s_state = "windup"
                        s_phase_step = 0
                        s_atk_hit = False
                    elif in_detect:
                        s_facing = _face_towards(s_feet[0], p_feet[0], s_facing)
                        s_state = "chase"
                        next_x = s_feet[0] + s_facing * chase_spd
                        s_feet[0] = min(bound_hi, max(bound_lo, next_x))
                    else:
                        s_state = "patrol"
                        next_x = s_feet[0] + s_facing * patrol_spd
                        if next_x <= bound_lo:
                            s_feet[0] = bound_lo
                            s_facing = 1
                        elif next_x >= bound_hi:
                            s_feet[0] = bound_hi
                            s_facing = -1
                        else:
                            s_feet[0] = next_x

                s_hurtbox = resolve_box(s_feet[0], s_feet[1], s_hurt_rel, s_facing)
                p_hurtbox = resolve_box(p_feet[0], p_feet[1], p_hurt_rel, p_facing)

                if p_atk_state == "active" and not p_atk_hit and p_hp > 0:
                    atk_box = resolve_box(p_feet[0], p_feet[1], atk_box_rel, p_facing)
                    if boxes_overlap(atk_box, s_hurtbox):
                        p_atk_hit = True
                        s_hp = max(0, s_hp - atk_dmg)
                        last_hit_result = "player_hit_sentinel"
                        player_hit_steps.append(step)
                        if s_hp == 0:
                            s_state = "defeated"
                            s_phase_step = 0
                            s_atk_hit = False
                            door_a_open = True

                if (
                    s_hp > 0
                    and s_state == "active"
                    and not s_atk_hit
                    and p_invuln == 0
                    and p_hp > 0
                ):
                    s_box = resolve_box(s_feet[0], s_feet[1], s_box_rel, s_facing)
                    if boxes_overlap(s_box, p_hurtbox):
                        s_atk_hit = True
                        p_hp = max(0, p_hp - s_dmg)
                        p_invuln = invuln_cfg
                        last_hit_result = "sentinel_hit_player"
                        sentinel_hit_steps.append(step)
                        if p_hp == 0:
                            p_atk_state = "idle"
                            p_atk_step = 0
                            p_atk_hit = False

                if s_hp > 0 and s_state in ("windup", "active", "recovery"):
                    s_phase_step += 1

        trace.append(
            {
                "step": step,
                "room": cur_room,
                "player_feet": [p_feet[0], p_feet[1]],
                "player_facing": p_facing,
                "player_hp": p_hp,
                "player_attack": p_atk_state,
                "player_invulnerability": p_invuln,
                "sentinel_feet": [s_feet[0], s_feet[1]],
                "sentinel_facing": s_facing,
                "sentinel_hp": s_hp,
                "sentinel_state": s_state,
                "door_a_open": door_a_open,
                "hud_message": hud_msg,
                "last_hit_result": last_hit_result,
            }
        )

    expected = case.get("expected")
    if expected is not None:
        _assert_expected_case(
            case_id,
            expected,
            trace,
            player_hit_steps,
            sentinel_hit_steps,
            transitions,
        )

    return {
        "id": case_id,
        "duration_steps": duration_steps,
        "player_hit_steps": player_hit_steps,
        "sentinel_hit_steps": sentinel_hit_steps,
        "transitions": transitions,
        "final": trace[-1],
        "trace": trace,
    }


def _load_cvco_input(cvco: dict[str, Any] | bytes | str | Path | None, fallback_manifest: dict[str, Any]) -> dict[str, Any]:
    if cvco is None:
        raw = _canonical_cvco_bytes(fallback_manifest)
        parsed = read_cvco(raw)
        parsed["sha256"] = _sha256_bytes(raw)
        return parsed
    if isinstance(cvco, dict) and "shapes" in cvco and "spawn_x" in cvco:
        return cvco
    path_or_bytes = cvco
    raw = Path(path_or_bytes).read_bytes() if isinstance(path_or_bytes, (str, Path)) else bytes(path_or_bytes)
    parsed = read_cvco(raw)
    parsed["sha256"] = _sha256_bytes(raw)
    return parsed


def validate_m6_fixture_manifest(
    manifest: dict[str, Any],
    *,
    room_a_cvco: dict[str, Any] | bytes | str | Path | None = None,
    room_b_cvco: dict[str, Any] | bytes | str | Path | None = None,
) -> dict[str, Any]:
    """Validate M6 fixture schema, simulation invariants, expected cases, and CVCO alignment."""
    if manifest.get("schema_version") != M6_SCHEMA_VERSION:
        raise ValueError(f"Unsupported M6 schema_version: {manifest.get('schema_version')!r}")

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

    parsed_a = _load_cvco_input(room_a_cvco, canonical_room_a_collision_manifest())
    parsed_b = _load_cvco_input(room_b_cvco, canonical_room_b_collision_manifest())

    rooms = manifest["rooms"]
    if set(rooms.keys()) != set(ROOM_IDS):
        raise ValueError(f"rooms must define {ROOM_IDS}, got {sorted(rooms.keys())}")

    cvco_by_room = {"room-a": parsed_a, "room-b": parsed_b}
    for rid in ROOM_IDS:
        rcfg = rooms[rid]
        cvco = cvco_by_room[rid]
        spawn = _require_point(f"rooms.{rid}.spawn_feet", rcfg["spawn_feet"])
        if [cvco["spawn_x"], cvco["spawn_y"]] != spawn:
            raise ValueError(
                f"rooms.{rid}.spawn_feet {spawn} != CVCO spawn {[cvco['spawn_x'], cvco['spawn_y']]}"
            )
        if _support_y_at_x(cvco["shapes"], spawn[0], spawn[1]) is None:
            raise ValueError(f"rooms.{rid}.spawn_feet {spawn} is not supported by CVCO geometry")
        if not _body_clear_of_solids(cvco["shapes"], spawn[0], spawn[1]):
            raise ValueError(f"rooms.{rid}.spawn_feet {spawn} overlaps solid CVCO geometry")
        if rcfg.get("cvco_sha256") and cvco.get("sha256") and rcfg["cvco_sha256"] != cvco["sha256"]:
            raise ValueError(
                f"rooms.{rid}.cvco_sha256 {rcfg['cvco_sha256']} != CVCO sha256 {cvco['sha256']}"
            )

        floor_x0, floor_x1 = _require_range(f"rooms.{rid}.flat_floor_x_range", rcfg["flat_floor_x_range"])
        floor_y = _require_finite(f"rooms.{rid}.flat_floor_y", rcfg["flat_floor_y"])
        if not _solid_floor_spans_segment(cvco["shapes"], floor_x0, floor_x1, floor_y):
            raise ValueError(
                f"rooms.{rid} flat floor [{floor_x0}, {floor_x1}] at y={floor_y} missing in CVCO"
            )

    # Validate doors and cross-room destinations against destination CVCO
    for rid in ROOM_IDS:
        rcfg = rooms[rid]
        cvco = cvco_by_room[rid]
        door = rcfg["door"]
        zx0, zx1 = _require_range(f"rooms.{rid}.door.zone_x", door["zone_x"])
        dy = _require_finite(f"rooms.{rid}.door.floor_y", door["floor_y"])
        if not _solid_floor_spans_segment(cvco["shapes"], zx0, zx1, dy):
            raise ValueError(f"rooms.{rid}.door zone [{zx0}, {zx1}] at y={dy} lacks solid CVCO floor")
        for sample_x in (zx0, 0.5 * (zx0 + zx1), zx1):
            if not _body_clear_of_solids(cvco["shapes"], sample_x, dy):
                raise ValueError(
                    f"rooms.{rid}.door zone sample ({sample_x}, {dy}) overlaps solid CVCO geometry"
                )

        dest_id = door["destination_room"]
        if dest_id not in cvco_by_room or dest_id == rid:
            raise ValueError(f"rooms.{rid}.door.destination_room invalid: {dest_id!r}")
        dest_cvco = cvco_by_room[dest_id]
        dest_door = rooms[dest_id]["door"]
        entry = _require_point(f"rooms.{rid}.door.destination_entry_feet", door["destination_entry_feet"])
        _require_facing(f"rooms.{rid}.door.destination_facing", door["destination_facing"])
        if _support_y_at_x(dest_cvco["shapes"], entry[0], entry[1]) is None:
            raise ValueError(
                f"rooms.{rid}.door.destination_entry_feet {entry} unsupported in {dest_id} CVCO"
            )
        if not _body_clear_of_solids(dest_cvco["shapes"], entry[0], entry[1]):
            raise ValueError(
                f"rooms.{rid}.door.destination_entry_feet {entry} overlaps solid geometry in {dest_id}"
            )
        dz0, dz1 = dest_door["zone_x"]
        if (
            abs(entry[1] - float(dest_door["floor_y"])) <= float(dest_door["vertical_tolerance_px"])
            and (dz0 - PLAYER_HALF_WIDTH) < entry[0] < (dz1 + PLAYER_HALF_WIDTH)
        ):
            raise ValueError(
                f"rooms.{rid}.door.destination_entry_feet {entry} must land outside {dest_id} door zone [{dz0}, {dz1}]"
            )

    # Validate sentinel patrol range and hitbox/hurtbox geometry against Room A CVCO
    sentinel = manifest["sentinel"]
    s_feet = _require_point("sentinel.start_feet", sentinel["start_feet"])
    bx0, bx1 = _require_range("sentinel.patrol_bounds_x", sentinel["patrol_bounds_x"])
    s_floor_y = _require_finite("sentinel.floor_y", sentinel["floor_y"])
    if not (bx0 <= s_feet[0] <= bx1) or not math.isclose(s_feet[1], s_floor_y, abs_tol=1e-6):
        raise ValueError(f"sentinel.start_feet {s_feet} outside patrol range [{bx0}, {bx1}] at y={s_floor_y}")
    if not _solid_floor_spans_segment(parsed_a["shapes"], bx0, bx1, s_floor_y):
        raise ValueError(f"sentinel patrol range [{bx0}, {bx1}] at y={s_floor_y} lacks solid Room A CVCO floor")
    if sentinel.get("solid_collision") is not False:
        raise ValueError("sentinel.solid_collision must be False")

    s_hurt = _require_box("sentinel.hurtbox_rel", sentinel["hurtbox_rel"])
    s_atk = sentinel["attack"]
    _require_box("sentinel.attack.hitbox_rel_right", s_atk["hitbox_rel_right"])
    s_phases = s_atk["phase_steps"]
    s_sum = (
        _require_int("sentinel.attack.phase_steps.windup", s_phases["windup"], minimum=1)
        + _require_int("sentinel.attack.phase_steps.active", s_phases["active"], minimum=1)
        + _require_int("sentinel.attack.phase_steps.recovery", s_phases["recovery"], minimum=1)
    )
    if _require_int("sentinel.attack.total_cycle_steps", s_atk["total_cycle_steps"], minimum=1) != s_sum:
        raise ValueError(f"sentinel.attack.total_cycle_steps != sum {s_sum}")

    # Check sentinel hurtbox clears Room A upper platform (x1=176) and ramp (x0=272) at start, and clears walls across patrol
    for sh in parsed_a["shapes"]:
        if int(sh["type"]) == CVCO_TYPE_SOLID_BOX and float(sh["y1"]) > s_floor_y and float(sh["y0"]) >= s_floor_y:
            continue
        if int(sh["type"]) in (CVCO_TYPE_SOLID_BOX, CVCO_TYPE_SLOPE):
            sx0, sy0, sx1, sy1 = float(sh["x0"]), float(sh["y0"]), float(sh["x1"]), float(sh["y1"])
            box = [min(sx0, sx1), min(sy0, sy1), max(sx0, sx1), max(sy0, sy1)]
            for px in (bx0, s_feet[0], bx1):
                hb = resolve_box(px, s_floor_y, s_hurt, 1)
                if boxes_overlap(hb, box):
                    raise ValueError(
                        f"Sentinel hurtbox at ({px}, {s_floor_y}) overlaps Room A shape {sh}"
                    )

    cases = manifest["expected_cases"]
    if not isinstance(cases, list) or not cases:
        raise ValueError("expected_cases must be a non-empty list")
    seen_ids: set[str] = set()
    summaries: list[dict[str, Any]] = []
    for case in cases:
        sim_res = simulate_m6_case(manifest, case)
        cid = sim_res["id"]
        if cid in seen_ids:
            raise ValueError(f"Duplicate expected_cases id: {cid}")
        seen_ids.add(cid)
        summaries.append(
            {
                "id": cid,
                "player_hit_steps": sim_res["player_hit_steps"],
                "sentinel_hit_steps": sim_res["sentinel_hit_steps"],
                "transitions": sim_res["transitions"],
            }
        )

    return {
        "valid": True,
        "schema_version": manifest["schema_version"],
        "room_a_cvco_sha256": parsed_a.get("sha256"),
        "room_b_cvco_sha256": parsed_b.get("sha256"),
        "case_count": len(summaries),
        "cases": summaries,
    }


def generate_m6_fixture_manifest(
    out_dir: str | Path,
    *,
    room_a_cvco: str | Path | None = None,
    room_b_cvco: str | Path | None = None,
) -> dict[str, Any]:
    """Generate, validate, and deterministically write <out_dir>/m6-fixture.json."""
    parsed_a = _load_cvco_input(room_a_cvco, canonical_room_a_collision_manifest())
    parsed_b = _load_cvco_input(room_b_cvco, canonical_room_b_collision_manifest())

    manifest = build_m6_fixture_manifest(room_a_cvco=parsed_a, room_b_cvco=parsed_b)
    validation = validate_m6_fixture_manifest(manifest, room_a_cvco=parsed_a, room_b_cvco=parsed_b)

    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    manifest_path = out_p / "m6-fixture.json"
    manifest_path.write_bytes(manifest_bytes)

    return {
        "manifest_path": str(manifest_path),
        "size_bytes": len(manifest_bytes),
        "sha256": _sha256_bytes(manifest_bytes),
        "room_a_cvco_sha256": validation["room_a_cvco_sha256"],
        "room_b_cvco_sha256": validation["room_b_cvco_sha256"],
        "case_count": validation["case_count"],
    }
