"""M3 collision descriptor converter (room.cvco v1)."""

from __future__ import annotations

import hashlib
import json
import math
import struct
from pathlib import Path
from typing import Any

CVCO_MAGIC = b"CVCO"
CVCO_VERSION = 1
CVCO_HEADER_STRUCT = struct.Struct("<4sHHIff")  # 20 bytes little-endian
CVCO_RECORD_STRUCT = struct.Struct("<HHffff")   # 20 bytes little-endian

CVCO_TYPE_SOLID_BOX = 0
CVCO_TYPE_ONEWAY_PLATFORM = 1
CVCO_TYPE_SLOPE = 2
CVCO_VALID_TYPES = frozenset({CVCO_TYPE_SOLID_BOX, CVCO_TYPE_ONEWAY_PLATFORM, CVCO_TYPE_SLOPE})

D17Z01S01_ORIGIN_WORLD = (-1006.0, 48.0)
D17Z01S01_PPU = 32.0


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _require_finite(name: str, value: float) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric, got bool")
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


def unity_to_cvco_px(
    wx: float,
    wy: float,
    origin: tuple[float, float] = D17Z01S01_ORIGIN_WORLD,
    ppu: float = D17Z01S01_PPU,
) -> tuple[float, float]:
    """Convert Unity world coordinates (+X right, +Y up) to CVCO reference pixels (+X right, +Y down)."""
    ox = _require_finite("origin_x", origin[0])
    oy = _require_finite("origin_y", origin[1])
    scale = _require_finite("ppu", ppu)
    if scale <= 0.0:
        raise ValueError(f"ppu must be > 0, got {scale}")
    return ((_require_finite("wx", wx) - ox) * scale, (oy - _require_finite("wy", wy)) * scale)


def validate_cvco_data(
    spawn_x: float,
    spawn_y: float,
    shapes: list[dict[str, Any]],
    *,
    version: int = CVCO_VERSION,
    reserved: int = 0,
) -> None:
    """Validate all room.cvco v1 invariants per docs/M3.md."""
    if version != CVCO_VERSION:
        raise ValueError(f"Unsupported CVCO version: {version}")
    if reserved != 0:
        raise ValueError(f"CVCO header reserved field must be 0, got {reserved}")

    _require_u32("count", len(shapes))
    _require_finite("spawn_x", spawn_x)
    _require_finite("spawn_y", spawn_y)

    for idx, shape in enumerate(shapes):
        stype = _require_u16(f"shapes[{idx}].type", shape["type"])
        sres = _require_u16(f"shapes[{idx}].reserved", shape.get("reserved", 0))
        if sres != 0:
            raise ValueError(f"shapes[{idx}].reserved must be 0, got {sres}")
        if stype not in CVCO_VALID_TYPES:
            raise ValueError(f"shapes[{idx}].type invalid: {stype}")

        x0 = _require_finite(f"shapes[{idx}].x0", shape["x0"])
        y0 = _require_finite(f"shapes[{idx}].y0", shape["y0"])
        x1 = _require_finite(f"shapes[{idx}].x1", shape["x1"])
        y1 = _require_finite(f"shapes[{idx}].y1", shape["y1"])

        if x0 >= x1:
            raise ValueError(f"shapes[{idx}] requires x0 < x1, got ({x0}, {x1})")
        if stype == CVCO_TYPE_SOLID_BOX and y0 >= y1:
            raise ValueError(f"shapes[{idx}] type 0 (solid box) requires y0 < y1, got ({y0}, {y1})")
        if stype == CVCO_TYPE_ONEWAY_PLATFORM and y0 != y1:
            raise ValueError(f"shapes[{idx}] type 1 (one-way platform) requires y0 == y1, got ({y0}, {y1})")
        if stype == CVCO_TYPE_SLOPE and y0 == y1:
            raise ValueError(f"shapes[{idx}] type 2 (slope) requires y0 != y1, got ({y0}, {y1})")


def pack_cvco(
    spawn_x: float,
    spawn_y: float,
    shapes: list[dict[str, Any]],
) -> bytes:
    """Pack a validated CVCO v1 binary buffer (20B header + 20B/shape)."""
    validate_cvco_data(spawn_x, spawn_y, shapes)
    chunks = [
        CVCO_HEADER_STRUCT.pack(
            CVCO_MAGIC,
            CVCO_VERSION,
            0,
            len(shapes),
            float(spawn_x),
            float(spawn_y),
        )
    ]
    for shape in shapes:
        chunks.append(
            CVCO_RECORD_STRUCT.pack(
                int(shape["type"]),
                0,
                float(shape["x0"]),
                float(shape["y0"]),
                float(shape["x1"]),
                float(shape["y1"]),
            )
        )
    return b"".join(chunks)


