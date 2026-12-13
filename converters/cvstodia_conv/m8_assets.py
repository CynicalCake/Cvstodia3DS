"""M8 original three-room art, two-actor atlas sources, reproducible packager, and PC reference register."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageDraw

from .m2_room import convert_m2_room, run_tex3ds_atlas
from .m3_clips import CVAN_M4_POSES
from .m3_collision import convert_m3_collision
from .m5_artpack import LOOP_TRUE_POSES, _draw_rect, _save_png, _write_single_pose_clip
from .m7_local import ENEMY_TARGET_POSES, PLAYER_ALL_POSES, pack_local_cvan
from .m8_zone import serialize_zone_txt, validate_zone_data


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _playable_zone_spec() -> dict[str, Any]:
    return {
        "version": 1,
        "start": "atrio",
        "finish": "refugio",
        "rooms": ["atrio", "galeria", "refugio"],
        "entries": [
            {"room": "atrio", "id": "este", "x": 336.0, "y": 168.0, "facing": -1},
            {"room": "galeria", "id": "oeste", "x": 96.0, "y": 192.0, "facing": 1},
            {"room": "galeria", "id": "este", "x": 352.0, "y": 192.0, "facing": -1},
            {"room": "refugio", "id": "oeste", "x": 96.0, "y": 192.0, "facing": 1},
        ],
        "doors": [
            {"room": "atrio", "x_min": 364.0, "x_max": 388.0, "y": 168.0, "dest_room": "galeria", "dest_entry": "oeste", "condition": "free"},
            {"room": "galeria", "x_min": 36.0, "x_max": 60.0, "y": 192.0, "dest_room": "atrio", "dest_entry": "este", "condition": "free"},
            {"room": "galeria", "x_min": 384.0, "x_max": 408.0, "y": 192.0, "dest_room": "refugio", "dest_entry": "oeste", "condition": "key"},
            {"room": "refugio", "x_min": 36.0, "x_max": 60.0, "y": 192.0, "dest_room": "galeria", "dest_entry": "este", "condition": "free"},
        ],
        "enemies": [
            {"room": "galeria", "id": "vigia", "x": 224.0, "y": 192.0, "facing": -1},
        ],
        "items": [
            {"room": "atrio", "id": "vial_1", "kind": "tonic", "x": 120.0, "y": 192.0, "condition": "always"},
            {"room": "galeria", "id": "llave_1", "kind": "key", "x": 272.0, "y": 192.0, "condition": "after_clear"},
        ],
    }


def _room_definitions() -> dict[str, dict[str, Any]]:
    return {
        "atrio": {
            "title": "Atrio de las Cenizas",
            "origin": (-112.0, -24.0),
            "ref_camera": [208.0, 156.0],
            "camera_bounds": [208.0, 156.0, 208.0, 156.0],
            "collision": {
                "name": "M8_Atrio_Cenizas",
                "spawn": [64.0, 192.0],
                "body_size_px": [16.0, 32.0],
                "shapes": [
                    {"type": 0, "x0": 0.0, "y0": 192.0, "x1": 416.0, "y1": 224.0, "label": "solid_floor"},
                    {"type": 0, "x0": -16.0, "y0": 64.0, "x1": 0.0, "y1": 224.0, "label": "solid_left_wall"},
                    {"type": 0, "x0": 416.0, "y0": 64.0, "x1": 432.0, "y1": 224.0, "label": "solid_right_wall"},
                    {"type": 1, "x0": 152.0, "y0": 144.0, "x1": 240.0, "y1": 144.0, "label": "tutorial_ledge"},
                    {"type": 2, "x0": 272.0, "y0": 192.0, "x1": 320.0, "y1": 168.0, "label": "east_ramp"},
                    {"type": 0, "x0": 320.0, "y0": 168.0, "x1": 416.0, "y1": 224.0, "label": "east_landing"},
                ],
            },
        },
        "galeria": {
            "title": "Galeria de la Vigia",
            "origin": (-96.0, -24.0),
            "ref_camera": [224.0, 156.0],
            "camera_bounds": [224.0, 156.0, 224.0, 156.0],
            "collision": {
                "name": "M8_Galeria_Vigia",
                "spawn": [96.0, 192.0],
                "body_size_px": [16.0, 32.0],
                "shapes": [
                    {"type": 0, "x0": 0.0, "y0": 192.0, "x1": 448.0, "y1": 224.0, "label": "solid_floor"},
                    {"type": 0, "x0": -16.0, "y0": 64.0, "x1": 0.0, "y1": 224.0, "label": "solid_left_wall"},
                    {"type": 0, "x0": 448.0, "y0": 64.0, "x1": 464.0, "y1": 224.0, "label": "solid_right_wall"},
                    {"type": 1, "x0": 160.0, "y0": 136.0, "x1": 288.0, "y1": 136.0, "label": "upper_catwalk"},
                ],
            },
        },
        "refugio": {
            "title": "Refugio del Alba",
            "origin": (-160.0, -24.0),
            "ref_camera": [160.0, 156.0],
            "camera_bounds": [160.0, 156.0, 160.0, 156.0],
            "collision": {
                "name": "M8_Refugio_Alba",
                "spawn": [96.0, 192.0],
                "body_size_px": [16.0, 32.0],
                "shapes": [
                    {"type": 0, "x0": 0.0, "y0": 192.0, "x1": 320.0, "y1": 224.0, "label": "solid_floor"},
                    {"type": 0, "x0": -16.0, "y0": 64.0, "x1": 0.0, "y1": 224.0, "label": "solid_left_wall"},
                    {"type": 0, "x0": 320.0, "y0": 64.0, "x1": 336.0, "y1": 224.0, "label": "solid_right_wall"},
                    {"type": 2, "x0": 176.0, "y0": 192.0, "x1": 208.0, "y1": 176.0, "label": "sanctuary_ramp"},
                    {"type": 0, "x0": 208.0, "y0": 176.0, "x1": 304.0, "y1": 224.0, "label": "sanctuary_dais"},
                ],
            },
        },
    }


def _draw_doorway(
    draw: ImageDraw.ImageDraw,
    x0: int,
    x1: int,
    floor_y: int,
    *,
    frame_color: tuple[int, int, int, int],
    trim_color: tuple[int, int, int, int],
    inner_color: tuple[int, int, int, int],
    chevron_color: tuple[int, int, int, int],
    locked: bool = False,
) -> None:
    cx = (x0 + x1) // 2
    _draw_rect(draw, x0 - 6, floor_y - 52, x1 + 6, floor_y, frame_color)
    draw.polygon(((x0 - 6, floor_y - 52), (cx, floor_y - 66), (x1 + 6, floor_y - 52)), fill=trim_color)
    _draw_rect(draw, x0, floor_y - 46, x1, floor_y, (16, 14, 18, 255))
    draw.polygon(((x0, floor_y - 46), (cx, floor_y - 58), (x1, floor_y - 46)), fill=(16, 14, 18, 255))
    _draw_rect(draw, x0 + 3, floor_y - 42, x1 - 3, floor_y - 3, inner_color)
    if locked:
        # Gold keyhole seal bar across portal
        _draw_rect(draw, x0, floor_y - 26, x1, floor_y - 22, (216, 166, 68, 255))
        _draw_rect(draw, cx - 3, floor_y - 29, cx + 3, floor_y - 19, (244, 206, 108, 255))
        _draw_rect(draw, cx - 1, floor_y - 26, cx + 1, floor_y - 21, (36, 22, 18, 255))
    _draw_rect(draw, x0, floor_y - 3, x1, floor_y + 1, trim_color)
    # Upward chevron above doorway
    top_y = floor_y - 78
    draw.polygon(((cx, top_y), (cx - 5, top_y + 5), (cx + 5, top_y + 5)), fill=chevron_color)
    _draw_rect(draw, cx - 2, top_y + 5, cx + 2, top_y + 10, chevron_color)


def _render_atrio_image() -> Image.Image:
    """Room 1 ('Atrio de las Cenizas', 640x360, origin (-112, -24)): indigo-obsidian & sandstone."""
    im = Image.new("RGBA", (640, 360), (14, 16, 26, 255))
    draw = ImageDraw.Draw(im)
    ox, oy = 112, 24

    # Indigo night sky/vault gradient inside playable span (0..416 -> img 112..528)
    for row in range(0, 216, 4):
        t = row / 216.0
        _draw_rect(draw, 96, row, 544, row + 4, (int(20 + 14 * (1 - t)), int(22 + 16 * (1 - t)), int(42 + 24 * (1 - t)), 255))
    for y in range(36, 216, 22):
        draw.line((112, y, 527, y), fill=(36, 40, 62, 255), width=1)
        for x in range(128 + ((y // 22) % 2) * 24, 524, 48):
            draw.line((x, y, x, min(215, y + 21)), fill=(36, 40, 62, 255), width=1)

    # Tall sandstone blind arches + candle sconces
    for ax in (164, 288, 398):
        _draw_rect(draw, ax - 20, 72, ax + 20, 216, (44, 44, 62, 255))
        draw.polygon(((ax - 20, 72), (ax, 46), (ax + 20, 72)), fill=(44, 44, 62, 255))
        _draw_rect(draw, ax - 13, 78, ax + 13, 216, (22, 24, 38, 255))
        draw.polygon(((ax - 13, 78), (ax, 54), (ax + 13, 78)), fill=(64, 78, 114, 255))
        _draw_rect(draw, ax - 3, 128, ax + 3, 134, (242, 186, 92, 255))
        _draw_rect(draw, ax - 1, 122, ax + 1, 128, (255, 238, 176, 255))

    # Small sandstone vial altar marker behind (120, 192) -> img (232, 216)
    vx, vy = 120 + ox, 192 + oy
    _draw_rect(draw, vx - 12, vy - 18, vx + 12, vy, (86, 78, 76, 255))
    _draw_rect(draw, vx - 14, vy - 20, vx + 14, vy - 17, (176, 152, 112, 255))

    # One-way tutorial ledge: X=152..240, Y=144 -> img 264..352, 168
    _draw_rect(draw, 152 + ox, 144 + oy, 240 + ox, 152 + oy, (112, 92, 74, 255))
    _draw_rect(draw, 152 + ox, 144 + oy, 240 + ox, 147 + oy, (214, 182, 118, 255))
    draw.line((158 + ox, 152 + oy, 168 + ox, 162 + oy), fill=(86, 68, 56, 255), width=3)
    draw.line((234 + ox, 152 + oy, 224 + ox, 162 + oy), fill=(86, 68, 56, 255), width=3)

    # East ramp (272,192)->(320,168) + landing (320..416, 168..224)
    draw.polygon(
        ((272 + ox, 192 + oy), (320 + ox, 168 + oy), (416 + ox, 168 + oy), (416 + ox, 248), (272 + ox, 248)),
        fill=(78, 72, 78, 255),
    )
    draw.line((272 + ox, 192 + oy, 320 + ox, 168 + oy), fill=(208, 174, 112, 255), width=2)
    draw.line((320 + ox, 168 + oy, 416 + ox, 168 + oy), fill=(208, 174, 112, 255), width=2)

    # Door A -> galeria: X=364..388, Y=168 -> img 476..500, 192
    _draw_doorway(
        draw,
        364 + ox,
        388 + ox,
        168 + oy,
        frame_color=(88, 76, 76, 255),
        trim_color=(214, 164, 82, 255),
        inner_color=(112, 46, 56, 255),
        chevron_color=(255, 224, 136, 255),
    )

    # Main floor X=0..416, Y=192..224 -> img 112..528, 216..248
    _draw_rect(draw, ox, 192 + oy, 416 + ox, 224 + oy, (68, 64, 74, 255))
    _draw_rect(draw, ox, 192 + oy, 416 + ox, 195 + oy, (176, 162, 138, 255))
    for fx in range(ox + 8, 416 + ox - 8, 24):
        draw.line((fx, 195 + oy, fx, 223 + oy), fill=(46, 44, 54, 255), width=1)
        _draw_rect(draw, fx + 4, 202 + oy, fx + 18, 214 + oy, (86, 82, 92, 255))

    # Vaulted under-floor
    _draw_rect(draw, 96, 248, 544, 360, (16, 18, 28, 255))
    for ax in range(124, 496, 56):
        _draw_rect(draw, ax, 248, ax + 14, 336, (34, 36, 52, 255))
        draw.arc((ax + 14, 248, ax + 56, 292), 180, 360, fill=(58, 62, 86, 255), width=3)

    # Walls X=-16..0 and X=416..432
    for wx in (-16 + ox, 416 + ox):
        _draw_rect(draw, wx, 64 + oy, wx + 16, 224 + oy, (78, 72, 82, 255))
        _draw_rect(draw, wx + 2, 68 + oy, wx + 14, 220 + oy, (112, 104, 114, 255))
    return im


def _render_galeria_image() -> Image.Image:
    """Room 2 ('Galeria de la Vigia', 640x360, origin (-96, -24)): crimson-charcoal & amber."""
    im = Image.new("RGBA", (640, 360), (18, 12, 16, 255))
    draw = ImageDraw.Draw(im)
    ox, oy = 96, 24

    for row in range(0, 216, 4):
        t = row / 216.0
        _draw_rect(draw, 80, row, 560, row + 4, (int(34 + 24 * (1 - t)), int(16 + 10 * (1 - t)), int(22 + 10 * (1 - t)), 255))
    for y in range(32, 216, 22):
        draw.line((96, y, 543, y), fill=(52, 28, 34, 255), width=1)
        for x in range(112 + ((y // 22) % 2) * 28, 540, 56):
            draw.line((x, y, x, min(215, y + 21)), fill=(52, 28, 34, 255), width=1)

    # Crimson stained clerestory windows + wrought iron pillars
    for wx in (198, 320, 442):
        _draw_rect(draw, wx - 18, 58, wx + 18, 134, (64, 34, 40, 255))
        draw.polygon(((wx - 18, 58), (wx, 34), (wx + 18, 58)), fill=(64, 34, 40, 255))
        _draw_rect(draw, wx - 10, 64, wx + 10, 128, (164, 62, 42, 255))
        draw.polygon(((wx - 10, 64), (wx, 44), (wx + 10, 64)), fill=(228, 126, 56, 255))
        draw.line((wx, 46, wx, 128), fill=(36, 20, 24, 255), width=2)

    # Upper catwalk X=160..288, Y=136 -> img 256..384, 160
    _draw_rect(draw, 160 + ox, 136 + oy, 288 + ox, 144 + oy, (96, 58, 48, 255))
    _draw_rect(draw, 160 + ox, 136 + oy, 288 + ox, 139 + oy, (218, 152, 78, 255))

    # Key drop dais behind (272, 192) -> img (368, 216)
    _draw_rect(draw, 272 + ox - 10, 192 + oy - 12, 272 + ox + 10, 192 + oy, (94, 70, 54, 255))
    _draw_rect(draw, 272 + ox - 12, 192 + oy - 14, 272 + ox + 12, 192 + oy - 11, (206, 158, 72, 255))

    # West free door -> atrio: X=36..60, Y=192 -> img 132..156, 216
    _draw_doorway(
        draw,
        36 + ox,
        60 + ox,
        192 + oy,
        frame_color=(82, 54, 54, 255),
        trim_color=(168, 174, 196, 255),
        inner_color=(52, 68, 108, 255),
        chevron_color=(196, 214, 248, 255),
    )
    # East key-locked door -> refugio: X=384..408, Y=192 -> img 480..504, 216
    _draw_doorway(
        draw,
        384 + ox,
        408 + ox,
        192 + oy,
        frame_color=(96, 62, 54, 255),
        trim_color=(238, 184, 78, 255),
        inner_color=(62, 144, 132, 255),
        chevron_color=(255, 228, 128, 255),
        locked=True,
    )

    # Main floor X=0..448, Y=192..224 -> img 96..544, 216..248
    _draw_rect(draw, ox, 192 + oy, 448 + ox, 224 + oy, (72, 46, 50, 255))
    _draw_rect(draw, ox, 192 + oy, 448 + ox, 195 + oy, (192, 134, 92, 255))
    for fx in range(ox + 8, 448 + ox - 8, 24):
        draw.line((fx, 195 + oy, fx, 223 + oy), fill=(48, 30, 34, 255), width=1)
        _draw_rect(draw, fx + 4, 202 + oy, fx + 18, 214 + oy, (92, 58, 60, 255))

    _draw_rect(draw, 80, 248, 560, 360, (20, 12, 16, 255))
    for ax in range(112, 520, 56):
        _draw_rect(draw, ax, 248, ax + 14, 336, (44, 26, 30, 255))
        draw.arc((ax + 14, 248, ax + 56, 292), 180, 360, fill=(76, 46, 48, 255), width=3)

    for wx in (-16 + ox, 448 + ox):
        _draw_rect(draw, wx, 64 + oy, wx + 16, 224 + oy, (86, 54, 54, 255))
        _draw_rect(draw, wx + 2, 68 + oy, wx + 14, 220 + oy, (118, 78, 72, 255))
    return im


def _render_refugio_image() -> Image.Image:
    """Room 3 ('Refugio del Alba', 640x360, origin (-160, -24)): marble & moonlit teal-gold."""
    im = Image.new("RGBA", (640, 360), (14, 22, 26, 255))
    draw = ImageDraw.Draw(im)
    ox, oy = 160, 24

    for row in range(0, 216, 4):
        t = row / 216.0
        _draw_rect(draw, 144, row, 496, row + 4, (int(34 + 20 * (1 - t)), int(54 + 28 * (1 - t)), int(58 + 26 * (1 - t)), 255))
    for y in range(28, 216, 22):
        draw.line((160, y, 479, y), fill=(78, 108, 108, 255), width=1)

    # Grand golden rose window above sanctuary dais (center img_x=416)
    rx, ry = 416, 98
    draw.ellipse((rx - 32, ry - 32, rx + 32, ry + 32), fill=(72, 104, 106, 255), outline=(228, 188, 96, 255), width=2)
    draw.ellipse((rx - 22, ry - 22, rx + 22, ry + 22), fill=(116, 206, 188, 255))
    draw.ellipse((rx - 10, ry - 10, rx + 10, ry + 10), fill=(255, 236, 152, 255))

    # Sanctuary ramp (176,192)->(208,176) + dais (208..304, 176..224)
    draw.polygon(
        ((176 + ox, 192 + oy), (208 + ox, 176 + oy), (304 + ox, 176 + oy), (304 + ox, 248), (176 + ox, 248)),
        fill=(124, 144, 142, 255),
    )
    draw.line((176 + ox, 192 + oy, 208 + ox, 176 + oy), fill=(238, 196, 102, 255), width=2)
    draw.line((208 + ox, 176 + oy, 304 + ox, 176 + oy), fill=(238, 196, 102, 255), width=2)
    # Golden reliquary monument on dais
    _draw_rect(draw, 252 + ox, 134 + oy, 276 + ox, 176 + oy, (206, 166, 78, 255))
    _draw_rect(draw, 258 + ox, 140 + oy, 270 + ox, 158 + oy, (148, 238, 214, 255))

    # Return door -> galeria: X=36..60, Y=192 -> img 196..220, 216
    _draw_doorway(
        draw,
        36 + ox,
        60 + ox,
        192 + oy,
        frame_color=(98, 128, 128, 255),
        trim_color=(226, 164, 92, 255),
        inner_color=(162, 72, 52, 255),
        chevron_color=(255, 224, 148, 255),
    )

    # Floor X=0..320, Y=192..224 -> img 160..480, 216..248
    _draw_rect(draw, ox, 192 + oy, 320 + ox, 224 + oy, (104, 124, 124, 255))
    _draw_rect(draw, ox, 192 + oy, 320 + ox, 195 + oy, (204, 222, 214, 255))
    for fx in range(ox + 8, 320 + ox - 8, 24):
        draw.line((fx, 195 + oy, fx, 223 + oy), fill=(76, 94, 96, 255), width=1)

    _draw_rect(draw, 144, 248, 496, 360, (18, 28, 32, 255))
    for ax in range(172, 430, 56):
        _draw_rect(draw, ax, 248, ax + 14, 336, (44, 62, 66, 255))
        draw.arc((ax + 14, 248, ax + 56, 292), 180, 360, fill=(84, 114, 114, 255), width=3)

    for wx in (-16 + ox, 320 + ox):
        _draw_rect(draw, wx, 64 + oy, wx + 16, 224 + oy, (108, 132, 132, 255))
        _draw_rect(draw, wx + 2, 68 + oy, wx + 14, 220 + oy, (148, 174, 170, 255))
    return im


def _render_warden_player_base(
    draw: ImageDraw.ImageDraw,
    px: int,
    py: int,
    *,
    bob: int = 0,
    stride: int = 0,
    lean: int = 0,
) -> None:
    """Original M8 player ('Custodio de Ceniza y Acero') anchored at (px, py)."""
    cx = px + lean
    top_y = py - 32 + bob
    # Bone-white mantle behind
    _draw_rect(draw, cx - 11, top_y + 9, cx - 3, py - 4, (176, 172, 164, 255))
    _draw_rect(draw, cx - 8, top_y + 10, cx + 1, py - 6, (224, 220, 210, 255))
    # Greaves anchored at py
    _draw_rect(draw, cx - 5 + stride, py - 8, cx - 1 + stride, py, (56, 64, 82, 255))
    _draw_rect(draw, cx + 1 - stride, py - 8, cx + 5 - stride, py, (78, 88, 110, 255))
    _draw_rect(draw, cx - 6 + stride, py - 2, cx - 1 + stride, py, (188, 152, 78, 255))
    _draw_rect(draw, cx + 1 - stride, py - 2, cx + 6 - stride, py, (188, 152, 78, 255))
    # Midnight-cobalt surcoat & brass belt
    _draw_rect(draw, cx - 5, top_y + 10, cx + 6, py - 7, (42, 64, 114, 255))
    _draw_rect(draw, cx - 6, py - 11, cx + 6, py - 8, (222, 178, 86, 255))
    # Tarnished silver helm + halo crest + bright cyan visor
    _draw_rect(draw, cx - 4, top_y + 3, cx + 5, top_y + 11, (164, 176, 190, 255))
    _draw_rect(draw, cx - 2, top_y, cx + 3, top_y + 4, (206, 216, 228, 255))
    _draw_rect(draw, cx - 6, top_y + 2, cx + 6, top_y + 3, (236, 188, 84, 255))
    _draw_rect(draw, cx + 1, top_y + 6, cx + 6, top_y + 8, (124, 244, 255, 255))


def _render_m8_player_clip(pose: str) -> tuple[list[int], list[tuple[Image.Image, tuple[float, float]]]]:
    w, h = 72, 52
    px, py = 24, 48

    def _new() -> tuple[Image.Image, ImageDraw.ImageDraw]:
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        return im, ImageDraw.Draw(im)

    if pose == "idle":
        frames = []
        for idx, bob in enumerate((0, 1, 2, 1)):
            im, draw = _new()
            _render_warden_player_base(draw, px, py, bob=bob)
            _draw_rect(draw, px + 4, py - 15 + bob, px + 11, py - 12 + bob, (222, 178, 86, 255))
            _draw_rect(draw, px - 12, py - 13 + bob, px + 5, py - 11 + bob, (198, 224, 242, 255))
            frames.append((im, (float(px), float(py))))
        return [180_000, 180_000, 180_000, 180_000], frames

    if pose == "run":
        frames = []
        for bob, stride in ((0, -4), (1, -2), (2, 1), (0, 4), (1, 2), (2, -1)):
            im, draw = _new()
            _render_warden_player_base(draw, px, py, bob=bob, stride=stride, lean=1)
            _draw_rect(draw, px - 16, py - 24 + bob, px - 6, py - 19 + bob, (214, 212, 202, 255))
            _draw_rect(draw, px - 13, py - 15 + bob, px + 4, py - 13 + bob, (198, 224, 242, 255))
            frames.append((im, (float(px), float(py))))
        return [80_000] * 6, frames

    if pose == "jump":
        frames = []
        for lift, stride in ((1, 1), (3, 2), (5, 3)):
            im, draw = _new()
            _render_warden_player_base(draw, px, py - lift, stride=stride)
            _draw_rect(draw, px + 6, py - 24 - lift, px + 9, py - 10 - lift, (218, 242, 255, 255))
            frames.append((im, (float(px), float(py))))
        return [70_000, 80_000, 90_000], frames

    if pose == "fall":
        frames = []
        for flutter, stride in ((0, -2), (2, -1), (-1, -2)):
            im, draw = _new()
            _render_warden_player_base(draw, px, py - 2, stride=stride)
            _draw_rect(draw, px - 14 + flutter, py - 32, px - 4, py - 18, (224, 220, 210, 255))
            frames.append((im, (float(px), float(py))))
        return [70_000, 70_000, 70_000], frames

    if pose == "dash":
        frames = []
        for idx, (trail, lift) in enumerate(((16, 0), (18, 0), (14, 1), (9, 2))):
            im, draw = _new()
            top = py - 14 - lift
            _draw_rect(draw, px - trail, top + 2, px - 4, py - 2, (196, 194, 186, 200))
            _draw_rect(draw, px - 8, top, px + 9, py - 2, (42, 64, 114, 255))
            _draw_rect(draw, px + 2, top - 2, px + 11, top + 6, (164, 176, 190, 255))
            _draw_rect(draw, px + 6, top + 1, px + 12, top + 3, (124, 244, 255, 255))
            _draw_rect(draw, px + 9, top + 6, px + 20 - idx, top + 8, (218, 242, 255, 255))
            _draw_rect(draw, px - 7, py - 3, px + 10, py, (56, 64, 82, 255))
            frames.append((im, (float(px), float(py))))
        return [60_000, 60_000, 70_000, 70_000], frames

    if pose == "windup":
        frames = []
        for lean, tip_y in ((-1, py - 35), (-3, py - 42)):
            im, draw = _new()
            _render_warden_player_base(draw, px, py, lean=lean)
            draw.line((px, py - 19, px - 12 + lean, tip_y), fill=(222, 178, 86, 255), width=3)
            draw.line((px - 9 + lean, tip_y + 3, px - 14 + lean, tip_y - 4), fill=(224, 248, 255, 255), width=2)
            _draw_rect(draw, px - 15 + lean, tip_y - 5, px - 10 + lean, tip_y, (132, 246, 255, 255))
            frames.append((im, (float(px), float(py))))
        return [33_333, 33_334], frames

    if pose == "active":
        # Bright sweeping greatsword arc strictly filling hitbox [8, -30, 44, -6] relative to (px, py)
        frames = []
        arcs = (
            ((px + 8, py - 29), (px + 34, py - 30), (px + 44, py - 20), (px + 34, py - 12), (px + 8, py - 15)),
            ((px + 8, py - 26), (px + 38, py - 28), (px + 44, py - 17), (px + 36, py - 6), (px + 8, py - 8)),
            ((px + 10, py - 20), (px + 36, py - 20), (px + 43, py - 10), (px + 28, py - 6), (px + 10, py - 9)),
        )
        for idx, outer in enumerate(arcs):
            im, draw = _new()
            _render_warden_player_base(draw, px, py, lean=2, stride=2)
            draw.polygon(outer, fill=(96, 212, 238, 255))
            inner = tuple((x - 1 if i in (1, 2) else x + 1, y + 2 if i in (0, 1) else y - 2) for i, (x, y) in enumerate(outer))
            draw.polygon(inner, fill=(248, 252, 232, 255))
            _draw_rect(draw, px + 39, py - 22 + idx * 4, px + 43, py - 18 + idx * 4, (255, 232, 136, 255))
            frames.append((im, (float(px), float(py))))
        return [33_333, 33_333, 33_334], frames

    if pose == "recovery":
        frames = []
        for bx, by, lean in ((px + 27, py - 8, 2), (px + 19, py - 11, 1), (px + 11, py - 13, 0)):
            im, draw = _new()
            _render_warden_player_base(draw, px, py, lean=lean)
            draw.line((px + 4, py - 16, bx, by), fill=(198, 224, 242, 255), width=2)
            _draw_rect(draw, px + 3, py - 17, px + 7, py - 14, (222, 178, 86, 255))
            frames.append((im, (float(px), float(py))))
        return [55_556, 55_556, 55_555], frames

    if pose == "down":
        im, draw = _new()
        _draw_rect(draw, px - 14, py - 8, px + 10, py, (42, 64, 114, 255))
        _draw_rect(draw, px - 10, py - 11, px + 2, py - 3, (224, 220, 210, 255))
        _draw_rect(draw, px + 2, py - 10, px + 10, py - 2, (164, 176, 190, 255))
        _draw_rect(draw, px - 16, py - 3, px + 14, py, (56, 64, 82, 255))
        return [100_000], [(im, (float(px), float(py)))]

    raise ValueError(f"Unsupported player pose {pose!r}")


def _render_m8_enemy_clip(pose: str) -> tuple[list[int], list[tuple[Image.Image, tuple[float, float]]]]:
    """Original M8 enemy ('Vigia de Hierro y Brasa', 88x56, feet (32, 50)): 6 poses, 18 frames."""
    w, h = 88, 56
    px, py = 32, 50

    def _draw_vigia(draw: ImageDraw.ImageDraw, *, ox: int = 0, oy: int = 0, core: tuple[int, int, int, int], flash: bool = False) -> None:
        iron = (242, 232, 214, 255) if flash else (74, 78, 92, 255)
        brass = (255, 244, 216, 255) if flash else (192, 146, 74, 255)
        # Sabatons & greaves
        _draw_rect(draw, px - 11 + ox, py - 6, px + 11 + ox, py, (48, 50, 58, 255))
        # Armored torso
        _draw_rect(draw, px - 10 + ox, py - 27 + oy, px + 10 + ox, py - 6, iron)
        _draw_rect(draw, px - 12 + ox, py - 29 + oy, px + 12 + ox, py - 23 + oy, brass)
        # Horned iron helm
        _draw_rect(draw, px - 7 + ox, py - 38 + oy, px + 7 + ox, py - 29 + oy, iron)
        _draw_rect(draw, px - 10 + ox, py - 41 + oy, px - 5 + ox, py - 36 + oy, brass)
        _draw_rect(draw, px + 5 + ox, py - 41 + oy, px + 10 + ox, py - 36 + oy, brass)
        # Furnace visor facing +X
        _draw_rect(draw, px + 1 + ox, py - 24 + oy, px + 10 + ox, py - 14 + oy, (26, 20, 24, 255))
        _draw_rect(draw, px + 3 + ox, py - 22 + oy, px + 9 + ox, py - 16 + oy, core)

    if pose == "target_idle":
        frames = []
        for idx, core in enumerate(((106, 212, 182, 255), (138, 236, 206, 255))):
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)
            _draw_vigia(draw, oy=idx % 2, core=core)
            # Upright halberd shaft
            _draw_rect(draw, px + 10, py - 38, px + 12, py, (148, 124, 92, 255))
            _draw_rect(draw, px + 9, py - 42, px + 15, py - 34, (196, 204, 216, 255))
            frames.append((im, (float(px), float(py))))
        return [250_000, 250_000], frames

    if pose == "target_windup":
        frames = []
        for idx, lift in enumerate((4, 5, 6, 8, 9, 10)):
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)
            ox = -(idx // 3)
            core = (255, 236, 134, 255) if idx % 2 else (246, 148, 46, 255)
            _draw_vigia(draw, ox=ox, core=core)
            # High raised glowing halberd head clearly above py-41 horns from frame 0
            hy = py - 39 - lift
            _draw_rect(draw, px - 5 + ox, hy - 1, px + 12 + ox, hy + 11, (44, 24, 22, 255))
            _draw_rect(draw, px - 4 + ox, hy, px + 11 + ox, hy + 10, (226, 142, 58, 255))
            _draw_rect(draw, px - 2 + ox, hy + 2, px + 9 + ox, hy + 8, core)
            # Alternating floor telegraph markers across [0, +48]
            for mi, gx in enumerate(range(px + 4 + (idx % 2) * 3, px + 48, 8)):
                ember = (255, 234, 132, 255) if (mi + idx) % 2 == 0 else (238, 82, 40, 255)
                _draw_rect(draw, gx, py - 4, gx + 4, py, ember)
            frames.append((im, (float(px), float(py))))
        return [66_667, 66_667, 66_667, 66_667, 66_666, 66_666], frames

    if pose == "target_active":
        # Fiery halberd cleave filling [0, -32, 48, -4] relative to (px, py)
        frames = []
        sweeps = (
            ((px + 2, py - 31), (px + 26, py - 32), (px + 48, py - 24), (px + 42, py - 12), (px + 10, py - 15)),
            ((px + 2, py - 26), (px + 24, py - 32), (px + 48, py - 20), (px + 45, py - 4), (px + 12, py - 6)),
            ((px + 4, py - 18), (px + 28, py - 22), (px + 47, py - 10), (px + 40, py - 4), (px + 10, py - 5)),
        )
        for outer in sweeps:
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)
            draw.polygon(outer, fill=(228, 78, 38, 255))
            inner = tuple((x - 1 if i in (1, 2) else x + 2, y + 2 if i in (0, 1) else y - 2) for i, (x, y) in enumerate(outer))
            draw.polygon(inner, fill=(255, 224, 122, 255))
            _draw_vigia(draw, ox=1, core=(255, 238, 152, 255))
            frames.append((im, (float(px), float(py))))
        return [44_444, 44_444, 44_445], frames

    if pose == "target_recovery":
        frames = []
        for idx in range(4):
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)
            _draw_vigia(draw, core=(140, 134, 150, 255) if idx < 2 else (112, 168, 156, 255))
            mx = px + 23 - idx * 4
            _draw_rect(draw, mx - 10, py - 12 - idx * 2, mx, py - 2 - idx * 2, (152, 114, 68, 255))
            frames.append((im, (float(px), float(py))))
        return [66_667, 66_667, 66_667, 66_666], frames

    if pose == "target_hit":
        frames = []
        for idx, (ox, flash) in enumerate(((-3, True), (-1, False))):
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)
            _draw_vigia(draw, ox=ox, core=(255, 250, 228, 255) if flash else (246, 194, 128, 255), flash=flash)
            _draw_rect(draw, px - 16, py - 28 + idx * 4, px - 12, py - 24 + idx * 4, (255, 236, 178, 255))
            _draw_rect(draw, px + 12, py - 32 + idx * 3, px + 15, py - 29 + idx * 3, (255, 236, 178, 255))
            frames.append((im, (float(px), float(py))))
        return [50_000, 50_000], frames

    if pose == "target_down":
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(im)
        _draw_rect(draw, px - 14, py - 6, px + 14, py, (48, 50, 58, 255))
        _draw_rect(draw, px - 10, py - 12, px + 5, py - 5, (74, 78, 92, 255))
        _draw_rect(draw, px + 5, py - 9, px + 16, py - 3, (192, 146, 74, 255))
        _draw_rect(draw, px - 4, py - 14, px + 3, py - 9, (96, 84, 74, 255))
        return [100_000], [(im, (float(px), float(py)))]

    raise ValueError(f"Unsupported enemy pose {pose!r}")


def _render_actor_review_sheet(
    clips_dir: Path,
    poses_to_show: list[tuple[str, int]],
    hitbox_rel_right: list[float],
    out_path: Path,
) -> str:
    cell_w, cell_h = 120, 76
    sheet = Image.new("RGBA", (cell_w * len(poses_to_show), cell_h * 2), (20, 18, 26, 255))
    sdraw = ImageDraw.Draw(sheet)

    for col, (pose, fidx) in enumerate(poses_to_show):
        clip_p = clips_dir / pose / "clip_manifest.json"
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
            base_x = col * cell_w + 54
            base_y = row * cell_h + 62
            sdraw.line((col * cell_w + 4, base_y, (col + 1) * cell_w - 4, base_y), fill=(80, 76, 94, 255))
            sdraw.line((base_x, base_y - 50, base_x, base_y + 6), fill=(80, 76, 94, 255))
            if facing == 1:
                draw_im = cropped
                draw_x = int(round(base_x + ox))
            else:
                draw_im = cropped.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                draw_x = int(round(base_x - ox - cw))
            draw_y = int(round(base_y + oy))
            sheet.paste(draw_im, (draw_x, draw_y), draw_im)

            if pose in ("active", "target_active"):
                rx0, ry0, rx1, ry1 = hitbox_rel_right
                if facing == 1:
                    hx0, hx1 = base_x + rx0, base_x + rx1
                else:
                    hx0, hx1 = base_x - rx1, base_x - rx0
                sdraw.rectangle((hx0, base_y + ry0, hx1 - 1, base_y + ry1 - 1), outline=(120, 255, 160, 255), width=1)

    _save_png(sheet, out_path)
    return str(out_path)


def _render_room_preview(
    room_im: Image.Image,
    room_id: str,
    spec: dict[str, Any],
    zone: dict[str, Any],
    out_path: Path,
) -> str:
    im = room_im.copy()
    draw = ImageDraw.Draw(im)
    ox = -int(spec["origin"][0])
    oy = -int(spec["origin"][1])

    for d in zone["doors"]:
        if d["room"] == room_id:
            draw.rectangle((d["x_min"] + ox, d["y"] + oy - 56, d["x_max"] + ox - 1, d["y"] + oy), outline=(120, 255, 180, 255))
    for it in zone["items"]:
        if it["room"] == room_id:
            ix, iy = int(it["x"]) + ox, int(it["y"]) + oy
            draw.rectangle((ix - 5, iy - 12, ix + 5, iy), outline=(255, 224, 110, 255))
    for en in zone["enemies"]:
        if en["room"] == room_id:
            ex, ey = int(en["x"]) + ox, int(en["y"]) + oy
            draw.rectangle((ex - 12, ey - 40, ex + 12, ey), outline=(255, 110, 110, 255))
    _save_png(im, out_path)
    return str(out_path)


def generate_m8_art_sources(
    out_src_dir: str | Path,
    *,
    preview_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Generate M8 zone.txt, 3 original rooms, and 2 original actor atlases (9 player + 6 enemy poses)."""
    out_p = Path(out_src_dir)
    if out_p.exists():
        shutil.rmtree(out_p)
    out_p.mkdir(parents=True, exist_ok=True)

    zone = _playable_zone_spec()
    zone_txt = serialize_zone_txt(zone)
    (out_p / "zone.txt").write_text(zone_txt, encoding="utf-8")

    room_renderers = {
        "atrio": _render_atrio_image,
        "galeria": _render_galeria_image,
        "refugio": _render_refugio_image,
    }
    room_defs = _room_definitions()
    previews: dict[str, str] = {}
    room_images: dict[str, Image.Image] = {}

    for rid, spec in room_defs.items():
        rdir = out_p / "rooms" / rid
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "collision_manifest.json").write_text(
            json.dumps(spec["collision"], indent=2) + "\n", encoding="utf-8"
        )
        im = room_renderers[rid]()
        room_images[rid] = im
        pieces = []
        ox, oy = spec["origin"]
        for iy, y0 in enumerate((0, 180)):
            for ix, x0 in enumerate((0, 320)):
                tname = f"{rid}_q{iy}_{ix}.png"
                _save_png(im.crop((x0, y0, x0 + 320, y0 + 180)), rdir / tname)
                pieces.append({"image": tname, "x": float(x0 + ox), "y": float(y0 + oy)})
        room_manifest = {
            "schema_version": 1,
            "room_name": spec["title"],
            "ref_camera": spec["ref_camera"],
            "camera_bounds": spec["camera_bounds"],
            "layers": [{"name": f"{rid}_Main", "parallax_x": 1.0, "parallax_y": 1.0, "pieces": pieces}],
        }
        (rdir / "room_manifest.json").write_text(json.dumps(room_manifest, indent=2) + "\n", encoding="utf-8")

    player_clips = {}
    for pose in PLAYER_ALL_POSES:
        durs, frames = _render_m8_player_clip(pose)
        res = _write_single_pose_clip(
            out_p / "clips" / "player" / pose,
            pose,
            CVAN_M4_POSES[pose],
            pose in LOOP_TRUE_POSES,
            durs,
            frames,
        )
        player_clips[pose] = {
            "manifest": f"clips/player/{pose}/clip_manifest.json",
            "sheet": f"clips/player/{pose}/sheet.png",
            "frame_count": len(frames),
            "duration_us": sum(durs),
        }

    enemy_clips = {}
    for pose in ENEMY_TARGET_POSES:
        durs, frames = _render_m8_enemy_clip(pose)
        res = _write_single_pose_clip(
            out_p / "clips" / "enemy" / pose,
            pose,
            CVAN_M4_POSES[pose],
            pose in LOOP_TRUE_POSES,
            durs,
            frames,
        )
        enemy_clips[pose] = {
            "manifest": f"clips/enemy/{pose}/clip_manifest.json",
            "sheet": f"clips/enemy/{pose}/sheet.png",
            "frame_count": len(frames),
            "duration_us": sum(durs),
        }

    if preview_dir is not None:
        prev_p = Path(preview_dir)
        prev_p.mkdir(parents=True, exist_ok=True)
        for rid, im in room_images.items():
            previews[rid] = _render_room_preview(im, rid, room_defs[rid], zone, prev_p / f"{rid}_preview.png")
        previews["player_attack"] = _render_actor_review_sheet(
            out_p / "clips" / "player",
            [("idle", 0), ("run", 1), ("windup", 1), ("active", 1), ("recovery", 1), ("down", 0)],
            [8.0, -30.0, 44.0, -6.0],
            prev_p / "player_attack_review.png",
        )
        previews["enemy_combat"] = _render_actor_review_sheet(
            out_p / "clips" / "enemy",
            [("target_idle", 0), ("target_windup", 0), ("target_windup", 4), ("target_active", 1), ("target_hit", 0), ("target_down", 0)],
            [0.0, -32.0, 48.0, -4.0],
            prev_p / "enemy_combat_review.png",
        )

    return {
        "src_dir": str(out_p),
        "zone_txt": str(out_p / "zone.txt"),
        "rooms": list(room_defs.keys()),
        "player_clips": player_clips,
        "enemy_clips": enemy_clips,
        "player_total_frames": sum(v["frame_count"] for v in player_clips.values()),
        "enemy_total_frames": sum(v["frame_count"] for v in enemy_clips.values()),
        "previews": previews,
    }


