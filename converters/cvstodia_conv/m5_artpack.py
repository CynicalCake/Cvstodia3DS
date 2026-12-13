"""M5 interchangeable external art packager, validator, and original visual variant generator."""

from __future__ import annotations

import hashlib
import io
import json
import math
import shutil
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Callable
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image, ImageDraw

from .m1_sprite import extract_unity_sprite_rect
from .m2_room import convert_m2_room, read_cvly, run_tex3ds_atlas
from .m3_clips import (
    CVAN_M4_POSES,
    CVAN_M4_POSE_ALIASES,
    DEFAULT_PPU,
    DEFAULT_SAMPLE_RATE_HZ,
    validate_clip_manifest,
)
from .m3_collision import CVCO_TYPE_SOLID_BOX, convert_m3_collision, read_cvco, synthetic_m3_manifest

CVAN_MAGIC = b"CVAN"
CVAN_VERSION = 1
CVAN_CLIP_COUNT = len(CVAN_M4_POSES)  # 15 poses (0..14)
CVAN_HEADER_STRUCT = struct.Struct("<4s6H")   # 16 bytes little-endian
CVAN_CLIP_STRUCT = struct.Struct("<4H")      # 8 bytes little-endian
CVAN_FRAME_STRUCT = struct.Struct("<4H2fIfI")  # 28 bytes little-endian

M4_FIXTURE_SPAWN = (64.0, 192.0)
M4_FIXTURE_TARGET_POS = (192.0, 192.0)
M4_FIXTURE_EXTRA_LEFT_WALL = {
    "type": CVCO_TYPE_SOLID_BOX,
    "x0": -16.0,
    "y0": 80.0,
    "x1": 0.0,
    "y1": 224.0,
    "label": "solid_left_wall",
}

LOOP_TRUE_POSES = frozenset({"idle", "run", "fall", "target_idle"})
AIRBORNE_POSES = frozenset({"jump", "fall"})
GROUNDED_POSES = frozenset(CVAN_M4_POSES.keys()) - AIRBORNE_POSES

# Exact 60 Hz phase duration budgets in microseconds matching engine/combat.c
M4_PHASE_BUDGET_US: dict[str, int] = {
    "windup": 66_667,          # 4 steps
    "active": 100_000,         # 6 steps
    "recovery": 166_667,       # 10 steps
    "target_hit": 100_000,     # 6 steps (COMBAT_REACT)
    "target_windup": 400_000,  # 24 steps
    "target_active": 133_333,  # 8 steps
    "target_recovery": 266_667,  # 16 steps
}
M4_PHASE_TOLERANCE_US = 2_000

