"""M3 synthetic animation clip generator and CVAN v1 manifest validator."""

from __future__ import annotations

import hashlib
import io
import json
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .m1_sprite import extract_unity_sprite_rect

CVAN_POSES = {
    "idle": 0,
    "run": 1,
    "jump": 2,
    "fall": 3,
    "dash": 4,
}
CVAN_M4_POSES = {
    "idle": 0,
    "run": 1,
    "jump": 2,
    "fall": 3,
    "dash": 4,
    "windup": 5,
    "active": 6,
    "recovery": 7,
    "down": 8,
    "target_idle": 9,
    "target_windup": 10,
    "target_active": 11,
    "target_recovery": 12,
    "target_hit": 13,
    "target_down": 14,
}
CVAN_M4_POSE_ALIASES = {
    **CVAN_M4_POSES,
    "player_idle": 0,
    "player_run": 1,
    "player_jump": 2,
    "player_fall": 3,
    "player_dash": 4,
    "penitent_dodge_anim": 4,
}
SYNTHETIC_CLIP_POSES = ("idle", "jump", "fall", "dash")
DEFAULT_PPU = 32.0
DEFAULT_SAMPLE_RATE_HZ = 100.0


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _draw_rect(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    color: tuple[int, int, int, int],
) -> None:
    draw.rectangle([x0, y0, x1 - 1, y1 - 1], fill=color)


def _draw_frame_index_pips(
    draw: ImageDraw.ImageDraw,
    left_x: int,
    top_y: int,
    frame_idx: int,
) -> None:
    """Draw 1-based asymmetric index pips at the top-left of the body."""
    for i in range(frame_idx + 1):
        px = left_x + i * 3
        _draw_rect(draw, px, top_y, px + 2, top_y + 2, (255, 255, 255, 255))


def _render_idle_frame(idx: int) -> tuple[Image.Image, tuple[float, float]]:
    """40x48 frame, standing silhouette breathing vertically with asymmetric right visor."""
    w, h = 40, 48
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)

    bob = (0, 1, 2, 1)[idx]
    feet_y = 42
    head_top = 8 + bob
    # Cape / left trailing silhouette (cyan dark)
    _draw_rect(draw, 10, head_top + 10, 15, feet_y - 4, (24, 120, 136, 255))
    # Torso (cyan main)
    _draw_rect(draw, 14, head_top + 9, 25, feet_y - 6, (48, 200, 224, 255))
    # Conical hood / head (bright cyan)
    _draw_rect(draw, 16, head_top, 23, head_top + 9, (96, 236, 255, 255))
    # Asymmetric right-facing visor + weapon hilt (gold/white)
    _draw_rect(draw, 21, head_top + 4, 26, head_top + 7, (255, 240, 128, 255))
    _draw_rect(draw, 25, head_top + 16, 31, head_top + 19, (224, 240, 255, 255))
    # Legs planted on feet_y
    _draw_rect(draw, 15, feet_y - 6, 18, feet_y, (32, 164, 188, 255))
    _draw_rect(draw, 21, feet_y - 6, 24, feet_y, (32, 164, 188, 255))
    # Foot anchor highlight line (translucent edge marker + solid sole)
    _draw_rect(draw, 14, feet_y - 1, 26, feet_y, (255, 255, 255, 255))
    _draw_frame_index_pips(draw, 8, 6, idx)
    return im, (19.5, float(feet_y))


