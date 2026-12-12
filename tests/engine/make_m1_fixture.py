#!/usr/bin/env python3
"""Generate the M1 fixture and verify the texels in the resulting T3X."""

import argparse
from pathlib import Path
import struct
import subprocess

from PIL import Image


PATTERN = (
    "RRR.....G",
    "RR....GGG",
    "R.....GGG",
    ".........",
    "..MMMMM..",
    "..MMMMM..",
    "..MMMMM..",
    "..MMMMM..",
    "BB.......",
    "BBB......",
    "BBB.....Y",
    "BBBB...YY",
    "BBBB..YYY",
)
PALETTE = {
    "R": (255, 48, 48, 255),
    "G": (40, 255, 85, 255),
    "B": (55, 112, 255, 255),
    "Y": (255, 224, 48, 255),
    "M": (255, 60, 192, 128),
    ".": (0, 0, 0, 0),
}


def rgba_at(texels, texture_width, x, y):
    # PICA200 orders 8x8 tiles by row and interleaves the bits of X and Y inside each tile.
    tile = (y // 8) * (texture_width // 8) + x // 8
    morton = 0
    for bit in range(3):
        morton |= ((x >> bit) & 1) << (2 * bit)
        morton |= ((y >> bit) & 1) << (2 * bit + 1)
    index = (64 * tile + morton) * 4
    return tuple(texels[index:index + 4][::-1])  # RGBA8 is stored in ABGR byte order.


def verify_texture(path):
    t3x = path.read_bytes()
    count, texture_params, color_format, mipmaps = struct.unpack_from("<HBBB", t3x)
    width, height = 8 << (texture_params & 7), 8 << ((texture_params >> 3) & 7)
    if (count, color_format, mipmaps, texture_params >> 6) != (1, 0, 0, 0):
        raise ValueError("Expected one RGBA8 subtexture without mipmaps")
    crop_width, crop_height, left, top, right, bottom = struct.unpack_from("<6H", t3x, 5)
    if (crop_width, crop_height) != (9, 13) or not (left < right <= 1024 and bottom < top <= 1024):
        raise ValueError("Unexpected subtexture size or orientation")
    if (right - left) * width != 1024 * crop_width or (top - bottom) * height != 1024 * crop_height:
        raise ValueError("Subtexture UVs do not match its pixel dimensions")

    uncompressed_size = width * height * 4
    if t3x[17:21] != bytes((0,)) + uncompressed_size.to_bytes(3, "little"):
        raise ValueError("Expected the uncompressed tex3ds payload")
    texels = t3x[21:]
    if len(texels) != uncompressed_size:
        raise ValueError("Incorrect byte count in the tex3ds payload")

    x0, y0 = left * width // 1024, (1024 - top) * height // 1024
    for y, row in enumerate(PATTERN):
        for x, symbol in enumerate(row):
            pixel = rgba_at(texels, width, x0 + x, y0 + y)
            expected = PALETTE[symbol]
            if pixel[3] != expected[3] or (expected[3] > 0 and pixel != expected):
                raise ValueError(f"Incorrect texel at ({x}, {y}): {pixel}, expected {expected}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--tex3ds", default="/opt/devkitpro/tools/bin/tex3ds")
    args = parser.parse_args()
    sd_dir = args.output_dir / "cvstodia-m1"
    sd_dir.mkdir(parents=True, exist_ok=True)

    frame = args.output_dir / "frame.png"
    image = Image.new("RGBA", (9, 13))
    image.putdata([PALETTE[symbol] for row in PATTERN for symbol in row])
    image.save(frame)

    texture = sd_dir / "sprite.t3x"
    subprocess.run([args.tex3ds, "-f", "rgba8", "-z", "none", "-o", texture, frame], check=True)
    verify_texture(texture)
    (sd_dir / "sprite.cvsm").write_bytes(struct.pack("<4s8H3f", b"CVSM", 1, 0, 16, 24, 3, 5, 9, 13,
                                                  7.5, 22.0, 32.0))
    print(f"OK: orientacion y alfa (0, 128, 255) de los 117 texels en {texture}")


if __name__ == "__main__":
    main()