def pack_m8_zone(
    src_dir: str | Path,
    out_data_dir: str | Path,
    *,
    tex3ds_atlas_runner: Callable[[list[Path], Path, Path], dict[str, int]] | None = None,
    wsl_distro: str = "Ubuntu",
) -> dict[str, Any]:
    """Convert M8 source rooms, zone.txt, player clips, and enemy clips into reproducible data/."""
    src_p = Path(src_dir).resolve()
    out_p = Path(out_data_dir)
    if out_p.exists():
        shutil.rmtree(out_p)
    out_p.mkdir(parents=True, exist_ok=True)
    runner = (
        tex3ds_atlas_runner
        if tex3ds_atlas_runner is not None
        else (lambda pngs, t3x, hdr: run_tex3ds_atlas(pngs, t3x, hdr, wsl_distro=wsl_distro))
    )

    shutil.copyfile(src_p / "zone.txt", out_p / "zone.txt")

    rooms_root = src_p / "rooms"
    for rdir in sorted((p for p in rooms_root.iterdir() if p.is_dir()), key=lambda p: p.name):
        dst_r = out_p / "rooms" / rdir.name
        dst_r.mkdir(parents=True, exist_ok=True)
        convert_m3_collision(rdir / "collision_manifest.json", out_path=dst_r / "room.cvco")
        convert_m2_room(
            rdir / "room_manifest.json",
            dst_r,
            tex3ds_atlas_runner=runner,
            wsl_distro=wsl_distro,
        )

    p_inputs = [
        (src_p / "clips" / "player" / pose / "clip_manifest.json", src_p / "clips" / "player" / pose / "sheet.png")
        for pose in PLAYER_ALL_POSES
    ]
    pack_local_cvan(p_inputs, out_p, output_stem="player", tex3ds_atlas_runner=runner, wsl_distro=wsl_distro)

    e_inputs = [
        (src_p / "clips" / "enemy" / pose / "clip_manifest.json", src_p / "clips" / "enemy" / pose / "sheet.png")
        for pose in ENEMY_TARGET_POSES
    ]
    pack_local_cvan(e_inputs, out_p, output_stem="enemy", tex3ds_atlas_runner=runner, wsl_distro=wsl_distro)

    return validate_zone_data(out_p, require_full_atlases=True)