def _render_jump_frame(idx: int) -> tuple[Image.Image, tuple[float, float]]:
    """44x52 frame, ascending jump pose; higher frames lift feet above anchor (pivot_y > feet_y)."""
    w, h = 44, 52
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)

    lift = (0, 2, 4, 5)[idx]
    feet_y = 44 - lift
    head_top = 10 - lift
    # Trailing cape down-left
    _draw_rect(draw, 9, head_top + 12, 16, feet_y + 2 - max(0, lift - 2), (176, 108, 16, 255))
    # Torso (amber)
    _draw_rect(draw, 16, head_top + 9, 27, feet_y - 6, (255, 184, 48, 255))
    # Hood
    _draw_rect(draw, 18, head_top, 25, head_top + 9, (255, 220, 96, 255))
    # Right visor + upward lance tip
    _draw_rect(draw, 23, head_top + 4, 28, head_top + 7, (255, 255, 200, 255))
    _draw_rect(draw, 27, head_top + 4, 30, head_top + 18, (255, 248, 224, 255))
    # Tucked knees
    _draw_rect(draw, 16, feet_y - 6, 20, feet_y, (216, 140, 24, 255))
    _draw_rect(draw, 22, feet_y - 7, 26, feet_y - 1, (216, 140, 24, 255))
    # Upward chevron indicator on right
    _draw_rect(draw, 33, 14 - lift, 35, 22 - lift, (255, 255, 255, 220))
    _draw_rect(draw, 31, 16 - lift, 37, 18 - lift, (255, 255, 255, 220))
    _draw_frame_index_pips(draw, 8, 4, idx)
    # Anchor stays at ground/foot reference y=46 (goes 2..7 px below frame bottom at peak!)
    anchor_y = 46.0 if idx < 2 else float(h + (idx - 1) * 2)
    return im, (21.5, anchor_y)


def _render_fall_frame(idx: int) -> tuple[Image.Image, tuple[float, float]]:
    """44x52 frame, looping descent pose with billowing cape and downward arrow."""
    w, h = 44, 52
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)

    flutter = (0, 2, -1)[idx]
    feet_y = 44
    head_top = 12
    # Billowing cape upward-left
    _draw_rect(draw, 8 + flutter, head_top + 2, 16, head_top + 20, (144, 48, 176, 255))
    # Torso (violet)
    _draw_rect(draw, 16, head_top + 9, 27, feet_y - 8, (208, 88, 248, 255))
    # Hood
    _draw_rect(draw, 18, head_top, 25, head_top + 9, (236, 144, 255, 255))
    # Right visor + angled blade
    _draw_rect(draw, 23, head_top + 4, 28, head_top + 7, (255, 240, 255, 255))
    _draw_rect(draw, 27, head_top + 12, 34, head_top + 15, (240, 224, 255, 255))
    # Extended landing legs
    _draw_rect(draw, 16, feet_y - 8, 20, feet_y, (164, 56, 200, 255))
    _draw_rect(draw, 22, feet_y - 8, 26, feet_y - 1, (164, 56, 200, 255))
    # Downward chevron indicator
    _draw_rect(draw, 33, 24 + idx, 35, 32 + idx, (255, 255, 255, 220))
    _draw_rect(draw, 31, 28 + idx, 37, 30 + idx, (255, 255, 255, 220))
    _draw_frame_index_pips(draw, 8, 4, idx)
    # Pivot slightly below sole (y=46) matching lifted airborne anchor convention
    return im, (21.5, 46.0)


def _render_dash_frame(idx: int) -> tuple[Image.Image, tuple[float, float]]:
    """60x32 frame, low crouched forward slide matching ~19 px reduced hitbox height."""
    w, h = 60, 32
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)

    feet_y = 28
    # Recover slightly on final frames (3, 4)
    crouch_h = (18, 18, 19, 21, 23)[idx]
    top_y = feet_y - crouch_h
    # Trailing motion streak behind (left side)
    trail_len = (16, 18, 15, 10, 6)[idx]
    _draw_rect(draw, 24 - trail_len, top_y + 4, 24, feet_y - 2, (168, 36, 48, 192))
    # Low crouched body (crimson)
    _draw_rect(draw, 22, top_y + 5, 42, feet_y - 3, (236, 68, 56, 255))
    # Forward-leaning hood & bright right visor
    _draw_rect(draw, 33, top_y, 43, top_y + 8, (255, 112, 80, 255))
    _draw_rect(draw, 40, top_y + 3, 46, top_y + 6, (255, 244, 176, 255))
    # Forward spear / slide edge (right)
    _draw_rect(draw, 43, top_y + 9, 54, top_y + 12, (255, 232, 216, 255))
    # Low boots skimming ground at feet_y
    _draw_rect(draw, 24, feet_y - 3, 44, feet_y, (196, 48, 40, 255))
    _draw_rect(draw, 38, feet_y - 1, 45, feet_y, (255, 255, 255, 255))
    _draw_frame_index_pips(draw, 6, 4, idx)
    return im, (34.5, float(feet_y))


