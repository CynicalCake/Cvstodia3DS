"""M2 static room converter (room.cvly v1 descriptor + Tex3DS RGBA8 .t3x atlas pages)."""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

from PIL import Image

from .m1_sprite import _win_to_wsl_path, extract_unity_sprite_rect, unity_pivot_to_top_left_px

CVLY_MAGIC = b"CVLY"
CVLY_VERSION = 1
CVLY_HEADER_STRUCT = struct.Struct("<4sHHHHIffffff")  # 40 bytes little-endian
CVLY_LAYER_STRUCT = struct.Struct("<ffII")            # 16 bytes little-endian
CVLY_PIECE_STRUCT = struct.Struct("<ffHH")            # 12 bytes little-endian

VIEWPORT_WIDTH = 400.0
VIEWPORT_HEIGHT = 225.0
VIEWPORT_ORIGIN_X = 0.0
VIEWPORT_ORIGIN_Y = 7.0
VIEWPORT_CENTER_X = 200.0
VIEWPORT_CENTER_Y = 119.5
VIEWPORT_SCALE = 5.0 / 8.0  # 0.625 (640x360 reference -> 400x225 viewport)

DEFAULT_MAX_PAGE_DIM = 1024

_TEX3DS_IDX_RE = re.compile(r"^\s*#define\s+([A-Za-z0-9_]+)_idx\s+(\d+)\s*$")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _require_finite(name: str, value: float) -> float:
    fval = float(value)
    if not math.isfinite(fval):
        raise ValueError(f"{name} must be finite, got {value}")
    return fval