def read_cvco(source: bytes | str | Path) -> dict[str, Any]:
    """Parse and strictly validate a room.cvco v1 binary file or buffer."""
    buf = Path(source).read_bytes() if isinstance(source, (str, Path)) else source
    if len(buf) < CVCO_HEADER_STRUCT.size:
        raise ValueError(
            f"CVCO buffer too small for header: {len(buf)} < {CVCO_HEADER_STRUCT.size}"
        )

    magic, version, reserved, count, spawn_x, spawn_y = CVCO_HEADER_STRUCT.unpack_from(buf, 0)

    if magic != CVCO_MAGIC:
        raise ValueError(f"Invalid CVCO magic: {magic!r}")
    if version != CVCO_VERSION:
        raise ValueError(f"Unsupported CVCO version: {version}")
    if reserved != 0:
        raise ValueError(f"CVCO header reserved field must be 0, got {reserved}")

    expected_size = CVCO_HEADER_STRUCT.size + count * CVCO_RECORD_STRUCT.size
    if len(buf) != expected_size:
        raise ValueError(
            f"CVCO exact size mismatch: expected {expected_size} bytes "
            f"(20 + {count}*20), got {len(buf)}"
        )

    shapes: list[dict[str, Any]] = []
    offset = CVCO_HEADER_STRUCT.size
    for _ in range(count):
        stype, sres, x0, y0, x1, y1 = CVCO_RECORD_STRUCT.unpack_from(buf, offset)
        offset += CVCO_RECORD_STRUCT.size
        shapes.append(
            {
                "type": stype,
                "reserved": sres,
                "x0": x0,
                "y0": y0,
                "x1": x1,
                "y1": y1,
            }
        )

    validate_cvco_data(spawn_x, spawn_y, shapes, version=version, reserved=reserved)

    return {
        "magic": magic.decode("ascii"),
        "version": version,
        "reserved": reserved,
        "count": count,
        "spawn_x": spawn_x,
        "spawn_y": spawn_y,
        "shapes": shapes,
    }


def convert_m3_collision(
    manifest: dict[str, Any] | str | Path,
    out_path: str | Path | None = None,
) -> dict[str, Any]:
    """Convert an M3 collision manifest JSON into room.cvco v1 and verify by re-reading."""
    if isinstance(manifest, (str, Path)):
        manifest_path = Path(manifest).resolve()
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        data = dict(manifest)

    spawn = data["spawn"]
    if len(spawn) != 2:
        raise ValueError(f"spawn must have 2 coordinates [x, y], got {spawn}")
    spawn_x, spawn_y = float(spawn[0]), float(spawn[1])

    shapes: list[dict[str, Any]] = []
    for raw in data["shapes"]:
        shapes.append(
            {
                "type": int(raw["type"]),
                "reserved": int(raw.get("reserved", 0)),
                "x0": float(raw["x0"]),
                "y0": float(raw["y0"]),
                "x1": float(raw["x1"]),
                "y1": float(raw["y1"]),
            }
        )

    blob = pack_cvco(spawn_x, spawn_y, shapes)
    parsed = read_cvco(blob)

    written_path: str | None = None
    if out_path is not None:
        dst = Path(out_path)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(blob)
        parsed = read_cvco(dst)
        written_path = str(dst)

    return {
        "cvco_path": written_path,
        "size_bytes": len(blob),
        "sha256": _sha256_bytes(blob),
        "cvco": parsed,
    }


def synthetic_m3_manifest() -> dict[str, Any]:
    """Return the exact synthetic M3 fixture manifest defined in docs/M3.md."""
    return {
        "name": "M3_Synthetic_Fixture",
        "spawn": [64.0, 192.0],
        "body_size_px": [16.0, 32.0],
        "shapes": [
            {"type": CVCO_TYPE_SOLID_BOX, "x0": 0.0, "y0": 192.0, "x1": 448.0, "y1": 224.0, "label": "solid_floor"},
            {"type": CVCO_TYPE_SOLID_BOX, "x0": 448.0, "y0": 80.0, "x1": 464.0, "y1": 224.0, "label": "solid_wall"},
            {"type": CVCO_TYPE_ONEWAY_PLATFORM, "x0": 96.0, "y0": 136.0, "x1": 176.0, "y1": 136.0, "label": "upper_platform"},
            {"type": CVCO_TYPE_SLOPE, "x0": 272.0, "y0": 192.0, "x1": 336.0, "y1": 160.0, "label": "ramp"},
            {"type": CVCO_TYPE_SOLID_BOX, "x0": 336.0, "y0": 160.0, "x1": 400.0, "y1": 224.0, "label": "solid_landing"},
        ],
    }


def generate_synthetic_m3_fixture(
    out_dir: str | Path,
    *,
    write_manifest: bool = True,
) -> dict[str, Any]:
    """Generate the shared M3 synthetic room.cvco (120 bytes) and optional manifest.json."""
    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)
    manifest = synthetic_m3_manifest()
    if write_manifest:
        manifest_path = out_p / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    else:
        manifest_path = None
    res = convert_m3_collision(manifest, out_path=out_p / "room.cvco")
    if manifest_path is not None:
        res["manifest_path"] = str(manifest_path)
    return res
