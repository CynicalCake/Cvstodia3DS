"""M6 two-room art source generator, atlas clarity audit, reproducible packager, and validator."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Callable

from PIL import Image, ImageDraw

from .m2_room import convert_m2_room, read_cvly, run_tex3ds_atlas
from .m3_clips import CVAN_M4_POSES
from .m3_collision import convert_m3_collision, read_cvco
from .m5_artpack import (
    CVAN_CLIP_COUNT,
    LOOP_TRUE_POSES,
    _draw_rect,
    _render_cloister_room_image,
    _render_player_clip_complete,
    _render_target_clip_complete,
    _save_png,
    _write_single_pose_clip,
    pack_m5_sd,
    read_cvan,
)
from .m6_fixture import (
    canonical_room_a_collision_manifest,
    canonical_room_b_collision_manifest,
    validate_m6_fixture_manifest,
)

T3X_HEADER_STRUCT = struct.Struct("<HBBB")
T3X_GPU_RGBA8 = 0


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def inspect_t3x_header(t3x_path: str | Path) -> dict[str, Any]:
    """Parse and validate a Tex3DS 2D RGBA8 .t3x header (width/height encoded as log2(dim)-3)."""
    p = Path(t3x_path)
    raw = p.read_bytes()
    if len(raw) < T3X_HEADER_STRUCT.size:
        raise ValueError(f"T3X file too small for header: {p} ({len(raw)} bytes)")
    subtex_count, type_and_size, fmt, mip_levels = T3X_HEADER_STRUCT.unpack_from(raw, 0)
    tex_type = (type_and_size >> 6) & 0x03
    w_log2 = type_and_size & 0x07
    h_log2 = (type_and_size >> 3) & 0x07
    if subtex_count == 0:
        raise ValueError(f"T3X has 0 subtextures: {p}")
    if tex_type != 0:
        raise ValueError(f"T3X must be 2D texture (type=0), got {tex_type} in {p}")
    if fmt != T3X_GPU_RGBA8:
        raise ValueError(f"T3X must be RGBA8 (fmt=0), got {fmt} in {p}")
    if mip_levels > w_log2 or mip_levels > h_log2:
        raise ValueError(f"T3X invalid mip_levels={mip_levels} for log2=({w_log2}, {h_log2}) in {p}")
    width = 8 << w_log2
    height = 8 << h_log2
    gpu_bytes = width * height * 4
    return {
        "path": str(p),
        "file_size_bytes": len(raw),
        "sha256": _sha256_bytes(raw),
        "subtexture_count": subtex_count,
        "width": width,
        "height": height,
        "format": "RGBA8",
        "mip_levels": mip_levels,
        "gpu_texture_bytes": gpu_bytes,
    }


def _render_door_chevron(draw: ImageDraw.ImageDraw, cx: int, top_y: int, fill: tuple[int, int, int, int]) -> None:
    """Draw a crisp upward chevron/arrow indicator above a doorway."""
    draw.polygon(((cx, top_y), (cx - 5, top_y + 5), (cx + 5, top_y + 5)), fill=fill)
    _draw_rect(draw, cx - 2, top_y + 5, cx + 2, top_y + 10, fill)


def _render_room_a_cloister_with_door() -> Image.Image:
    """Render Room A (640x360, origin (-80, -24)) preserving M5 geometry and marking Door A at X=368..392, Y=160."""
    im = _render_cloister_room_image()
    draw = ImageDraw.Draw(im)

    # Patrol range subtle brass floor studs at world X=160 and X=240 (img_x=240, 320; floor top img_y=216)
    for px in (240, 320):
        _draw_rect(draw, px - 2, 216, px + 2, 220, (226, 174, 88, 255))
        _draw_rect(draw, px - 1, 217, px + 1, 219, (255, 228, 152, 255))

    # Door A on landing: world X=368..392, Y=160 -> img_x=448..472, img_y=184
    # Repaint background masonry over the right-most lancet window behind the doorway (img_x=440..498, img_y=34..184)
    for row in range(34, 184, 4):
        t = row / 216.0
        r = int(28 + 22 * (1.0 - t))
        g = int(16 + 10 * (1.0 - t))
        b = int(22 + 12 * (1.0 - t))
        _draw_rect(draw, 440, row, 498, min(184, row + 4), (r, g, b, 255))
    for idx_y, y in enumerate(range(32, 184, 23)):
        if y >= 34:
            draw.line((440, y, 497, y), fill=(44, 28, 34, 255), width=1)
        offset = (idx_y % 2) * 28
        for x in range(48 + offset, 498, 56):
            if 440 <= x <= 497:
                draw.line((x, max(34, y), x, min(183, y + 22)), fill=(44, 28, 34, 255), width=1)
    # Solid cloister stone portal pier (img_x=438..482, img_y=102..184)
    _draw_rect(draw, 438, 120, 482, 184, (54, 36, 40, 255))
    draw.polygon(((438, 120), (460, 102), (482, 120)), fill=(54, 36, 40, 255))
    # Outer carved stone & brass arch framing [442..478]
    _draw_rect(draw, 442, 134, 478, 184, (116, 84, 72, 255))
    draw.polygon(((442, 134), (460, 118), (478, 134)), fill=(164, 122, 66, 255))
    # Recessed dark portal aligned strictly to playable zone [448..472] (24 px wide)
    _draw_rect(draw, 448, 138, 472, 184, (22, 14, 20, 255))
    draw.polygon(((448, 138), (460, 125), (472, 138)), fill=(22, 14, 20, 255))
    # Inner cool moonlight / vestibule hint glow & brass lintel bars
    _draw_rect(draw, 452, 142, 468, 180, (44, 62, 70, 255))
    _draw_rect(draw, 455, 146, 465, 178, (88, 138, 136, 255))
    _draw_rect(draw, 448, 154, 472, 156, (172, 126, 66, 255))
    _draw_rect(draw, 448, 168, 472, 170, (172, 126, 66, 255))
    # Glowing brass threshold strip marking exact [368..392] at Y=160 (img_y=181..185)
    _draw_rect(draw, 448, 181, 472, 185, (238, 184, 86, 255))
    _draw_rect(draw, 450, 182, 470, 184, (255, 236, 170, 255))
    # Upward chevron emblem above arch (img_x=460 = world X=380)
    _render_door_chevron(draw, 460, 107, (252, 212, 114, 255))

    return im


def _render_room_b_vestibule_image() -> Image.Image:
    """Render original 640x360 pixel art for Room B ('Vestibulo de Caliza y Verdigris') at origin (-160, -24).

    Playable floor: world X=0..320 (img_x=160..480), Y=192 (img_y=216).
    Solid walls: X=-16..0 (img_x=144..160) and X=320..336 (img_x=480..496).
    Return Door B: world X=32..56, Y=192 -> img_x=192..216, img_y=216.
    """
    im = Image.new("RGBA", (640, 360), (14, 20, 26, 255))
    draw = ImageDraw.Draw(im)

    # Outer deep slate flanks outside walls (img_x=0..144 and 496..640)
    _draw_rect(draw, 0, 0, 640, 360, (14, 20, 28, 255))
    # Subtle exterior stone ribs on flanks
    for fx in (32, 88, 536, 592):
        _draw_rect(draw, fx, 24, fx + 16, 336, (22, 30, 40, 255))

    # Interior cool limestone & mist gradient (img_x=144..496, img_y=0..216)
    for row in range(0, 216, 4):
        t = row / 216.0
        r = int(28 + 18 * (1.0 - t))
        g = int(42 + 22 * (1.0 - t))
        b = int(50 + 22 * (1.0 - t))
        _draw_rect(draw, 144, row, 496, row + 4, (r, g, b, 255))

    # Limestone ashlar courses across vestibule backdrop (img_x=160..480, img_y=28..216)
    for idx_y, y in enumerate(range(28, 216, 22)):
        draw.line((160, y, 479, y), fill=(64, 82, 90, 255), width=1)
        offset = (idx_y % 2) * 24
        for x in range(176 + offset, 478, 48):
            draw.line((x, y, x, min(215, y + 21)), fill=(64, 82, 90, 255), width=1)

    # Vaulted ceiling arches & ribs
    _draw_rect(draw, 144, 0, 496, 32, (34, 46, 54, 255))
    _draw_rect(draw, 144, 30, 496, 34, (112, 134, 132, 255))
    for rx in (172, 248, 320, 392, 464):
        _draw_rect(draw, rx - 5, 32, rx + 5, 216, (48, 64, 72, 255))
        _draw_rect(draw, rx - 2, 32, rx + 2, 216, (70, 92, 98, 255))

    # Two cool moonlit clerestory niches (world X=128 and X=224 -> img_x=288, 384)
    for nx in (288, 384):
        _draw_rect(draw, nx - 18, 72, nx + 18, 152, (42, 56, 64, 255))
        draw.polygon(((nx - 18, 72), (nx, 48), (nx + 18, 72)), fill=(42, 56, 64, 255))
        _draw_rect(draw, nx - 11, 78, nx + 11, 144, (24, 38, 46, 255))
        draw.polygon(((nx - 11, 78), (nx, 56), (nx + 11, 78)), fill=(64, 134, 128, 255))
        _draw_rect(draw, nx - 8, 84, nx + 8, 140, (78, 158, 148, 255))
        draw.line((nx, 58, nx, 140), fill=(36, 52, 60, 255), width=2)
        draw.line((nx - 8, 110, nx + 8, 110), fill=(36, 52, 60, 255), width=2)
        _draw_rect(draw, nx - 22, 150, nx + 22, 156, (108, 130, 128, 255))

    # Oxidized copper / verdigris hanging lanterns
    for lx in (248, 336, 432):
        draw.line((lx, 32, lx, 68), fill=(72, 110, 104, 255), width=2)
        _draw_rect(draw, lx - 6, 68, lx + 6, 73, (88, 156, 138, 255))
        _draw_rect(draw, lx - 5, 73, lx + 5, 85, (124, 224, 198, 255))
        _draw_rect(draw, lx - 2, 76, lx + 2, 82, (220, 252, 240, 255))
        _draw_rect(draw, lx - 4, 85, lx + 4, 89, (74, 130, 118, 255))

    # Eastern limestone reliquary shrine / altar (non-colliding background landmark, img_x=404..456)
    _draw_rect(draw, 404, 196, 456, 216, (94, 114, 116, 255))
    _draw_rect(draw, 412, 170, 448, 196, (76, 94, 98, 255))
    _draw_rect(draw, 420, 154, 440, 170, (104, 158, 146, 255))
    _draw_rect(draw, 426, 158, 434, 166, (176, 240, 220, 255))

    # Return Door B aligned strictly to world X=32..56, Y=192 -> img_x=192..216, img_y=216
    _draw_rect(draw, 182, 144, 226, 216, (76, 98, 102, 255))
    draw.polygon(((182, 144), (204, 124), (226, 144)), fill=(96, 148, 138, 255))
    _draw_rect(draw, 186, 148, 222, 216, (104, 130, 130, 255))
    # Recessed portal opening exact [192..216] (24 px wide) with warm cloister-amber beacon
    _draw_rect(draw, 192, 154, 216, 216, (28, 22, 20, 255))
    draw.polygon(((192, 154), (204, 140), (216, 154)), fill=(28, 22, 20, 255))
    _draw_rect(draw, 196, 158, 212, 212, (148, 86, 42, 255))
    _draw_rect(draw, 199, 164, 209, 210, (226, 154, 72, 255))
    # Threshold strip marking exact [32..56] at Y=192 (img_y=213..217)
    _draw_rect(draw, 192, 213, 216, 217, (124, 224, 196, 255))
    _draw_rect(draw, 194, 214, 214, 216, (224, 252, 240, 255))
    # Upward chevron emblem above Door B arch (img_x=204 = world X=44)
    _render_door_chevron(draw, 204, 114, (176, 244, 224, 255))

    # Flat limestone floor (world X=0..320, Y=192..224 -> img_x=160..480, img_y=216..248)
    _draw_rect(draw, 160, 216, 480, 248, (76, 94, 100, 255))
    _draw_rect(draw, 160, 216, 480, 219, (146, 174, 172, 255))
    # Keep door threshold visible on floor rim
    _draw_rect(draw, 192, 216, 216, 219, (176, 244, 224, 255))
    for fx in range(168, 476, 24):
        draw.line((fx, 219, fx, 247), fill=(52, 66, 74, 255), width=1)
        _draw_rect(draw, fx + 4, 226, fx + 18, 238, (94, 116, 120, 255))

    # Under-floor vaulted shadows (img_y=248..360)
    _draw_rect(draw, 144, 248, 496, 360, (18, 24, 32, 255))
    for ax in range(172, 430, 56):
        _draw_rect(draw, ax, 248, ax + 14, 336, (34, 46, 54, 255))
        draw.arc((ax + 14, 248, ax + 56, 292), 180, 360, fill=(64, 88, 92, 255), width=3)

    # Solid left and right limestone walls (img_x=144..160 and 480..496, img_y=104..248)
    for wx in (144, 480):
        _draw_rect(draw, wx, 104, wx + 16, 248, (74, 92, 98, 255))
        _draw_rect(draw, wx + 2, 108, wx + 14, 244, (112, 134, 136, 255))
        for wy in range(116, 244, 16):
            draw.line((wx, wy, wx + 15, wy), fill=(48, 62, 68, 255), width=1)
        tx = wx + 16 if wx == 144 else wx - 4
        _draw_rect(draw, tx, 148, tx + 4, 160, (86, 152, 138, 255))
        _draw_rect(draw, tx, 140, tx + 4, 148, (166, 244, 224, 255))

    return im


def _render_target_windup_m6() -> tuple[list[int], list[tuple[Image.Image, tuple[float, float]]]]:
    """Refined target_windup clip (6 frames, 400_000 us) with clear silhouette separation from frame 0.

    Keeps the exact 88x56 cell, foot pivot (32.0, 50.0), 24-step budget, and pose ID 10.
    """
    w, h = 88, 56
    px, py = 32, 50
    frames: list[tuple[Image.Image, tuple[float, float]]] = []
    lifts = (4, 5, 6, 8, 9, 10)

    for idx, lift in enumerate(lifts):
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(im)
        ox = -(idx // 3)
        core = (255, 236, 134, 255) if idx % 2 else (244, 154, 48, 255)

        # Sentinel body matching M5 proportions
        stone = (118, 92, 84, 255)
        bronze = (168, 124, 68, 255)
        _draw_rect(draw, px - 12 + ox, py - 6, px + 12 + ox, py, (78, 58, 56, 255))
        _draw_rect(draw, px - 10 + ox, py - 28, px + 10 + ox, py - 6, stone)
        _draw_rect(draw, px - 12 + ox, py - 30, px + 12 + ox, py - 24, bronze)
        _draw_rect(draw, px - 8 + ox, py - 38, px + 8 + ox, py - 29, stone)
        _draw_rect(draw, px - 3 + ox, py - 40, px + 3 + ox, py - 37, bronze)
        _draw_rect(draw, px + 1 + ox, py - 24, px + 10 + ox, py - 14, (44, 30, 32, 255))
        _draw_rect(draw, px + 3 + ox, py - 22, px + 9 + ox, py - 16, core)

        # Raised glowing censer-mace cleanly above py-40 head crest from frame 0 onward
        top_mace = py - 38 - lift
        _draw_rect(draw, px - 5 + ox, top_mace - 1, px + 11 + ox, top_mace + 11, (48, 28, 26, 255))
        _draw_rect(draw, px - 4 + ox, top_mace, px + 10 + ox, top_mace + 10, (216, 154, 68, 255))
        _draw_rect(draw, px - 2 + ox, top_mace + 2, px + 8 + ox, top_mace + 8, core)

        # High-contrast alternating crimson-amber & bright gold telegraph markers across [0, +48]
        for marker_i, gx in enumerate(range(px + 4 + (idx % 2) * 3, px + 48, 8)):
            ember = (255, 232, 128, 255) if (marker_i + idx) % 2 == 0 else (238, 92, 42, 255)
            _draw_rect(draw, gx, py - 4, gx + 4, py, ember)

        frames.append((im, (float(px), float(py))))

    return [66_667, 66_667, 66_667, 66_667, 66_666, 66_666], frames


def _render_preview_assets(src_dir: Path, preview_dir: Path) -> dict[str, str]:
    """Save composite previews for Room A, Room B, and left/right mirrored sentinel poses."""
    preview_dir.mkdir(parents=True, exist_ok=True)

    # Room A composite + Door A overlay marker
    room_a_im = _render_room_a_cloister_with_door()
    da_draw = ImageDraw.Draw(room_a_im)
    da_draw.rectangle((448, 120, 471, 184), outline=(120, 255, 180, 255), width=1)
    room_a_prev = preview_dir / "room_a_preview.png"
    _save_png(room_a_im, room_a_prev)

    # Room B composite + Door B overlay marker
    room_b_im = _render_room_b_vestibule_image()
    db_draw = ImageDraw.Draw(room_b_im)
    db_draw.rectangle((192, 136, 215, 216), outline=(120, 255, 180, 255), width=1)
    room_b_prev = preview_dir / "room_b_preview.png"
    _save_png(room_b_im, room_b_prev)

    # Sentinel facing review sheet: idle, windup[0..5], active[0..2], down facing right (+1) and left (-1)
    poses_to_show = [
        ("target_idle", 0),
        ("target_windup", 0),
        ("target_windup", 2),
        ("target_windup", 5),
        ("target_active", 1),
        ("target_down", 0),
    ]
    cell_w, cell_h = 116, 76
    sheet = Image.new("RGBA", (cell_w * len(poses_to_show), cell_h * 2), (24, 18, 24, 255))
    sdraw = ImageDraw.Draw(sheet)

    for col, (pose, fidx) in enumerate(poses_to_show):
        clip_p = src_dir / "room-a" / "clips" / pose / "clip_manifest.json"
        cdata = json.loads(clip_p.read_text(encoding="utf-8"))
        fr = cdata["frames"][fidx]
        with Image.open(clip_p.parent / "sheet.png") as raw_sh:
            sh = raw_sh.convert("RGBA")
        ux, uy, uw, uh = [int(v) for v in fr["unity_rect"]]
        top_y = sh.height - (uy + uh)
        cell = sh.crop((ux, top_y, ux + uw, top_y + uh))
        cx, cy, cw, ch = [int(v) for v in fr["crop"]]
        cropped = cell.crop((cx, cy, cx + cw, cy + ch))
        ox, oy = float(fr["draw_offset_px"][0]), float(fr["draw_offset_px"][1])

        for row, facing in enumerate((1, -1)):
            base_x = col * cell_w + 56
            base_y = row * cell_h + 62
            sdraw.line((col * cell_w + 6, base_y, (col + 1) * cell_w - 6, base_y), fill=(90, 80, 96, 255))
            sdraw.line((base_x, base_y - 48, base_x, base_y + 6), fill=(90, 80, 96, 255))
            if facing == 1:
                draw_im = cropped
                draw_x = int(round(base_x + ox))
            else:
                draw_im = cropped.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                draw_x = int(round(base_x - ox - cw))
            draw_y = int(round(base_y + oy))
            sheet.paste(draw_im, (draw_x, draw_y), draw_im)

    sentinel_prev = preview_dir / "sentinel_facing_review.png"
    _save_png(sheet, sentinel_prev)
    return {
        "room_a_preview": str(room_a_prev),
        "room_b_preview": str(room_b_prev),
        "sentinel_facing_review": str(sentinel_prev),
    }


def generate_m6_art_sources(
    out_src_dir: str | Path,
    *,
    m5_source_manifest: str | Path | None = None,
    preview_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Generate external manifests and original PNGs for M6 Room A, Room B, and the 47-frame atlas."""
    out_p = Path(out_src_dir)
    room_a_dir = out_p / "room-a"
    room_b_dir = out_p / "room-b"
    room_a_dir.mkdir(parents=True, exist_ok=True)
    room_b_dir.mkdir(parents=True, exist_ok=True)

    # 1) Room A collision + art (640x360 sliced into 4x 320x180 PNGs)
    col_a = canonical_room_a_collision_manifest()
    col_a_path = room_a_dir / "room" / "collision_manifest.json"
    col_a_path.parent.mkdir(parents=True, exist_ok=True)
    col_a_path.write_text(json.dumps(col_a, indent=2) + "\n", encoding="utf-8")

    room_a_im = _render_room_a_cloister_with_door()
    pieces_a: list[dict[str, Any]] = []
    for idx_y, y0 in enumerate((0, 180)):
        for idx_x, x0 in enumerate((0, 320)):
            tile_name = f"cloister_q{idx_y}_{idx_x}.png"
            _save_png(room_a_im.crop((x0, y0, x0 + 320, y0 + 180)), room_a_dir / "room" / tile_name)
            pieces_a.append({"image": tile_name, "x": float(x0 - 80), "y": float(y0 - 24)})

    room_a_manifest = {
        "schema_version": 1,
        "room_name": "Claustro_Ceniza_Laton",
        "ref_camera": [240.0, 156.0],
        "camera_bounds": [240.0, 156.0, 240.0, 156.0],
        "layers": [
            {
                "name": "Cloister_Main",
                "parallax_x": 1.0,
                "parallax_y": 1.0,
                "pieces": pieces_a,
            }
        ],
    }
    (room_a_dir / "room" / "room_manifest.json").write_text(
        json.dumps(room_a_manifest, indent=2) + "\n", encoding="utf-8"
    )

    # 2) Actor clips (reuse 14 unchanged M5 clips when --m5-source given, refine target_windup for 0-step clarity)
    m5_pack_data: dict[str, Any] | None = None
    m5_base_dir: Path | None = None
    if m5_source_manifest is not None:
        m5_path = Path(m5_source_manifest).resolve()
        m5_pack_data = json.loads(m5_path.read_text(encoding="utf-8-sig"))
        m5_base_dir = m5_path.parent

    clips_entry: dict[str, dict[str, str]] = {}
    clip_sources: dict[str, str] = {}
    for pose_name, pose_id in CVAN_M4_POSES.items():
        dst_clip_dir = room_a_dir / "clips" / pose_name
        dst_clip_dir.mkdir(parents=True, exist_ok=True)
        if pose_name == "target_windup":
            durations, frames = _render_target_windup_m6()
            _write_single_pose_clip(
                dst_clip_dir,
                pose_name,
                pose_id,
                pose_name in LOOP_TRUE_POSES,
                durations,
                frames,
            )
            clip_sources[pose_name] = "M6 refined target_windup (immediate raised censer + floor telegraph)"
        elif m5_pack_data is not None and m5_base_dir is not None and pose_name in m5_pack_data.get("clips", {}):
            src_entry = m5_pack_data["clips"][pose_name]
            src_manifest = m5_base_dir / src_entry["manifest"]
            src_sheet = m5_base_dir / src_entry["sheet"]
            shutil.copyfile(src_manifest, dst_clip_dir / "clip_manifest.json")
            shutil.copyfile(src_sheet, dst_clip_dir / "sheet.png")
            clip_sources[pose_name] = f"M5 complete ({src_manifest.name})"
        else:
            clip_fn = _render_target_clip_complete if pose_name.startswith("target_") else _render_player_clip_complete
            durations, frames = clip_fn(pose_name)
            _write_single_pose_clip(
                dst_clip_dir,
                pose_name,
                pose_id,
                pose_name in LOOP_TRUE_POSES,
                durations,
                frames,
            )
            clip_sources[pose_name] = "M5 complete generator"

        clips_entry[pose_name] = {
            "manifest": f"clips/{pose_name}/clip_manifest.json",
            "sheet": f"clips/{pose_name}/sheet.png",
        }

    pack_a_manifest = {
        "schema_version": 1,
        "pack_name": "cvstodia-m6-room-a",
        "variant": "complete",
        "provenance": {
            "origin": "Cvstodia3DS original procedural pixel art (Claustro de Ceniza y Laton + M6 Door A + refined target_windup)",
            "license": "Project internal original asset (no third-party or proprietary game data)",
            "author": "Cvstodia3DS research pipeline",
        },
        "collision_manifest": "room/collision_manifest.json",
        "room_manifest": "room/room_manifest.json",
        "clips": clips_entry,
    }
    pack_a_path = room_a_dir / "pack_manifest.json"
    pack_a_bytes = (json.dumps(pack_a_manifest, indent=2) + "\n").encode("utf-8")
    pack_a_path.write_bytes(pack_a_bytes)

    # 3) Room B collision + original vestibule art (640x360 sliced into 4x 320x180 PNGs)
    col_b = canonical_room_b_collision_manifest()
    col_b_path = room_b_dir / "collision_manifest.json"
    col_b_path.write_text(json.dumps(col_b, indent=2) + "\n", encoding="utf-8")

    room_b_im = _render_room_b_vestibule_image()
    pieces_b: list[dict[str, Any]] = []
    for idx_y, y0 in enumerate((0, 180)):
        for idx_x, x0 in enumerate((0, 320)):
            tile_name = f"vestibule_q{idx_y}_{idx_x}.png"
            _save_png(room_b_im.crop((x0, y0, x0 + 320, y0 + 180)), room_b_dir / tile_name)
            pieces_b.append({"image": tile_name, "x": float(x0 - 160), "y": float(y0 - 24)})

    room_b_manifest = {
        "schema_version": 1,
        "room_name": "Vestibulo_Caliza_Verdigris",
        "ref_camera": [160.0, 156.0],
        "camera_bounds": [160.0, 156.0, 160.0, 156.0],
        "layers": [
            {
                "name": "Vestibule_Main",
                "parallax_x": 1.0,
                "parallax_y": 1.0,
                "pieces": pieces_b,
            }
        ],
    }
    room_b_manifest_path = room_b_dir / "room_manifest.json"
    room_b_manifest_path.write_text(json.dumps(room_b_manifest, indent=2) + "\n", encoding="utf-8")

    previews: dict[str, str] = {}
    if preview_dir is not None:
        previews = _render_preview_assets(out_p, Path(preview_dir))

    return {
        "src_dir": str(out_p),
        "room_a_pack_manifest": str(pack_a_path),
        "room_b_collision_manifest": str(col_b_path),
        "room_b_room_manifest": str(room_b_manifest_path),
        "pose_count": len(clips_entry),
        "clip_sources": clip_sources,
        "previews": previews,
    }


