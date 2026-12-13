#!/usr/bin/env python3
"""Build the M4 SD package using original procedural pixel art."""

import argparse
from pathlib import Path
from shutil import copyfile
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "engine"))
from make_m3_clips import PIVOT, POSES, robot, write_clip
from make_m3_fixture import write_fixture
from pack_m3_clips import pack_clips
from converters.cvstodia_conv.m2_room import pack_cvly, run_tex3ds_atlas


def build_room(work, package):
    write_fixture(package, extra_shapes=((0, -16, 80, 0, 224),))

    room = Image.new("RGBA", (640, 360), "#101724")
    draw = ImageDraw.Draw(room)
    for y in range(44, 232, 25):
        draw.line((16, y, 623, y), fill="#1b2637", width=2)
        for x in range(40 + (y % 2) * 32, 623, 64):
            draw.line((x, y, x, y + 24), fill="#1b2637", width=2)
    for x in (112, 188, 358, 465):
        draw.rounded_rectangle((x - 23, 62, x + 23, 158), radius=9, fill="#26384b", outline="#365269", width=3)
        draw.rectangle((x - 14, 75, x + 14, 143), fill="#152734")
        draw.rectangle((x - 10, 98, x + 10, 139), fill="#1e5158")
        draw.line((x - 10, 98, x + 10, 98), fill="#4b9391", width=2)
    draw.rounded_rectangle((244, 95, 300, 211), radius=14, fill="#1a2635", outline="#3b4d66", width=3)
    draw.line((254, 109, 290, 109), fill="#537591", width=3)
    for x in (236, 272, 308):
        draw.line((x - 7, 212, x + 7, 212), fill="#bf9b68", width=2)
    draw.rectangle((80, 216, 527, 247), fill="#334152")
    for x in (64, 528):
        draw.rectangle((x, 104, x + 15, 247), fill="#334152")
        draw.line((x + 7, 114, x + 7, 203), fill="#566a80", width=2)
    draw.rectangle((176, 160, 255, 167), fill="#54667a")
    draw.line((176, 160, 255, 160), fill="#eab76b", width=2)
    draw.polygon(((352, 216), (416, 184), (479, 184), (479, 241), (352, 241)), fill="#44546a")
    draw.line(((80, 216), (352, 216), (416, 184), (479, 184)), fill="#879bab", width=2)
    draw.line((480, 216, 527, 216), fill="#879bab", width=2)
    draw.line((80, 243, 527, 243), fill="#222c3f", width=3)
    for x in range(96, 528, 28):
        draw.rectangle((x, 235, x + 2, 237), fill="#7b8ca0")
    for x in range(90, 528, 40):
        draw.line((x, 247, x - 14, 286), fill="#1b2434", width=3)

    pieces, images = [], []
    for x, y in ((0, 0), (320, 0), (0, 180), (320, 180)):
        path = work / f"room_{x}_{y}.png"
        room.crop((x, y, x + 320, y + 180)).save(path)
        pieces.append({"x": x - 80, "y": y - 24, "page": 0})
        images.append(path)
    indices = run_tex3ds_atlas(images, package / "page-0.t3x", work / "room.h")
    for piece, path in zip(pieces, images, strict=True):
        piece["subtexture"] = indices[path.stem]
    layers = [{"parallax_x": 1, "parallax_y": 1, "first_piece": 0, "piece_count": len(pieces)}]
    (package / "room.cvly").write_bytes(pack_cvly(240, 156, 240, 156, 240, 156, 1, layers, pieces))


PLAYER_PIVOT = (24, 44)
TARGET_PIVOT = (32, 46)
PLAYER_COLOR = "#57a9b7"