POSE_ID_TO_NAME = {pose_id: name for name, pose_id in CVAN_M4_POSES.items()}


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _require_u16(name: str, value: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0 or value > 0xFFFF:
        raise ValueError(f"{name} out of u16 range: {value!r}")
    return value


def _require_u32(name: str, value: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0 or value > 0xFFFFFFFF:
        raise ValueError(f"{name} out of u32 range: {value!r}")
    return value


def resolve_cvan_pose_id(name: Any) -> int:
    """Resolve a pose name or numeric pose ID into a canonical M4 CVAN pose ID (0..14)."""
    if isinstance(name, int) and not isinstance(name, bool):
        if 0 <= name < CVAN_CLIP_COUNT:
            return name
        raise ValueError(f"Unknown CVAN pose ID: {name!r}")
    if isinstance(name, str):
        key = name.strip().casefold()
        if key in CVAN_M4_POSE_ALIASES:
            return CVAN_M4_POSE_ALIASES[key]
    raise ValueError(f"Unknown CVAN pose {name!r}")


def pack_cvan(
    clips: list[dict[str, Any]],
    frames: list[dict[str, Any]],
) -> bytes:
    """Pack a validated CVAN v1 binary buffer matching engine/cvan.c."""
    if not clips or len(clips) > CVAN_CLIP_COUNT:
        raise ValueError(f"CVAN clip_count must be in 1..{CVAN_CLIP_COUNT}, got {len(clips)}")
    if not frames or len(frames) > 0xFFFF:
        raise ValueError(f"CVAN frame_count must be in 1..65535, got {len(frames)}")

    seen_ids: set[int] = set()
    expected_first = 0
    clip_records: list[tuple[int, int, int, int]] = []
    for clip in clips:
        pose_id = _require_u16("clip.id", int(clip["id"]))
        if pose_id >= CVAN_CLIP_COUNT or pose_id in seen_ids:
            raise ValueError(f"Invalid or duplicate CVAN clip id: {pose_id}")
        seen_ids.add(pose_id)
        loop_flag = 1 if bool(clip["loop"]) else 0
        first = _require_u16("clip.first", int(clip["first"]))
        count = _require_u16("clip.count", int(clip["count"]))
        if count == 0:
            raise ValueError(f"CVAN clip {pose_id} count must be > 0")
        if first != expected_first:
            raise ValueError(f"CVAN clip {pose_id} first={first} != expected {expected_first}")
        expected_first += count
        clip_records.append((pose_id, loop_flag, first, count))

    if expected_first != len(frames):
        raise ValueError(f"CVAN clips cover {expected_first} frames, expected {len(frames)}")

    chunks = [
        CVAN_HEADER_STRUCT.pack(
            CVAN_MAGIC,
            CVAN_VERSION,
            0,
            len(clips),
            len(frames),
            1,
            0,
        )
    ]
    for rec in clip_records:
        chunks.append(CVAN_CLIP_STRUCT.pack(*rec))

    for idx, frame in enumerate(frames):
        page = _require_u16(f"frames[{idx}].page", int(frame.get("page", 0)))
        if page != 0:
            raise ValueError(f"CVAN v1 requires page=0, got {page}")
        subtex = _require_u16(f"frames[{idx}].subtexture", int(frame["subtexture"]))
        width = _require_u16(f"frames[{idx}].width", int(frame["width"]))
        height = _require_u16(f"frames[{idx}].height", int(frame["height"]))
        if width == 0 or height == 0:
            raise ValueError(f"frames[{idx}] dimensions must be positive: {(width, height)}")
        ox = float(frame["offset_x"])
        oy = float(frame["offset_y"])
        if not (math.isfinite(ox) and math.isfinite(oy)):
            raise ValueError(f"frames[{idx}] offset must be finite: {(ox, oy)}")
        duration_us = _require_u32(f"frames[{idx}].duration_us", int(frame["duration_us"]))
        if duration_us == 0:
            raise ValueError(f"frames[{idx}] duration_us must be > 0")
        ppu = float(frame.get("ppu", DEFAULT_PPU))
        if ppu != DEFAULT_PPU:
            raise ValueError(f"frames[{idx}] ppu must be {DEFAULT_PPU}, got {ppu}")
        chunks.append(CVAN_FRAME_STRUCT.pack(0, subtex, width, height, ox, oy, duration_us, ppu, 0))

    blob = b"".join(chunks)
    read_cvan(blob)
    return blob


def read_cvan(
    source: bytes | str | Path,
    *,
    subtex_count: int | None = None,
    require_all_m4_poses: bool = False,
) -> dict[str, Any]:
    """Parse and strictly validate a player.cvan v1 binary file or buffer."""
    buf = Path(source).read_bytes() if isinstance(source, (str, Path)) else source
    if len(buf) < CVAN_HEADER_STRUCT.size:
        raise ValueError(f"CVAN buffer too small for header: {len(buf)} < {CVAN_HEADER_STRUCT.size}")

    magic, version, reserved0, clip_count, frame_count, page_count, reserved1 = (
        CVAN_HEADER_STRUCT.unpack_from(buf, 0)
    )
    if magic != CVAN_MAGIC:
        raise ValueError(f"Invalid CVAN magic: {magic!r}")
    if version != CVAN_VERSION:
        raise ValueError(f"Unsupported CVAN version: {version}")
    if reserved0 != 0 or reserved1 != 0:
        raise ValueError(f"CVAN reserved fields must be 0, got ({reserved0}, {reserved1})")
    if page_count != 1:
        raise ValueError(f"CVAN v1 requires page_count=1, got {page_count}")
    if not (1 <= clip_count <= CVAN_CLIP_COUNT) or frame_count == 0:
        raise ValueError(f"Invalid CVAN clip/frame counts: clips={clip_count}, frames={frame_count}")

    expected_size = (
        CVAN_HEADER_STRUCT.size
        + clip_count * CVAN_CLIP_STRUCT.size
        + frame_count * CVAN_FRAME_STRUCT.size
    )
    if len(buf) != expected_size:
        raise ValueError(f"CVAN exact size mismatch: expected {expected_size}, got {len(buf)}")

    offset = CVAN_HEADER_STRUCT.size
    seen_ids: set[int] = set()
    next_first = 0
    clips_out: list[dict[str, Any]] = []
    for _ in range(clip_count):
        cid, flags, first, count = CVAN_CLIP_STRUCT.unpack_from(buf, offset)
        offset += CVAN_CLIP_STRUCT.size
        if cid >= CVAN_CLIP_COUNT or cid in seen_ids:
            raise ValueError(f"Invalid or duplicate CVAN clip id: {cid}")
        if flags > 1 or count == 0 or first != next_first or count > frame_count - next_first:
            raise ValueError(
                f"Invalid CVAN clip table entry id={cid} flags={flags} first={first} count={count}"
            )
        seen_ids.add(cid)
        next_first += count
        clips_out.append(
            {
                "id": cid,
                "pose": POSE_ID_TO_NAME[cid],
                "loop": flags != 0,
                "first": first,
                "count": count,
                "duration_us": 0,
            }
        )

    if next_first != frame_count:
        raise ValueError(f"CVAN clip coverage mismatch: {next_first} != {frame_count}")
    if require_all_m4_poses and len(seen_ids) != CVAN_CLIP_COUNT:
        missing = [POSE_ID_TO_NAME[i] for i in range(CVAN_CLIP_COUNT) if i not in seen_ids]
        raise ValueError(f"Missing required M4 poses in CVAN: {missing}")

    frames_out: list[dict[str, Any]] = []
    for clip in clips_out:
        clip_dur = 0
        for _ in range(clip["count"]):
            page, subtex, width, height, ox, oy, duration_us, ppu, fres = (
                CVAN_FRAME_STRUCT.unpack_from(buf, offset)
            )
            offset += CVAN_FRAME_STRUCT.size
            if page != 0 or width == 0 or height == 0 or duration_us == 0 or fres != 0:
                raise ValueError("Invalid CVAN frame header/size/duration")
            if not (math.isfinite(ox) and math.isfinite(oy)) or ppu != DEFAULT_PPU:
                raise ValueError(f"Invalid CVAN frame offset/ppu: offset=({ox}, {oy}), ppu={ppu}")
            if subtex_count is not None and subtex >= subtex_count:
                raise ValueError(f"CVAN frame subtexture {subtex} >= subtex_count {subtex_count}")
            clip_dur += duration_us
            frames_out.append(
                {
                    "page": page,
                    "subtexture": subtex,
                    "width": width,
                    "height": height,
                    "offset_x": ox,
                    "offset_y": oy,
                    "duration_us": duration_us,
                    "ppu": ppu,
                }
            )
        clip["duration_us"] = clip_dur

    return {
        "magic": magic.decode("ascii"),
        "version": version,
        "clip_count": clip_count,
        "frame_count": frame_count,
        "page_count": page_count,
        "clips": clips_out,
        "frames": frames_out,
    }


def _resolve_rel(base_dir: Path, raw_path: str | Path, label: str) -> Path:
    if not isinstance(raw_path, (str, Path)) or not str(raw_path).strip():
        raise ValueError(f"{label} must be a non-empty path")
    p = Path(raw_path)
    return p if p.is_absolute() else (base_dir / p)


def _check_file_exists(path: Path, label: str) -> Path:
    if not path.is_file():
        raise FileNotFoundError(f"Missing {label}: {path}")
    return path


def _validate_foot_pivot(pose_name: str, frame_idx: int, frame: dict[str, Any]) -> None:
    ox, oy = float(frame["draw_offset_px"][0]), float(frame["draw_offset_px"][1])
    cw, ch = int(frame["crop"][2]), int(frame["crop"][3])
    if not (ox < 0.0 and ox + cw > 0.0):
        raise ValueError(
            f"{pose_name} frame {frame_idx}: horizontal foot pivot must lie inside crop width "
            f"(offset_x={ox}, crop_w={cw})"
        )
    if pose_name in GROUNDED_POSES:
        foot_bottom_offset = oy + ch
        if abs(foot_bottom_offset) > 2.0:
            raise ValueError(
                f"{pose_name} frame {frame_idx}: grounded foot bottom (offset_y + crop_h = "
                f"{foot_bottom_offset:.2f}) deviates > 2.0 px from anchor y=0"
            )
    else:
        if oy >= 0.0 or oy + ch > 2.0:
            raise ValueError(
                f"{pose_name} frame {frame_idx}: airborne pose must stay at or above foot anchor "
                f"(offset_y={oy:.2f}, bottom={oy + ch:.2f})"
            )


def _validate_collision_fixture(collision_data: dict[str, Any]) -> None:
    spawn = collision_data.get("spawn")
    if not isinstance(spawn, list) or len(spawn) != 2:
        raise ValueError(f"collision_manifest.spawn must be [x, y], got {spawn!r}")
    sx, sy = float(spawn[0]), float(spawn[1])
    if (sx, sy) != M4_FIXTURE_SPAWN:
        raise ValueError(
            f"M4 fixture requires spawn={list(M4_FIXTURE_SPAWN)}, got {[sx, sy]}"
        )
    shapes = collision_data.get("shapes")
    if not isinstance(shapes, list) or not shapes:
        raise ValueError("collision_manifest.shapes must be a non-empty list")

    def _has_floor_at(x: float, y: float) -> bool:
        for sh in shapes:
            if (
                int(sh["type"]) == CVCO_TYPE_SOLID_BOX
                and float(sh["x0"]) <= x <= float(sh["x1"])
                and float(sh["y0"]) == y
                and float(sh["y1"]) > y
            ):
                return True
        return False

    if not _has_floor_at(*M4_FIXTURE_SPAWN):
        raise ValueError(f"No solid floor found at M4 player spawn {M4_FIXTURE_SPAWN}")
    if not _has_floor_at(*M4_FIXTURE_TARGET_POS):
        raise ValueError(f"No solid floor found at M4 target position {M4_FIXTURE_TARGET_POS}")


def validate_m5_pack_manifest(
    pack_manifest_path: str | Path,
    *,
    executable: str | Path | None = None,
) -> dict[str, Any]:
    """Strictly validate an M5 pack_manifest.json and every referenced manifest and PNG."""
    pack_path = _check_file_exists(Path(pack_manifest_path).resolve(), "pack_manifest")
    pack_data = json.loads(pack_path.read_text(encoding="utf-8-sig"))
    base_dir = pack_path.parent

    if pack_data.get("schema_version") != 1:
        raise ValueError(f"Unsupported pack_manifest schema_version: {pack_data.get('schema_version')!r}")
    pack_name = pack_data.get("pack_name")
    if not isinstance(pack_name, str) or not pack_name.strip():
        raise ValueError("pack_manifest.pack_name must be a non-empty string")
    variant = pack_data.get("variant")
    if not isinstance(variant, str) or not variant.strip():
        raise ValueError("pack_manifest.variant must be a non-empty string")

    prov = pack_data.get("provenance")
    if not isinstance(prov, dict):
        raise ValueError("pack_manifest.provenance must be an object")
    for field in ("origin", "license"):
        val = prov.get(field)
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"pack_manifest.provenance.{field} must be a non-empty string")

    if executable is not None:
        exe_path = _check_file_exists(Path(executable), "boot.3dsx executable")
        if exe_path.read_bytes()[:4] != b"3DSX":
            raise ValueError(f"Executable does not have a valid 3DSX header: {exe_path}")

    col_path = _check_file_exists(
        _resolve_rel(base_dir, pack_data.get("collision_manifest"), "collision_manifest"),
        "collision_manifest",
    )
    col_data = json.loads(col_path.read_text(encoding="utf-8-sig"))
    _validate_collision_fixture(col_data)

    room_path = _check_file_exists(
        _resolve_rel(base_dir, pack_data.get("room_manifest"), "room_manifest"),
        "room_manifest",
    )
    room_data = json.loads(room_path.read_text(encoding="utf-8-sig"))
    room_dir = room_path.parent
    layers = room_data.get("layers")
    if not isinstance(layers, list) or not layers:
        raise ValueError("room_manifest.layers must be a non-empty list")
    for l_idx, layer in enumerate(layers):
        pieces = layer.get("pieces")
        if not isinstance(pieces, list) or not pieces:
            raise ValueError(f"room_manifest.layers[{l_idx}].pieces must be a non-empty list")
        for p_idx, piece in enumerate(pieces):
            img_rel = piece.get("image")
            _check_file_exists(
                _resolve_rel(room_dir, img_rel, f"room.layers[{l_idx}].pieces[{p_idx}].image"),
                f"room piece image ({img_rel})",
            )

    raw_clips = pack_data.get("clips")
    if not isinstance(raw_clips, dict):
        raise ValueError("pack_manifest.clips must be a mapping of pose -> {manifest, sheet}")

    resolved_by_id: dict[int, dict[str, Any]] = {}
    for raw_pose, entry in raw_clips.items():
        pose_id = resolve_cvan_pose_id(raw_pose)
        canonical = POSE_ID_TO_NAME[pose_id]
        if pose_id in resolved_by_id:
            raise ValueError(f"Duplicate M4 pose entry for {canonical!r} (id={pose_id})")
        if not isinstance(entry, dict):
            raise ValueError(f"clips[{raw_pose!r}] must be an object with 'manifest'")

        clip_manifest_path = _check_file_exists(
            _resolve_rel(base_dir, entry.get("manifest"), f"clips[{raw_pose!r}].manifest"),
            f"clip manifest for {canonical}",
        )
        clip_data = json.loads(clip_manifest_path.read_text(encoding="utf-8-sig"))

        clip_name = clip_data.get("clip_name", "")
        declared_pose = clip_data.get("pose", clip_name)
        if resolve_cvan_pose_id(declared_pose) != pose_id:
            raise ValueError(
                f"clips[{raw_pose!r}]: clip manifest pose {declared_pose!r} != {canonical!r}"
            )
        if "clip_id" in clip_data and clip_data["clip_id"] != pose_id:
            raise ValueError(
                f"clips[{raw_pose!r}]: clip_id {clip_data['clip_id']!r} != {pose_id}"
            )

        if "sheet" in entry and entry["sheet"] is not None:
            sheet_path = _resolve_rel(base_dir, entry["sheet"], f"clips[{raw_pose!r}].sheet")
        else:
            src_rel = clip_data.get("source_sheet", {}).get("path")
            sheet_path = _resolve_rel(
                clip_manifest_path.parent, src_rel, f"clips[{raw_pose!r}].source_sheet.path"
            )
        _check_file_exists(sheet_path, f"sprite sheet PNG for {canonical}")

        val_info = validate_clip_manifest(clip_data, sheet_path, max_clip_id=CVAN_CLIP_COUNT - 1)
        expected_loop = canonical in LOOP_TRUE_POSES
        if clip_data["loop"] is not expected_loop:
            raise ValueError(
                f"Pose {canonical!r} requires loop={expected_loop}, got {clip_data['loop']!r}"
            )
        if canonical in M4_PHASE_BUDGET_US:
            budget = M4_PHASE_BUDGET_US[canonical]
            if abs(val_info["duration_us"] - budget) > M4_PHASE_TOLERANCE_US:
                raise ValueError(
                    f"Pose {canonical!r} duration {val_info['duration_us']} us differs from "
                    f"M4 60 Hz budget {budget} us"
                )
        for idx, frame in enumerate(clip_data["frames"]):
            _validate_foot_pivot(canonical, idx, frame)

        resolved_by_id[pose_id] = {
            "pose_id": pose_id,
            "pose": canonical,
            "manifest_path": clip_manifest_path,
            "sheet_path": sheet_path,
            "manifest": clip_data,
            "duration_us": val_info["duration_us"],
        }

    missing_poses = [POSE_ID_TO_NAME[i] for i in range(CVAN_CLIP_COUNT) if i not in resolved_by_id]
    if missing_poses:
        raise ValueError(f"Missing required M4 poses in pack_manifest.clips: {missing_poses}")

    return {
        "pack_path": pack_path,
        "pack_name": pack_name,
        "variant": variant,
        "provenance": prov,
        "collision_path": col_path,
        "room_path": room_path,
        "clips_ordered": [resolved_by_id[i] for i in range(CVAN_CLIP_COUNT)],
    }


def pack_m5_sd(
    pack_manifest_path: str | Path,
    out_dir: str | Path,
    *,
    executable: str | Path | None = None,
    sd_subdir: str = "3ds/cvstodia-m5",
    zip_path: str | Path | None = None,
    tex3ds_atlas_runner: Callable[[list[Path], Path, Path], dict[str, int]] | None = None,
    wsl_distro: str = "Ubuntu",
) -> dict[str, Any]:
    """Convert validated external manifests and PNGs into an M4-compatible SD directory and ZIP."""
    validated = validate_m5_pack_manifest(pack_manifest_path, executable=executable)
    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)

    rel_parts = [part for part in Path(sd_subdir).parts if part not in ("", ".")]
    if not rel_parts or any(part == ".." for part in rel_parts):
        raise ValueError(f"Invalid sd_subdir: {sd_subdir!r}")
    rel_sd = Path(*rel_parts)

    runner = (
        tex3ds_atlas_runner
        if tex3ds_atlas_runner is not None
        else (lambda pngs, t3x, hdr: run_tex3ds_atlas(pngs, t3x, hdr, wsl_distro=wsl_distro))
    )

    with TemporaryDirectory(dir=out_p, prefix="m5_stage_") as tmp_name:
        work = Path(tmp_name)
        package = work / "package"
        package.mkdir()

        if executable is not None:
            shutil.copyfile(Path(executable), package / "boot.3dsx")

        # 1) Collision (room.cvco)
        col_res = convert_m3_collision(validated["collision_path"], out_path=package / "room.cvco")
        read_cvco(package / "room.cvco")

        # 2) Room art (room.cvly + page-*.t3x)
        room_res = convert_m2_room(
            validated["room_path"],
            package,
            tex3ds_atlas_runner=runner,
            wsl_distro=wsl_distro,
        )
        page_counts = [p["subtexture_count"] for p in room_res["pages"]]
        read_cvly(package / "room.cvly", page_subtex_counts=page_counts)

        # 3) Actor animation clips (player.cvan + player.t3x)
        frame_images: list[Path] = []
        clips_meta: list[dict[str, Any]] = []
        frames_meta: list[dict[str, Any]] = []

        for clip_info in validated["clips_ordered"]:
            manifest = clip_info["manifest"]
            with Image.open(clip_info["sheet_path"]) as raw_sheet:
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
                    "id": clip_info["pose_id"],
                    "loop": bool(manifest["loop"]),
                    "first": first,
                    "count": len(manifest["frames"]),
                }
            )

        indices = runner(frame_images, package / "player.t3x", work / "player.h")
        if set(indices.keys()) != {fm["stem"] for fm in frames_meta}:
            raise RuntimeError("tex3ds header symbols do not match CVAN frame stems")
        for fm in frames_meta:
            fm["subtexture"] = indices[fm["stem"]]

        cvan_blob = pack_cvan(clips_meta, frames_meta)
        cvan_path = package / "player.cvan"
        cvan_path.write_bytes(cvan_blob)
        cvan_info = read_cvan(cvan_path, subtex_count=len(indices), require_all_m4_poses=True)

        # 4) Write deterministic SD folder and ZIP archive
        sd_target = out_p / "sd" / rel_sd
        if sd_target.exists():
            shutil.rmtree(sd_target)
        sd_target.mkdir(parents=True, exist_ok=True)

        zip_out = (
            Path(zip_path)
            if zip_path is not None
            else (out_p / f"{validated['pack_name']}-sd.zip")
        )
        zip_out.parent.mkdir(parents=True, exist_ok=True)
        tmp_zip = work / zip_out.name

        files_summary: dict[str, dict[str, Any]] = {}
        with ZipFile(tmp_zip, "w", compression=ZIP_DEFLATED) as archive:
            for src_file in sorted(package.iterdir(), key=lambda p: p.name):
                raw = src_file.read_bytes()
                arcname = (rel_sd / src_file.name).as_posix()
                zinfo = ZipInfo(filename=arcname, date_time=(1980, 1, 1, 0, 0, 0))
                zinfo.compress_type = ZIP_DEFLATED
                zinfo.external_attr = 0o644 << 16
                archive.writestr(zinfo, raw)
                dst_file = sd_target / src_file.name
                src_file.replace(dst_file)
                files_summary[src_file.name] = {
                    "path": str(dst_file),
                    "size_bytes": len(raw),
                    "sha256": _sha256_bytes(raw),
                }

        shutil.move(str(tmp_zip), str(zip_out))

    return {
        "pack_name": validated["pack_name"],
        "variant": validated["variant"],
        "provenance": validated["provenance"],
        "sd_dir": str(sd_target),
        "sd_subdir": rel_sd.as_posix(),
        "zip_path": str(zip_out),
        "zip_size_bytes": zip_out.stat().st_size,
        "zip_sha256": _sha256_file(zip_out),
        "collision": {"shapes": col_res["cvco"]["count"], "spawn": [col_res["cvco"]["spawn_x"], col_res["cvco"]["spawn_y"]]},
        "room": {"pages": room_res["cvly"]["page_count"], "pieces": room_res["cvly"]["piece_count"]},
        "cvan": {"clips": cvan_info["clip_count"], "frames": cvan_info["frame_count"]},
        "files": files_summary,
    }


