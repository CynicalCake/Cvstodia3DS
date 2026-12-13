"""M8 CVZONE 1 zone.txt parser, validator, reachability checker, and flat first-crossover fixture."""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
from collections import deque
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Callable

from PIL import Image, ImageDraw

from .m2_room import convert_m2_room, read_cvly, run_tex3ds_atlas
from .m3_clips import CVAN_M4_POSES
from .m3_collision import CVCO_TYPE_SLOPE, CVCO_TYPE_SOLID_BOX, convert_m3_collision, read_cvco
from .m4_combat import boxes_overlap, resolve_box
from .m5_artpack import (
    LOOP_TRUE_POSES,
    M4_PHASE_BUDGET_US,
    M4_PHASE_TOLERANCE_US,
    _render_player_pose_minimal,
    _render_target_pose_minimal,
    _write_single_pose_clip,
    read_cvan,
)
from .m6_fixture import (
    DOOR_VERTICAL_TOLERANCE_PX,
    PLAYER_HALF_WIDTH,
    _body_clear_of_solids,
    _solid_floor_spans_segment,
    _support_y_at_x,
)
from .m6_two_room import inspect_t3x_header
from .m7_local import ENEMY_TARGET_POSES, PLAYER_ALL_POSES, pack_local_cvan

CVZONE_VERSION = 1
_ASCII_ID_RE = re.compile(r"^[a-z0-9_]+$")
_VALID_DOOR_CONDITIONS = frozenset({"free", "key"})
_VALID_ITEM_KINDS = frozenset({"tonic", "key"})
_VALID_ITEM_CONDITIONS = frozenset({"always", "after_clear"})
_ENEMY_HURTBOX_REL = [-12.0, -40.0, 12.0, 0.0]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _require_id(name: str, token: str) -> str:
    if not isinstance(token, str) or not _ASCII_ID_RE.match(token):
        raise ValueError(f"{name} must match ^[a-z0-9_]+$, got {token!r}")
    return token


def _require_finite_num(name: str, token: str) -> float:
    try:
        val = float(token)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric, got {token!r}") from exc
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite, got {token!r}")
    return val


def _require_facing_token(name: str, token: str | int) -> int:
    try:
        val = int(token)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be -1 or 1, got {token!r}") from exc
    if str(token).strip() not in ("-1", "1") and not isinstance(token, int):
        raise ValueError(f"{name} must be -1 or 1, got {token!r}")
    if val not in (-1, 1):
        raise ValueError(f"{name} must be -1 or 1, got {val}")
    return val


