"""M1 static sprite converter (CVSM v1 descriptor + RGBA8 Tex3DS .t3x texture)."""

from __future__ import annotations

import json
import math
import shutil
import struct
import subprocess
from pathlib import Path
from typing import Any, Callable

from PIL import Image

CVSM_MAGIC = b"CVSM"
CVSM_VERSION = 1
CVSM_STRUCT = struct.Struct("<4sHHHHHHHHfff")  # 32 bytes little-endian


def _win_to_wsl_path(path: Path) -> str:
    """Convert an absolute Windows path (e.g. E:\\foo\\bar) to /mnt/e/foo/bar."""
    resolved = path.resolve()
    drive = resolved.drive.rstrip(":").lower()
    if not drive:
        return resolved.as_posix()
    rest = resolved.as_posix().split(":", 1)[1].lstrip("/")
    return f"/mnt/{drive}/{rest}"


def validate_cvsm_fields(
    orig_w: int,
    orig_h: int,
    crop_x: int,
    crop_y: int,
    crop_w: int,
    crop_h: int,
    pivot_x: float,
    pivot_y: float,
    ppu: float,
    reserved: int = 0,
    version: int = CVSM_VERSION,
) -> None:
    """Validate all CVSM v1 invariants per docs/M1.md."""
    if version != CVSM_VERSION:
        raise ValueError(f"Unsupported CVSM version: {version}")
    if reserved != 0:
        raise ValueError(f"CVSM reserved field must be 0, got {reserved}")
    for name, val in (
        ("orig_w", orig_w),
        ("orig_h", orig_h),
        ("crop_x", crop_x),
        ("crop_y", crop_y),
        ("crop_w", crop_w),
        ("crop_h", crop_h),
    ):
        if not isinstance(val, int) or val < 0 or val > 0xFFFF:
            raise ValueError(f"{name} out of u16 range: {val}")
    if orig_w <= 0 or orig_h <= 0:
        raise ValueError(f"Original dimensions must be positive, got {orig_w}x{orig_h}")
    if crop_w <= 0 or crop_h <= 0:
        raise ValueError(f"Crop dimensions must be positive, got {crop_w}x{crop_h}")
    if crop_x + crop_w > orig_w or crop_y + crop_h > orig_h:
        raise ValueError(
            f"Crop ({crop_x}, {crop_y}, {crop_w}, {crop_h}) exceeds original frame {orig_w}x{orig_h}"
        )
    for name, val in (("pivot_x", pivot_x), ("pivot_y", pivot_y), ("ppu", ppu)):
        if not math.isfinite(val):
            raise ValueError(f"{name} must be finite, got {val}")
    if ppu <= 0.0:
        raise ValueError(f"ppu must be > 0, got {ppu}")


def pack_cvsm(
    orig_w: int,
    orig_h: int,
    crop_x: int,
    crop_y: int,
    crop_w: int,
    crop_h: int,
    pivot_x: float,
    pivot_y: float,
    ppu: float,
) -> bytes:
    """Pack a validated 32-byte little-endian CVSM v1 descriptor."""
    validate_cvsm_fields(orig_w, orig_h, crop_x, crop_y, crop_w, crop_h, pivot_x, pivot_y, ppu)
    return CVSM_STRUCT.pack(
        CVSM_MAGIC,
        CVSM_VERSION,
        0,
        orig_w,
        orig_h,
        crop_x,
        crop_y,
        crop_w,
        crop_h,
        float(pivot_x),
        float(pivot_y),
        float(ppu),
    )


def read_cvsm(source: bytes | str | Path) -> dict[str, Any]:
    """Parse and strictly validate a 32-byte CVSM v1 descriptor."""
    buf = Path(source).read_bytes() if isinstance(source, (str, Path)) else source
    if len(buf) != CVSM_STRUCT.size:
        raise ValueError(f"CVSM descriptor must be exactly {CVSM_STRUCT.size} bytes, got {len(buf)}")
    magic, version, reserved, ow, oh, cx, cy, cw, ch, px, py, ppu = CVSM_STRUCT.unpack(buf)
    if magic != CVSM_MAGIC:
        raise ValueError(f"Invalid CVSM magic: {magic!r}")
    validate_cvsm_fields(ow, oh, cx, cy, cw, ch, px, py, ppu, reserved=reserved, version=version)
    return {
        "magic": magic.decode("ascii"),
        "version": version,
        "reserved": reserved,
        "orig_w": ow,
        "orig_h": oh,
        "crop_x": cx,
        "crop_y": cy,
        "crop_w": cw,
        "crop_h": ch,
        "pivot_x": px,
        "pivot_y": py,
        "ppu": ppu,
        "draw_offset_x": cx - px,
        "draw_offset_y": cy - py,
    }