def player_combat(pose, phase):
    frame = Image.new("RGBA", (72, 54))
    body = robot("dash" if pose == "down" else "idle", phase, PLAYER_COLOR if pose != "down" else "#5c6b7c")
    frame.alpha_composite(body, (PLAYER_PIVOT[0] - PIVOT[0], PLAYER_PIVOT[1] - PIVOT[1]))
    draw = ImageDraw.Draw(frame)
    if pose == "windup":
        draw.line((30, 29, 17, 14 - phase * 3), fill="#5d6a7f", width=6)
        draw.line((29, 27, 17, 14 - phase * 3), fill="#f4b86c", width=2)
    elif pose == "active":
        draw.polygon(((30, 23), (55, 16), (67, 21), (50, 31 + phase * 4), (32, 37)), fill="#e9b65c")
        draw.polygon(((30, 26), (60, 20), (64, 22), (49, 26 + phase * 4), (32, 31)), fill="#fff4c7")
    elif pose == "recovery":
        draw.line((30, 29, 44 - phase * 5, 39), fill="#a8c2cc", width=3)
    return frame


def target_combat(pose, phase):
    frame = Image.new("RGBA", (88, 54))
    draw = ImageDraw.Draw(frame)
    if pose == "target_down":
        draw.polygon(((19, 45), (20, 39), (32, 38), (40, 42), (45, 45)), fill="#657389")
        draw.line((20, 45, 45, 45), fill="#334152")
        return frame

    lamp = {
        "target_idle": "#6ec5b4", "target_windup": ("#f4ae49", "#fff0a3")[phase % 2],
        "target_active": "#fff3bf", "target_recovery": "#788ba5", "target_hit": "#fff5e7",
    }[pose]
    if pose == "target_active":
        draw.polygon(((32, 29), (46, 20), (61, 26), (79, 14), (76, 32), (58, 40), (45, 32)), fill="#f27854")
        draw.line(((32, 29), (46, 24), (61, 30), (79, 15)), fill=lamp, width=2)
    elif pose == "target_windup":
        for x in (44, 52, 60, 68, 76):
            draw.line((x - 3, 44, x + 3, 44), fill=lamp, width=2)
        draw.arc((21 - phase, 0, 43 + phase, 18), 205, 335, fill=lamp, width=2)
    body = "#f7dfbc" if pose == "target_hit" else "#8e819b"
    draw.polygon(((20, 40), (21, 22), (27, 6), (37, 6), (43, 22), (44, 40)), fill=body)
    draw.rectangle((20, 40, 43, 45), fill="#4a506b")
    draw.rectangle((30, 19, 43, 29), fill="#423e58")
    draw.rectangle((34, 21, 42, 27), fill=lamp)
    draw.line((22, 39, 41, 39), fill="#c9b6cc", width=2)
    return frame


def build_actors(work, package):
    inputs = []
    for pose, loop, _, color in POSES:
        durations = (85, 85, 85) if pose == "run" else (110, 115, 120)
        frames = [robot(pose, i, PLAYER_COLOR if pose == "idle" else color) for i in range(len(durations))]
        inputs.append(write_clip(work, pose, loop, durations, frames, PIVOT))

    for pose, durations in (("windup", (33, 34)), ("active", (50, 50)), ("recovery", (83, 84)), ("down", (100,))):
        frames = [player_combat(pose, i) for i in range(len(durations))]
        inputs.append(write_clip(work, pose, False, durations, frames, PLAYER_PIVOT))

    for pose, durations in (
        ("target_idle", (100,)), ("target_windup", (100, 100, 100, 100)), ("target_active", (133,)),
        ("target_recovery", (267,)), ("target_hit", (100,)), ("target_down", (100,)),
    ):
        frames = [target_combat(pose, i) for i in range(len(durations))]
        inputs.append(write_clip(work, pose, pose == "target_idle", durations, frames, TARGET_PIVOT))

    pack_clips(inputs, package)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    directory = args.directory
    relative = Path("3ds") / "cvstodia-m4"
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as temporary:
        work = Path(temporary)
        package = work / "package"
        package.mkdir()
        copyfile(args.executable, package / "boot.3dsx")
        build_room(work, package)
        build_actors(work, package)

        sd = directory / "sd" / relative
        sd.mkdir(parents=True, exist_ok=True)
        archive_path = work / "cvstodia-m4-sd.zip"
        with ZipFile(archive_path, "w", ZIP_DEFLATED) as archive:
            for path in sorted(package.iterdir()):
                archive.writestr(ZipInfo((relative / path.name).as_posix()), path.read_bytes(), ZIP_DEFLATED)
                path.replace(sd / path.name)
        archive_path.replace(directory / archive_path.name)


if __name__ == "__main__":
    main()