def generate_m8_pc_register(
    out_path: str | Path,
    *,
    pc_traces_summary: str | Path | None = None,
) -> dict[str, Any]:
    """Generate the M8 PC reference & timing evidence register distinguishing data, models, and fixtures."""
    summary_data: dict[str, Any] = {}
    if pc_traces_summary is not None:
        sp = Path(pc_traces_summary)
        if not sp.is_file():
            raise FileNotFoundError(f"Missing PC traces summary: {sp}")
        summary_data = json.loads(sp.read_text(encoding="utf-8-sig"))

    cases: list[dict[str, Any]] = [
        {
            "id": "pc_movement_braking",
            "category": "movement",
            "evidence_type": "bytecode_model",
            "source_build": "Steam AppID 774361 / BuildID 20206233 (Assembly-CSharp-firstpass.dll PlatformCharacterPhysics + platform_controller_25014.yaml)",
            "cadence_hz": 60,
            "units": {"distance": "reference_px (32 px/u)", "time": "seconds"},
            "input": "Release horizontal axis from steady 160.0 px/s cruise on flat ground at t=0",
            "expected_metrics": summary_data.get(
                "case_1_braking",
                {
                    "pc_60hz": {"time_vx_lt_1px_s": 0.45, "dist_at_vx_lt_1px": 13.2363},
                    "engine_60hz": {"time_vx_zero_s": 0.45, "dist_at_vx_zero_px": 13.2363},
                },
            ),
            "verification_status": "exact_60hz_match_vs_bytecode_model; live_video_measurement_pending",
        },
        {
            "id": "pc_movement_air_reverse",
            "category": "movement",
            "evidence_type": "bytecode_model",
            "source_build": "Steam AppID 774361 / BuildID 20206233 (PlatformCharacterPhysics + air_reverse.json)",
            "cadence_hz": 60,
            "units": {"distance": "reference_px (32 px/u)", "time": "seconds"},
            "input": "Flip axis +1 -> -1 mid-air at t=0 from 160.0 px/s",
            "expected_metrics": summary_data.get(
                "case_2_air_reverse",
                {
                    "pc_60hz": {"time_vx_cross_zero_s": 0.033333, "max_forward_overshoot_px": 1.6296, "x_at_landing_px": -121.7202},
                    "engine_60hz": {"time_vx_cross_zero_s": 0.033333, "max_forward_overshoot_px": 1.6296, "x_at_landing_px": -121.7202},
                },
            ),
            "verification_status": "exact_60hz_match_vs_bytecode_model",
        },
        {
            "id": "pc_movement_jump_short_and_hold",
            "category": "movement",
            "evidence_type": "bytecode_model",
            "source_build": "Steam AppID 774361 / BuildID 20206233 (PlatformCharacterInput JumpButtonHold + jump_short_hold.json)",
            "cadence_hz": 60,
            "units": {"distance": "reference_px (32 px/u)", "time": "seconds"},
            "input": "Tap jump (1 frame / 4 frames) and full hold (>= 0.25 s = 15 frames)",
            "expected_metrics": summary_data.get(
                "case_3_jump_short_and_hold",
                {
                    "pc_60hz_tap_1frame": {"apex_height_px": 56.1618, "air_time_s": 0.7, "steps": 42},
                    "pc_60hz_hold_full": {"apex_height_px": 74.5333, "air_time_s": 0.833333, "steps": 50},
                },
            ),
            "verification_status": "exact_60hz_match_vs_bytecode_model",
        },
        {
            "id": "pc_movement_dash_from_rest",
            "category": "movement",
            "evidence_type": "bytecode_model",
            "source_build": "Steam AppID 774361 / BuildID 20206233 (Dash.cs IL + dash_28594.yaml + clip_penitent_dodge_2204.yaml)",
            "cadence_hz": 60,
            "units": {"distance": "reference_px (32 px/u)", "time": "seconds"},
            "input": "Press B / Dash from rest on flat ground at t=0",
            "expected_metrics": summary_data.get(
                "case_4_dash_from_rest",
                {
                    "pc_60hz": {"dash_end_time_s": 0.35, "dash_end_x_px": 114.5502, "dash_steps": 21, "total_dist_with_recovery_px": 127.8727},
                    "engine_60hz": {"dash_end_time_s": 0.366667, "dash_end_x_px": 121.4835, "dash_steps": 22, "total_dist_with_coast_px": 134.7198},
                },
            ),
            "animation_vs_active_window_note": (
                "Visual clip penitent_dodge_anim lasts 0.78 s (14 keyframes, DashBehaviour locks PLAYER_LOGIC until exit with early cancel >0.39 s), "
                "whereas physics impulse DashRideBase lasts 0.35 s (20+1 steps in PC vs 21+1 steps / +6.85 px in engine/movement.c)."
            ),
            "open_differences": [
                "1 extra impulse step in engine/movement.c (22 vs 21 steps, +6.85 px)",
                "Control lock release timing (0.35 s in 3DS vs 0.78 s animation / 0.39 s cancel in PC DashBehaviour)",
            ],
            "verification_status": "open_difference_documented",
        },
        {
            "id": "pc_clip_player_run_read",
            "category": "animation_data",
            "evidence_type": "data_read",
            "source_build": "Steam AppID 774361 / BuildID 20206233 (resources.assets AnimationClip PID 2265 + local-assets/m3/clip_run/clip_manifest.json)",
            "cadence_hz": 100,
            "units": {"duration": "seconds / microseconds", "pivot": "reference_px (32 px/u)"},
            "input": "Continuous grounded run cycle",
            "expected_metrics": {
                "frame_count": 14,
                "duration_s": 0.56,
                "duration_us": 560000,
                "loop": True,
                "animation_events": ["t=0.04 PlayFootStep", "t=0.20 GetStepDust", "t=0.32 PlayFootStep", "t=0.48 GetStepDust"],
                "damage_window": None,
            },
            "verification_status": "verified_on_3ds_hardware_m3_and_m7",
        },
        {
            "id": "m8_player_ground_attack_fixture",
            "category": "combat",
            "evidence_type": "test_fixture",
            "source_build": "Cvstodia3DS M4/M7/M8 contract (engine/combat.c + docs/M8.md); PC attack clip/events pending export",
            "cadence_hz": 60,
            "units": {"phases": "steps @ 60 Hz", "hitbox": "reference_px relative to feet"},
            "input": "Press Y while grounded and idle",
            "expected_metrics": {
                "visual_clip_duration_us": 333334,
                "phase_steps": {"startup": 4, "active": 6, "recovery": 10},
                "damage_window_steps": [4, 9],
                "hitbox_rel_right": [8.0, -30.0, 44.0, -6.0],
                "damage": 1,
                "max_hits_per_swing": 1,
            },
            "animation_vs_damage_window_note": (
                "Full visual swing is 20 steps (333.33 ms); damage is strictly restricted to the 6-step active window (steps 4..9), NOT the full clip duration. "
                "Local PC attack AnimationClip and hitbox animation events are not yet exported from Blasphemous_Data."
            ),
            "verification_status": "fixture_contract_verified; pc_attack_reference_pending",
        },
        {
            "id": "m8_enemy_counterattack_fixture",
            "category": "combat",
            "evidence_type": "test_fixture",
            "source_build": "Cvstodia3DS M4/M7/M8 contract (engine/combat.c + docs/M8.md)",
            "cadence_hz": 60,
            "units": {"phases": "steps @ 60 Hz", "hitbox": "reference_px relative to feet"},
            "input": "Non-lethal hit while enemy idle",
            "expected_metrics": {
                "visual_clip_durations_us": {"target_hit": 100000, "target_windup": 400000, "target_active": 133333, "target_recovery": 266667},
                "phase_steps": {"react": 6, "windup": 24, "active": 8, "recovery": 16},
                "damage_window_steps": [30, 37],
                "hitbox_rel_right": [0.0, -32.0, 48.0, -4.0],
                "damage": 1,
                "max_hits_per_activation": 1,
            },
            "animation_vs_damage_window_note": (
                "Full counter cycle is 54 steps (900 ms); damage window spans only the 8 active steps (target_active = 133.33 ms)."
            ),
            "verification_status": "fixture_contract_verified",
        },
    ]

    doc = {
        "schema_version": 1,
        "name": "M8_PC_Reference_And_Timing_Register",
        "evidence_legend": {
            "measurement": "Direct empirical video/runtime capture on PC",
            "data_read": "Serialized asset/clip/event metadata read from Steam copy (no execution)",
            "bytecode_model": "Exact 60 Hz / 74 Hz / 144 Hz simulation of verified Unity C# IL equations",
            "test_fixture": "Project-defined M4..M8 gameplay fixture values pending PC extraction/measurement",
        },
        "cases": cases,
    }

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    blob = (json.dumps(doc, indent=2) + "\n").encode("utf-8")
    out_p.write_bytes(blob)
    return {
        "register_path": str(out_p),
        "size_bytes": len(blob),
        "sha256": _sha256_bytes(blob),
        "case_count": len(cases),
    }