def pack_m6_data(
    src_dir: str | Path,
    out_data_dir: str | Path,
    *,
    wsl_distro: str = "Ubuntu",
    tex3ds_atlas_runner: Callable[[list[Path], Path, Path], dict[str, int]] | None = None,
) -> dict[str, Any]:
    """Convert M6 Room A (via m5-pack-sd) and Room B (via m2-room + m3-collision) into reproducible data/."""
    src_p = Path(src_dir).resolve()
    out_p = Path(out_data_dir)
    pack_a_manifest = src_p / "room-a" / "pack_manifest.json"
    col_b_manifest = src_p / "room-b" / "collision_manifest.json"
    room_b_manifest = src_p / "room-b" / "room_manifest.json"

    for req in (pack_a_manifest, col_b_manifest, room_b_manifest):
        if not req.is_file():
            raise FileNotFoundError(f"Missing M6 source file: {req}")

    if out_p.exists():
        shutil.rmtree(out_p)
    out_p.mkdir(parents=True, exist_ok=True)
    room_a_out = out_p / "room-a"
    room_b_out = out_p / "room-b"
    room_a_out.mkdir(parents=True, exist_ok=True)
    room_b_out.mkdir(parents=True, exist_ok=True)

    # 1) Room A + shared player.cvan / player.t3x via m5-pack-sd
    with TemporaryDirectory(dir=out_p, prefix="m6_stage_a_") as tmp_stage:
        stage_p = Path(tmp_stage)
        m5_res = pack_m5_sd(
            pack_a_manifest,
            stage_p,
            sd_subdir="m6-room-a",
            tex3ds_atlas_runner=tex3ds_atlas_runner,
            wsl_distro=wsl_distro,
        )
        sd_a = Path(m5_res["sd_dir"])
        for item in sorted(sd_a.iterdir(), key=lambda p: p.name):
            if item.name in ("player.cvan", "player.t3x"):
                shutil.copyfile(item, out_p / item.name)
            else:
                shutil.copyfile(item, room_a_out / item.name)

    # 2) Room B via m3-collision and m2-room
    convert_m3_collision(col_b_manifest, out_path=room_b_out / "room.cvco")
    convert_m2_room(
        room_b_manifest,
        room_b_out,
        tex3ds_atlas_runner=tex3ds_atlas_runner,
        wsl_distro=wsl_distro,
    )

    files_out: dict[str, dict[str, Any]] = {}
    for rel_path in sorted(p.relative_to(out_p).as_posix() for p in out_p.rglob("*") if p.is_file()):
        fp = out_p / rel_path
        files_out[rel_path] = {
            "size_bytes": fp.stat().st_size,
            "sha256": _sha256_file(fp),
        }

    return {
        "data_dir": str(out_p),
        "files": files_out,
    }


