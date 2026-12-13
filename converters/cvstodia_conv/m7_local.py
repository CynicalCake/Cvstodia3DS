"""M7 generic local asset packager, validator, and pose-by-pose package auditor."""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Callable

from PIL import Image

from .m1_sprite import extract_unity_sprite_rect, read_cvsm
from .m2_room import convert_m2_room, read_cvly, run_tex3ds_atlas
from .m3_clips import CVAN_M4_POSES, DEFAULT_PPU, validate_clip_manifest
from .m3_collision import CVCO_TYPE_SLOPE, CVCO_TYPE_SOLID_BOX, convert_m3_collision, read_cvco
from .m4_combat import boxes_overlap, resolve_box
from .m5_artpack import (
    AIRBORNE_POSES,
    CVAN_CLIP_COUNT,
    POSE_ID_TO_NAME,
    pack_cvan,
    read_cvan,
    resolve_cvan_pose_id,
)
from .m6_fixture import _body_clear_of_solids, _solid_floor_spans_segment, _support_y_at_x
from .m6_two_room import inspect_t3x_header

PLAYER_MOVEMENT_POSES = ("idle", "run", "jump", "fall", "dash")
PLAYER_ATTACK_POSES = ("windup", "active", "recovery")
PLAYER_ALL_POSES = (*PLAYER_MOVEMENT_POSES, *PLAYER_ATTACK_POSES, "down")
ENEMY_TARGET_POSES = (
    "target_idle",
    "target_windup",
    "target_active",
    "target_recovery",
    "target_hit",
    "target_down",
)
LOCAL_GROUNDED_MAX_LIFT_PX = 8.0

# Explicit inventory of m5_artpack.validate_m5_pack_manifest checks tied to the M4/M5 combat fixture.
M5_FIXTURE_ONLY_CONSTRAINTS: tuple[dict[str, str], ...] = (
    {
        "check": "M4_FIXTURE_SPAWN == (64.0, 192.0)",
        "reason": "Hardcodes the synthetic M3/M4 cloister spawn; real rooms use their own CVCO spawn (e.g., (576, 896) in D17Z01S01).",
    },
    {
        "check": "Solid floor at M4_FIXTURE_TARGET_POS (192.0, 192.0)",
        "reason": "Hardcodes the M4 dummy pedestal; M7 encounters take start_feet and patrol_bounds_x from encounter.json.",
    },
    {
        "check": "All 15 combined poses (0..14) required in a single player.cvan",
        "reason": "Blocks partial player atlases (such as M3's 14-frame run-only clip) and prevents splitting player.cvan from enemy.cvan.",
    },
    {
        "check": "M4_PHASE_BUDGET_US (+/- 2000 us) on windup/active/recovery and target_*",
        "reason": "Enforces M4's fixed 4/6/10 and 6/24/8/16 step counts; real extracted clips use their native Unity frame durations.",
    },
    {
        "check": "abs(offset_y + crop_h) <= 2.0 on grounded poses",
        "reason": "Rejects real Blasphemous run/dodge frames where both feet leave the ground mid-stride (e.g., Player_Run frames 6, 7, 13 lift 3..5 px above pivot).",
    },
    {
        "check": "Hardcoded LOOP_TRUE_POSES set",
        "reason": "Overrides per-clip loop metadata; real Unity clips (e.g., Player_Jump loop=1 in YAML) vary by Animator state.",
    },
)

_RAW_YAML_POSE_PATTERNS: dict[str, tuple[str, ...]] = {
    "idle": ("clip_player_idle",),
    "run": ("clip_player_run",),
    "jump": ("clip_player_jump",),
    "fall": ("clip_player_fall",),
    "dash": ("clip_penitent_dodge", "clip_player_dash"),
    "attack": ("clip_player_attack", "clip_penitent_attack", "slash", "combo"),
}


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _resolve_path(base_dir: Path, raw_path: str | Path, label: str) -> Path:
    if not isinstance(raw_path, (str, Path)) or not str(raw_path).strip():
        raise ValueError(f"{label} must be a non-empty path")
    p = Path(raw_path)
    return p if p.is_absolute() else (base_dir / p)