# ---------------------------------------------------------------------------
# Original synthetic art sources: "Claustro de Ceniza y Laton"
# ---------------------------------------------------------------------------

def _draw_rect(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int, fill: Any) -> None:
    draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=fill)


def _render_cloister_room_image() -> Image.Image:
    """Render an original 640x360 Gothic-cloister background aligned to the M4 fixture geometry."""
    im = Image.new("RGBA", (640, 360), (20, 13, 18, 255))
    draw = ImageDraw.Draw(im)

    # Warm dusk gradient on upper wall
    for row in range(0, 216, 4):
        t = row / 216.0
        r = int(28 + 22 * (1.0 - t))
        g = int(16 + 10 * (1.0 - t))
        b = int(22 + 12 * (1.0 - t))
        _draw_rect(draw, 0, row, 640, row + 4, (r, g, b, 255))

    # Ashlar masonry courses across backdrop (y=32..216)
    for idx_y, y in enumerate(range(32, 216, 23)):
        draw.line((16, y, 623, y), fill=(44, 28, 34, 255), width=1)
        offset = (idx_y % 2) * 28
        for x in range(48 + offset, 620, 56):
            draw.line((x, y, x, min(215, y + 22)), fill=(44, 28, 34, 255), width=1)

    # Pointed Gothic stained-glass lancet windows
    for wx in (118, 216, 320, 468):
        _draw_rect(draw, wx - 22, 68, wx + 22, 168, (58, 38, 44, 255))
        draw.polygon(((wx - 22, 68), (wx, 38), (wx + 22, 68)), fill=(58, 38, 44, 255))
        _draw_rect(draw, wx - 14, 74, wx + 14, 158, (30, 18, 24, 255))
        draw.polygon(((wx - 14, 74), (wx, 48), (wx + 14, 74)), fill=(30, 18, 24, 255))
        _draw_rect(draw, wx - 10, 82, wx + 10, 154, (132, 64, 38, 255))
        draw.polygon(((wx - 10, 82), (wx, 56), (wx + 10, 82)), fill=(198, 124, 52, 255))
        # Mullions
        draw.line((wx, 58, wx, 154), fill=(40, 24, 30, 255), width=2)
        draw.line((wx - 10, 108, wx + 10, 108), fill=(40, 24, 30, 255), width=2)
        draw.line((wx - 10, 132, wx + 10, 132), fill=(40, 24, 30, 255), width=2)
        # Sill
        _draw_rect(draw, wx - 26, 166, wx + 26, 174, (92, 64, 62, 255))

    # Hanging brass censers / lanterns
    for lx in (167, 272, 394):
        draw.line((lx, 0, lx, 62), fill=(86, 68, 52, 255), width=2)
        _draw_rect(draw, lx - 6, 62, lx + 6, 67, (176, 132, 64, 255))
        _draw_rect(draw, lx - 5, 67, lx + 5, 79, (246, 188, 92, 255))
        _draw_rect(draw, lx - 2, 70, lx + 2, 76, (255, 240, 190, 255))
        _draw_rect(draw, lx - 4, 79, lx + 4, 84, (140, 102, 52, 255))

    # Stone altar / alcove behind target at world x=192 -> img x=272
    _draw_rect(draw, 248, 128, 296, 216, (48, 32, 38, 255))
    _draw_rect(draw, 254, 134, 290, 216, (32, 20, 26, 255))
    _draw_rect(draw, 244, 122, 300, 128, (110, 78, 68, 255))
    # Brass floor markings under target zone
    _draw_rect(draw, 248, 214, 296, 216, (186, 138, 66, 255))

    # One-way platform (world x=96..176, y=136 -> img x=176..256, y=160)
    _draw_rect(draw, 176, 160, 256, 168, (96, 62, 46, 255))
    _draw_rect(draw, 176, 160, 256, 162, (218, 164, 84, 255))
    for bx in range(182, 254, 16):
        _draw_rect(draw, bx, 163, bx + 4, 167, (172, 122, 60, 255))
    # Timber brackets
    draw.line((182, 168, 192, 178), fill=(76, 48, 38, 255), width=3)
    draw.line((250, 168, 240, 178), fill=(76, 48, 38, 255), width=3)

    # Ramp (world (272, 192)->(336, 160) -> img (352, 216)->(416, 184))
    # Solid landing (world x=336..400, y=160..224 -> img x=416..480, y=184..248)
    draw.polygon(((352, 216), (416, 184), (480, 184), (480, 248), (352, 248)), fill=(78, 56, 56, 255))
    draw.line((352, 216, 416, 184), fill=(208, 158, 92, 255), width=2)
    draw.line((416, 184, 480, 184), fill=(208, 158, 92, 255), width=2)
    for sx in range(364, 414, 10):
        sy = int(216 - (sx - 352) * 0.5)
        _draw_rect(draw, sx, sy + 2, sx + 4, sy + 6, (112, 82, 74, 255))

    # Main floor (world x=0..448, y=192..224 -> img x=80..528, y=216..248)
    _draw_rect(draw, 80, 216, 528, 248, (72, 50, 52, 255))
    _draw_rect(draw, 80, 216, 528, 219, (182, 138, 96, 255))
    for fx in range(88, 524, 24):
        draw.line((fx, 219, fx, 247), fill=(52, 35, 38, 255), width=1)
        _draw_rect(draw, fx + 4, 226, fx + 18, 238, (88, 62, 62, 255))

    # Under-floor vaulted shadows (y=248..360)
    _draw_rect(draw, 64, 248, 544, 360, (24, 15, 20, 255))
    for ax in range(96, 520, 56):
        _draw_rect(draw, ax, 248, ax + 14, 336, (44, 29, 34, 255))
        draw.arc((ax + 14, 248, ax + 56, 292), 180, 360, fill=(64, 44, 48, 255), width=3)

    # Left and right stone walls (img x=64..80 and 528..544, y=104..248)
    for wx in (64, 528):
        _draw_rect(draw, wx, 104, wx + 16, 248, (82, 58, 58, 255))
        _draw_rect(draw, wx + 2, 108, wx + 14, 244, (108, 78, 72, 255))
        for wy in range(116, 244, 16):
            draw.line((wx, wy, wx + 15, wy), fill=(54, 36, 38, 255), width=1)
        # Torch sconce on inner wall
        tx = wx + 16 if wx == 64 else wx - 4
        _draw_rect(draw, tx, 148, tx + 4, 160, (176, 132, 68, 255))
        _draw_rect(draw, tx, 140, tx + 4, 148, (250, 178, 74, 255))

    return im


