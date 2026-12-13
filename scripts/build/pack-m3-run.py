#!/usr/bin/env python3
"""Pack a verified Player_Run manifest and its local PNG sheet for M3."""

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from converters.cvstodia_conv.m1_sprite import extract_unity_sprite_rect
from converters.cvstodia_conv.m2_room import run_tex3ds_atlas


def pack_run(manifest, source, directory):
    if manifest["clip_name"] != "Player_Run" or manifest["loop"] is not True:
        raise ValueError("expected a looping Player_Run clip")
    frames = manifest["frames"]
    if len(frames) != manifest["frame_count"] or not 1 <= len(frames) <= 65535:
        raise ValueError("invalid frame count")
    source_bytes = source.read_bytes()
    source_hash = hashlib.sha256(source_bytes).hexdigest()
    if source_hash.lower() != manifest["source_sheet"]["sha256"].lower():
        raise ValueError("source PNG SHA-256 differs from the manifest")
    with Image.open(io.BytesIO(source_bytes)) as image:
        sheet = image.convert("RGBA")
    if list(sheet.size) != manifest["source_sheet"]["size"]:
        raise ValueError("source PNG dimensions differ from the manifest")

    with TemporaryDirectory(dir=directory.parent) as temporary:
        work = Path(temporary)
        images, records = [], []
        elapsed = 0
        for i, frame in enumerate(frames):
            duration = round(frame["duration_s"] * 1_000_000)
            if frame["index"] != i or round(frame["time_s"] * 1_000_000) != elapsed or not 0 < duration <= 0xFFFFFFFF:
                raise ValueError(f"frame {i}: invalid order or duration")
            if frame["ppu"] != 32:
                raise ValueError(f"frame {i}: expected 32 PPU")
            pixels, pivot = extract_unity_sprite_rect(sheet, tuple(frame["unity_rect"]), tuple(frame["pivot_unity_norm"]))
            if list(pixels.size) != frame["orig_size"]:
                raise ValueError(f"frame {i}: invalid rectangle")
            x, y, w, h = frame["crop"]
            box = (x, y, x + w, y + h)
            if pixels.getchannel("A").getbbox() != box:
                raise ValueError(f"frame {i}: alpha bounds differ from the manifest")
            ox, oy = frame["draw_offset_px"]
            if not (math.isclose(x - pivot[0], ox, abs_tol=1e-5) and math.isclose(y - pivot[1], oy, abs_tol=1e-5)):
                raise ValueError(f"frame {i}: draw offset differs from the verified pivot")
            path = work / f"frame_{i:05d}.png"
            pixels.crop(box).save(path)
            images.append(path)
            records.append((w, h, ox, oy, duration))
            elapsed += duration
        if elapsed != round(manifest["duration_s"] * 1_000_000):
            raise ValueError("frame durations do not match the clip duration")

        texture = work / "player.t3x"
        indices = run_tex3ds_atlas(images, texture, work / "player.h")
        data = bytearray(struct.pack("<4s6H", b"CVAN", 1, 0, 1, len(records), 1, 0))
        data.extend(struct.pack("<4H", 1, 1, 0, len(records)))
        for image, (w, h, ox, oy, duration) in zip(images, records):
            data.extend(struct.pack("<4H2fIfI", 0, indices[image.stem], w, h, ox, oy, duration, 32, 0))
        descriptor = work / "player.cvan"
        descriptor.write_bytes(data)
        directory.mkdir(exist_ok=True)
        texture.replace(directory / texture.name)
        descriptor.replace(directory / descriptor.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    pack_run(json.loads(args.manifest.read_text(encoding="utf-8")), args.sheet, args.output)


if __name__ == "__main__":
    main()
