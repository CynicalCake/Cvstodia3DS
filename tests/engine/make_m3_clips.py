"""Generate original geometric sprites with asymmetric pivots for M3 tests."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw


SIZE = (40, 48)
PIVOT = (17, 40)
POSES = (
    ("idle", True, (140, 220, 180), "#53d7be"),
    ("run", True, (55, 45, 80), "#55aaff"),
    ("jump", False, (65, 80, 100), "#ffd46b"),
    ("fall", True, (60, 85, 115), "#e497ff"),
    ("dash", False, (40, 55, 75), "#ff8569"),
)


def robot(pose, phase, color):
    frame = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(frame)
    bob = (0, 2, 1)[phase]
    if pose == "dash":
        draw.rectangle((6 + bob, 29, 31 + bob, 36), fill=color)
        draw.rectangle((10, 36, 14 + phase, 39), fill="#edf6ff")
        draw.rectangle((28 - phase, 36, 30, 39), fill="#edf6ff")
        draw.rectangle((28 + bob, 27, 33 + bob, 30), fill="#fff1b0")
        return frame

    lift = 2 + phase if pose in ("jump", "fall") else 0
    stride = (-4, 3, 0)[phase] if pose == "run" else phase
    head = 13 - bob - lift
    draw.rectangle((10, head, 25, head + 17), fill=color)
    draw.rectangle((24, head + 3, 29, head + 6), fill="#fff1b0")
    draw.rectangle((10, head + 11, 15, head + 14), fill="#173451")
    draw.rectangle((11 + stride, head + 18, 14 + stride, 39 - lift), fill="#edf6ff")
    draw.rectangle((22 - stride, head + 18, 25 - stride, 39 - lift), fill="#edf6ff")
    return frame


def make_clip(directory, pose, loop, durations, color):
    write_clip(directory, pose, loop, durations, [robot(pose, i, color) for i in range(len(durations))], PIVOT)


def write_clip(directory, pose, loop, durations, images, pivot):
    width, height = images[0].size
    sheet = Image.new("RGBA", (width * len(durations), height))
    frames = []
    time_ms = 0
    for index, (duration, frame) in enumerate(zip(durations, images, strict=True)):
        sheet.paste(frame, (index * width, 0))
        x, y, right, bottom = frame.getchannel("A").getbbox()
        frames.append({
            "index": index, "time_s": time_ms / 1000, "duration_s": duration / 1000, "ppu": 32,
            "unity_rect": [index * width, 0, width, height], "orig_size": [width, height],
            "crop": [x, y, right - x, bottom - y],
            "pivot_unity_norm": [pivot[0] / width, 1 - pivot[1] / height],
            "draw_offset_px": [x - pivot[0], y - pivot[1]],
        })
        time_ms += duration

    path = directory / f"{pose}.png"
    sheet.save(path)
    manifest = {
        "clip_name": pose, "loop": loop, "frame_count": len(frames), "duration_s": time_ms / 1000,
        "source_sheet": {"path": path.name, "size": list(sheet.size),
                         "sha256": hashlib.sha256(path.read_bytes()).hexdigest()},
        "frames": frames,
    }
    (directory / f"{pose}.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return directory / f"{pose}.json", path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args().directory
    directory.mkdir(parents=True, exist_ok=True)
    for pose in POSES:
        make_clip(directory, *pose)


if __name__ == "__main__":
    main()