def _save_png(im: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    path.write_bytes(buf.getvalue())


def _render_pilgrim_base(
    draw: ImageDraw.ImageDraw,
    pivot_x: int,
    feet_y: int,
    *,
    bob: int = 0,
    stride: int = 0,
    lean: int = 0,
    crouch: int = 0,
    cloak_color: tuple[int, int, int, int] = (148, 36, 48, 255),
    tunic_color: tuple[int, int, int, int] = (214, 200, 176, 255),
    steel_color: tuple[int, int, int, int] = (118, 128, 142, 255),
) -> None:
    """Draw the original Iron Pilgrim character anchored with boots on feet_y."""
    cx = pivot_x + lean
    top_y = feet_y - 32 + bob + crouch

    # Flowing crimson cloak behind
    _draw_rect(draw, cx - 10, top_y + 9, cx - 3, feet_y - 4, (106, 24, 34, 255))
    _draw_rect(draw, cx - 8, top_y + 10, cx + 2, feet_y - 6, cloak_color)

    # Boots anchored cleanly at feet_y
    if crouch == 0:
        _draw_rect(draw, cx - 5 + stride, feet_y - 8, cx - 1 + stride, feet_y, (64, 52, 56, 255))
        _draw_rect(draw, cx + 1 - stride, feet_y - 8, cx + 5 - stride, feet_y, (86, 70, 74, 255))
        _draw_rect(draw, cx - 6 + stride, feet_y - 2, cx - 1 + stride, feet_y, (164, 124, 72, 255))
        _draw_rect(draw, cx + 1 - stride, feet_y - 2, cx + 6 - stride, feet_y, (164, 124, 72, 255))
    else:
        # Low crouched boots for slide/down
        _draw_rect(draw, cx - 9, feet_y - 4, cx + 7, feet_y, (72, 58, 62, 255))

    # Ivory tunic torso
    _draw_rect(draw, cx - 5, top_y + 10, cx + 6, feet_y - 7, tunic_color)
    # Brass belt & sash
    _draw_rect(draw, cx - 6, feet_y - 11, cx + 6, feet_y - 8, (196, 150, 70, 255))

    # Pointed iron helm / capirote hood
    _draw_rect(draw, cx - 4, top_y + 3, cx + 5, top_y + 11, steel_color)
    _draw_rect(draw, cx - 2, top_y, cx + 3, top_y + 4, (152, 162, 176, 255))
    # Visor slit facing +X
    _draw_rect(draw, cx + 1, top_y + 6, cx + 6, top_y + 8, (250, 214, 124, 255))


def _render_player_pose_minimal(pose: str) -> tuple[Image.Image, tuple[float, float]]:
    """Render one crisp frame per player pose for the M5 minimal visual variant."""
    w, h = 72, 52
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    px, py = 24, 48

    if pose == "idle":
        _render_pilgrim_base(draw, px, py)
        # Sheathed sword at hip
        _draw_rect(draw, px + 5, py - 15, px + 11, py - 12, (206, 162, 80, 255))
        _draw_rect(draw, px - 10, py - 13, px + 6, py - 11, (186, 198, 212, 255))
    elif pose == "run":
        _render_pilgrim_base(draw, px, py, bob=1, stride=3, lean=1)
        _draw_rect(draw, px - 12, py - 16, px + 4, py - 14, (204, 216, 228, 255))
    elif pose == "jump":
        _render_pilgrim_base(draw, px, py - 3, stride=2)
        _draw_rect(draw, px + 6, py - 24, px + 9, py - 10, (220, 232, 244, 255))
        return im, (float(px), float(py))
    elif pose == "fall":
        _render_pilgrim_base(draw, px, py - 2, stride=-2)
        _draw_rect(draw, px - 13, py - 30, px - 4, py - 18, (148, 36, 48, 255))
        return im, (float(px), float(py))
    elif pose == "dash":
        # Low crouched slide <= 16 px height matching reduced hurtbox
        _draw_rect(draw, px - 16, py - 12, px - 4, py - 2, (132, 30, 42, 200))
        _draw_rect(draw, px - 8, py - 14, px + 9, py - 2, (176, 46, 56, 255))
        _draw_rect(draw, px + 2, py - 15, px + 11, py - 8, (128, 138, 152, 255))
        _draw_rect(draw, px + 6, py - 12, px + 12, py - 10, (250, 214, 124, 255))
        _draw_rect(draw, px + 9, py - 7, px + 19, py - 5, (224, 234, 244, 255))
        _draw_rect(draw, px - 7, py - 3, px + 10, py, (72, 58, 62, 255))
    elif pose == "windup":
        _render_pilgrim_base(draw, px, py, lean=-1)
        # Sword raised back over shoulder
        draw.line((px + 2, py - 20, px - 10, py - 36), fill=(214, 170, 86, 255), width=3)
        draw.line((px - 8, py - 34, px - 13, py - 40), fill=(246, 240, 224, 255), width=2)
    elif pose == "active":
        _render_pilgrim_base(draw, px, py, lean=1, stride=2)
        # Forward crescent blade arc filling [8, -30, 44, -6] relative to (px, py)
        draw.polygon(
            ((px + 6, py - 25), (px + 34, py - 30), (px + 44, py - 20), (px + 36, py - 8), (px + 8, py - 11)),
            fill=(226, 168, 72, 255),
        )
        draw.polygon(
            ((px + 8, py - 22), (px + 36, py - 26), (px + 42, py - 18), (px + 32, py - 12), (px + 10, py - 15)),
            fill=(255, 242, 198, 255),
        )
    elif pose == "recovery":
        _render_pilgrim_base(draw, px, py, lean=1)
        draw.line((px + 4, py - 15, px + 22, py - 7), fill=(196, 208, 220, 255), width=2)
    elif pose == "down":
        # Fallen pilgrim resting on ground
        _draw_rect(draw, px - 14, py - 8, px + 10, py, (110, 28, 38, 255))
        _draw_rect(draw, px - 10, py - 11, px + 2, py - 3, (176, 162, 142, 255))
        _draw_rect(draw, px + 2, py - 10, px + 10, py - 2, (104, 114, 128, 255))
        _draw_rect(draw, px - 16, py - 3, px + 14, py, (64, 52, 56, 255))

    return im, (float(px), float(py))


def _render_target_pose_minimal(pose: str) -> tuple[Image.Image, tuple[float, float]]:
    """Render one crisp frame per target pose for the M5 minimal visual variant."""
    w, h = 88, 56
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    px, py = 32, 50

    if pose == "target_down":
        # Shattered bronze sentinel pedestal & extinguished censer on ground
        _draw_rect(draw, px - 13, py - 6, px + 13, py, (78, 62, 58, 255))
        _draw_rect(draw, px - 10, py - 12, px + 4, py - 5, (112, 86, 68, 255))
        _draw_rect(draw, px + 4, py - 9, px + 14, py - 3, (94, 72, 56, 255))
        _draw_rect(draw, px - 4, py - 14, px + 2, py - 9, (64, 56, 58, 255))
        return im, (float(px), float(py))

    core_colors = {
        "target_idle": (118, 198, 174, 255),
        "target_hit": (255, 248, 224, 255),
        "target_windup": (250, 178, 62, 255),
        "target_active": (255, 232, 144, 255),
        "target_recovery": (122, 118, 134, 255),
    }
    core = core_colors[pose]
    stone = (242, 224, 196, 255) if pose == "target_hit" else (118, 92, 84, 255)
    bronze = (255, 238, 208, 255) if pose == "target_hit" else (168, 124, 68, 255)

    if pose == "target_active":
        # Fiery censer sweep filling [0, -32, 48, -4] relative to (px, py)
        draw.polygon(
            ((px + 2, py - 26), (px + 24, py - 32), (px + 48, py - 24), (px + 44, py - 6), (px + 12, py - 8)),
            fill=(228, 86, 44, 255),
        )
        draw.polygon(
            ((px + 6, py - 22), (px + 28, py - 26), (px + 45, py - 18), (px + 38, py - 10), (px + 14, py - 12)),
            fill=(255, 220, 118, 255),
        )

    # Sentinel body (~24x40 px centered on px, bottom at py)
    _draw_rect(draw, px - 12, py - 6, px + 12, py, (78, 58, 56, 255))
    _draw_rect(draw, px - 10, py - 28, px + 10, py - 6, stone)
    _draw_rect(draw, px - 12, py - 30, px + 12, py - 24, bronze)
    _draw_rect(draw, px - 8, py - 38, px + 8, py - 29, stone)
    _draw_rect(draw, px - 3, py - 40, px + 3, py - 37, bronze)
    # Visor / core furnace facing +X
    _draw_rect(draw, px + 1, py - 24, px + 10, py - 14, (44, 30, 32, 255))
    _draw_rect(draw, px + 3, py - 22, px + 9, py - 16, core)

    if pose == "target_windup":
        # Raised heavy censer-mace + glowing ember warning arcs
        _draw_rect(draw, px - 4, py - 46, px + 10, py - 36, (216, 154, 68, 255))
        _draw_rect(draw, px - 2, py - 44, px + 8, py - 38, (255, 232, 138, 255))
        for gx in range(px + 6, px + 48, 8):
            _draw_rect(draw, gx, py - 4, gx + 4, py, (248, 168, 54, 255))
    elif pose == "target_recovery":
        # Lowered heavy mace resting forward
        _draw_rect(draw, px + 10, py - 14, px + 22, py - 4, (132, 100, 62, 255))

    return im, (float(px), float(py))


def _render_player_clip_complete(pose: str) -> tuple[list[int], list[tuple[Image.Image, tuple[float, float]]]]:
    """Render multi-frame original animations for all 9 player M4 poses."""
    w, h = 72, 52
    px, py = 24, 48

    def _new() -> tuple[Image.Image, ImageDraw.ImageDraw]:
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        return im, ImageDraw.Draw(im)

    if pose == "idle":
        frames = []
        for idx, bob in enumerate((0, 1, 2, 1)):
            im, draw = _new()
            _render_pilgrim_base(draw, px, py, bob=bob)
            sway = (0, 1, 1, 0)[idx]
            _draw_rect(draw, px - 11 - sway, py - 18 + bob, px - 7, py - 5, (124, 28, 38, 255))
            _draw_rect(draw, px + 5, py - 15 + bob, px + 11, py - 12 + bob, (206, 162, 80, 255))
            _draw_rect(draw, px - 10, py - 13 + bob, px + 6, py - 11 + bob, (186, 198, 212, 255))
            frames.append((im, (float(px), float(py))))
        return [180_000, 180_000, 180_000, 180_000], frames

    if pose == "run":
        frames = []
        for bob, stride in ((0, -4), (1, -2), (2, 1), (0, 4), (1, 2), (2, -1)):
            im, draw = _new()
            _render_pilgrim_base(draw, px, py, bob=bob, stride=stride, lean=1)
            # Trailing crimson scarf
            _draw_rect(draw, px - 16, py - 24 + bob, px - 6, py - 19 + bob, (162, 38, 52, 255))
            _draw_rect(draw, px - 12, py - 15 + bob, px + 4, py - 13 + bob, (204, 216, 228, 255))
            frames.append((im, (float(px), float(py))))
        return [80_000] * 6, frames

    if pose == "jump":
        frames = []
        for lift, stride in ((1, 1), (3, 2), (5, 3)):
            im, draw = _new()
            _render_pilgrim_base(draw, px, py - lift, stride=stride)
            _draw_rect(draw, px + 6, py - 24 - lift, px + 9, py - 10 - lift, (226, 236, 246, 255))
            _draw_rect(draw, px - 12, py - 18, px - 5, py - 6, (120, 28, 38, 230))
            frames.append((im, (float(px), float(py))))
        return [70_000, 80_000, 90_000], frames

    if pose == "fall":
        frames = []
        for flutter, stride in ((0, -2), (2, -1), (-1, -2)):
            im, draw = _new()
            _render_pilgrim_base(draw, px, py - 2, stride=stride)
            _draw_rect(draw, px - 14 + flutter, py - 32, px - 4, py - 17, (156, 38, 52, 255))
            _draw_rect(draw, px + 6, py - 17, px + 14, py - 14, (214, 224, 236, 255))
            frames.append((im, (float(px), float(py))))
        return [70_000, 70_000, 70_000], frames

    if pose == "dash":
        frames = []
        for idx, (trail, height_lift) in enumerate(((16, 0), (18, 0), (14, 1), (9, 2))):
            im, draw = _new()
            top = py - 14 - height_lift
            _draw_rect(draw, px - trail, top + 2, px - 4, py - 2, (132, 30, 42, 195))
            _draw_rect(draw, px - 8, top, px + 9, py - 2, (176, 46, 56, 255))
            _draw_rect(draw, px + 2, top - 2, px + 11, top + 6, (128, 138, 152, 255))
            _draw_rect(draw, px + 6, top + 1, px + 12, top + 3, (250, 214, 124, 255))
            _draw_rect(draw, px + 9, top + 6, px + 20 - idx, top + 8, (228, 238, 248, 255))
            _draw_rect(draw, px - 7, py - 3, px + 10, py, (72, 58, 62, 255))
            frames.append((im, (float(px), float(py))))
        return [60_000, 60_000, 70_000, 70_000], frames

    if pose == "windup":
        frames = []
        for lean, tip_y in ((0, py - 34), (-2, py - 41)):
            im, draw = _new()
            _render_pilgrim_base(draw, px, py, lean=lean)
            draw.line((px + 1, py - 19, px - 11 + lean, tip_y), fill=(214, 170, 86, 255), width=3)
            draw.line((px - 8 + lean, tip_y + 3, px - 13 + lean, tip_y - 4), fill=(255, 244, 214, 255), width=2)
            _draw_rect(draw, px - 14 + lean, tip_y - 5, px - 10 + lean, tip_y - 1, (255, 224, 120, 255))
            frames.append((im, (float(px), float(py))))
        return [33_333, 33_334], frames

    if pose == "active":
        frames = []
        arcs = (
            ((px + 6, py - 29), (px + 32, py - 30), (px + 44, py - 21), (px + 34, py - 13), (px + 8, py - 16)),
            ((px + 6, py - 26), (px + 36, py - 28), (px + 44, py - 18), (px + 36, py - 6), (px + 8, py - 9)),
            ((px + 8, py - 20), (px + 34, py - 20), (px + 42, py - 11), (px + 28, py - 6), (px + 10, py - 9)),
        )
        for idx, outer in enumerate(arcs):
            im, draw = _new()
            _render_pilgrim_base(draw, px, py, lean=1, stride=2)
            draw.polygon(outer, fill=(222, 152, 62, 255))
            inner = tuple((x - 1 if i in (1, 2) else x + 1, y + 2 if i in (0, 1) else y - 2) for i, (x, y) in enumerate(outer))
            draw.polygon(inner, fill=(255, 242, 198, 255))
            # Ember sparks along slash tip
            _draw_rect(draw, px + 39, py - 22 + idx * 4, px + 43, py - 19 + idx * 4, (255, 210, 110, 255))
            frames.append((im, (float(px), float(py))))
        return [33_333, 33_333, 33_334], frames

    if pose == "recovery":
        frames = []
        for blade_x, blade_y, lean in ((px + 25, py - 8, 2), (px + 18, py - 11, 1), (px + 10, py - 13, 0)):
            im, draw = _new()
            _render_pilgrim_base(draw, px, py, lean=lean)
            draw.line((px + 4, py - 16, blade_x, blade_y), fill=(196, 208, 220, 255), width=2)
            _draw_rect(draw, px + 3, py - 17, px + 7, py - 14, (206, 162, 80, 255))
            frames.append((im, (float(px), float(py))))
        return [55_556, 55_556, 55_555], frames

    if pose == "down":
        im, _ = _render_player_pose_minimal("down")
        return [100_000], [(im, (float(px), float(py)))]

    raise ValueError(f"Unexpected player pose {pose!r}")


def _render_target_clip_complete(pose: str) -> tuple[list[int], list[tuple[Image.Image, tuple[float, float]]]]:
    """Render multi-frame original animations for all 6 target M4 poses."""
    w, h = 88, 56
    px, py = 32, 50

    def _draw_sentinel_body(
        draw: ImageDraw.ImageDraw,
        *,
        ox: int = 0,
        oy: int = 0,
        core: tuple[int, int, int, int],
        hit_flash: bool = False,
    ) -> None:
        stone = (244, 226, 198, 255) if hit_flash else (118, 92, 84, 255)
        bronze = (255, 240, 212, 255) if hit_flash else (168, 124, 68, 255)
        _draw_rect(draw, px - 12 + ox, py - 6, px + 12 + ox, py, (78, 58, 56, 255))
        _draw_rect(draw, px - 10 + ox, py - 28 + oy, px + 10 + ox, py - 6, stone)
        _draw_rect(draw, px - 12 + ox, py - 30 + oy, px + 12 + ox, py - 24 + oy, bronze)
        _draw_rect(draw, px - 8 + ox, py - 38 + oy, px + 8 + ox, py - 29 + oy, stone)
        _draw_rect(draw, px - 3 + ox, py - 40 + oy, px + 3 + ox, py - 37 + oy, bronze)
        _draw_rect(draw, px + 1 + ox, py - 24 + oy, px + 10 + ox, py - 14 + oy, (44, 30, 32, 255))
        _draw_rect(draw, px + 3 + ox, py - 22 + oy, px + 9 + ox, py - 16 + oy, core)

    if pose == "target_idle":
        frames = []
        for idx, core in enumerate(((118, 198, 174, 255), (144, 224, 198, 255))):
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)
            _draw_sentinel_body(draw, oy=idx % 2, core=core)
            frames.append((im, (float(px), float(py))))
        return [250_000, 250_000], frames

    if pose == "target_hit":
        frames = []
        for idx, (ox, flash) in enumerate(((-3, True), (-1, False))):
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)
            _draw_sentinel_body(
                draw,
                ox=ox,
                core=(255, 250, 228, 255) if flash else (246, 194, 128, 255),
                hit_flash=flash,
            )
            # Impact sparks
            _draw_rect(draw, px - 16, py - 28 + idx * 4, px - 12, py - 24 + idx * 4, (255, 236, 178, 255))
            _draw_rect(draw, px + 12, py - 32 + idx * 3, px + 15, py - 29 + idx * 3, (255, 236, 178, 255))
            frames.append((im, (float(px), float(py))))
        return [50_000, 50_000], frames

    if pose == "target_windup":
        frames = []
        for idx in range(6):
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)
            core = (255, 236, 134, 255) if idx % 2 else (244, 154, 48, 255)
            _draw_sentinel_body(draw, ox=-(idx // 3), core=core)
            # Censer-mace rising above sentinel over the 24-step telegraph
            lift = min(10, idx * 2)
            _draw_rect(draw, px - 4, py - 38 - lift, px + 10, py - 28 - lift, (216, 154, 68, 255))
            _draw_rect(draw, px - 2, py - 36 - lift, px + 8, py - 30 - lift, core)
            # Pulsing ember telegraph markers across [0, +48] danger zone
            for gx in range(px + 4 + (idx % 2) * 4, px + 48, 8):
                _draw_rect(draw, gx, py - 3, gx + 4, py, core)
            frames.append((im, (float(px), float(py))))
        return [66_667, 66_667, 66_667, 66_667, 66_666, 66_666], frames

    if pose == "target_active":
        frames = []
        sweeps = (
            ((px + 2, py - 31), (px + 26, py - 32), (px + 48, py - 24), (px + 42, py - 12), (px + 10, py - 15)),
            ((px + 2, py - 26), (px + 24, py - 32), (px + 48, py - 20), (px + 45, py - 4), (px + 12, py - 6)),
            ((px + 4, py - 18), (px + 28, py - 22), (px + 47, py - 10), (px + 40, py - 4), (px + 10, py - 5)),
        )
        for outer in sweeps:
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)
            draw.polygon(outer, fill=(228, 86, 44, 255))
            inner = tuple((x - 1 if i in (1, 2) else x + 2, y + 2 if i in (0, 1) else y - 2) for i, (x, y) in enumerate(outer))
            draw.polygon(inner, fill=(255, 224, 122, 255))
            _draw_sentinel_body(draw, ox=1, core=(255, 238, 152, 255))
            frames.append((im, (float(px), float(py))))
        return [44_444, 44_444, 44_445], frames

    if pose == "target_recovery":
        frames = []
        for idx in range(4):
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)
            _draw_sentinel_body(draw, core=(140, 134, 150, 255) if idx < 2 else (120, 152, 148, 255))
            mace_x = px + 22 - idx * 4
            _draw_rect(draw, mace_x - 10, py - 12 - idx * 2, mace_x, py - 2 - idx * 2, (132, 100, 62, 255))
            frames.append((im, (float(px), float(py))))
        return [66_667, 66_667, 66_667, 66_666], frames

    if pose == "target_down":
        im, _ = _render_target_pose_minimal("target_down")
        return [100_000], [(im, (float(px), float(py)))]

    raise ValueError(f"Unexpected target pose {pose!r}")