def compute_draw_offset(desc: dict[str, Any]) -> tuple[float, float]:
    """Return (dx, dy) such that draw_corner = anchor + (dx, dy)."""
    return (float(desc["crop_x"]) - float(desc["pivot_x"]), float(desc["crop_y"]) - float(desc["pivot_y"]))


def unity_pivot_to_top_left_px(
    norm_x: float,
    norm_y: float,
    orig_w: float,
    orig_h: float,
) -> tuple[float, float]:
    """Convert Unity Sprite m_Pivot (normalized bottom-left, +Y up) to top-left pixel coords (+Y down)."""
    return (float(norm_x) * float(orig_w), (1.0 - float(norm_y)) * float(orig_h))


def extract_unity_sprite_rect(
    sheet_im: Image.Image,
    unity_rect: tuple[float, float, float, float],
    unity_pivot_norm: tuple[float, float] | None = None,
) -> tuple[Image.Image, tuple[float, float] | None]:
    """Extract a single frame from a Unity Texture2D sheet using bottom-left m_Rect [x, y, w, h].
    Returns (cropped_frame_im, pivot_in_frame_top_left_px).
    """
    sw, sh = sheet_im.size
    rx, ry, rw, rh = [float(v) for v in unity_rect]
    x0_f = rx
    y0_f = sh - (ry + rh)
    x1_f = rx + rw
    y1_f = sh - ry
    ix0, iy0 = round(x0_f), round(y0_f)
    ix1, iy1 = round(x1_f), round(y1_f)
    if ix0 < 0 or iy0 < 0 or ix1 > sw or iy1 > sh or ix1 <= ix0 or iy1 <= iy0:
        raise ValueError(f"unity_sprite_rect {unity_rect} maps out of bounds on {sw}x{sh} sheet: {(ix0, iy0, ix1, iy1)}")
    frame_im = sheet_im.crop((ix0, iy0, ix1, iy1))
    if unity_pivot_norm is None:
        return frame_im, None
    # Exact pivot in sheet top-left coordinates, then expressed relative to (ix0, iy0)
    px_norm, py_norm = float(unity_pivot_norm[0]), float(unity_pivot_norm[1])
    sheet_piv_x = rx + px_norm * rw
    sheet_piv_y = sh - (ry + py_norm * rh)
    return frame_im, (sheet_piv_x - ix0, sheet_piv_y - iy0)