_CLIP_SPECS: dict[str, dict[str, Any]] = {
    "idle": {
        "clip_id": CVAN_POSES["idle"],
        "clip_name": "Synthetic_Idle",
        "loop": True,
        "durations_s": [0.18, 0.18, 0.18, 0.18],
        "renderer": _render_idle_frame,
    },
    "jump": {
        "clip_id": CVAN_POSES["jump"],
        "clip_name": "Synthetic_Jump",
        "loop": False,
        "durations_s": [0.06, 0.08, 0.10, 0.12],
        "renderer": _render_jump_frame,
    },
    "fall": {
        "clip_id": CVAN_POSES["fall"],
        "clip_name": "Synthetic_Fall",
        "loop": True,
        "durations_s": [0.06, 0.06, 0.06],
        "renderer": _render_fall_frame,
    },
    "dash": {
        "clip_id": CVAN_POSES["dash"],
        "clip_name": "Synthetic_Dash",
        "loop": False,
        "durations_s": [0.06, 0.06, 0.07, 0.08, 0.08],
        "renderer": _render_dash_frame,
    },
}


def validate_clip_manifest(
    manifest: dict[str, Any],
    sheet_source: bytes | str | Path,
    *,
    max_clip_id: int = 4,
) -> dict[str, Any]:
    """Strictly validate a clip_manifest.json against its PNG sprite sheet and CVAN v1 rules."""
    sheet_bytes = (
        Path(sheet_source).read_bytes()
        if isinstance(sheet_source, (str, Path))
        else sheet_source
    )
    sheet_sha256 = _sha256_bytes(sheet_bytes)

    src_info = manifest["source_sheet"]
    if sheet_sha256 != str(src_info["sha256"]).upper():
        raise ValueError(
            f"source_sheet sha256 mismatch: manifest={src_info['sha256']} actual={sheet_sha256}"
        )

    with Image.open(io.BytesIO(sheet_bytes)) as raw_im:
        sheet = raw_im.convert("RGBA")

    if list(sheet.size) != list(src_info["size"]):
        raise ValueError(
            f"source_sheet size mismatch: manifest={src_info['size']} actual={list(sheet.size)}"
        )

    clip_id = manifest.get("clip_id")
    if clip_id is not None and (not isinstance(clip_id, int) or isinstance(clip_id, bool) or clip_id < 0 or clip_id > max_clip_id):
        raise ValueError(f"clip_id must be in 0..{max_clip_id}, got {clip_id}")

    if not isinstance(manifest.get("loop"), bool):
        raise ValueError(f"loop must be boolean, got {manifest.get('loop')!r}")

    frames = manifest["frames"]
    if len(frames) != manifest["frame_count"] or not (1 <= len(frames) <= 0xFFFF):
        raise ValueError(f"Invalid frame_count {manifest['frame_count']} for {len(frames)} frames")

    elapsed_us = 0
    for idx, frame in enumerate(frames):
        if frame["index"] != idx:
            raise ValueError(f"Frame {idx} has out-of-order index {frame['index']}")
        time_us = round(float(frame["time_s"]) * 1_000_000)
        if time_us != elapsed_us:
            raise ValueError(f"Frame {idx} time_us {time_us} != expected elapsed {elapsed_us}")
        dur_us = round(float(frame["duration_s"]) * 1_000_000)
        if dur_us <= 0 or dur_us > 0xFFFFFFFF:
            raise ValueError(f"Frame {idx} invalid duration_us {dur_us}")
        if float(frame["ppu"]) != DEFAULT_PPU:
            raise ValueError(f"Frame {idx} expected ppu={DEFAULT_PPU}, got {frame['ppu']}")

        u_rect = tuple(float(v) for v in frame["unity_rect"])
        u_piv = tuple(float(v) for v in frame["pivot_unity_norm"])
        pixels, pivot = extract_unity_sprite_rect(sheet, u_rect, u_piv)
        if pivot is None:
            raise ValueError(f"Frame {idx} missing pivot")
        if list(pixels.size) != list(frame["orig_size"]):
            raise ValueError(
                f"Frame {idx} orig_size {frame['orig_size']} != extracted {list(pixels.size)}"
            )

        cx, cy, cw, ch = [int(v) for v in frame["crop"]]
        if cw <= 0 or ch <= 0:
            raise ValueError(f"Frame {idx} crop dimensions must be positive: {(cw, ch)}")
        box = (cx, cy, cx + cw, cy + ch)
        actual_bbox = pixels.getchannel("A").getbbox()
        if actual_bbox != box:
            raise ValueError(f"Frame {idx} alpha bbox {actual_bbox} != manifest crop box {box}")

        ox, oy = float(frame["draw_offset_px"][0]), float(frame["draw_offset_px"][1])
        if not (
            math.isfinite(ox)
            and math.isfinite(oy)
            and math.isclose(cx - pivot[0], ox, abs_tol=1e-5)
            and math.isclose(cy - pivot[1], oy, abs_tol=1e-5)
        ):
            raise ValueError(
                f"Frame {idx} draw_offset_px {(ox, oy)} != {(cx - pivot[0], cy - pivot[1])}"
            )
        elapsed_us += dur_us

    total_us = round(float(manifest["duration_s"]) * 1_000_000)
    if elapsed_us != total_us:
        raise ValueError(f"Sum of frame durations {elapsed_us} us != clip duration {total_us} us")

    return {
        "frame_count": len(frames),
        "duration_us": total_us,
        "sheet_sha256": sheet_sha256,
    }