def _require_u16(name: str, value: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0 or value > 0xFFFF:
        raise ValueError(f"{name} out of u16 range: {value}")
    return value


def _require_u32(name: str, value: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0 or value > 0xFFFFFFFF:
        raise ValueError(f"{name} out of u32 range: {value}")
    return value


def validate_cvly_data(
    ref_x: float,
    ref_y: float,
    min_x: float,
    min_y: float,
    max_x: float,
    max_y: float,
    page_count: int,
    layers: list[dict[str, Any]],
    pieces: list[dict[str, Any]],
    *,
    version: int = CVLY_VERSION,
    reserved: int = 0,
    page_subtex_counts: list[int] | None = None,
) -> None:
    """Validate all room.cvly v1 invariants per docs/M2.md."""
    if version != CVLY_VERSION:
        raise ValueError(f"Unsupported CVLY version: {version}")
    if reserved != 0:
        raise ValueError(f"CVLY reserved field must be 0, got {reserved}")

    layer_count = _require_u16("layer_count", len(layers))
    page_count = _require_u16("page_count", page_count)
    piece_count = _require_u32("piece_count", len(pieces))

    if layer_count <= 0:
        raise ValueError("CVLY layer_count must be > 0")
    if page_count <= 0:
        raise ValueError("CVLY page_count must be > 0")
    if piece_count <= 0:
        raise ValueError("CVLY piece_count must be > 0")

    rx = _require_finite("ref_x", ref_x)
    ry = _require_finite("ref_y", ref_y)
    mn_x = _require_finite("min_x", min_x)
    mn_y = _require_finite("min_y", min_y)
    mx_x = _require_finite("max_x", max_x)
    mx_y = _require_finite("max_y", max_y)

    if mn_x > mx_x or mn_y > mx_y:
        raise ValueError(f"Invalid camera bounds order: ({mn_x}, {mn_y}) .. ({mx_x}, {mx_y})")
    if rx < mn_x or rx > mx_x or ry < mn_y or ry > mx_y:
        raise ValueError(
            f"Initial camera ({rx}, {ry}) outside bounds ({mn_x}, {mn_y}, {mx_x}, {mx_y})"
        )

    expected_first = 0
    for idx, layer in enumerate(layers):
        _require_finite(f"layers[{idx}].parallax_x", layer["parallax_x"])
        _require_finite(f"layers[{idx}].parallax_y", layer["parallax_y"])
        first_piece = _require_u32(f"layers[{idx}].first_piece", layer["first_piece"])
        cnt = _require_u32(f"layers[{idx}].piece_count", layer["piece_count"])
        if cnt <= 0:
            raise ValueError(f"layers[{idx}].piece_count must be > 0, got {cnt}")
        if first_piece != expected_first:
            raise ValueError(
                f"layers[{idx}].first_piece must be {expected_first} (contiguous non-overlapping), got {first_piece}"
            )
        expected_first += cnt
        if expected_first > piece_count:
            raise ValueError(
                f"layers[{idx}] range [{first_piece}, {expected_first}) exceeds piece_count {piece_count}"
            )

    if expected_first != piece_count:
        raise ValueError(
            f"Layers cover {expected_first} pieces, expected exact total {piece_count}"
        )

    if page_subtex_counts is not None and len(page_subtex_counts) != page_count:
        raise ValueError(
            f"page_subtex_counts length ({len(page_subtex_counts)}) != page_count ({page_count})"
        )

    for idx, piece in enumerate(pieces):
        _require_finite(f"pieces[{idx}].x", piece["x"])
        _require_finite(f"pieces[{idx}].y", piece["y"])
        page = _require_u16(f"pieces[{idx}].page", piece["page"])
        subtex = _require_u16(f"pieces[{idx}].subtexture", piece["subtexture"])
        if page >= page_count:
            raise ValueError(f"pieces[{idx}].page {page} >= page_count {page_count}")
        if page_subtex_counts is not None and subtex >= page_subtex_counts[page]:
            raise ValueError(
                f"pieces[{idx}].subtexture {subtex} >= page {page} subtexture count {page_subtex_counts[page]}"
            )


def pack_cvly(
    ref_x: float,
    ref_y: float,
    min_x: float,
    min_y: float,
    max_x: float,
    max_y: float,
    page_count: int,
    layers: list[dict[str, Any]],
    pieces: list[dict[str, Any]],
) -> bytes:
    """Pack a validated CVLY v1 binary buffer (40B header + 16B/layer + 12B/piece)."""
    validate_cvly_data(ref_x, ref_y, min_x, min_y, max_x, max_y, page_count, layers, pieces)
    chunks = [
        CVLY_HEADER_STRUCT.pack(
            CVLY_MAGIC,
            CVLY_VERSION,
            len(layers),
            page_count,
            0,
            len(pieces),
            float(ref_x),
            float(ref_y),
            float(min_x),
            float(min_y),
            float(max_x),
            float(max_y),
        )
    ]
    for layer in layers:
        chunks.append(
            CVLY_LAYER_STRUCT.pack(
                float(layer["parallax_x"]),
                float(layer["parallax_y"]),
                int(layer["first_piece"]),
                int(layer["piece_count"]),
            )
        )
    for piece in pieces:
        chunks.append(
            CVLY_PIECE_STRUCT.pack(
                float(piece["x"]),
                float(piece["y"]),
                int(piece["page"]),
                int(piece["subtexture"]),
            )
        )
    return b"".join(chunks)


def read_cvly(
    source: bytes | str | Path,
    *,
    page_subtex_counts: list[int] | None = None,
) -> dict[str, Any]:
    """Parse and strictly validate a room.cvly v1 binary file or buffer."""
    buf = Path(source).read_bytes() if isinstance(source, (str, Path)) else source
    if len(buf) < CVLY_HEADER_STRUCT.size:
        raise ValueError(
            f"CVLY buffer too small for header: {len(buf)} < {CVLY_HEADER_STRUCT.size}"
        )

    (
        magic,
        version,
        layer_count,
        page_count,
        reserved,
        piece_count,
        ref_x,
        ref_y,
        min_x,
        min_y,
        max_x,
        max_y,
    ) = CVLY_HEADER_STRUCT.unpack_from(buf, 0)

    if magic != CVLY_MAGIC:
        raise ValueError(f"Invalid CVLY magic: {magic!r}")
    if version != CVLY_VERSION:
        raise ValueError(f"Unsupported CVLY version: {version}")
    if reserved != 0:
        raise ValueError(f"CVLY reserved field must be 0, got {reserved}")

    expected_size = (
        CVLY_HEADER_STRUCT.size
        + layer_count * CVLY_LAYER_STRUCT.size
        + piece_count * CVLY_PIECE_STRUCT.size
    )
    if len(buf) != expected_size:
        raise ValueError(
            f"CVLY exact size mismatch: expected {expected_size} bytes "
            f"(40 + {layer_count}*16 + {piece_count}*12), got {len(buf)}"
        )

    offset = CVLY_HEADER_STRUCT.size
    layers: list[dict[str, Any]] = []
    for _ in range(layer_count):
        px, py, first_p, count_p = CVLY_LAYER_STRUCT.unpack_from(buf, offset)
        offset += CVLY_LAYER_STRUCT.size
        layers.append(
            {
                "parallax_x": px,
                "parallax_y": py,
                "first_piece": first_p,
                "piece_count": count_p,
            }
        )

    pieces: list[dict[str, Any]] = []
    for _ in range(piece_count):
        x, y, page, subtex = CVLY_PIECE_STRUCT.unpack_from(buf, offset)
        offset += CVLY_PIECE_STRUCT.size
        pieces.append(
            {
                "x": x,
                "y": y,
                "page": page,
                "subtexture": subtex,
            }
        )

    validate_cvly_data(
        ref_x,
        ref_y,
        min_x,
        min_y,
        max_x,
        max_y,
        page_count,
        layers,
        pieces,
        version=version,
        reserved=reserved,
        page_subtex_counts=page_subtex_counts,
    )

    return {
        "magic": magic.decode("ascii"),
        "version": version,
        "layer_count": layer_count,
        "page_count": page_count,
        "reserved": reserved,
        "piece_count": piece_count,
        "ref_x": ref_x,
        "ref_y": ref_y,
        "min_x": min_x,
        "min_y": min_y,
        "max_x": max_x,
        "max_y": max_y,
        "layers": layers,
        "pieces": pieces,
    }


def clamp_camera(
    cam_x: float,
    cam_y: float,
    min_x: float,
    min_y: float,
    max_x: float,
    max_y: float,
) -> tuple[float, float]:
    """Clamp camera center to [min_x, max_x] x [min_y, max_y]."""
    cx = min(max(float(cam_x), float(min_x)), float(max_x))
    cy = min(max(float(cam_y), float(min_y)), float(max_y))
    return cx, cy


def project_piece_screen(
    piece_x: float,
    piece_y: float,
    parallax_x: float,
    parallax_y: float,
    ref_x: float,
    ref_y: float,
    cam_x: float,
    cam_y: float,
    bounds: tuple[float, float, float, float] | None = None,
) -> tuple[float, float]:
    """Project a piece's top-left reference position to 3DS top-screen pixels."""
    if bounds is not None:
        cx, cy = clamp_camera(cam_x, cam_y, bounds[0], bounds[1], bounds[2], bounds[3])
    else:
        cx, cy = float(cam_x), float(cam_y)
    sx = VIEWPORT_CENTER_X + (float(piece_x) - float(ref_x) - float(parallax_x) * (cx - float(ref_x))) * VIEWPORT_SCALE
    sy = VIEWPORT_CENTER_Y + (float(piece_y) - float(ref_y) - float(parallax_y) * (cy - float(ref_y))) * VIEWPORT_SCALE
    return sx, sy


def parse_tex3ds_header(header_text: str, header_stem: str | None = None) -> dict[str, int]:
    """Parse #define <header>_<stem>_idx <n> lines emitted by tex3ds --atlas -H."""
    mapping: dict[str, int] = {}
    prefix = f"{header_stem}_" if header_stem else None
    for line in header_text.splitlines():
        m = _TEX3DS_IDX_RE.match(line)
        if not m:
            continue
        raw_name = m.group(1)
        idx = int(m.group(2))
        if prefix and raw_name.startswith(prefix):
            stem = raw_name[len(prefix) :]
        else:
            stem = raw_name
        if stem in mapping:
            raise ValueError(f"Duplicate tex3ds subtexture symbol in header: {stem}")
        mapping[stem] = idx

    if not mapping:
        raise ValueError("No #define *_idx entries found in tex3ds header")
    indices = sorted(mapping.values())
    if indices != list(range(len(indices))):
        raise ValueError(f"tex3ds subtexture indices must be contiguous 0..N-1, got {indices}")
    return mapping


def run_tex3ds_atlas(
    png_paths: list[Path],
    out_t3x: Path,
    header_path: Path,
    *,
    wsl_distro: str = "Ubuntu",
) -> dict[str, int]:
    """Invoke tex3ds --atlas -f rgba8 -z none -H <header> -o <t3x> <pngs...> and return {stem: idx}."""
    if not png_paths:
        raise ValueError("run_tex3ds_atlas requires at least one PNG path")

    native = shutil.which("tex3ds")
    if native:
        cmd = [
            native,
            "--atlas",
            "-f",
            "rgba8",
            "-z",
            "none",
            "-H",
            str(header_path),
            "-o",
            str(out_t3x),
            *[str(p) for p in png_paths],
        ]
    else:
        cmd = [
            "wsl",
            "-d",
            wsl_distro,
            "--",
            "/opt/devkitpro/tools/bin/tex3ds",
            "--atlas",
            "-f",
            "rgba8",
            "-z",
            "none",
            "-H",
            _win_to_wsl_path(header_path),
            "-o",
            _win_to_wsl_path(out_t3x),
            *[_win_to_wsl_path(p) for p in png_paths],
        ]

    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(
            f"tex3ds --atlas failed (rc={res.returncode}): stdout={res.stdout.strip()} stderr={res.stderr.strip()}"
        )
    if not out_t3x.exists() or out_t3x.stat().st_size == 0:
        raise RuntimeError(f"tex3ds --atlas did not produce a non-empty file at {out_t3x}")
    if not header_path.exists():
        raise RuntimeError(f"tex3ds --atlas did not produce header file at {header_path}")

    return parse_tex3ds_header(header_path.read_text(encoding="utf-8"), header_stem=header_path.stem)


def _rotated_point_in_expanded_image(
    px: float,
    py: float,
    w: int,
    h: int,
    angle_deg: float,
    rot_w: int,
    rot_h: int,
) -> tuple[float, float]:
    """Map (px, py) in top-left coords of (w, h) to expanded CCW-rotated image of size (rot_w, rot_h)."""
    rad = math.radians(angle_deg)
    c = math.cos(rad)
    s = math.sin(rad)
    ux = px - w * 0.5
    vy = py - h * 0.5
    ux_rot = ux * c + vy * s
    vy_rot = -ux * s + vy * c
    return (rot_w * 0.5 + ux_rot, rot_h * 0.5 + vy_rot)


def _resolve_pivot_px(piece: dict[str, Any], w: int, h: int) -> tuple[float, float] | None:
    if "pivot_top_left_px" in piece and piece["pivot_top_left_px"] is not None:
        pv = piece["pivot_top_left_px"]
        return (float(pv[0]), float(pv[1]))
    if "pivot_unity_norm" in piece and piece["pivot_unity_norm"] is not None:
        pv = piece["pivot_unity_norm"]
        return unity_pivot_to_top_left_px(float(pv[0]), float(pv[1]), w, h)
    return None


def _bake_piece(piece: dict[str, Any], base_dir: Path) -> tuple[Image.Image, float, float] | None:
    """Load, slice, flip, scale, rotate, and optionally auto-crop a piece.
    Returns (baked_rgba_image, top_left_x, top_left_y) or None if fully transparent after auto_crop.
    """
    img_path = Path(piece["image"])
    if not img_path.is_absolute():
        img_path = base_dir / img_path

    with Image.open(img_path) as raw_im:
        im = raw_im.convert("RGBA")

    pivot_px: tuple[float, float] | None = None
    if piece.get("unity_sprite_rect") is not None:
        u_rect = tuple(float(v) for v in piece["unity_sprite_rect"])
        u_piv = None
        if piece.get("pivot_unity_norm") is not None:
            u_piv = tuple(float(v) for v in piece["pivot_unity_norm"])
        im, pivot_px = extract_unity_sprite_rect(im, u_rect, u_piv)
        if pivot_px is None and piece.get("pivot_top_left_px") is not None:
            pv = piece["pivot_top_left_px"]
            pivot_px = (float(pv[0]), float(pv[1]))
    elif piece.get("crop_rect") is not None:
        cx, cy, cw, ch = [int(v) for v in piece["crop_rect"]]
        im = im.crop((cx, cy, cx + cw, cy + ch))
        pivot_px = _resolve_pivot_px(piece, im.width, im.height)
    else:
        pivot_px = _resolve_pivot_px(piece, im.width, im.height)

    raw_sx = float(piece.get("scale_x", 1.0))
    raw_sy = float(piece.get("scale_y", 1.0))
    flip_x = bool(piece.get("flip_x", False)) ^ (raw_sx < 0.0)
    flip_y = bool(piece.get("flip_y", False)) ^ (raw_sy < 0.0)
    abs_sx = abs(raw_sx)
    abs_sy = abs(raw_sy)
    if abs_sx <= 0.0 or abs_sy <= 0.0:
        raise ValueError(f"Piece scale cannot be zero: ({raw_sx}, {raw_sy})")

    if flip_x:
        im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if pivot_px is not None:
            pivot_px = (im.width - pivot_px[0], pivot_px[1])
    if flip_y:
        im = im.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        if pivot_px is not None:
            pivot_px = (pivot_px[0], im.height - pivot_px[1])

    if abs(abs_sx - 1.0) > 1e-6 or abs(abs_sy - 1.0) > 1e-6:
        new_w = max(1, round(im.width * abs_sx))
        new_h = max(1, round(im.height * abs_sy))
        rx_scale = new_w / im.width
        ry_scale = new_h / im.height
        im = im.resize((new_w, new_h), resample=Image.Resampling.NEAREST)
        if pivot_px is not None:
            pivot_px = (pivot_px[0] * rx_scale, pivot_px[1] * ry_scale)

    rot_deg = float(piece.get("rotation_deg", 0.0)) % 360.0
    if abs(rot_deg) > 1e-4 and abs(rot_deg - 360.0) > 1e-4:
        pre_w, pre_h = im.size
        if abs(rot_deg - 90.0) < 1e-4:
            im = im.transpose(Image.Transpose.ROTATE_90)
            if pivot_px is not None:
                pivot_px = (pivot_px[1], pre_w - pivot_px[0])
        elif abs(rot_deg - 180.0) < 1e-4:
            im = im.transpose(Image.Transpose.ROTATE_180)
            if pivot_px is not None:
                pivot_px = (pre_w - pivot_px[0], pre_h - pivot_px[1])
        elif abs(rot_deg - 270.0) < 1e-4:
            im = im.transpose(Image.Transpose.ROTATE_270)
            if pivot_px is not None:
                pivot_px = (pre_h - pivot_px[1], pivot_px[0])
        else:
            im = im.rotate(rot_deg, expand=True, resample=Image.Resampling.NEAREST)
            if pivot_px is not None:
                pivot_px = _rotated_point_in_expanded_image(
                    pivot_px[0], pivot_px[1], pre_w, pre_h, rot_deg, im.width, im.height
                )

    if "x" in piece and "y" in piece:
        pos_x = float(piece["x"])
        pos_y = float(piece["y"])
    elif "anchor_x" in piece and "anchor_y" in piece and pivot_px is not None:
        pos_x = float(piece["anchor_x"]) - pivot_px[0]
        pos_y = float(piece["anchor_y"]) - pivot_px[1]
    else:
        raise ValueError(
            "Piece must define either ('x', 'y') or ('anchor_x', 'anchor_y') with a pivot"
        )

    if piece.get("auto_crop", False):
        bbox = im.getchannel("A").getbbox()
        if bbox is None:
            return None
        bx0, by0, bx1, by1 = bbox
        if (bx0, by0, bx1, by1) != (0, 0, im.width, im.height):
            im = im.crop(bbox)
            pos_x += float(bx0)
            pos_y += float(by0)

    return im, pos_x, pos_y


def _split_oversized_image(
    im: Image.Image, pos_x: float, pos_y: float, max_dim: int
) -> list[tuple[Image.Image, float, float]]:
    if im.width <= max_dim and im.height <= max_dim:
        return [(im, pos_x, pos_y)]
    parts: list[tuple[Image.Image, float, float]] = []
    for y0 in range(0, im.height, max_dim):
        y1 = min(y0 + max_dim, im.height)
        for x0 in range(0, im.width, max_dim):
            x1 = min(x0 + max_dim, im.width)
            tile = im.crop((x0, y0, x1, y1))
            if tile.getchannel("A").getbbox() is None:
                continue
            parts.append((tile, pos_x + float(x0), pos_y + float(y0)))
    return parts if parts else [(im.crop((0, 0, min(im.width, max_dim), min(im.height, max_dim))), pos_x, pos_y)]


def _pack_shelves(items: list[dict[str, Any]], max_dim: int) -> list[list[dict[str, Any]]]:
    """Conservative shelf partitioner to group subtextures into <= max_dim x max_dim pages."""
    ordered = sorted(items, key=lambda it: (-it["height"], -it["width"], it["uid"]))
    pages: list[list[dict[str, Any]]] = []
    cur_page: list[dict[str, Any]] = []
    cur_x = 0
    cur_y = 0
    shelf_h = 0

    for it in ordered:
        w, h = it["width"], it["height"]
        if w > max_dim or h > max_dim:
            raise ValueError(f"Subtexture {w}x{h} exceeds max_page_dim {max_dim}")
        if cur_x + w <= max_dim and cur_y + max(shelf_h, h) <= max_dim:
            cur_page.append(it)
            cur_x += w
            shelf_h = max(shelf_h, h)
        elif cur_y + shelf_h + h <= max_dim:
            cur_y += shelf_h
            cur_x = w
            shelf_h = h
            cur_page.append(it)
        else:
            if cur_page:
                pages.append(cur_page)
            cur_page = [it]
            cur_x = w
            cur_y = 0
            shelf_h = h

    if cur_page:
        pages.append(cur_page)
    return pages


def _compile_page_with_bisect(
    page_items: list[dict[str, Any]],
    start_page_idx: int,
    out_dir: Path,
    stage_dir: Path,
    runner: Callable[[list[Path], Path, Path], dict[str, int]],
) -> tuple[list[tuple[int, Path, int]], dict[int, tuple[int, int]]]:
    """Compile a page via tex3ds_atlas_runner, bisecting automatically if atlas packing fails."""
    page_stage = stage_dir / f"p{start_page_idx}_{len(page_items)}"
    page_stage.mkdir(parents=True, exist_ok=True)
    png_paths: list[Path] = []
    stem_to_uid: dict[str, int] = {}
    for local_i, it in enumerate(page_items):
        stem = f"s{local_i:04d}"
        png_p = page_stage / f"{stem}.png"
        it["image"].save(png_p, format="PNG")
        png_paths.append(png_p)
        stem_to_uid[stem] = it["uid"]

    t3x_path = out_dir / f"page-{start_page_idx}.t3x"
    hdr_path = page_stage / f"page_{start_page_idx}.h"
    try:
        idx_map = runner(png_paths, t3x_path, hdr_path)
    except RuntimeError:
        if len(page_items) <= 1:
            raise
        if t3x_path.exists():
            t3x_path.unlink()
        mid = len(page_items) // 2
        left_pages, left_loc = _compile_page_with_bisect(
            page_items[:mid], start_page_idx, out_dir, stage_dir, runner
        )
        right_pages, right_loc = _compile_page_with_bisect(
            page_items[mid:], start_page_idx + len(left_pages), out_dir, stage_dir, runner
        )
        left_loc.update(right_loc)
        return left_pages + right_pages, left_loc

    if set(idx_map.keys()) != set(stem_to_uid.keys()):
        raise RuntimeError(
            f"tex3ds header symbols {sorted(idx_map.keys())} do not match inputs {sorted(stem_to_uid.keys())}"
        )

    uid_loc = {stem_to_uid[stem]: (start_page_idx, sub_idx) for stem, sub_idx in idx_map.items()}
    return [(start_page_idx, t3x_path, len(page_items))], uid_loc


def convert_m2_room(
    manifest: dict[str, Any] | str | Path,
    out_dir: str | Path,
    *,
    tex3ds_atlas_runner: Callable[[list[Path], Path, Path], dict[str, int]] | None = None,
    wsl_distro: str = "Ubuntu",
    max_page_dim: int = DEFAULT_MAX_PAGE_DIM,
) -> dict[str, Any]:
    """Convert an M2 room manifest JSON + PNG pieces into room.cvly and page-<i>.t3x files."""
    if isinstance(manifest, (str, Path)):
        manifest_path = Path(manifest).resolve()
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        base_dir = manifest_path.parent
    else:
        data = dict(manifest)
        base_dir = Path(data.get("base_dir", ".")).resolve()

    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)

    ref_cam = data["ref_camera"]
    bounds = data["camera_bounds"]
    ref_x, ref_y = float(ref_cam[0]), float(ref_cam[1])
    min_x, min_y, max_x, max_y = (
        float(bounds[0]),
        float(bounds[1]),
        float(bounds[2]),
        float(bounds[3]),
    )

    raw_layers = data["layers"]
    if not raw_layers:
        raise ValueError("Manifest must contain at least one layer")

    dedup_map: dict[tuple[Any, int, int, str], int] = {}
    unique_items: list[dict[str, Any]] = []
    pending_layers: list[dict[str, Any]] = []
    pending_pieces: list[dict[str, Any]] = []
    skipped_empty = 0

    for layer in raw_layers:
        px = float(layer["parallax_x"])
        py = float(layer["parallax_y"])
        first_piece = len(pending_pieces)
        layer_piece_count = 0

        for piece in layer["pieces"]:
            baked = _bake_piece(piece, base_dir)
            if baked is None:
                skipped_empty += 1
                continue
            im, x_pos, y_pos = baked
            group = piece.get("page_group", 0)
            for tile_im, tx, ty in _split_oversized_image(im, x_pos, y_pos, max_page_dim):
                digest = _sha256_bytes(tile_im.tobytes())
                key = (group, tile_im.width, tile_im.height, digest)
                if key not in dedup_map:
                    uid = len(unique_items)
                    dedup_map[key] = uid
                    unique_items.append(
                        {
                            "uid": uid,
                            "page_group": group,
                            "width": tile_im.width,
                            "height": tile_im.height,
                            "image": tile_im,
                        }
                    )
                else:
                    uid = dedup_map[key]
                pending_pieces.append({"x": tx, "y": ty, "uid": uid})
                layer_piece_count += 1

        if layer_piece_count == 0:
            raise ValueError(f"Layer {layer.get('name', '?')!r} produced 0 non-empty pieces")

        pending_layers.append(
            {
                "name": layer.get("name", ""),
                "parallax_x": px,
                "parallax_y": py,
                "first_piece": first_piece,
                "piece_count": layer_piece_count,
            }
        )

    # Partition unique items by page_group in stable insertion order
    groups_in_order: list[Any] = []
    by_group: dict[Any, list[dict[str, Any]]] = {}
    for it in unique_items:
        g = it["page_group"]
        if g not in by_group:
            groups_in_order.append(g)
            by_group[g] = []
        by_group[g].append(it)

    planned_pages: list[list[dict[str, Any]]] = []
    for g in groups_in_order:
        planned_pages.extend(_pack_shelves(by_group[g], max_page_dim))

    runner = (
        tex3ds_atlas_runner
        if tex3ds_atlas_runner is not None
        else (lambda pngs, t3x, hdr: run_tex3ds_atlas(pngs, t3x, hdr, wsl_distro=wsl_distro))
    )

    # Remove stale page-*.t3x from out_p before writing
    for old_t3x in out_p.glob("page-*.t3x"):
        old_t3x.unlink()

    compiled_pages: list[tuple[int, Path, int]] = []
    uid_to_loc: dict[int, tuple[int, int]] = {}
    with tempfile.TemporaryDirectory(prefix="cvly_stage_") as tmp_stage:
        stage_dir = Path(tmp_stage)
        next_page_idx = 0
        for p_items in planned_pages:
            pages_out, loc_out = _compile_page_with_bisect(
                p_items, next_page_idx, out_p, stage_dir, runner
            )
            compiled_pages.extend(pages_out)
            uid_to_loc.update(loc_out)
            next_page_idx += len(pages_out)

    final_pieces: list[dict[str, Any]] = []
    for p in pending_pieces:
        page_idx, sub_idx = uid_to_loc[p["uid"]]
        final_pieces.append(
            {
                "x": p["x"],
                "y": p["y"],
                "page": page_idx,
                "subtexture": sub_idx,
            }
        )

    page_subtex_counts = [cnt for _, _, cnt in compiled_pages]
    cvly_bytes = pack_cvly(
        ref_x,
        ref_y,
        min_x,
        min_y,
        max_x,
        max_y,
        len(compiled_pages),
        pending_layers,
        final_pieces,
    )
    cvly_path = out_p / "room.cvly"
    cvly_path.write_bytes(cvly_bytes)

    parsed = read_cvly(cvly_bytes, page_subtex_counts=page_subtex_counts)
    pages_report = []
    for page_idx, t3x_p, sub_cnt in compiled_pages:
        t3x_bytes = t3x_p.read_bytes()
        pages_report.append(
            {
                "page": page_idx,
                "file": t3x_p.name,
                "path": str(t3x_p),
                "size_bytes": len(t3x_bytes),
                "sha256": _sha256_bytes(t3x_bytes),
                "subtexture_count": sub_cnt,
            }
        )

    return {
        "cvly_path": str(cvly_path),
        "cvly_size_bytes": len(cvly_bytes),
        "cvly_sha256": _sha256_bytes(cvly_bytes),
        "unique_subtextures": len(unique_items),
        "raw_piece_count": len(final_pieces) + skipped_empty,
        "skipped_empty_pieces": skipped_empty,
        "pages": pages_report,
        "cvly": parsed,
        "layer_names": [l["name"] for l in pending_layers],
    }


def _make_asymmetric_tile(
    w: int,
    h: int,
    fill_rgba: tuple[int, int, int, int],
    *,
    translucent_band: tuple[int, int, int, int] | None = None,
    corner_px: int = 8,
    notch_right: bool = False,
) -> Image.Image:
    """Create an asymmetric RGBA test tile with distinct colored corners to expose flips/order."""
    im = Image.new("RGBA", (w, h), fill_rgba)
    px = im.load()
    c = min(corner_px, w // 3, h // 3)
    for y in range(h):
        for x in range(w):
            if translucent_band is not None and (h // 3) <= y < (2 * h // 3):
                px[x, y] = translucent_band
            if x < c and y < c:
                px[x, y] = (255, 32, 32, 255)      # TL: red
            elif x >= w - c and y < c:
                px[x, y] = (32, 240, 64, 255)      # TR: green
            elif x < c and y >= h - c:
                px[x, y] = (48, 96, 255, 255)      # BL: blue
            elif x >= w - c and y >= h - c:
                px[x, y] = (255, 232, 32, 255)     # BR: yellow
            elif x == 0 or y == 0 or x == w - 1 or y == h - 1:
                px[x, y] = (240, 240, 240, 255)    # 1px crisp border
            elif x == (y * w) // max(1, h):
                px[x, y] = (255, 255, 255, 255)    # diagonal asymmetry line
            if notch_right and x >= w - c and (h // 2 - c // 2) <= y < (h // 2 + c // 2):
                px[x, y] = (0, 0, 0, 0)
    return im


def generate_synthetic_m2_fixture(fixture_dir: str | Path) -> Path:
    """Generate the shared M2 synthetic 1280x360 scene manifest and PNGs per docs/M2.md."""
    fdir = Path(fixture_dir)
    fdir.mkdir(parents=True, exist_ok=True)

    # Layer 0 (BG, parallax_x=0.5, page_group=0): wide cards overlapping MG & FG
    bg_left = _make_asymmetric_tile(
        220, 260, (36, 48, 88, 255), translucent_band=(64, 96, 160, 255), corner_px=10
    )
    bg_right = _make_asymmetric_tile(
        220, 260, (48, 36, 88, 255), translucent_band=(108, 64, 152, 255), corner_px=10, notch_right=True
    )
    bg_left_p = fdir / "bg_left.png"
    bg_right_p = fdir / "bg_right.png"
    bg_left.save(bg_left_p, format="PNG")
    bg_right.save(bg_right_p, format="PNG")

    # Layer 1 (MG, parallax_x=1.0, page_group=0): shares page-0 with BG => subtextures > 0
    mg_pillar = _make_asymmetric_tile(
        96, 220, (80, 92, 64, 255), translucent_band=(160, 180, 96, 176), corner_px=8
    )
    mg_edge = _make_asymmetric_tile(
        80, 320, (128, 64, 48, 255), translucent_band=(200, 112, 72, 200), corner_px=8, notch_right=True
    )
    mg_pillar_p = fdir / "mg_pillar.png"
    mg_edge_p = fdir / "mg_edge.png"
    mg_pillar.save(mg_pillar_p, format="PNG")
    mg_edge.save(mg_edge_p, format="PNG")

    # Layer 2 (FG, parallax_x=1.25, page_group=1): separate page-1.t3x with 2 subtextures
    fg_frame = _make_asymmetric_tile(
        112, 180, (140, 48, 96, 144), translucent_band=(220, 140, 64, 128), corner_px=10
    )
    fg_gate = _make_asymmetric_tile(
        72, 280, (48, 132, 140, 160), translucent_band=(96, 210, 220, 128), corner_px=8, notch_right=True
    )
    fg_frame_p = fdir / "fg_frame.png"
    fg_gate_p = fdir / "fg_gate.png"
    fg_frame.save(fg_frame_p, format="PNG")
    fg_gate.save(fg_gate_p, format="PNG")

    manifest = {
        "name": "M2_Synthetic_Reference_1280x360",
        "ref_camera": [320.0, 180.0],
        "camera_bounds": [320.0, 180.0, 960.0, 180.0],
        "layers": [
            {
                "name": "bg_parallax_0_5",
                "parallax_x": 0.5,
                "parallax_y": 1.0,
                "pieces": [
                    {"image": bg_left_p.name, "x": 110.0, "y": 50.0, "page_group": 0},
                    {"image": bg_right_p.name, "x": 360.0, "y": 50.0, "page_group": 0},
                    {"image": bg_left_p.name, "x": 620.0, "y": 50.0, "page_group": 0},
                    {"image": bg_right_p.name, "x": 860.0, "y": 50.0, "page_group": 0},
                ],
            },
            {
                "name": "mg_parallax_1_0",
                "parallax_x": 1.0,
                "parallax_y": 1.0,
                "pieces": [
                    {"image": mg_edge_p.name, "x": 0.0, "y": 20.0, "page_group": 0},
                    {"image": mg_pillar_p.name, "x": 200.0, "y": 70.0, "page_group": 0},
                    {"image": mg_pillar_p.name, "x": 450.0, "y": 70.0, "page_group": 0},
                    {"image": mg_pillar_p.name, "x": 760.0, "y": 70.0, "page_group": 0},
                    {"image": mg_pillar_p.name, "x": 1000.0, "y": 70.0, "page_group": 0},
                    {"image": mg_edge_p.name, "x": 1200.0, "y": 20.0, "page_group": 0},
                ],
            },
            {
                "name": "fg_parallax_1_25",
                "parallax_x": 1.25,
                "parallax_y": 1.0,
                "pieces": [
                    {"image": fg_frame_p.name, "x": 180.0, "y": 90.0, "page_group": 1},
                    {"image": fg_gate_p.name, "x": 480.0, "y": 40.0, "page_group": 1},
                    {"image": fg_frame_p.name, "x": 820.0, "y": 90.0, "page_group": 1},
                    {"image": fg_gate_p.name, "x": 1140.0, "y": 40.0, "page_group": 1},
                ],
            },
        ],
    }
    manifest_path = fdir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest_path