def resolve_m1_metadata(meta: dict[str, Any], img_size: tuple[int, int], alpha_bbox: tuple[int, int, int, int] | None) -> dict[str, Any]:
    """Normalize M1 metadata JSON into explicit orig/crop/pivot/ppu fields."""
    img_w, img_h = img_size
    orig_w = int(meta.get("orig_w", meta.get("orig_width", img_w)))
    orig_h = int(meta.get("orig_h", meta.get("orig_height", img_h)))
    ppu = float(meta["ppu"])

    if "crop" in meta and meta["crop"] is not None:
        c = meta["crop"]
        if isinstance(c, dict):
            cx, cy, cw, ch = int(c["x"]), int(c["y"]), int(c["w"]), int(c["h"])
        else:
            cx, cy, cw, ch = int(c[0]), int(c[1]), int(c[2]), int(c[3])
    elif meta.get("auto_crop", True):
        if alpha_bbox is None:
            raise ValueError("Cannot auto-crop a fully transparent image")
        x0, y0, x1, y1 = alpha_bbox
        cx, cy, cw, ch = x0, y0, x1 - x0, y1 - y0
    else:
        cx, cy, cw, ch = 0, 0, orig_w, orig_h

    if "pivot_top_left_px" in meta:
        pv = meta["pivot_top_left_px"]
        px, py = float(pv[0]), float(pv[1])
    elif "pivot_unity_norm" in meta:
        pv = meta["pivot_unity_norm"]
        px, py = unity_pivot_to_top_left_px(float(pv[0]), float(pv[1]), orig_w, orig_h)
    elif "pivot" in meta:
        pv = meta["pivot"]
        space = str(meta.get("pivot_space", "top_left_px")).lower()
        if space == "unity_normalized":
            px, py = unity_pivot_to_top_left_px(float(pv[0]), float(pv[1]), orig_w, orig_h)
        elif space == "top_left_px":
            px, py = float(pv[0]), float(pv[1])
        else:
            raise ValueError(f"Unsupported pivot_space: {space}")
    else:
        raise ValueError("Metadata must specify 'pivot', 'pivot_top_left_px', or 'pivot_unity_norm'")

    validate_cvsm_fields(orig_w, orig_h, cx, cy, cw, ch, px, py, ppu)
    return {
        "orig_w": orig_w,
        "orig_h": orig_h,
        "crop_x": cx,
        "crop_y": cy,
        "crop_w": cw,
        "crop_h": ch,
        "pivot_x": px,
        "pivot_y": py,
        "ppu": ppu,
    }


def run_tex3ds(frame_png: Path, out_t3x: Path, wsl_distro: str = "Ubuntu") -> None:
    """Invoke tex3ds -f rgba8 -z none -o <out_t3x> <frame_png> natively or via WSL."""
    native = shutil.which("tex3ds")
    if native:
        cmd = [native, "-f", "rgba8", "-z", "none", "-o", str(out_t3x), str(frame_png)]
        res = subprocess.run(cmd, capture_output=True, text=True)
    else:
        in_wsl = _win_to_wsl_path(frame_png)
        out_wsl = _win_to_wsl_path(out_t3x)
        shell_cmd = f"/opt/devkitpro/tools/bin/tex3ds -f rgba8 -z none -o '{out_wsl}' '{in_wsl}'"
        cmd = ["wsl", "-d", wsl_distro, "--", "bash", "-lc", shell_cmd]
        res = subprocess.run(cmd, capture_output=True, text=True)

    if res.returncode != 0:
        raise RuntimeError(
            f"tex3ds failed (rc={res.returncode}): stdout={res.stdout.strip()} stderr={res.stderr.strip()}"
        )
    if not out_t3x.exists() or out_t3x.stat().st_size == 0:
        raise RuntimeError(f"tex3ds did not produce a non-empty file at {out_t3x}")