def parse_zone_txt(text: str) -> dict[str, Any]:
    """Parse and strictly validate CVZONE 1 text format per docs/M8.md."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise ValueError("zone.txt is empty")

    header = lines[0].split()
    if len(header) != 2 or header[0] != "CVZONE":
        raise ValueError(f"Expected 'CVZONE 1' header, got {lines[0]!r}")
    if header[1] != str(CVZONE_VERSION):
        raise ValueError(f"Unsupported CVZONE version: {header[1]!r}")

    start_room: str | None = None
    finish_room: str | None = None
    rooms: list[str] = []
    seen_rooms: set[str] = set()
    entries: list[dict[str, Any]] = []
    seen_entries: dict[str, set[str]] = {}
    doors: list[dict[str, Any]] = []
    enemies: list[dict[str, Any]] = []
    seen_enemy_ids: set[str] = set()
    enemy_rooms: set[str] = set()
    items: list[dict[str, Any]] = []
    seen_item_ids: set[str] = set()

    for line_no, raw_line in enumerate(lines[1:], start=2):
        parts = raw_line.split()
        rec = parts[0]
        if rec == "start":
            if len(parts) != 2:
                raise ValueError(f"Line {line_no}: start expects 1 argument")
            if start_room is not None:
                raise ValueError(f"Line {line_no}: duplicate start record")
            start_room = _require_id("start.room", parts[1])
        elif rec == "finish":
            if len(parts) != 2:
                raise ValueError(f"Line {line_no}: finish expects 1 argument")
            if finish_room is not None:
                raise ValueError(f"Line {line_no}: duplicate finish record")
            finish_room = _require_id("finish.room", parts[1])
        elif rec == "room":
            if len(parts) != 2:
                raise ValueError(f"Line {line_no}: room expects 1 argument")
            rid = _require_id("room.id", parts[1])
            if rid in seen_rooms:
                raise ValueError(f"Line {line_no}: duplicate room id {rid!r}")
            seen_rooms.add(rid)
            rooms.append(rid)
            seen_entries.setdefault(rid, set())
        elif rec == "entry":
            if len(parts) != 6:
                raise ValueError(f"Line {line_no}: entry expects 5 arguments")
            rid = _require_id("entry.room", parts[1])
            eid = _require_id("entry.id", parts[2])
            x = _require_finite_num("entry.x", parts[3])
            y = _require_finite_num("entry.y", parts[4])
            facing = _require_facing_token("entry.facing", parts[5])
            if eid in seen_entries.setdefault(rid, set()):
                raise ValueError(f"Line {line_no}: duplicate entry {eid!r} in room {rid!r}")
            seen_entries[rid].add(eid)
            entries.append({"room": rid, "id": eid, "x": x, "y": y, "facing": facing})
        elif rec == "door":
            if len(parts) != 8:
                raise ValueError(f"Line {line_no}: door expects 7 arguments")
            rid = _require_id("door.room", parts[1])
            x_min = _require_finite_num("door.x_min", parts[2])
            x_max = _require_finite_num("door.x_max", parts[3])
            if x_min >= x_max:
                raise ValueError(f"Line {line_no}: door requires x_min < x_max, got {[x_min, x_max]}")
            y = _require_finite_num("door.y", parts[4])
            dest_room = _require_id("door.dest_room", parts[5])
            dest_entry = _require_id("door.dest_entry", parts[6])
            cond = parts[7]
            if cond not in _VALID_DOOR_CONDITIONS:
                raise ValueError(f"Line {line_no}: invalid door condition {cond!r}")
            doors.append(
                {
                    "room": rid,
                    "x_min": x_min,
                    "x_max": x_max,
                    "y": y,
                    "dest_room": dest_room,
                    "dest_entry": dest_entry,
                    "condition": cond,
                }
            )
        elif rec == "enemy":
            if len(parts) != 6:
                raise ValueError(f"Line {line_no}: enemy expects 5 arguments")
            rid = _require_id("enemy.room", parts[1])
            eid = _require_id("enemy.id", parts[2])
            x = _require_finite_num("enemy.x", parts[3])
            y = _require_finite_num("enemy.y", parts[4])
            facing = _require_facing_token("enemy.facing", parts[5])
            if eid in seen_enemy_ids:
                raise ValueError(f"Line {line_no}: duplicate enemy id {eid!r}")
            if rid in enemy_rooms:
                raise ValueError(f"Line {line_no}: room {rid!r} already has an enemy (max 1 per room)")
            seen_enemy_ids.add(eid)
            enemy_rooms.add(rid)
            enemies.append({"room": rid, "id": eid, "x": x, "y": y, "facing": facing})
        elif rec == "item":
            if len(parts) != 7:
                raise ValueError(f"Line {line_no}: item expects 6 arguments")
            rid = _require_id("item.room", parts[1])
            iid = _require_id("item.id", parts[2])
            kind = parts[3]
            if kind not in _VALID_ITEM_KINDS:
                raise ValueError(f"Line {line_no}: invalid item kind {kind!r}")
            x = _require_finite_num("item.x", parts[4])
            y = _require_finite_num("item.y", parts[5])
            cond = parts[6]
            if cond not in _VALID_ITEM_CONDITIONS:
                raise ValueError(f"Line {line_no}: invalid item condition {cond!r}")
            if iid in seen_item_ids:
                raise ValueError(f"Line {line_no}: duplicate item id {iid!r}")
            seen_item_ids.add(iid)
            items.append(
                {"room": rid, "id": iid, "kind": kind, "x": x, "y": y, "condition": cond}
            )
        else:
            raise ValueError(f"Line {line_no}: unknown record type {rec!r}")

    if not rooms:
        raise ValueError("zone.txt must declare at least one room")
    if start_room is None or start_room not in seen_rooms:
        raise ValueError(f"start room {start_room!r} is missing or undeclared")
    if finish_room is None or finish_room not in seen_rooms:
        raise ValueError(f"finish room {finish_room!r} is missing or undeclared")

    entry_lookup = {(e["room"], e["id"]): e for e in entries}
    for e in entries:
        if e["room"] not in seen_rooms:
            raise ValueError(f"entry {e['id']!r} references undeclared room {e['room']!r}")
    for d in doors:
        if d["room"] not in seen_rooms:
            raise ValueError(f"door in undeclared room {d['room']!r}")
        if (d["dest_room"], d["dest_entry"]) not in entry_lookup:
            raise ValueError(
                f"door destination ({d['dest_room']!r}, {d['dest_entry']!r}) does not exist"
            )
    for en in enemies:
        if en["room"] not in seen_rooms:
            raise ValueError(f"enemy {en['id']!r} references undeclared room {en['room']!r}")
    for it in items:
        if it["room"] not in seen_rooms:
            raise ValueError(f"item {it['id']!r} references undeclared room {it['room']!r}")
        if it["condition"] == "after_clear" and it["room"] not in enemy_rooms:
            raise ValueError(
                f"item {it['id']!r} has condition 'after_clear' in room {it['room']!r} with no enemy"
            )

    return {
        "version": CVZONE_VERSION,
        "start": start_room,
        "finish": finish_room,
        "rooms": rooms,
        "entries": entries,
        "doors": doors,
        "enemies": enemies,
        "items": items,
    }


def _fmt_num(val: float) -> str:
    if math.isclose(val, round(val), abs_tol=1e-6):
        return str(int(round(val)))
    return f"{val:.6g}"


def serialize_zone_txt(zone: dict[str, Any]) -> str:
    """Serialize a parsed CVZONE 1 dictionary back to canonical zone.txt text."""
    lines = [
        f"CVZONE {int(zone.get('version', CVZONE_VERSION))}",
        f"start {zone['start']}",
    ]
    for rid in zone["rooms"]:
        lines.append(f"room {rid}")
    for e in zone["entries"]:
        lines.append(
            f"entry {e['room']} {e['id']} {_fmt_num(e['x'])} {_fmt_num(e['y'])} {int(e['facing'])}"
        )
    for d in zone["doors"]:
        lines.append(
            f"door {d['room']} {_fmt_num(d['x_min'])} {_fmt_num(d['x_max'])} {_fmt_num(d['y'])} "
            f"{d['dest_room']} {d['dest_entry']} {d['condition']}"
        )
    for en in zone["enemies"]:
        lines.append(
            f"enemy {en['room']} {en['id']} {_fmt_num(en['x'])} {_fmt_num(en['y'])} {int(en['facing'])}"
        )
    for it in zone["items"]:
        lines.append(
            f"item {it['room']} {it['id']} {it['kind']} {_fmt_num(it['x'])} {_fmt_num(it['y'])} {it['condition']}"
        )
    lines.append(f"finish {zone['finish']}")
    return "\n".join(lines) + "\n"


def _bfs_reachable(start: str, doors: list[dict[str, Any]], *, allow_key: bool) -> set[str]:
    visited = {start}
    queue = deque([start])
    while queue:
        cur = queue.popleft()
        for d in doors:
            if d["room"] != cur:
                continue
            if d["condition"] == "key" and not allow_key:
                continue
            nxt = d["dest_room"]
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    return visited


def _validate_zone_reachability(zone: dict[str, Any]) -> dict[str, Any]:
    start = zone["start"]
    finish = zone["finish"]
    doors = zone["doors"]
    items = zone["items"]

    free_reachable = _bfs_reachable(start, doors, allow_key=False)
    has_key_door = any(d["condition"] == "key" for d in doors)
    key_items = [it for it in items if it["kind"] == "key"]
    reachable_keys = [it["id"] for it in key_items if it["room"] in free_reachable]
    if has_key_door and not reachable_keys:
        raise ValueError(
            f"Zone has key-locked door(s) but no key item is reachable via free doors from {start!r}"
        )

    unlocked_reachable = _bfs_reachable(start, doors, allow_key=True)
    if finish not in unlocked_reachable:
        raise ValueError(f"Finish room {finish!r} is not reachable from {start!r}")

    return_reachable = _bfs_reachable(finish, doors, allow_key=True)
    if start not in return_reachable:
        raise ValueError(f"Round-trip back to start {start!r} from {finish!r} is not possible")

    return {
        "free_reachable_rooms": sorted(free_reachable),
        "unlocked_reachable_rooms": sorted(unlocked_reachable),
        "reachable_key_ids": reachable_keys,
        "round_trip_confirmed": True,
    }


def _validate_room_geometry_against_zone(
    room_id: str,
    cvco: dict[str, Any],
    zone: dict[str, Any],
) -> None:
    shapes = cvco["shapes"]
    sx, sy = float(cvco["spawn_x"]), float(cvco["spawn_y"])
    if _support_y_at_x(shapes, sx, sy) is None:
        raise ValueError(f"Room {room_id!r} CVCO spawn ({sx}, {sy}) is unsupported")
    if not _body_clear_of_solids(shapes, sx, sy):
        raise ValueError(f"Room {room_id!r} CVCO spawn ({sx}, {sy}) overlaps solid geometry")

    room_doors = [d for d in zone["doors"] if d["room"] == room_id]
    for i, da in enumerate(room_doors):
        if not _solid_floor_spans_segment(shapes, da["x_min"], da["x_max"], da["y"]):
            raise ValueError(
                f"Room {room_id!r} door [{da['x_min']}, {da['x_max']}] at y={da['y']} lacks solid CVCO floor"
            )
        for sample_x in (da["x_min"], 0.5 * (da["x_min"] + da["x_max"]), da["x_max"]):
            if not _body_clear_of_solids(shapes, sample_x, da["y"]):
                raise ValueError(
                    f"Room {room_id!r} door sample ({sample_x}, {da['y']}) overlaps solid CVCO geometry"
                )
        for db in room_doors[i + 1 :]:
            if abs(da["y"] - db["y"]) <= DOOR_VERTICAL_TOLERANCE_PX:
                if da["x_min"] < db["x_max"] and db["x_min"] < da["x_max"]:
                    raise ValueError(
                        f"Room {room_id!r} has overlapping door zones: {da} and {db}"
                    )

    for en in zone["entries"]:
        if en["room"] != room_id:
            continue
        if _support_y_at_x(shapes, en["x"], en["y"]) is None:
            raise ValueError(
                f"Room {room_id!r} entry {en['id']!r} ({en['x']}, {en['y']}) is unsupported by CVCO"
            )
        if not _body_clear_of_solids(shapes, en["x"], en["y"]):
            raise ValueError(
                f"Room {room_id!r} entry {en['id']!r} ({en['x']}, {en['y']}) overlaps solid geometry"
            )
        for d in room_doors:
            if (
                abs(en["y"] - d["y"]) <= DOOR_VERTICAL_TOLERANCE_PX
                and (d["x_min"] - PLAYER_HALF_WIDTH) < en["x"] < (d["x_max"] + PLAYER_HALF_WIDTH)
            ):
                raise ValueError(
                    f"Room {room_id!r} entry {en['id']!r} ({en['x']}, {en['y']}) overlaps door [{d['x_min']}, {d['x_max']}]"
                )

    for enemy in zone["enemies"]:
        if enemy["room"] != room_id:
            continue
        ex, ey = enemy["x"], enemy["y"]
        if not _solid_floor_spans_segment(shapes, ex - 12.0, ex + 12.0, ey):
            raise ValueError(
                f"Room {room_id!r} enemy {enemy['id']!r} ({ex}, {ey}) lacks solid floor support"
            )
        hb = resolve_box(ex, ey, _ENEMY_HURTBOX_REL, enemy["facing"])
        for sh in shapes:
            stype = int(sh["type"])
            if stype not in (CVCO_TYPE_SOLID_BOX, CVCO_TYPE_SLOPE):
                continue
            if stype == CVCO_TYPE_SOLID_BOX and float(sh["y1"]) > ey and float(sh["y0"]) >= ey:
                continue
            sx0, sy0, sx1, sy1 = float(sh["x0"]), float(sh["y0"]), float(sh["x1"]), float(sh["y1"])
            sbox = [min(sx0, sx1), min(sy0, sy1), max(sx0, sx1), max(sy0, sy1)]
            if boxes_overlap(hb, sbox):
                raise ValueError(
                    f"Room {room_id!r} enemy {enemy['id']!r} hurtbox overlaps CVCO shape {sh}"
                )

    for it in zone["items"]:
        if it["room"] != room_id:
            continue
        if _support_y_at_x(shapes, it["x"], it["y"]) is None:
            raise ValueError(
                f"Room {room_id!r} item {it['id']!r} ({it['x']}, {it['y']}) is unsupported by CVCO"
            )
        if not _body_clear_of_solids(shapes, it["x"], it["y"], half_width=6.0, body_height=16.0):
            raise ValueError(
                f"Room {room_id!r} item {it['id']!r} ({it['x']}, {it['y']}) overlaps solid geometry"
            )


def validate_zone_data(
    zone_dir: str | Path,
    *,
    require_full_atlases: bool = False,
) -> dict[str, Any]:
    """Validate an M8 zone directory (zone.txt, rooms/<id>/, player + enemy CVAN/T3X)."""
    zdir = Path(zone_dir)
    if not zdir.is_dir():
        raise FileNotFoundError(f"Missing M8 zone directory: {zdir}")

    zone_txt_path = zdir / "zone.txt"
    if not zone_txt_path.is_file():
        raise FileNotFoundError(f"Missing zone.txt in {zdir}")
    zone = parse_zone_txt(zone_txt_path.read_text(encoding="utf-8"))
    reachability = _validate_zone_reachability(zone)

    rooms_report: dict[str, dict[str, Any]] = {}
    max_room_gpu = 0
    for rid in zone["rooms"]:
        rdir = zdir / "rooms" / rid
        if not rdir.is_dir():
            raise FileNotFoundError(f"Missing room directory: {rdir}")
        cvco_p = rdir / "room.cvco"
        cvly_p = rdir / "room.cvly"
        if not cvco_p.is_file() or not cvly_p.is_file():
            raise FileNotFoundError(f"Room {rid!r} must contain room.cvco and room.cvly")

        cvco = read_cvco(cvco_p)
        _validate_room_geometry_against_zone(rid, cvco, zone)

        prelim_cvly = read_cvly(cvly_p)
        pages_info: list[dict[str, Any]] = []
        subtex_counts: list[int] = []
        for idx in range(prelim_cvly["page_count"]):
            page_p = rdir / f"page-{idx}.t3x"
            if not page_p.is_file():
                raise FileNotFoundError(f"Room {rid!r} missing {page_p.name}")
            t3x = inspect_t3x_header(page_p)
            pages_info.append({"page": idx, **t3x})
            subtex_counts.append(t3x["subtexture_count"])

        cvly = read_cvly(cvly_p, page_subtex_counts=subtex_counts)
        room_gpu = sum(p["gpu_texture_bytes"] for p in pages_info)
        max_room_gpu = max(max_room_gpu, room_gpu)
        rooms_report[rid] = {
            "cvco_sha256": _sha256_file(cvco_p),
            "cvco_size_bytes": cvco_p.stat().st_size,
            "cvco_spawn": [cvco["spawn_x"], cvco["spawn_y"]],
            "cvco_shapes": cvco["count"],
            "cvly_sha256": _sha256_file(cvly_p),
            "cvly_size_bytes": cvly_p.stat().st_size,
            "cvly_layers": cvly["layer_count"],
            "cvly_pieces": cvly["piece_count"],
            "page_count": cvly["page_count"],
            "pages": pages_info,
            "room_gpu_texture_bytes": room_gpu,
        }

    # Shared player and enemy atlases
    atlases_report: dict[str, Any] = {}
    for stem, expected_poses in (("player", PLAYER_ALL_POSES), ("enemy", ENEMY_TARGET_POSES)):
        cvan_p = zdir / f"{stem}.cvan"
        t3x_p = zdir / f"{stem}.t3x"
        if not cvan_p.is_file() or not t3x_p.is_file():
            raise FileNotFoundError(f"Zone missing {stem}.cvan or {stem}.t3x in {zdir}")
        t3x = inspect_t3x_header(t3x_p)
        cvan = read_cvan(cvan_p, subtex_count=t3x["subtexture_count"], require_all_m4_poses=False)
        clips_by_pose = {c["pose"]: c for c in cvan["clips"]}

        if require_full_atlases:
            missing = [p for p in expected_poses if p not in clips_by_pose]
            if missing:
                raise ValueError(f"{stem}.cvan missing required M8 poses: {missing}")
            for p_name, clip in clips_by_pose.items():
                if p_name in M4_PHASE_BUDGET_US:
                    budget = M4_PHASE_BUDGET_US[p_name]
                    if abs(clip["duration_us"] - budget) > M4_PHASE_TOLERANCE_US:
                        raise ValueError(
                            f"{stem}.cvan pose {p_name!r} duration {clip['duration_us']} us != M8 budget {budget} us"
                        )

        atlases_report[stem] = {
            "cvan_sha256": _sha256_file(cvan_p),
            "cvan_size_bytes": cvan_p.stat().st_size,
            "t3x": t3x,
            "clip_count": cvan["clip_count"],
            "frame_count": cvan["frame_count"],
            "poses": [c["pose"] for c in cvan["clips"]],
            "clips": cvan["clips"],
        }

    shared_gpu = (
        atlases_report["player"]["t3x"]["gpu_texture_bytes"]
        + atlases_report["enemy"]["t3x"]["gpu_texture_bytes"]
    )
    sorted_room_gpus = sorted((r["room_gpu_texture_bytes"] for r in rooms_report.values()), reverse=True)
    peak_two_rooms = sum(sorted_room_gpus[:2])

    files_summary: dict[str, dict[str, Any]] = {}
    for rel in sorted(p.relative_to(zdir).as_posix() for p in zdir.rglob("*") if p.is_file()):
        fp = zdir / rel
        files_summary[rel] = {
            "size_bytes": fp.stat().st_size,
            "sha256": _sha256_file(fp),
        }

    return {
        "valid": True,
        "zone_dir": str(zdir),
        "zone_txt_sha256": _sha256_file(zone_txt_path),
        "zone": zone,
        "reachability": reachability,
        "rooms": rooms_report,
        "atlases": atlases_report,
        "shared_actor_gpu_bytes": shared_gpu,
        "steady_max_gpu_bytes": shared_gpu + max_room_gpu,
        "peak_transition_gpu_bytes": shared_gpu + peak_two_rooms,
        "files": files_summary,
    }


def flat_example_zone_txt() -> str:
    """Return the exact first-crossover zone.txt example from project/docs/M8.md."""
    return (
        "CVZONE 1\n"
        "start atrio\n"
        "room atrio\n"
        "room galeria\n"
        "room refugio\n"
        "entry atrio este 232 192 -1\n"
        "entry galeria oeste 80 192 1\n"
        "entry galeria este 232 192 -1\n"
        "entry refugio oeste 80 192 1\n"
        "door atrio 256 280 192 galeria oeste free\n"
        "door galeria 40 64 192 atrio este free\n"
        "door galeria 256 280 192 refugio oeste key\n"
        "door refugio 40 64 192 galeria este free\n"
        "enemy galeria vigia 176 192 -1\n"
        "item atrio vial_1 tonic 120 192 always\n"
        "item galeria llave_1 key 220 192 after_clear\n"
        "finish refugio\n"
    )


def _render_flat_room_png(room_id: str, tint: tuple[int, int, int]) -> Image.Image:
    im = Image.new("RGBA", (320, 240), (tint[0], tint[1], tint[2], 255))
    draw = ImageDraw.Draw(im)
    draw.rectangle((0, 192, 319, 239), fill=(72, 68, 76, 255))
    draw.rectangle((0, 192, 319, 194), fill=(180, 172, 160, 255))
    if room_id in ("atrio", "galeria"):
        draw.rectangle((256, 136, 279, 191), fill=(36, 28, 34, 255), outline=(220, 180, 90, 255))
    if room_id in ("galeria", "refugio"):
        draw.rectangle((40, 136, 63, 191), fill=(36, 28, 34, 255), outline=(140, 210, 190, 255))
    return im


def generate_m8_flat_fixture(
    out_dir: str | Path,
    *,
    tex3ds_atlas_runner: Callable[[list[Path], Path, Path], dict[str, int]] | None = None,
    wsl_distro: str = "Ubuntu",
) -> dict[str, Any]:
    """Generate the M8 first-crossover flat three-room fixture matching project/docs/M8.md."""
    out_p = Path(out_dir)
    if out_p.exists():
        shutil.rmtree(out_p)
    out_p.mkdir(parents=True, exist_ok=True)
    runner = (
        tex3ds_atlas_runner
        if tex3ds_atlas_runner is not None
        else (lambda pngs, t3x, hdr: run_tex3ds_atlas(pngs, t3x, hdr, wsl_distro=wsl_distro))
    )

    zone_text = flat_example_zone_txt()
    (out_p / "zone.txt").write_text(zone_text, encoding="utf-8")

    room_tints = {
        "atrio": (28, 30, 48),
        "galeria": (44, 24, 30),
        "refugio": (22, 42, 46),
    }

    with TemporaryDirectory(dir=out_p, prefix="m8_fix_") as tmp_name:
        work = Path(tmp_name)
        for rid, tint in room_tints.items():
            rdir = out_p / "rooms" / rid
            rdir.mkdir(parents=True, exist_ok=True)
            col = {
                "name": f"M8_Flat_{rid}",
                "spawn": [80.0, 192.0],
                "shapes": [
                    {"type": 0, "x0": 0.0, "y0": 192.0, "x1": 320.0, "y1": 224.0},
                    {"type": 0, "x0": -16.0, "y0": 80.0, "x1": 0.0, "y1": 224.0},
                    {"type": 0, "x0": 320.0, "y0": 80.0, "x1": 336.0, "y1": 224.0},
                ],
            }
            convert_m3_collision(col, out_path=rdir / "room.cvco")

            src_r = work / f"src_{rid}"
            src_r.mkdir()
            _render_flat_room_png(rid, tint).save(src_r / "bg.png", format="PNG")
            rm = {
                "schema_version": 1,
                "ref_camera": [160.0, 120.0],
                "camera_bounds": [160.0, 120.0, 160.0, 120.0],
                "layers": [
                    {
                        "name": "Flat_Main",
                        "parallax_x": 1.0,
                        "parallax_y": 1.0,
                        "pieces": [{"image": "bg.png", "x": 0.0, "y": 0.0}],
                    }
                ],
            }
            convert_m2_room(rm | {"base_dir": str(src_r)}, rdir, tex3ds_atlas_runner=runner, wsl_distro=wsl_distro)

        # Minimal 9-pose player + 6-pose enemy clips
        minimal_durations = {
            "idle": [180_000],
            "run": [100_000],
            "jump": [100_000],
            "fall": [100_000],
            "dash": [100_000],
            "windup": [66_667],
            "active": [100_000],
            "recovery": [166_667],
            "down": [100_000],
            "target_idle": [200_000],
            "target_windup": [400_000],
            "target_active": [133_333],
            "target_recovery": [266_667],
            "target_hit": [100_000],
            "target_down": [100_000],
        }
        p_inputs = []
        for pose in PLAYER_ALL_POSES:
            res = _write_single_pose_clip(
                work / "clips" / pose,
                pose,
                CVAN_M4_POSES[pose],
                pose in LOOP_TRUE_POSES,
                minimal_durations[pose],
                [_render_player_pose_minimal(pose)],
            )
            p_inputs.append((res["manifest"], res["sheet"]))
        pack_local_cvan(p_inputs, out_p, output_stem="player", tex3ds_atlas_runner=runner, wsl_distro=wsl_distro)

        e_inputs = []
        for pose in ENEMY_TARGET_POSES:
            res = _write_single_pose_clip(
                work / "clips" / pose,
                pose,
                CVAN_M4_POSES[pose],
                pose in LOOP_TRUE_POSES,
                minimal_durations[pose],
                [_render_target_pose_minimal(pose)],
            )
            e_inputs.append((res["manifest"], res["sheet"]))
        pack_local_cvan(e_inputs, out_p, output_stem="enemy", tex3ds_atlas_runner=runner, wsl_distro=wsl_distro)

    return validate_zone_data(out_p, require_full_atlases=True)
