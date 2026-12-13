#!/usr/bin/env python3
"""Pack pose manifests into one CVAN v1 and T3X pair."""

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


POSE_NAMES = {
    "idle": 0, "run": 1, "jump": 2, "fall": 3, "dash": 4,
    "player_idle": 0, "player_run": 1, "player_jump": 2, "player_fall": 3,
    "player_dash": 4, "penitent_dodge_anim": 4,
    "windup": 5, "active": 6, "recovery": 7, "down": 8,
    "target_idle": 9, "target_windup": 10, "target_active": 11, "target_recovery": 12,
    "target_hit": 13, "target_down": 14,
}


def clip_pose(manifest):
    name = manifest.get("clip_name", "")
    if not isinstance(name, str):
        raise ValueError("clip_name must be a string")
    pose = manifest.get("pose", name)
    pose_id = pose if type(pose) is int else POSE_NAMES.get(str(pose).casefold())
    if pose_id not in POSE_NAMES.values():
        raise ValueError(f"unknown CVAN pose {pose!r}")
    clip_id = manifest.get("clip_id", pose_id)
    if type(clip_id) is not int or clip_id != pose_id or POSE_NAMES.get(name.casefold(), pose_id) != pose_id:
        raise ValueError(f"clip {name!r}: pose conflicts with the clip name")
    return pose_id


def prepare_clip(manifest, source, work, first_frame):
    frames = manifest["frames"]
    if len(frames) != manifest["frame_count"] or not 1 <= len(frames) <= 65535 - first_frame:
        raise ValueError("invalid frame count")
    if type(manifest["loop"]) is not bool:
        raise ValueError("expected a boolean loop flag")
    source_bytes = source.read_bytes()
    source_hash = hashlib.sha256(source_bytes).hexdigest()
    if source_hash.lower() != manifest["source_sheet"]["sha256"].lower():
        raise ValueError("source PNG SHA-256 differs from the manifest")
    with Image.open(io.BytesIO(source_bytes)) as image:
        sheet = image.convert("RGBA")
    if list(sheet.size) != manifest["source_sheet"]["size"]:
        raise ValueError("source PNG dimensions differ from the manifest")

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
        path = work / f"frame_{first_frame + i:05d}.png"
        pixels.crop(box).save(path)
        images.append(path)
        records.append((w, h, ox, oy, duration))
        elapsed += duration
    if elapsed != round(manifest["duration_s"] * 1_000_000):
        raise ValueError("frame durations do not match the clip duration")
    return images, records


def pack_clips(inputs, directory):
    directory.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory.parent) as temporary:
        work = Path(temporary)
        clips, images, records = {}, [], []
        for manifest_path, source in inputs:
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
                pose = clip_pose(manifest)
                if pose in clips:
                    raise ValueError(f"duplicate pose {pose}")
                first = len(records)
                clip_images, clip_frames = prepare_clip(manifest, source, work, first)
                clips[pose] = (manifest["loop"], first, len(clip_frames))
                images.extend(clip_images)
                records.extend(clip_frames)
            except (KeyError, TypeError, ValueError, OverflowError, OSError) as error:
                raise ValueError(f"{manifest_path}: {error}") from error

        texture = work / "player.t3x"
        indices = run_tex3ds_atlas(images, texture, work / "player.h")
        data = bytearray(struct.pack("<4s6H", b"CVAN", 1, 0, len(clips), len(records), 1, 0))
        for pose, (loop, first, count) in clips.items():
            data.extend(struct.pack("<4H", pose, loop, first, count))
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
    parser.add_argument("--clip", nargs=2, action="append", default=[], type=Path, metavar=("MANIFEST", "SHEET"),
                        help="append another pose manifest and its local PNG sheet")
    args = parser.parse_args()
    try:
        pack_clips([(args.manifest, args.sheet), *args.clip], args.output)
    except (ValueError, RuntimeError, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