def validate_local_clip_pivots(pose_name: str, frames: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate foot-anchored pivots for real or synthetic clips (allows natural stride lift up to 8 px)."""
    if not frames:
        raise ValueError(f"{pose_name}: clip must have at least 1 frame")

    min_bottom = float("inf")
    max_bottom = float("-inf")
    for idx, frame in enumerate(frames):
        ox, oy = float(frame["draw_offset_px"][0]), float(frame["draw_offset_px"][1])
        cw, ch = int(frame["crop"][2]), int(frame["crop"][3])
        if not (ox < 0.0 and ox + cw > 0.0):
            raise ValueError(
                f"{pose_name} frame {idx}: horizontal foot pivot must lie inside crop width "
                f"(offset_x={ox}, crop_w={cw})"
            )
        bottom_offset = oy + ch
        if oy >= 0.0 or bottom_offset > 2.0:
            raise ValueError(
                f"{pose_name} frame {idx}: foot anchor sinks below sprite bottom "
                f"(offset_y={oy:.2f}, bottom={bottom_offset:.2f})"
            )
        if pose_name not in AIRBORNE_POSES and bottom_offset < -LOCAL_GROUNDED_MAX_LIFT_PX:
            raise ValueError(
                f"{pose_name} frame {idx}: grounded bottom lift {bottom_offset:.2f} px exceeds "
                f"-{LOCAL_GROUNDED_MAX_LIFT_PX:.1f} px tolerance"
            )
        min_bottom = min(min_bottom, bottom_offset)
        max_bottom = max(max_bottom, bottom_offset)

    return {
        "pose": pose_name,
        "bottom_offset_range_px": [round(min_bottom, 6), round(max_bottom, 6)],
    }


def _classify_cvan_scope(present_poses: list[str]) -> str:
    pset = set(present_poses)
    has_player = any(p in PLAYER_ALL_POSES for p in pset)
    has_enemy = any(p in ENEMY_TARGET_POSES for p in pset)
    if has_player and has_enemy:
        return "combined"
    if has_enemy:
        return "enemy_only"
    return "player_only"


def pack_local_cvan(
    clip_inputs: list[tuple[str | Path, str | Path | None]],
    out_dir: str | Path,
    *,
    output_stem: str = "player",
    tex3ds_atlas_runner: Callable[[list[Path], Path, Path], dict[str, int]] | None = None,
    wsl_distro: str = "Ubuntu",
) -> dict[str, Any]:
    """Convert 1..15 validated clip manifests + PNG sheets into <output_stem>.cvan and <output_stem>.t3x."""
    if not clip_inputs:
        raise ValueError("pack_local_cvan requires at least one (manifest, sheet) entry")
    if output_stem not in ("player", "enemy"):
        raise ValueError(f"output_stem must be 'player' or 'enemy', got {output_stem!r}")

    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)
    runner = (
        tex3ds_atlas_runner
        if tex3ds_atlas_runner is not None
        else (lambda pngs, t3x, hdr: run_tex3ds_atlas(pngs, t3x, hdr, wsl_distro=wsl_distro))
    )

    loaded_by_id: dict[int, dict[str, Any]] = {}
    for manifest_raw, sheet_raw in clip_inputs:
        manifest_path = Path(manifest_raw).resolve()
        if not manifest_path.is_file():
            raise FileNotFoundError(f"Missing clip manifest: {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))

        declared = manifest.get("pose", manifest.get("clip_name"))
        pose_id = resolve_cvan_pose_id(declared)
        canonical = POSE_ID_TO_NAME[pose_id]
        if "clip_id" in manifest and manifest["clip_id"] != pose_id:
            raise ValueError(f"{manifest_path}: clip_id {manifest['clip_id']!r} != {pose_id} ({canonical})")
        if pose_id in loaded_by_id:
            raise ValueError(f"Duplicate pose {canonical!r} (id={pose_id}) in clip inputs")

        if sheet_raw is not None:
            sheet_path = Path(sheet_raw).resolve()
        else:
            src_rel = manifest.get("source_sheet", {}).get("path")
            sheet_path = _resolve_path(manifest_path.parent, src_rel, f"{manifest_path}.source_sheet.path")
        if not sheet_path.is_file():
            raise FileNotFoundError(f"Missing sprite sheet PNG for {canonical}: {sheet_path}")

        clip_val = validate_clip_manifest(manifest, sheet_path, max_clip_id=CVAN_CLIP_COUNT - 1)
        pivot_val = validate_local_clip_pivots(canonical, manifest["frames"])

        loaded_by_id[pose_id] = {
            "pose_id": pose_id,
            "pose": canonical,
            "manifest_path": manifest_path,
            "sheet_path": sheet_path,
            "manifest": manifest,
            "duration_us": clip_val["duration_us"],
            "pivot_range_px": pivot_val["bottom_offset_range_px"],
        }

    with TemporaryDirectory(dir=out_p, prefix="m7_cvan_") as tmp_name:
        work = Path(tmp_name)
        frame_images: list[Path] = []
        clips_meta: list[dict[str, Any]] = []
        frames_meta: list[dict[str, Any]] = []

        for pose_id in sorted(loaded_by_id.keys()):
            info = loaded_by_id[pose_id]
            manifest = info["manifest"]
            with Image.open(info["sheet_path"]) as raw_sheet:
                sheet_im = raw_sheet.convert("RGBA")

            first = len(frames_meta)
            for frame in manifest["frames"]:
                pixels, _ = extract_unity_sprite_rect(
                    sheet_im,
                    tuple(float(v) for v in frame["unity_rect"]),
                    tuple(float(v) for v in frame["pivot_unity_norm"]),
                )
                cx, cy, cw, ch = [int(v) for v in frame["crop"]]
                cropped = pixels.crop((cx, cy, cx + cw, cy + ch))
                img_path = work / f"frame_{len(frame_images):05d}.png"
                cropped.save(img_path, format="PNG")
                frame_images.append(img_path)

                ox, oy = float(frame["draw_offset_px"][0]), float(frame["draw_offset_px"][1])
                duration_us = round(float(frame["duration_s"]) * 1_000_000)
                frames_meta.append(
                    {
                        "stem": img_path.stem,
                        "width": cw,
                        "height": ch,
                        "offset_x": ox,
                        "offset_y": oy,
                        "duration_us": duration_us,
                    }
                )

            clips_meta.append(
                {
                    "id": pose_id,
                    "loop": bool(manifest["loop"]),
                    "first": first,
                    "count": len(manifest["frames"]),
                }
            )

        t3x_tmp = work / f"{output_stem}.t3x"
        hdr_tmp = work / f"{output_stem}.h"
        indices = runner(frame_images, t3x_tmp, hdr_tmp)
        if set(indices.keys()) != {fm["stem"] for fm in frames_meta}:
            raise RuntimeError("tex3ds header symbols do not match local CVAN frame stems")
        for fm in frames_meta:
            fm["subtexture"] = indices[fm["stem"]]

        cvan_blob = pack_cvan(clips_meta, frames_meta)
        cvan_tmp = work / f"{output_stem}.cvan"
        cvan_tmp.write_bytes(cvan_blob)

        t3x_out = out_p / f"{output_stem}.t3x"
        cvan_out = out_p / f"{output_stem}.cvan"
        t3x_tmp.replace(t3x_out)
        cvan_tmp.replace(cvan_out)

    t3x_info = inspect_t3x_header(t3x_out)
    cvan_info = read_cvan(cvan_out, subtex_count=t3x_info["subtexture_count"], require_all_m4_poses=False)
    present_poses = [clip["pose"] for clip in cvan_info["clips"]]

    return {
        "stem": output_stem,
        "scope": _classify_cvan_scope(present_poses),
        "cvan_path": str(cvan_out),
        "cvan_size_bytes": cvan_out.stat().st_size,
        "cvan_sha256": _sha256_file(cvan_out),
        "t3x": t3x_info,
        "clip_count": cvan_info["clip_count"],
        "frame_count": cvan_info["frame_count"],
        "present_poses": present_poses,
        "missing_movement_poses": [p for p in PLAYER_MOVEMENT_POSES if p not in present_poses],
        "missing_attack_poses": [p for p in PLAYER_ATTACK_POSES if p not in present_poses],
        "clips": cvan_info["clips"],
    }


def validate_local_encounter(encounter: dict[str, Any], cvco_data: dict[str, Any]) -> dict[str, Any]:
    """Validate a data-driven M7 encounter definition against an arbitrary room's CVCO shapes."""
    if encounter.get("schema_version") != 1:
        raise ValueError(f"Unsupported encounter schema_version: {encounter.get('schema_version')!r}")
    enemy_id = encounter.get("enemy_id")
    if not isinstance(enemy_id, str) or not enemy_id.strip():
        raise ValueError("encounter.enemy_id must be a non-empty string")

    start_feet = encounter.get("start_feet")
    if not isinstance(start_feet, list) or len(start_feet) != 2:
        raise ValueError(f"encounter.start_feet must be [x, y], got {start_feet!r}")
    sx, sy = float(start_feet[0]), float(start_feet[1])

    facing = encounter.get("initial_facing")
    if facing not in (-1, 1):
        raise ValueError(f"encounter.initial_facing must be -1 or 1, got {facing!r}")

    bounds = encounter.get("patrol_bounds_x")
    if not isinstance(bounds, list) or len(bounds) != 2:
        raise ValueError(f"encounter.patrol_bounds_x must be [min_x, max_x], got {bounds!r}")
    bx0, bx1 = float(bounds[0]), float(bounds[1])
    if not (math.isfinite(bx0) and math.isfinite(bx1) and bx0 < bx1):
        raise ValueError(f"encounter.patrol_bounds_x invalid: {bounds!r}")

    floor_y = float(encounter["floor_y"])
    max_hp = int(encounter["max_hp"])
    if max_hp < 1:
        raise ValueError(f"encounter.max_hp must be >= 1, got {max_hp}")
    if not (bx0 <= sx <= bx1) or not math.isclose(sy, floor_y, abs_tol=1e-6):
        raise ValueError(
            f"encounter.start_feet {start_feet} must lie within patrol_bounds_x {bounds} at y={floor_y}"
        )

    shapes = cvco_data["shapes"]
    if not _solid_floor_spans_segment(shapes, bx0, bx1, floor_y):
        raise ValueError(
            f"encounter patrol_bounds_x [{bx0}, {bx1}] at y={floor_y} lacks continuous solid CVCO floor"
        )

    hurt_rel = encounter.get("hurtbox_rel", [-12.0, -40.0, 12.0, 0.0])
    if not isinstance(hurt_rel, list) or len(hurt_rel) != 4:
        raise ValueError(f"encounter.hurtbox_rel must be [x0, y0, x1, y1], got {hurt_rel!r}")
    hurt_rel_f = [float(v) for v in hurt_rel]
    for sh in shapes:
        stype = int(sh["type"])
        if stype not in (CVCO_TYPE_SOLID_BOX, CVCO_TYPE_SLOPE):
            continue
        if stype == CVCO_TYPE_SOLID_BOX and float(sh["y1"]) > floor_y and float(sh["y0"]) >= floor_y:
            continue
        sx0, sy0, sx1, sy1 = float(sh["x0"]), float(sh["y0"]), float(sh["x1"]), float(sh["y1"])
        sbox = [min(sx0, sx1), min(sy0, sy1), max(sx0, sx1), max(sy0, sy1)]
        for sample_x in (bx0, sx, bx1):
            hb = resolve_box(sample_x, floor_y, hurt_rel_f, 1)
            if boxes_overlap(hb, sbox):
                raise ValueError(f"encounter hurtbox at ({sample_x}, {floor_y}) overlaps CVCO shape {sh}")

    return {
        "valid": True,
        "enemy_id": enemy_id,
        "start_feet": [sx, sy],
        "patrol_bounds_x": [bx0, bx1],
        "floor_y": floor_y,
        "max_hp": max_hp,
    }


def _scan_raw_yaml_clips(raw_dir: Path) -> dict[str, dict[str, Any]]:
    """Inspect exported Unity YAML clips and PNG sheets in raw_dir without reading proprietary PNG pixels."""
    yaml_clips: list[dict[str, Any]] = []
    for ypath in sorted(raw_dir.glob("clip_*.yaml")):
        txt = ypath.read_text(encoding="utf-8", errors="replace")
        m_name = re.search(r"m_Name:\s*(.+)", txt)
        m_sr = re.search(r"m_SampleRate:\s*([\d.eE+-]+)", txt)
        m_stop = re.search(r"m_StopTime:\s*([\d.eE+-]+)", txt)
        m_loop = re.search(r"m_LoopTime:\s*(\d+)", txt)

        in_pptr = False
        pairs: list[tuple[float, int]] = []
        cur_t: float | None = None
        for ln in txt.splitlines():
            if "m_PPtrCurves:" in ln:
                in_pptr = True
                continue
            if in_pptr and re.match(r"^  [a-zA-Z_]", ln):
                in_pptr = False
            if in_pptr:
                mt = re.search(r"time:\s*([\d.eE+-]+)", ln)
                if mt:
                    cur_t = float(mt.group(1))
                mp = re.search(r"(?:m_PathID|fileID):\s*(-?\d+)", ln)
                if mp and cur_t is not None:
                    pairs.append((cur_t, int(mp.group(1))))
                    cur_t = None

        unique_pids = {pid for _, pid in pairs}
        yaml_clips.append(
            {
                "file": ypath.name,
                "name": m_name.group(1).strip() if m_name else ypath.stem,
                "sample_rate_hz": float(m_sr.group(1)) if m_sr else None,
                "duration_s": float(m_stop.group(1)) if m_stop else None,
                "loop": (m_loop.group(1) == "1") if m_loop else None,
                "raw_keyframes": len(pairs),
                "unique_sprite_pids": len(unique_pids),
            }
        )

    # Map canonical poses to raw YAML files and raw PNG exports
    animator_files = sorted(p.name for p in raw_dir.glob("animator_*.yaml"))
    has_attack_params = False
    for anim_name in animator_files:
        anim_txt = (raw_dir / anim_name).read_text(encoding="utf-8", errors="replace")
        if "m_Name: ATTACK" in anim_txt or "BASIC_COMBO" in anim_txt:
            has_attack_params = True

    pose_meta: dict[str, dict[str, Any]] = {}
    for pose_key, patterns in _RAW_YAML_POSE_PATTERNS.items():
        matched_yaml = [
            yc for yc in yaml_clips if any(yc["file"].lower().startswith(pat) for pat in patterns)
        ]
        # Check subfolder <raw_dir>/clip_<pose> for exported PNGs
        png_dir = raw_dir / f"clip_{pose_key}"
        pngs = sorted(p.name for p in png_dir.glob("*.png")) if png_dir.is_dir() else []
        pose_meta[pose_key] = {
            "has_yaml_clip": bool(matched_yaml),
            "yaml_clips": matched_yaml,
            "has_animator_params": has_attack_params if pose_key == "attack" else bool(animator_files),
            "raw_png_count": len(pngs),
        }
    return pose_meta


def audit_local_package(
    package_dir: str | Path,
    *,
    clip_manifests: list[str | Path] | None = None,
    raw_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Read and validate an M7 local package directory and report pose-by-pose asset coverage."""
    pkg = Path(package_dir)
    if not pkg.is_dir():
        raise FileNotFoundError(f"Missing local package directory: {pkg}")

    files_report: dict[str, dict[str, Any]] = {}
    for fp in sorted(pkg.iterdir(), key=lambda p: p.name):
        if fp.is_file():
            files_report[fp.name] = {
                "size_bytes": fp.stat().st_size,
                "sha256": _sha256_file(fp),
            }

    # 1) Room collision (room.cvco)
    cvco_path = pkg / "room.cvco"
    if not cvco_path.is_file():
        raise FileNotFoundError(f"Missing room.cvco in {pkg}")
    cvco_info = read_cvco(cvco_path)
    if _support_y_at_x(cvco_info["shapes"], cvco_info["spawn_x"], cvco_info["spawn_y"]) is None:
        raise ValueError(
            f"room.cvco spawn ({cvco_info['spawn_x']}, {cvco_info['spawn_y']}) is unsupported by shapes"
        )
    if not _body_clear_of_solids(cvco_info["shapes"], cvco_info["spawn_x"], cvco_info["spawn_y"]):
        raise ValueError(
            f"room.cvco spawn ({cvco_info['spawn_x']}, {cvco_info['spawn_y']}) overlaps solid geometry"
        )

    # 2) Room visuals (room.cvly + page-*.t3x)
    cvly_path = pkg / "room.cvly"
    if not cvly_path.is_file():
        raise FileNotFoundError(f"Missing room.cvly in {pkg}")
    prelim_cvly = read_cvly(cvly_path)
    pages_info: list[dict[str, Any]] = []
    subtex_counts: list[int] = []
    for idx in range(prelim_cvly["page_count"]):
        page_path = pkg / f"page-{idx}.t3x"
        if not page_path.is_file():
            raise FileNotFoundError(f"Missing room page texture: {page_path}")
        t3x = inspect_t3x_header(page_path)
        pages_info.append({"page": idx, **t3x})
        subtex_counts.append(t3x["subtexture_count"])
    cvly_info = read_cvly(cvly_path, page_subtex_counts=subtex_counts)
    room_gpu_bytes = sum(p["gpu_texture_bytes"] for p in pages_info)

    # 3) Optional fallback static sprite (sprite.cvsm + sprite.t3x)
    fallback_info: dict[str, Any] | None = None
    if (pkg / "sprite.cvsm").is_file() or (pkg / "sprite.t3x").is_file():
        if not ((pkg / "sprite.cvsm").is_file() and (pkg / "sprite.t3x").is_file()):
            raise FileNotFoundError("Fallback sprite requires both sprite.cvsm and sprite.t3x")
        cvsm = read_cvsm(pkg / "sprite.cvsm")
        if cvsm["ppu"] != DEFAULT_PPU:
            raise ValueError(f"sprite.cvsm ppu must be {DEFAULT_PPU}, got {cvsm['ppu']}")
        sprite_t3x = inspect_t3x_header(pkg / "sprite.t3x")
        if sprite_t3x["subtexture_count"] != 1:
            raise ValueError(f"sprite.t3x must have 1 subtexture, got {sprite_t3x['subtexture_count']}")
        fallback_info = {"cvsm": cvsm, "t3x": sprite_t3x}

    # 4) Actor CVAN/T3X atlases (player and optional separate enemy)
    atlases: dict[str, Any] = {}
    for stem in ("player", "enemy"):
        cvan_p = pkg / f"{stem}.cvan"
        t3x_p = pkg / f"{stem}.t3x"
        if cvan_p.is_file() or t3x_p.is_file():
            if not (cvan_p.is_file() and t3x_p.is_file()):
                raise FileNotFoundError(f"{stem} atlas requires both {stem}.cvan and {stem}.t3x")
            t3x = inspect_t3x_header(t3x_p)
            cvan = read_cvan(cvan_p, subtex_count=t3x["subtexture_count"], require_all_m4_poses=False)
            present = [c["pose"] for c in cvan["clips"]]
            atlases[stem] = {
                "scope": _classify_cvan_scope(present),
                "cvan_sha256": _sha256_file(cvan_p),
                "cvan_size_bytes": cvan_p.stat().st_size,
                "t3x": t3x,
                "clip_count": cvan["clip_count"],
                "frame_count": cvan["frame_count"],
                "present_poses": present,
                "clips": cvan["clips"],
            }

    # 5) Optional encounter.json
    encounter_info: dict[str, Any] | None = None
    if (pkg / "encounter.json").is_file():
        enc_data = json.loads((pkg / "encounter.json").read_text(encoding="utf-8-sig"))
        encounter_info = validate_local_encounter(enc_data, cvco_info)

    # 6) Optional clip_manifests validation
    manifests_by_pose: dict[str, dict[str, Any]] = {}
    for cm_raw in clip_manifests or []:
        cm_path = Path(cm_raw).resolve()
        if not cm_path.is_file():
            raise FileNotFoundError(f"Missing clip manifest: {cm_path}")
        cm_data = json.loads(cm_path.read_text(encoding="utf-8-sig"))
        pose_id = resolve_cvan_pose_id(cm_data.get("pose", cm_data.get("clip_name")))
        pose_name = POSE_ID_TO_NAME[pose_id]
        sheet_rel = cm_data.get("source_sheet", {}).get("path")
        sheet_path = _resolve_path(cm_path.parent, sheet_rel, f"{cm_path}.source_sheet.path")
        cval = validate_clip_manifest(cm_data, sheet_path, max_clip_id=CVAN_CLIP_COUNT - 1)
        pval = validate_local_clip_pivots(pose_name, cm_data["frames"])
        manifests_by_pose[pose_name] = {
            "manifest_path": str(cm_path),
            "manifest_sha256": _sha256_file(cm_path),
            "sheet_path": str(sheet_path),
            "sheet_sha256": cval["sheet_sha256"],
            "frame_count": cval["frame_count"],
            "duration_us": cval["duration_us"],
            "bottom_offset_range_px": pval["bottom_offset_range_px"],
        }

    # 7) Optional raw YAML/PNG metadata scan
    raw_scan = _scan_raw_yaml_clips(Path(raw_dir)) if raw_dir is not None else {}

    player_clips = {c["pose"]: c for c in atlases.get("player", {}).get("clips", [])}
    pose_status: dict[str, dict[str, Any]] = {}
    for pose_key in ("idle", "run", "jump", "fall", "dash", "attack"):
        raw_entry = raw_scan.get(pose_key, {})
        if pose_key == "attack":
            sub_poses = PLAYER_ATTACK_POSES
            manifest_present = all(p in manifests_by_pose for p in sub_poses)
            atlas_present = all(p in player_clips for p in sub_poses)
            atlas_detail = {p: player_clips[p] for p in sub_poses if p in player_clips}
            manifest_detail = {p: manifests_by_pose[p] for p in sub_poses if p in manifests_by_pose}
        else:
            manifest_present = pose_key in manifests_by_pose
            atlas_present = pose_key in player_clips
            atlas_detail = player_clips.get(pose_key)
            manifest_detail = manifests_by_pose.get(pose_key)

        has_yaml = bool(raw_entry.get("has_yaml_clip", False))
        has_anim_params = bool(raw_entry.get("has_animator_params", False))
        raw_png_cnt = int(raw_entry.get("raw_png_count", 0))
        has_png = raw_png_cnt > 0 or manifest_present

        pending: list[str] = []
        if not has_png:
            pending.append("export_png_sheet")
        if not manifest_present:
            pending.append("generate_clip_manifest")
        if not atlas_present:
            pending.append("pack_into_player_cvan_t3x")

        pose_status[pose_key] = {
            "has_metadata": has_yaml or has_anim_params,
            "has_yaml_clip": has_yaml,
            "raw_png_count": raw_png_cnt,
            "has_png_image": has_png,
            "has_clip_manifest": manifest_present,
            "in_player_cvan": atlas_present,
            "reader_validated": atlas_present or manifest_present,
            "atlas_clip": atlas_detail,
            "manifest": manifest_detail,
            "pending": pending,
        }

    total_gpu_bytes = room_gpu_bytes
    if fallback_info is not None:
        total_gpu_bytes += fallback_info["t3x"]["gpu_texture_bytes"]
    for a_info in atlases.values():
        total_gpu_bytes += a_info["t3x"]["gpu_texture_bytes"]

    return {
        "valid": True,
        "package_dir": str(pkg),
        "file_count": len(files_report),
        "files": files_report,
        "room": {
            "cvco": {
                "spawn": [cvco_info["spawn_x"], cvco_info["spawn_y"]],
                "shape_count": cvco_info["count"],
                "sha256": _sha256_file(cvco_path),
            },
            "cvly": {
                "layer_count": cvly_info["layer_count"],
                "page_count": cvly_info["page_count"],
                "piece_count": cvly_info["piece_count"],
                "ref_camera": [cvly_info["ref_x"], cvly_info["ref_y"]],
                "camera_bounds": [cvly_info["min_x"], cvly_info["min_y"], cvly_info["max_x"], cvly_info["max_y"]],
                "sha256": _sha256_file(cvly_path),
            },
            "pages": pages_info,
            "room_gpu_texture_bytes": room_gpu_bytes,
        },
        "fallback_sprite": fallback_info,
        "atlases": atlases,
        "encounter": encounter_info,
        "total_gpu_texture_bytes": total_gpu_bytes,
        "pose_status": pose_status,
        "raw_yaml_summary": raw_scan,
    }


def pack_local_package(
    config_manifest_path: str | Path,
    out_dir: str | Path,
    *,
    tex3ds_atlas_runner: Callable[[list[Path], Path, Path], dict[str, int]] | None = None,
    wsl_distro: str = "Ubuntu",
) -> dict[str, Any]:
    """Build a validated M7 local SD package from arbitrary room geometry/art and partial or full clip sets."""
    cfg_path = Path(config_manifest_path).resolve()
    if not cfg_path.is_file():
        raise FileNotFoundError(f"Missing local pack manifest: {cfg_path}")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    base_dir = cfg_path.parent

    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)
    runner = (
        tex3ds_atlas_runner
        if tex3ds_atlas_runner is not None
        else (lambda pngs, t3x, hdr: run_tex3ds_atlas(pngs, t3x, hdr, wsl_distro=wsl_distro))
    )

    # 1) Room binaries (either prebuilt_room_dir or source manifests)
    if "prebuilt_room_dir" in cfg and cfg["prebuilt_room_dir"] is not None:
        src_room = _resolve_path(base_dir, cfg["prebuilt_room_dir"], "prebuilt_room_dir")
        for req in ("room.cvco", "room.cvly"):
            if not (src_room / req).is_file():
                raise FileNotFoundError(f"Missing {req} in prebuilt_room_dir: {src_room}")
            shutil.copyfile(src_room / req, out_p / req)
        cvly_pre = read_cvly(out_p / "room.cvly")
        for idx in range(cvly_pre["page_count"]):
            p_file = src_room / f"page-{idx}.t3x"
            if not p_file.is_file():
                raise FileNotFoundError(f"Missing {p_file.name} in prebuilt_room_dir: {src_room}")
            shutil.copyfile(p_file, out_p / p_file.name)
    else:
        col_path = _resolve_path(base_dir, cfg["collision_manifest"], "collision_manifest")
        room_path = _resolve_path(base_dir, cfg["room_manifest"], "room_manifest")
        convert_m3_collision(col_path, out_path=out_p / "room.cvco")
        convert_m2_room(room_path, out_p, tex3ds_atlas_runner=runner, wsl_distro=wsl_distro)

    # 2) Optional fallback sprite (sprite.cvsm + sprite.t3x)
    if "fallback_sprite_dir" in cfg and cfg["fallback_sprite_dir"] is not None:
        fb_dir = _resolve_path(base_dir, cfg["fallback_sprite_dir"], "fallback_sprite_dir")
        for fname in ("sprite.cvsm", "sprite.t3x"):
            shutil.copyfile(fb_dir / fname, out_p / fname)

    # 3) Player clips -> player.cvan + player.t3x
    clip_manifest_paths: list[Path] = []
    raw_player_clips = cfg.get("player_clips", [])
    if raw_player_clips:
        p_inputs: list[tuple[Path, Path | None]] = []
        for idx, entry in enumerate(raw_player_clips):
            mp = _resolve_path(base_dir, entry["manifest"], f"player_clips[{idx}].manifest")
            sp = (
                _resolve_path(base_dir, entry["sheet"], f"player_clips[{idx}].sheet")
                if entry.get("sheet") is not None
                else None
            )
            p_inputs.append((mp, sp))
            clip_manifest_paths.append(mp)
        pack_local_cvan(
            p_inputs,
            out_p,
            output_stem="player",
            tex3ds_atlas_runner=runner,
            wsl_distro=wsl_distro,
        )

    # 4) Optional separate enemy clips -> enemy.cvan + enemy.t3x
    raw_enemy_clips = cfg.get("enemy_clips", [])
    if raw_enemy_clips:
        e_inputs: list[tuple[Path, Path | None]] = []
        for idx, entry in enumerate(raw_enemy_clips):
            mp = _resolve_path(base_dir, entry["manifest"], f"enemy_clips[{idx}].manifest")
            sp = (
                _resolve_path(base_dir, entry["sheet"], f"enemy_clips[{idx}].sheet")
                if entry.get("sheet") is not None
                else None
            )
            e_inputs.append((mp, sp))
        pack_local_cvan(
            e_inputs,
            out_p,
            output_stem="enemy",
            tex3ds_atlas_runner=runner,
            wsl_distro=wsl_distro,
        )

    # 5) Optional encounter.json
    if "encounter" in cfg and cfg["encounter"] is not None:
        enc_obj = cfg["encounter"]
        if isinstance(enc_obj, (str, Path)):
            enc_path = _resolve_path(base_dir, enc_obj, "encounter")
            enc_data = json.loads(enc_path.read_text(encoding="utf-8-sig"))
        else:
            enc_data = dict(enc_obj)
        cvco_info = read_cvco(out_p / "room.cvco")
        validate_local_encounter(enc_data, cvco_info)
        (out_p / "encounter.json").write_text(json.dumps(enc_data, indent=2) + "\n", encoding="utf-8")

    return audit_local_package(out_p, clip_manifests=clip_manifest_paths)
