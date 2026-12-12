#!/usr/bin/env python3
"""Check the uncompressed RGBA8 pages referenced by the shared M2 fixture."""

import argparse
from pathlib import Path
import struct


def read_page(path):
    data = path.read_bytes()
    count, params, color_format, mipmaps = struct.unpack_from("<HBBB", data)
    if not count or params >> 6 or color_format or mipmaps:
        raise ValueError(f"{path.name}: expected an RGBA8 atlas without mipmaps")
    width, height = 8 << (params & 7), 8 << ((params >> 3) & 7)
    texture_bytes = width * height * 4
    payload_offset = 5 + 12 * count
    payload_header = b"\0" + texture_bytes.to_bytes(3, "little")
    if data[payload_offset:payload_offset + 4] != payload_header:
        raise ValueError(f"{path.name}: incorrect uncompressed payload header")
    if len(data) != payload_offset + 4 + texture_bytes:
        raise ValueError(f"{path.name}: incorrect uncompressed payload length")

    for index in range(count):
        w, h, left, top, right, bottom = struct.unpack_from("<6H", data, 5 + 12 * index)
        if not (left < right <= 1024 and top <= 1024 and bottom <= 1024 and top != bottom):
            raise ValueError(f"{path.name}: invalid UV coordinates for image {index}")
        # A rotated atlas entry uses U for the image's vertical axis.
        if top < bottom:
            u_span, v_span = bottom - top, right - left
            u_pixels, v_pixels = h, w
        else:
            u_span, v_span = right - left, top - bottom
            u_pixels, v_pixels = w, h
        if u_span * width != u_pixels * 1024 or v_span * height != v_pixels * 1024:
            raise ValueError(f"{path.name}: incorrect UV span for image {index}")
    return count, width, height, texture_bytes


def verify_package(directory):
    room = (directory / "room.cvly").read_bytes()
    magic, version, layers, pages, reserved, pieces = struct.unpack_from("<4s4HI", room)
    if (magic, version, reserved) != (b"CVLY", 1, 0) or len(room) != 40 + 16 * layers + 12 * pieces:
        raise ValueError("room.cvly: incorrect header or table length")

    counts = []
    total_bytes = 0
    for index in range(pages):
        name = f"page-{index}.t3x"
        count, width, height, texture_bytes = read_page(directory / name)
        print(f"{name}: RGBA8 {width}x{height}, {count} subtextures, {texture_bytes} texture bytes")
        counts.append(count)
        total_bytes += texture_bytes
    for index in range(pieces):
        page, subtexture = struct.unpack_from("<2H", room, 40 + 16 * layers + 12 * index + 8)
        if page >= pages or subtexture >= counts[page]:
            raise ValueError(f"room.cvly: invalid page/subtexture in piece {index}")
    print(f"OK: {pieces} references and {total_bytes} texture bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        verify_package(args.directory)
    except (OSError, ValueError, struct.error) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