def _pack_clip_sheet(frame_images: list[Image.Image], padding: int = 2) -> tuple[Image.Image, list[list[float]]]:
    """Pack rendered frame images horizontally on a power-of-two RGBA sheet and return Unity bottom-left m_Rects."""
    cell_w = max(im.width for im in frame_images) + padding * 2
    cell_h = max(im.height for im in frame_images) + padding * 2
    raw_w = cell_w * len(frame_images)
    sheet_w = 1 << (max(1, raw_w - 1)).bit_length()
    sheet_h = 1 << (max(1, cell_h - 1)).bit_length()

    sheet = Image.new("RGBA", (sheet_w, sheet_h), (0, 0, 0, 0))
    unity_rects: list[list[float]] = []
    for i, fim in enumerate(frame_images):
        top_x = i * cell_w + padding
        top_y = padding
        sheet.paste(fim, (top_x, top_y))
        # Unity bottom-left coordinates: y = sheet_h - (top_y + fim.height)
        u_y = sheet_h - (top_y + fim.height)
        unity_rects.append([float(top_x), float(u_y), float(fim.width), float(fim.height)])
    return sheet, unity_rects


def generate_synthetic_m3_clip(pose: str, out_dir: str | Path) -> dict[str, Any]:
    """Generate a deterministic synthetic clip (<out_dir>/sheet.png + clip_manifest.json) for one pose."""
    pose_key = pose.lower()
    if pose_key not in _CLIP_SPECS:
        raise ValueError(f"Unsupported synthetic pose {pose!r}; expected one of {SYNTHETIC_CLIP_POSES}")

    spec = _CLIP_SPECS[pose_key]
    durations = spec["durations_s"]
    renderer = spec["renderer"]

    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)

    rendered = [renderer(i) for i in range(len(durations))]
    frame_images = [item[0] for item in rendered]
    frame_pivots = [item[1] for item in rendered]

    sheet_im, unity_rects = _pack_clip_sheet(frame_images)
    sheet_buf = io.BytesIO()
    sheet_im.save(sheet_buf, format="PNG")
    sheet_bytes = sheet_buf.getvalue()
    sheet_sha256 = _sha256_bytes(sheet_bytes)

    sheet_path = out_p / "sheet.png"
    sheet_path.write_bytes(sheet_bytes)

    frames_out: list[dict[str, Any]] = []
    elapsed_us = 0
    for idx, (fim, (piv_x, piv_y), u_rect, dur_s) in enumerate(
        zip(frame_images, frame_pivots, unity_rects, durations)
    ):
        bbox = fim.getchannel("A").getbbox()
        if bbox is None:
            raise ValueError(f"Synthetic pose {pose_key} frame {idx} is fully transparent")
        cx0, cy0, cx1, cy1 = bbox
        crop = [cx0, cy0, cx1 - cx0, cy1 - cy0]
        pu = piv_x / float(fim.width)
        pv = 1.0 - (piv_y / float(fim.height))

        # Recompute exact top-left pivot after float64 normalization for bit-exact validation
        exact_px = pu * float(fim.width)
        exact_py = (1.0 - pv) * float(fim.height)
        draw_off = [round(cx0 - exact_px, 6), round(cy0 - exact_py, 6)]

        time_s = round(elapsed_us / 1_000_000.0, 6)
        elapsed_us += round(dur_s * 1_000_000)

        frames_out.append(
            {
                "index": idx,
                "name": f"synthetic_{pose_key}_{idx}",
                "time_s": time_s,
                "duration_s": dur_s,
                "ppu": DEFAULT_PPU,
                "unity_rect": u_rect,
                "orig_size": [fim.width, fim.height],
                "crop": crop,
                "pivot_unity_norm": [round(pu, 8), round(pv, 8)],
                "pivot_top_left_px": [round(exact_px, 6), round(exact_py, 6)],
                "draw_offset_px": draw_off,
            }
        )

    # Re-sync exact draw_offset_px from rounded pivot_unity_norm
    for fr in frames_out:
        rw, rh = float(fr["orig_size"][0]), float(fr["orig_size"][1])
        pu_r, pv_r = float(fr["pivot_unity_norm"][0]), float(fr["pivot_unity_norm"][1])
        px_r = pu_r * rw
        py_r = (1.0 - pv_r) * rh
        fr["pivot_top_left_px"] = [round(px_r, 6), round(py_r, 6)]
        fr["draw_offset_px"] = [round(float(fr["crop"][0]) - px_r, 6), round(float(fr["crop"][1]) - py_r, 6)]

    total_duration_s = round(elapsed_us / 1_000_000.0, 6)
    manifest = {
        "clip_id": spec["clip_id"],
        "pose": pose_key,
        "clip_name": spec["clip_name"],
        "loop": spec["loop"],
        "sample_rate_hz": DEFAULT_SAMPLE_RATE_HZ,
        "duration_s": total_duration_s,
        "frame_count": len(frames_out),
        "source_sheet": {
            "path": "sheet.png",
            "size": [sheet_im.width, sheet_im.height],
            "sha256": sheet_sha256,
        },
        "frames": frames_out,
    }

    validate_clip_manifest(manifest, sheet_bytes)

    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    manifest_path = out_p / "clip_manifest.json"
    manifest_path.write_bytes(manifest_bytes)
    manifest_sha256 = _sha256_bytes(manifest_bytes)

    return {
        "pose": pose_key,
        "clip_id": spec["clip_id"],
        "clip_name": spec["clip_name"],
        "loop": spec["loop"],
        "frame_count": len(frames_out),
        "duration_s": total_duration_s,
        "manifest_path": str(manifest_path),
        "manifest_size_bytes": len(manifest_bytes),
        "manifest_sha256": manifest_sha256,
        "sheet_path": str(sheet_path),
        "sheet_size": [sheet_im.width, sheet_im.height],
        "sheet_size_bytes": len(sheet_bytes),
        "sheet_sha256": sheet_sha256,
    }


def generate_synthetic_m3_clips(
    out_dir: str | Path,
    poses: tuple[str, ...] | list[str] = SYNTHETIC_CLIP_POSES,
) -> dict[str, Any]:
    """Generate synthetic M3 clips under <out_dir>/<pose>/ and write clips_index.json when >1 pose."""
    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)
    results: dict[str, Any] = {}
    for pose in poses:
        pose_key = pose.lower()
        results[pose_key] = generate_synthetic_m3_clip(pose_key, out_p / pose_key)

    out_summary: dict[str, Any] = {"clips": results}
    if len(results) > 1:
        portable_index: dict[str, Any] = {}
        for pose_key, info in results.items():
            portable_index[pose_key] = {
                **info,
                "manifest_path": f"{pose_key}/clip_manifest.json",
                "sheet_path": f"{pose_key}/sheet.png",
            }
        index_path = out_p / "clips_index.json"
        index_bytes = (json.dumps(portable_index, indent=2) + "\n").encode("utf-8")
        index_path.write_bytes(index_bytes)
        out_summary["index_path"] = str(index_path)
        out_summary["index_sha256"] = _sha256_bytes(index_bytes)
    return out_summary