def convert_m1_sprite(
    image_path: str | Path,
    metadata: dict[str, Any] | str | Path,
    out_dir: str | Path,
    *,
    tex3ds_runner: Callable[[Path, Path], None] | None = None,
    wsl_distro: str = "Ubuntu",
) -> dict[str, Any]:
    """Crop PNG according to M1 metadata and emit frame.png, sprite.cvsm, and sprite.t3x."""
    img_p = Path(image_path)
    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)

    meta = json.loads(Path(metadata).read_text(encoding="utf-8")) if isinstance(metadata, (str, Path)) else dict(metadata)

    with Image.open(img_p) as raw_im:
        im = raw_im.convert("RGBA")

    # Optional: if AssetRipper exported the full Texture2D sheet for a Sprite, slice out m_Rect first
    if "unity_sprite_rect" in meta and meta["unity_sprite_rect"] is not None:
        u_rect = tuple(float(v) for v in meta["unity_sprite_rect"])
        u_piv = None
        if "pivot_unity_norm" in meta:
            u_piv = tuple(float(v) for v in meta["pivot_unity_norm"])
        elif "pivot" in meta and str(meta.get("pivot_space", "")).lower() == "unity_normalized":
            u_piv = tuple(float(v) for v in meta["pivot"])
        im, frame_piv = extract_unity_sprite_rect(im, u_rect, u_piv)
        if frame_piv is not None:
            meta = dict(meta)
            meta["pivot_top_left_px"] = [frame_piv[0], frame_piv[1]]
            meta.setdefault("orig_w", im.width)
            meta.setdefault("orig_h", im.height)

    alpha_bbox = im.getchannel("A").getbbox()
    resolved = resolve_m1_metadata(meta, im.size, alpha_bbox)

    ow, oh = resolved["orig_w"], resolved["orig_h"]
    cx, cy, cw, ch = resolved["crop_x"], resolved["crop_y"], resolved["crop_w"], resolved["crop_h"]

    if im.size == (ow, oh):
        cropped = im.crop((cx, cy, cx + cw, cy + ch))
    elif im.size == (cw, ch) and meta.get("input_is_precropped", False):
        cropped = im
    else:
        raise ValueError(
            f"Input image size {im.size} does not match orig {ow}x{oh} (or pre-cropped {cw}x{ch})"
        )

    if cropped.size != (cw, ch):
        raise ValueError(f"Cropped image size {cropped.size} != expected {cw}x{ch}")

    frame_png = out_p / "frame.png"
    cvsm_path = out_p / "sprite.cvsm"
    t3x_path = out_p / "sprite.t3x"

    cropped.save(frame_png, format="PNG")
    cvsm_bytes = pack_cvsm(
        ow,
        oh,
        cx,
        cy,
        cw,
        ch,
        resolved["pivot_x"],
        resolved["pivot_y"],
        resolved["ppu"],
    )
    cvsm_path.write_bytes(cvsm_bytes)

    runner = tex3ds_runner if tex3ds_runner is not None else (lambda src, dst: run_tex3ds(src, dst, wsl_distro=wsl_distro))
    runner(frame_png, t3x_path)

    parsed = read_cvsm(cvsm_bytes)
    return {
        "frame_png": str(frame_png),
        "cvsm_path": str(cvsm_path),
        "t3x_path": str(t3x_path),
        "cvsm": parsed,
        "cvsm_hex": cvsm_bytes.hex(),
        "t3x_size": t3x_path.stat().st_size,
    }


def generate_synthetic_m1_fixture(out_dir: str | Path) -> tuple[Path, Path]:
    """Generate the exact M1 synthetic fixture specified in docs/M1.md:
    orig 16x24, crop (3, 5, 9, 13), pivot (7.5, 22.0), ppu 32.0 -> draw_offset (-4.5, -17.0).
    Uses asymmetric corner colors and a translucent strip to catch flips, rotations, and alpha bugs.
    """
    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)

    im = Image.new("RGBA", (16, 24), (0, 0, 0, 0))
    px = im.load()
    cx, cy, cw, ch = 3, 5, 9, 13
    for ly in range(ch):
        for lx in range(cw):
            x, y = cx + lx, cy + ly
            # Asymmetric translucent interior band (rows 5..7)
            if 5 <= ly <= 7:
                px[x, y] = (200, 120, 40, 128)
            # Top-left 3x3: bright red (opaque)
            elif lx < 3 and ly < 3:
                px[x, y] = (255, 32, 32, 255)
            # Top-right 3x3: bright green (opaque)
            elif lx >= cw - 3 and ly < 3:
                px[x, y] = (32, 255, 64, 255)
            # Bottom-left 3x3: bright blue (opaque)
            elif lx < 3 and ly >= ch - 3:
                px[x, y] = (48, 96, 255, 255)
            # Bottom-right 3x3: bright yellow (opaque)
            elif lx >= cw - 3 and ly >= ch - 3:
                px[x, y] = (255, 240, 32, 255)
            # Asymmetric diagonal marker
            elif lx == ly % cw:
                px[x, y] = (255, 255, 255, 255)
            else:
                px[x, y] = (96, 48, 128, 255)

    png_path = out_p / "synthetic_frame.png"
    meta_path = out_p / "synthetic_meta.json"
    im.save(png_path, format="PNG")

    meta = {
        "name": "M1_Synthetic_Fixture",
        "orig_w": 16,
        "orig_h": 24,
        "crop": [3, 5, 9, 13],
        "pivot": [7.5, 22.0],
        "pivot_space": "top_left_px",
        "ppu": 32.0,
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return png_path, meta_path
