"""Binary packers and readers for Cvstodia3DS draft intermediate formats (CVSP v1, CVRM v1)."""

from __future__ import annotations

import json
import os
import struct
import zlib
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

TEX_FMT_RGBA8 = 0
TEX_FMT_RGB565 = 1
TEX_FMT_RGBA4 = 2
TEX_FMT_RGBA5551 = 3

TEX_FORMAT_NAMES = {
    "RGBA8": TEX_FMT_RGBA8,
    "RGB565": TEX_FMT_RGB565,
    "RGBA4": TEX_FMT_RGBA4,
    "RGBA5551": TEX_FMT_RGBA5551,
}

WRAP_MODES = {
    "LOOP": 0,
    "ONCE": 1,
    "PINGPONG": 2,
}

COLLIDER_KINDS = {
    "SOLID_AABB": 0,
    "ONEWAY_UP": 1,
    "ONEWAY_DOWN": 2,
    "SLOPE_RIGHT": 3,
    "SLOPE_LEFT": 4,
    "CLIFF_LEDGE": 5,
    "LADDER": 6,
    "TRAP_HAZARD": 7,
    "TRIGGER": 8,
}

BLEND_MODES = {
    "alpha": 0,
    "additive": 1,
}

# Struct definitions (little-endian, matching docs/CONVERSION-DRAFT.md)
CVSP_HDR_STRUCT = struct.Struct("<4sHHfHHHHI")       # 24 bytes
PAGE_HDR_STRUCT = struct.Struct("<HHBBHI")           # 12 bytes
PALETTE_NAME_STRUCT = struct.Struct("<32s")          # 32 bytes (+ 1024B RGBA8)
FRAME_STRUCT = struct.Struct("<HHHHHhhH")            # 16 bytes
ANIM_CLIP_STRUCT = struct.Struct("<32sfBBHHH")       # 44 bytes
ANIM_STEP_STRUCT = struct.Struct("<HHHH")            # 8 bytes

CVRM_HDR_STRUCT = struct.Struct("<4sHH32sfffffffffffHHHHI")  # 96 bytes
LAYER_STRUCT = struct.Struct("<32sffhBBI")                    # 48 bytes
COLLIDER_STRUCT = struct.Struct("<BBHffffffI")                # 32 bytes
DOOR_STRUCT = struct.Struct("<32s32sffffff")                  # 88 bytes
ENTITY_STRUCT = struct.Struct("<32s32sffI")                   # 76 bytes


def _build_morton_lut() -> np.ndarray:
    """Return 64-entry Morton (Z-order) index LUT for 8x8 PICA200 texture tiles."""
    lut = np.zeros(64, dtype=np.int32)
    for y in range(8):
        for x in range(8):
            lut[y * 8 + x] = (
                (x & 1)
                | ((y & 1) << 1)
                | ((x & 2) << 1)
                | ((y & 2) << 2)
                | ((x & 4) << 2)
                | ((y & 4) << 3)
            )
    return lut


MORTON_LUT = _build_morton_lut()


def _pack_fixed_str(text: str, size: int) -> bytes:
    """Encode UTF-8 string into fixed-size NUL-padded buffer (truncating safely if needed)."""
    raw = text.encode("utf-8")[: size - 1]
    return raw.ljust(size, b"\x00")


def _unpack_fixed_str(buf: bytes) -> str:
    """Decode NUL-terminated UTF-8 string from fixed-size buffer."""
    return buf.split(b"\x00", 1)[0].decode("utf-8", "replace")


def _next_pot(n: int, lo: int = 8) -> int:
    p = lo
    while p < n:
        p *= 2
    return p


def _stable_tag_hash(tag: str) -> int:
    return zlib.crc32(tag.encode("utf-8")) & 0xFFFFFFFF if tag else 0


class _ShelfPacker:
    """Simple shelf-based texture atlas packer with 1-px padding."""

    def __init__(self, width: int, height: int, pad: int = 1) -> None:
        self.w = width
        self.h = height
        self.pad = pad
        self.x = 0
        self.y = 0
        self.row_h = 0

    def add(self, iw: int, ih: int) -> tuple[int, int] | None:
        pw, ph = iw + self.pad, ih + self.pad
        if pw > self.w or ph > self.h:
            return None
        if self.x + pw > self.w:
            self.x = 0
            self.y += self.row_h
            self.row_h = 0
        if self.y + ph > self.h:
            return None
        pos = (self.x, self.y)
        self.x += pw
        self.row_h = max(self.row_h, ph)
        return pos