def validate_m6_data(
    data_dir: str | Path,
    fixture_manifest_path: str | Path,
) -> dict[str, Any]:
    """Validate M6 data/ tree: T3X pages, CVAN 15-pose/47-frame refs, CVLY page/subtex refs, CVCO & fixture."""
    data_p = Path(data_dir)
    if not data_p.is_dir():
        raise FileNotFoundError(f"Missing M6 data directory: {data_p}")

    fixture_p = Path(fixture_manifest_path)
    fixture_data = json.loads(fixture_p.read_text(encoding="utf-8"))

    # 1) Shared actor atlas: player.t3x + player.cvan
    player_t3x_path = data_p / "player.t3x"
    player_cvan_path = data_p / "player.cvan"
    if not player_t3x_path.is_file():
        raise FileNotFoundError(f"Missing shared actor atlas: {player_t3x_path}")
    if not player_cvan_path.is_file():
        raise FileNotFoundError(f"Missing shared actor CVAN: {player_cvan_path}")

    actor_t3x = inspect_t3x_header(player_t3x_path)
    cvan_info = read_cvan(
        player_cvan_path,
        subtex_count=actor_t3x["subtexture_count"],
        require_all_m4_poses=True,
    )
    if cvan_info["clip_count"] != CVAN_CLIP_COUNT or cvan_info["frame_count"] != 47:
        raise ValueError(
            f"Expected 15 clips and 47 frames in player.cvan, got {cvan_info['clip_count']}/{cvan_info['frame_count']}"
        )

    # 2) Validate each room directory
    room_reports: dict[str, dict[str, Any]] = {}
    room_cvcos: dict[str, dict[str, Any]] = {}
    for room_id in ("room-a", "room-b"):
        rdir = data_p / room_id
        if not rdir.is_dir():
            raise FileNotFoundError(f"Missing room directory: {rdir}")
        cvco_path = rdir / "room.cvco"
        cvly_path = rdir / "room.cvly"
        if not cvco_path.is_file():
            raise FileNotFoundError(f"Missing {cvco_path}")
        if not cvly_path.is_file():
            raise FileNotFoundError(f"Missing {cvly_path}")

        cvco_raw = cvco_path.read_bytes()
        cvco_info = read_cvco(cvco_raw)
        cvco_info["sha256"] = _sha256_bytes(cvco_raw)
        room_cvcos[room_id] = cvco_info

        # Pre-read CVLY header to learn page_count, then inspect every page-<i>.t3x
        prelim_cvly = read_cvly(cvly_path)
        pages_info: list[dict[str, Any]] = []
        subtex_counts: list[int] = []
        for p_idx in range(prelim_cvly["page_count"]):
            page_path = rdir / f"page-{p_idx}.t3x"
            if not page_path.is_file():
                raise FileNotFoundError(f"Missing room page texture: {page_path}")
            t3x_info = inspect_t3x_header(page_path)
            pages_info.append({"page": p_idx, **t3x_info})
            subtex_counts.append(t3x_info["subtexture_count"])

        # Re-validate CVLY with exact page subtexture counts
        cvly_info = read_cvly(cvly_path, page_subtex_counts=subtex_counts)
        room_gpu_bytes = sum(p["gpu_texture_bytes"] for p in pages_info)
        room_file_bytes = sum(p["file_size_bytes"] for p in pages_info)

        room_reports[room_id] = {
            "cvco_sha256": cvco_info["sha256"],
            "cvco_size_bytes": len(cvco_raw),
            "cvco_shapes": cvco_info["count"],
            "cvco_spawn": [cvco_info["spawn_x"], cvco_info["spawn_y"]],
            "cvly_sha256": _sha256_file(cvly_path),
            "cvly_size_bytes": cvly_path.stat().st_size,
            "cvly_layers": cvly_info["layer_count"],
            "cvly_pieces": cvly_info["piece_count"],
            "page_count": cvly_info["page_count"],
            "pages": pages_info,
            "room_gpu_texture_bytes": room_gpu_bytes,
            "room_t3x_file_bytes": room_file_bytes,
            "total_with_shared_actor_gpu_bytes": room_gpu_bytes + actor_t3x["gpu_texture_bytes"],
        }

    # 3) Cross-check CVCOs, door zones, and entry points against m6-fixture.json
    fixture_val = validate_m6_fixture_manifest(
        fixture_data,
        room_a_cvco=room_cvcos["room-a"],
        room_b_cvco=room_cvcos["room-b"],
    )

    files_summary: dict[str, dict[str, Any]] = {}
    for rel_path in sorted(p.relative_to(data_p).as_posix() for p in data_p.rglob("*") if p.is_file()):
        fp = data_p / rel_path
        files_summary[rel_path] = {
            "size_bytes": fp.stat().st_size,
            "sha256": _sha256_file(fp),
        }

    return {
        "valid": True,
        "shared_actor": {
            "cvan_sha256": _sha256_file(player_cvan_path),
            "cvan_size_bytes": player_cvan_path.stat().st_size,
            "clips": cvan_info["clip_count"],
            "frames": cvan_info["frame_count"],
            "t3x": actor_t3x,
        },
        "rooms": room_reports,
        "peak_transition_gpu_bytes": (
            actor_t3x["gpu_texture_bytes"]
            + room_reports["room-a"]["room_gpu_texture_bytes"]
            + room_reports["room-b"]["room_gpu_texture_bytes"]
        ),
        "fixture_validation": fixture_val,
        "files": files_summary,
    }