def _write_single_pose_clip(
    clip_dir: Path,
    pose_name: str,
    pose_id: int,
    loop: bool,
    durations_us: list[int],
    frames: list[tuple[Image.Image, tuple[float, float]]],
) -> dict[str, Any]:
    clip_dir.mkdir(parents=True, exist_ok=True)
    padding = 2
    cell_w = max(im.width for im, _ in frames) + padding * 2
    cell_h = max(im.height for im, _ in frames) + padding * 2
    raw_w = cell_w * len(frames)
    sheet_w = 1 << (max(1, raw_w - 1)).bit_length()
    sheet_h = 1 << (max(1, cell_h - 1)).bit_length()

    sheet = Image.new("RGBA", (sheet_w, sheet_h), (0, 0, 0, 0))
    unity_rects: list[list[float]] = []
    for i, (fim, _) in enumerate(frames):
        tx = i * cell_w + padding
        ty = padding
        sheet.paste(fim, (tx, ty))
        uy = sheet_h - (ty + fim.height)
        unity_rects.append([float(tx), float(uy), float(fim.width), float(fim.height)])

    sheet_buf = io.BytesIO()
    sheet.save(sheet_buf, format="PNG")
    sheet_bytes = sheet_buf.getvalue()
    sheet_sha256 = _sha256_bytes(sheet_bytes)
    sheet_path = clip_dir / "sheet.png"
    sheet_path.write_bytes(sheet_bytes)

    frames_out: list[dict[str, Any]] = []
    elapsed_us = 0
    for idx, ((fim, (px, py)), u_rect, dur_us) in enumerate(zip(frames, unity_rects, durations_us)):
        bbox = fim.getchannel("A").getbbox()
        if bbox is None:
            raise ValueError(f"Pose {pose_name} frame {idx} is fully transparent")
        cx0, cy0, cx1, cy1 = bbox
        pu = round(px / float(fim.width), 8)
        pv = round(1.0 - (py / float(fim.height)), 8)
        px_r = pu * float(fim.width)
        py_r = (1.0 - pv) * float(fim.height)
        frames_out.append(
            {
                "index": idx,
                "name": f"m5_{pose_name}_{idx}",
                "time_s": round(elapsed_us / 1_000_000.0, 6),
                "duration_s": round(dur_us / 1_000_000.0, 6),
                "ppu": DEFAULT_PPU,
                "unity_rect": u_rect,
                "orig_size": [fim.width, fim.height],
                "crop": [cx0, cy0, cx1 - cx0, cy1 - cy0],
                "pivot_unity_norm": [pu, pv],
                "pivot_top_left_px": [round(px_r, 6), round(py_r, 6)],
                "draw_offset_px": [round(cx0 - px_r, 6), round(cy0 - py_r, 6)],
            }
        )
        elapsed_us += dur_us

    manifest = {
        "clip_id": pose_id,
        "pose": pose_name,
        "clip_name": pose_name,
        "loop": loop,
        "sample_rate_hz": DEFAULT_SAMPLE_RATE_HZ,
        "duration_s": round(elapsed_us / 1_000_000.0, 6),
        "frame_count": len(frames_out),
        "source_sheet": {
            "path": "sheet.png",
            "size": [sheet.width, sheet.height],
            "sha256": sheet_sha256,
        },
        "frames": frames_out,
    }
    validate_clip_manifest(manifest, sheet_bytes, max_clip_id=CVAN_CLIP_COUNT - 1)
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    manifest_path = clip_dir / "clip_manifest.json"
    manifest_path.write_bytes(manifest_bytes)
    return {"manifest": manifest_path, "sheet": sheet_path}