def _pack_pages(images: list[Image.Image], max_size: int = 1024) -> tuple[list[Image.Image], list[tuple[int, int, int]]]:
    """Pack RGBA images into power-of-two atlas pages."""
    if not images:
        raise ValueError("Cannot pack empty sprite frame list")
    order = sorted(range(len(images)), key=lambda i: -images[i].height)
    packers: list[_ShelfPacker] = []
    placements: list[tuple[int, int, int]] = [(0, 0, 0)] * len(images)

    for idx in order:
        im = images[idx]
        if im.width <= 0 or im.height <= 0:
            raise ValueError(f"Frame {idx} has invalid size {im.size}")
        for pi, pk in enumerate(packers):
            pos = pk.add(im.width, im.height)
            if pos is not None:
                placements[idx] = (pi, pos[0], pos[1])
                break
        else:
            pk = _ShelfPacker(max_size, max_size)
            pos = pk.add(im.width, im.height)
            if pos is None:
                raise ValueError(f"Frame {idx} ({im.size}) exceeds max page size {max_size}x{max_size}")
            packers.append(pk)
            placements[idx] = (len(packers) - 1, pos[0], pos[1])

    used: dict[int, tuple[int, int]] = {}
    for idx, (pi, x, y) in enumerate(placements):
        uw, uh = used.get(pi, (0, 0))
        used[pi] = (max(uw, x + images[idx].width), max(uh, y + images[idx].height))

    pages: list[Image.Image] = []
    for pi in range(len(packers)):
        uw, uh = used[pi]
        pages.append(Image.new("RGBA", (_next_pot(uw), _next_pot(uh)), (0, 0, 0, 0)))

    for idx, (pi, x, y) in enumerate(placements):
        pages[pi].paste(images[idx], (x, y))

    return pages, placements


