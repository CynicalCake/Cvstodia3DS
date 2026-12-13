#!/usr/bin/env python3
"""Assemble a private M7 SD directory from M3 data or a research package."""

import argparse
import json
import math
from pathlib import Path
from shutil import copyfile
import struct
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests" / "engine")]
from converters.cvstodia_conv.m5_artpack import read_cvan
from verify_m2_pages import read_page, verify_package


def validate_atlas(source, stem, required=()):
    texture = source / f"{stem}.t3x"
    count, _, _, texture_bytes = read_page(texture)
    atlas = read_cvan(source / f"{stem}.cvan", subtex_count=count)
    poses = {clip["pose"] for clip in atlas["clips"]}
    if missing := set(required) - poses:
        raise ValueError(f"{source}: missing CVAN poses {', '.join(sorted(missing))}")
    pixels = texture.read_bytes()
    for frame in atlas["frames"]:
        dimensions = struct.unpack_from("<2H", pixels, 5 + 12 * frame["subtexture"])
        if dimensions != (frame["width"], frame["height"]):
            raise ValueError(f"{source}: CVAN frame dimensions differ from T3X")
    print(f"{source}: {atlas['frame_count']} frames, {texture_bytes} bytes, {', '.join(sorted(poses))}")


def copy_atlas(source, stem, target, actor):
    for extension in ("cvan", "t3x"):
        copyfile(source / f"{stem}.{extension}", target / f"{actor}.{extension}")


def read_encounter(path):
    manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise ValueError(f"{path}: expected encounter schema_version 1")
    feet = manifest.get("start_feet")
    if (not isinstance(feet, list) or len(feet) != 2 or
            any(type(axis) not in (int, float) or not math.isfinite(axis) for axis in feet)):
        raise ValueError(f"{path}: expected finite start_feet [x, y]")
    return feet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("base_sd_directory", type=Path)
    parser.add_argument("private_output", type=Path)
    parser.add_argument("--player-atlas", type=Path, help="output directory from pack_m3_clips.py")
    parser.add_argument("--enemy-atlas", type=Path, help="directory containing the enemy CVAN and T3X")
    parser.add_argument("--encounter", type=Path, help="research encounter.json with the enemy feet coordinates")
    args = parser.parse_args()

    base = args.base_sd_directory
    player = args.player_atlas or base
    encounter = args.encounter
    if encounter is None and (base / "encounter.json").is_file():
        encounter = base / "encounter.json"
    if args.enemy_atlas and encounter is None:
        parser.error("--enemy-atlas requires encounter.json")

    verify_package(base)
    _, _, _, page_count = struct.unpack_from("<4s3H", (base / "room.cvly").read_bytes())
    validate_atlas(player, "player")
    if encounter:
        feet = read_encounter(encounter)
        enemy = args.enemy_atlas or base
        stem = "player" if args.enemy_atlas and not (enemy / "enemy.cvan").is_file() else "enemy"
        validate_atlas(enemy, stem, ("target_idle", "target_windup", "target_active", "target_recovery",
                                    "target_hit", "target_down"))
    target = args.private_output / "3ds" / "cvstodia-m7"
    if target.exists():
        parser.error(f"{target} already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as temporary:
        package = Path(temporary) / target.name
        package.mkdir()
        names = ("room.cvco", "room.cvly", "sprite.cvsm", "sprite.t3x", *(f"page-{i}.t3x" for i in range(page_count)))
        for name in names:
            copyfile(base / name, package / name)
        copyfile(args.executable, package / "boot.3dsx")
        copy_atlas(player, "player", package, "player")
        if encounter:
            copy_atlas(enemy, stem, package, "enemy")
            copyfile(encounter, package / "encounter.json")
            (package / "encounter.txt").write_text(f"{feet[0]:.9g} {feet[1]:.9g}\n", encoding="ascii")
        package.rename(target)
    print(target)


if __name__ == "__main__":
    main()