def generate_m5_art_sources(
    out_dir: str | Path,
    *,
    variant: str = "complete",
) -> dict[str, Any]:
    """Generate external manifests and original PNG sheets for the M5 interchangeable art package."""
    if variant not in ("minimal", "complete"):
        raise ValueError(f"Unsupported M5 variant {variant!r}; expected 'minimal' or 'complete'")

    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)

    # 1) Collision manifest matching the exact M4 fixture geometry
    col_manifest = synthetic_m3_manifest()
    col_manifest["name"] = "M5_Cloister_Fixture"
    col_manifest["shapes"] = [*col_manifest["shapes"], M4_FIXTURE_EXTRA_LEFT_WALL]
    col_path = out_p / "room" / "collision_manifest.json"
    col_path.parent.mkdir(parents=True, exist_ok=True)
    col_path.write_text(json.dumps(col_manifest, indent=2) + "\n", encoding="utf-8")

    # 2) Room art (640x360 sliced into 4 external 320x180 PNGs)
    room_im = _render_cloister_room_image()
    pieces: list[dict[str, Any]] = []
    for idx_y, y0 in enumerate((0, 180)):
        for idx_x, x0 in enumerate((0, 320)):
            tile_name = f"cloister_q{idx_y}_{idx_x}.png"
            _save_png(room_im.crop((x0, y0, x0 + 320, y0 + 180)), out_p / "room" / tile_name)
            pieces.append({"image": tile_name, "x": float(x0 - 80), "y": float(y0 - 24)})

    room_manifest = {
        "schema_version": 1,
        "room_name": "Claustro_Ceniza_Laton",
        "ref_camera": [240.0, 156.0],
        "camera_bounds": [240.0, 156.0, 240.0, 156.0],
        "layers": [
            {
                "name": "Cloister_Main",
                "parallax_x": 1.0,
                "parallax_y": 1.0,
                "pieces": pieces,
            }
        ],
    }
    room_path = out_p / "room" / "room_manifest.json"
    room_path.write_text(json.dumps(room_manifest, indent=2) + "\n", encoding="utf-8")

    # 3) Actor clips for all 15 M4 poses
    minimal_durations_us = {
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

    clips_entry: dict[str, dict[str, str]] = {}
    for pose_name, pose_id in CVAN_M4_POSES.items():
        is_target = pose_name.startswith("target_")
        if variant == "minimal":
            renderer = _render_target_pose_minimal if is_target else _render_player_pose_minimal
            durations = minimal_durations_us[pose_name]
            frames = [renderer(pose_name)]
        else:
            clip_fn = _render_target_clip_complete if is_target else _render_player_clip_complete
            durations, frames = clip_fn(pose_name)
        _write_single_pose_clip(
            out_p / "clips" / pose_name,
            pose_name,
            pose_id,
            pose_name in LOOP_TRUE_POSES,
            durations,
            frames,
        )
        clips_entry[pose_name] = {
            "manifest": f"clips/{pose_name}/clip_manifest.json",
            "sheet": f"clips/{pose_name}/sheet.png",
        }

    pack_manifest = {
        "schema_version": 1,
        "pack_name": "cvstodia-m5-cloister",
        "variant": variant,
        "provenance": {
            "origin": "Cvstodia3DS original procedural pixel art (Claustro de Ceniza y Laton)",
            "license": "Project internal original asset (no third-party or proprietary game data)",
            "author": "Cvstodia3DS research pipeline",
        },
        "collision_manifest": "room/collision_manifest.json",
        "room_manifest": "room/room_manifest.json",
        "clips": clips_entry,
    }
    pack_path = out_p / "pack_manifest.json"
    pack_bytes = (json.dumps(pack_manifest, indent=2) + "\n").encode("utf-8")
    pack_path.write_bytes(pack_bytes)

    return {
        "pack_manifest": str(pack_path),
        "pack_manifest_sha256": _sha256_bytes(pack_bytes),
        "variant": variant,
        "pose_count": len(clips_entry),
        "room_pieces": len(pieces),
    }