def encode_pixels(img: Image.Image, fmt: int, morton: bool = True) -> bytes:
    """Encode an RGBA POT image into linear or 8x8 Morton-swizzled 3DS pixel bytes."""
    arr = np.asarray(img.convert("RGBA"), dtype=np.uint8)
    h, w, _ = arr.shape
    if (w & (w - 1)) != 0 or (h & (h - 1)) != 0 or w < 8 or h < 8:
        raise ValueError(f"Page dimensions must be power-of-two >= 8, got {w}x{h}")

    if fmt == TEX_FMT_RGBA8:
        # PICA200 RGBA8 byte order: A, B, G, R
        px = np.stack([arr[..., 3], arr[..., 2], arr[..., 1], arr[..., 0]], axis=-1).astype(np.uint8)
        bpp = 4
    elif fmt in (TEX_FMT_RGB565, TEX_FMT_RGBA4, TEX_FMT_RGBA5551):
        r, g, b, a = [arr[..., c].astype(np.uint16) for c in range(4)]
        if fmt == TEX_FMT_RGB565:
            val = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        elif fmt == TEX_FMT_RGBA4:
            val = ((r >> 4) << 12) | ((g >> 4) << 8) | ((b >> 4) << 4) | (a >> 4)
        else:
            val = ((r >> 3) << 11) | ((g >> 3) << 6) | ((b >> 3) << 1) | (a >> 7)
        px = val.astype("<u2").view(np.uint8).reshape(h, w, 2)
        bpp = 2
    else:
        raise ValueError(f"Unsupported texture format id: {fmt}")

    if not morton:
        return px.tobytes()

    tiles = px.reshape(h // 8, 8, w // 8, 8, bpp).transpose(0, 2, 1, 3, 4).reshape(h // 8, w // 8, 64, bpp)
    swizzled = np.empty_like(tiles)
    swizzled[:, :, MORTON_LUT, :] = tiles
    return swizzled.tobytes()


def decode_pixels(raw: bytes, width: int, height: int, fmt: int, morton: bool = True) -> np.ndarray:
    """Decode CVSP page bytes back into an (H, W, 4) uint8 RGBA array for verification."""
    bpp = 4 if fmt == TEX_FMT_RGBA8 else 2
    expected = width * height * bpp
    if len(raw) != expected:
        raise ValueError(f"Expected {expected} bytes for {width}x{height} fmt={fmt}, got {len(raw)}")

    buf = np.frombuffer(raw, dtype=np.uint8)
    if morton:
        swizzled = buf.reshape(height // 8, width // 8, 64, bpp)
        # encode did: swizzled[:, :, MORTON_LUT, :] = tiles
        # so inverse is: tiles = swizzled[:, :, MORTON_LUT, :]
        tiles = swizzled[:, :, MORTON_LUT, :]
        px = tiles.reshape(height // 8, width // 8, 8, 8, bpp).transpose(0, 2, 1, 3, 4).reshape(height, width, bpp)
    else:
        px = buf.reshape(height, width, bpp)

    if fmt == TEX_FMT_RGBA8:
        return np.stack([px[..., 3], px[..., 2], px[..., 1], px[..., 0]], axis=-1)

    vals = px.view("<u2").reshape(height, width)
    if fmt == TEX_FMT_RGBA5551:
        r = ((vals >> 11) & 0x1F) * 255 // 31
        g = ((vals >> 6) & 0x1F) * 255 // 31
        b = ((vals >> 1) & 0x1F) * 255 // 31
        a = (vals & 0x1) * 255
    elif fmt == TEX_FMT_RGBA4:
        r = ((vals >> 12) & 0xF) * 17
        g = ((vals >> 8) & 0xF) * 17
        b = ((vals >> 4) & 0xF) * 17
        a = (vals & 0xF) * 17
    elif fmt == TEX_FMT_RGB565:
        r = ((vals >> 11) & 0x1F) * 255 // 31
        g = ((vals >> 5) & 0x3F) * 255 // 63
        b = (vals & 0x1F) * 255 // 31
        a = np.full_like(r, 255)
    else:
        raise ValueError(f"Unsupported texture format id: {fmt}")

    return np.stack([r, g, b, a], axis=-1).astype(np.uint8)


def convert_sprite_manifest(
    manifest: dict[str, Any] | str | Path,
    base_dir: str | Path | None = None,
    out_path: str | Path | None = None,
) -> bytes:
    """Convert a sprite/animation manifest + PNG frames into CVSP v1 binary."""
    if isinstance(manifest, (str, Path)):
        mpath = Path(manifest)
        if base_dir is None:
            base_dir = mpath.parent
        data = json.loads(mpath.read_text(encoding="utf-8"))
    else:
        data = manifest
        base_dir = Path(base_dir or ".")

    ppu = float(data.get("ppu", 32.0))
    if ppu <= 0:
        raise ValueError(f"ppu must be > 0, got {ppu}")

    fmt_key = str(data.get("format", "RGBA5551")).upper()
    if fmt_key not in TEX_FORMAT_NAMES:
        raise ValueError(f"Unknown format {fmt_key}; expected one of {list(TEX_FORMAT_NAMES)}")
    fmt = TEX_FORMAT_NAMES[fmt_key]
    morton = bool(data.get("morton", True))

    frame_defs = data.get("frames") or []
    if not frame_defs:
        raise ValueError("Sprite manifest requires at least one entry in 'frames'")

    images: list[Image.Image] = []
    frame_names: dict[str, int] = {}
    pivots: list[tuple[float, float]] = []

    for idx, fdef in enumerate(frame_defs):
        name = str(fdef["name"])
        if name in frame_names:
            raise ValueError(f"Duplicate frame name: {name}")
        img_path = Path(base_dir) / str(fdef["image"])
        im = Image.open(img_path).convert("RGBA")
        pv = fdef.get("pivot", [0.5, 0.0])
        images.append(im)
        frame_names[name] = idx
        pivots.append((float(pv[0]), float(pv[1])))

    pages, placements = _pack_pages(images)

    palettes = data.get("palettes") or []
    anim_defs = data.get("animations") or []
    steps_flat: list[tuple[int, int, int, int]] = []
    anim_records: list[tuple[str, float, int, int, int, int]] = []

    for adef in anim_defs:
        aname = str(adef["name"])
        fps = float(adef.get("fps", 12.0))
        wrap_key = str(adef.get("wrap", "LOOP")).upper()
        if wrap_key not in WRAP_MODES:
            raise ValueError(f"Unknown wrap mode {wrap_key}")
        wrap = WRAP_MODES[wrap_key]
        loop_start = int(adef.get("loop_start", 0))
        first_step = len(steps_flat)
        steps = adef.get("steps") or []
        for st in steps:
            fname = str(st["frame"])
            if fname not in frame_names:
                raise ValueError(f"Animation '{aname}' references unknown frame '{fname}'")
            dur_ms = int(st.get("duration_ms", round(1000.0 / fps) if fps > 0 else 100))
            ev_id = int(st.get("event_id", 0))
            sflags = int(st.get("flags", 0))
            steps_flat.append((frame_names[fname], dur_ms, ev_id, sflags))
        anim_records.append((aname, fps, wrap, loop_start, first_step, len(steps)))

    chunks: list[bytes] = [
        CVSP_HDR_STRUCT.pack(
            b"CVSP",
            1,
            1 if morton else 0,
            ppu,
            len(pages),
            len(images),
            len(anim_records),
            len(palettes),
            len(steps_flat),
        )
    ]

    for pg in pages:
        encoded = encode_pixels(pg, fmt, morton=morton)
        chunks.append(PAGE_HDR_STRUCT.pack(pg.width, pg.height, fmt, 0, 0, len(encoded)))
        chunks.append(encoded)
        pad = (-len(encoded)) & 3
        if pad:
            chunks.append(b"\x00" * pad)

    for pal in palettes:
        pname = _pack_fixed_str(str(pal["name"]), 32)
        colors = pal["colors"]
        if len(colors) != 256:
            raise ValueError(f"Palette '{pal['name']}' must contain exactly 256 colors")
        chunks.append(pname)
        chunks.append(struct.pack("<256I", *[int(c) for c in colors]))

    for idx, ((pi, x, y), im, (pvx, pvy)) in enumerate(zip(placements, images, pivots)):
        # Unity pivot is bottom-up [0..1]; offset_x/y is top-left relative to pivot in +Y down screen pixels
        ox = round(-pvx * im.width)
        oy = round(-(1.0 - pvy) * im.height)
        chunks.append(FRAME_STRUCT.pack(pi, x, y, im.width, im.height, ox, oy, 0))

    for aname, fps, wrap, loop_start, first_step, count in anim_records:
        chunks.append(
            ANIM_CLIP_STRUCT.pack(_pack_fixed_str(aname, 32), fps, wrap, loop_start, first_step, count, 0)
        )

    for frame_idx, dur_ms, ev_id, sflags in steps_flat:
        chunks.append(ANIM_STEP_STRUCT.pack(frame_idx, dur_ms, ev_id, sflags))

    blob = b"".join(chunks)
    if out_path is not None:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_bytes(blob)
    return blob


def read_cvsp(source: bytes | str | Path) -> dict[str, Any]:
    """Parse a CVSP v1 binary buffer or file into structured metadata + raw page bytes."""
    buf = Path(source).read_bytes() if isinstance(source, (str, Path)) else source
    magic, ver, flags, ppu, npages, nframes, nanims, npals, nsteps = CVSP_HDR_STRUCT.unpack_from(buf, 0)
    if magic != b"CVSP" or ver != 1:
        raise ValueError(f"Invalid CVSP header: magic={magic!r}, ver={ver}")

    off = CVSP_HDR_STRUCT.size
    morton = bool(flags & 1)
    pages = []
    for _ in range(npages):
        w, h, fmt, comp, _, sz = PAGE_HDR_STRUCT.unpack_from(buf, off)
        off += PAGE_HDR_STRUCT.size
        pdata = buf[off : off + sz]
        off += sz + ((-sz) & 3)
        pages.append({"width": w, "height": h, "format": fmt, "compression": comp, "data": pdata})

    palettes = []
    for _ in range(npals):
        pname = _unpack_fixed_str(buf[off : off + 32])
        off += 32
        colors = list(struct.unpack_from("<256I", buf, off))
        off += 1024
        palettes.append({"name": pname, "colors": colors})

    frames = []
    for _ in range(nframes):
        pi, x, y, w, h, ox, oy, fflags = FRAME_STRUCT.unpack_from(buf, off)
        off += FRAME_STRUCT.size
        frames.append({"page": pi, "x": x, "y": y, "w": w, "h": h, "ox": ox, "oy": oy, "flags": fflags})

    anims = []
    for _ in range(nanims):
        aname_b, fps, wrap, ls, first, cnt, _ = ANIM_CLIP_STRUCT.unpack_from(buf, off)
        off += ANIM_CLIP_STRUCT.size
        anims.append({
            "name": _unpack_fixed_str(aname_b),
            "fps": fps,
            "wrap": wrap,
            "loop_start": ls,
            "first_step": first,
            "step_count": cnt,
        })

    steps = []
    for _ in range(nsteps):
        fi, dur, ev, sf = ANIM_STEP_STRUCT.unpack_from(buf, off)
        off += ANIM_STEP_STRUCT.size
        steps.append({"frame": fi, "duration_ms": dur, "event_id": ev, "flags": sf})

    return {
        "version": ver,
        "morton": morton,
        "ppu": ppu,
        "pages": pages,
        "palettes": palettes,
        "frames": frames,
        "anims": anims,
        "steps": steps,
    }


def convert_room_manifest(
    manifest: dict[str, Any] | str | Path,
    out_path: str | Path | None = None,
) -> bytes:
    """Convert a room manifest JSON (synthetic or extracted) into CVRM v1 binary."""
    data = json.loads(Path(manifest).read_text(encoding="utf-8")) if isinstance(manifest, (str, Path)) else manifest

    room_id = str(data["room_id"])
    origin = data.get("origin", [0.0, 0.0])
    ox, oy = float(origin[0]), float(origin[1])
    normalize = bool(data.get("normalize_from_origin", True))
    dx, dy = (-ox, -oy) if normalize else (0.0, 0.0)

    width_u = float(data["width_units"])
    height_u = float(data["height_units"])
    if width_u <= 0 or height_u <= 0:
        raise ValueError(f"Room dimensions must be positive, got {width_u}x{height_u}")
    ppu = float(data.get("ppu", 32.0))

    cam_b = data.get("camera_bounds", [ox, oy, ox + width_u, oy + height_u])
    cmin_x = float(cam_b[0]) + dx
    cmin_y = float(cam_b[1]) + dy
    cmax_x = float(cam_b[2]) + dx
    cmax_y = float(cam_b[3]) + dy

    sp = data.get("default_spawn", [ox + 2.0, oy + 2.0])
    spawn_x = float(sp[0]) + dx
    spawn_y = float(sp[1]) + dy

    layers = data.get("layers") or []
    colliders = data.get("colliders") or []
    doors = data.get("doors") or []
    entities = data.get("entities") or []

    chunks: list[bytes] = [
        CVRM_HDR_STRUCT.pack(
            b"CVRM",
            1,
            0,
            _pack_fixed_str(room_id, 32),
            ox,
            oy,
            width_u,
            height_u,
            ppu,
            cmin_x,
            cmin_y,
            cmax_x,
            cmax_y,
            spawn_x,
            spawn_y,
            len(layers),
            len(colliders),
            len(doors),
            len(entities),
            0,
        )
    ]

    for lyr in layers:
        bmode = BLEND_MODES.get(str(lyr.get("blend", "alpha")).lower(), 0)
        chunks.append(
            LAYER_STRUCT.pack(
                _pack_fixed_str(str(lyr["name"]), 32),
                float(lyr.get("parallax_x", 1.0)),
                float(lyr.get("parallax_y", 1.0)),
                int(lyr.get("sort_order", 0)),
                bmode,
                int(lyr.get("flags", 0)),
                _stable_tag_hash(str(lyr.get("art_ref", lyr["name"]))),
            )
        )

    for col in colliders:
        kname = str(col.get("kind", "SOLID_AABB")).upper()
        if kname not in COLLIDER_KINDS:
            raise ValueError(f"Unknown collider kind: {kname}")
        cflags = (1 if col.get("is_trigger", False) else 0) | (2 if col.get("active", True) else 0)
        cx, cy = float(col["x"]) + dx, float(col["y"]) + dy
        cw, ch = float(col["w"]), float(col["h"])
        p0, p1 = float(col.get("param0", 0.0)), float(col.get("param1", 0.0))
        chunks.append(
            COLLIDER_STRUCT.pack(
                COLLIDER_KINDS[kname],
                int(col.get("unity_layer", 0)),
                cflags,
                cx,
                cy,
                cw,
                ch,
                p0,
                p1,
                _stable_tag_hash(str(col.get("tag", ""))),
            )
        )

    for dr in doors:
        tx, ty = float(dr["trig_x"]) + dx, float(dr["trig_y"]) + dy
        tw, th = float(dr["trig_w"]), float(dr["trig_h"])
        sx, sy = float(dr["spawn_x"]) + dx, float(dr["spawn_y"]) + dy
        chunks.append(
            DOOR_STRUCT.pack(
                _pack_fixed_str(str(dr["id"]), 32),
                _pack_fixed_str(str(dr.get("target_room", "")), 32),
                tx,
                ty,
                tw,
                th,
                sx,
                sy,
            )
        )

    for ent in entities:
        chunks.append(
            ENTITY_STRUCT.pack(
                _pack_fixed_str(str(ent["name"]), 32),
                _pack_fixed_str(str(ent["kind"]), 32),
                float(ent["x"]) + dx,
                float(ent["y"]) + dy,
                int(ent.get("flags", 0)),
            )
        )

    blob = b"".join(chunks)
    if out_path is not None:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_bytes(blob)
    return blob


def read_cvrm(source: bytes | str | Path) -> dict[str, Any]:
    """Parse a CVRM v1 binary buffer or file into structured metadata."""
    buf = Path(source).read_bytes() if isinstance(source, (str, Path)) else source
    (
        magic,
        ver,
        flags,
        room_id_b,
        ox,
        oy,
        w_u,
        h_u,
        ppu,
        cmin_x,
        cmin_y,
        cmax_x,
        cmax_y,
        spx,
        spy,
        nlayers,
        ncols,
        ndoors,
        nents,
        _,
    ) = CVRM_HDR_STRUCT.unpack_from(buf, 0)
    if magic != b"CVRM" or ver != 1:
        raise ValueError(f"Invalid CVRM header: magic={magic!r}, ver={ver}")

    off = CVRM_HDR_STRUCT.size
    layers = []
    for _ in range(nlayers):
        nm_b, px, py, so, bm, lf, ah = LAYER_STRUCT.unpack_from(buf, off)
        off += LAYER_STRUCT.size
        layers.append({
            "name": _unpack_fixed_str(nm_b),
            "parallax_x": px,
            "parallax_y": py,
            "sort_order": so,
            "blend": bm,
            "flags": lf,
            "art_ref_hash": ah,
        })

    colliders = []
    for _ in range(ncols):
        kind, ul, cf, cx, cy, cw, ch, p0, p1, th = COLLIDER_STRUCT.unpack_from(buf, off)
        off += COLLIDER_STRUCT.size
        colliders.append({
            "kind": kind,
            "unity_layer": ul,
            "flags": cf,
            "x": cx,
            "y": cy,
            "w": cw,
            "h": ch,
            "param0": p0,
            "param1": p1,
            "tag_hash": th,
        })

    doors = []
    for _ in range(ndoors):
        did_b, tgt_b, tx, ty, tw, th, sx, sy = DOOR_STRUCT.unpack_from(buf, off)
        off += DOOR_STRUCT.size
        doors.append({
            "id": _unpack_fixed_str(did_b),
            "target_room": _unpack_fixed_str(tgt_b),
            "trig_x": tx,
            "trig_y": ty,
            "trig_w": tw,
            "trig_h": th,
            "spawn_x": sx,
            "spawn_y": sy,
        })

    entities = []
    for _ in range(nents):
        nm_b, kd_b, ex, ey, ef = ENTITY_STRUCT.unpack_from(buf, off)
        off += ENTITY_STRUCT.size
        entities.append({
            "name": _unpack_fixed_str(nm_b),
            "kind": _unpack_fixed_str(kd_b),
            "x": ex,
            "y": ey,
            "flags": ef,
        })

    return {
        "version": ver,
        "flags": flags,
        "room_id": _unpack_fixed_str(room_id_b),
        "origin": (ox, oy),
        "width_units": w_u,
        "height_units": h_u,
        "ppu": ppu,
        "camera_bounds": (cmin_x, cmin_y, cmax_x, cmax_y),
        "default_spawn": (spx, spy),
        "layers": layers,
        "colliders": colliders,
        "doors": doors,
        "entities": entities,
    }
