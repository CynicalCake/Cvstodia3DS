#!/usr/bin/env python3
"""Package the validated M5 room and atlas with an original M6 test vestibule."""

import argparse
from pathlib import Path
from shutil import copyfile
import struct
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests" / "engine")]
from converters.cvstodia_conv.m2_room import pack_cvly, run_tex3ds_atlas
from converters.cvstodia_conv.m5_artpack import read_cvan
from verify_m2_pages import read_page, verify_package

SD_ROOT = Path("3ds/cvstodia-m6")
M5_ROOT = "3ds/cvstodia-m5/"


def build_vestibule(work, room):
    room.mkdir()
    shapes = ((0, 0, 192, 240, 224), (0, -16, 80, 0, 224), (0, 240, 80, 256, 224))
    with (room / "room.cvco").open("wb") as collision:
        collision.write(struct.pack("<4sHHIff", b"CVCO", 1, 0, len(shapes), 72, 192))
        for kind, x0, y0, x1, y1 in shapes:
            collision.write(struct.pack("<HHffff", kind, 0, x0, y0, x1, y1))

    # The image starts at world (-40, 48); the door spans world x=32..56.
    image = Image.new("RGBA", (320, 192), "#101d20")
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 38, 279, 143), fill="#203739", outline="#46726b", width=2)
    for x in (124, 182, 240):
        draw.rounded_rectangle((x, 53, x + 27, 113), radius=12, fill="#17282c", outline="#4b7660", width=2)
        draw.line((x + 13, 65, x + 13, 99), fill="#749f85", width=2)
    draw.rounded_rectangle((68, 88, 100, 150), radius=8, fill="#14262a", outline="#659a89", width=3)
    draw.rectangle((72, 96, 96, 143), fill="#14262a")
    draw.rectangle((40, 144, 279, 175), fill="#39464c")
    draw.line((40, 144, 279, 144), fill="#8ebbad", width=2)
    draw.line((72, 144, 96, 144), fill="#74e8ce", width=2)
    for x in (24, 280):
        draw.rectangle((x, 32, x + 15, 175), fill="#45726c", outline="#294445", width=2)
    for x in range(52, 276, 16):
        draw.line((x, 156, x + 7, 169), fill="#50666a")

    png = work / "vestibule.png"
    image.save(png)
    indices = run_tex3ds_atlas([png], room / "page-0.t3x", work / "vestibule.h")
    layers = [{"parallax_x": 1, "parallax_y": 1, "first_piece": 0, "piece_count": 1}]
    pieces = [{"x": -40, "y": 48, "page": 0, "subtexture": indices[png.stem]}]
    (room / "room.cvly").write_bytes(pack_cvly(120, 145, 120, 145, 120, 145, 1, layers, pieces))


def copy_m5(source, package):
    room = package / "room-a"
    room.mkdir()
    with ZipFile(source) as archive:
        for name in ("player.cvan", "player.t3x"):
            (package / name).write_bytes(archive.read(M5_ROOT + name))
        visual = archive.read(M5_ROOT + "room.cvly")
        _, _, _, pages = struct.unpack_from("<4s3H", visual)
        (room / "room.cvly").write_bytes(visual)
        for name in ("room.cvco", *(f"page-{i}.t3x" for i in range(pages))):
            (room / name).write_bytes(archive.read(M5_ROOT + name))

    atlas = package / "player.t3x"
    count, _, _, texture_bytes = read_page(atlas)
    atlas_data = atlas.read_bytes()
    animation = read_cvan(package / "player.cvan", subtex_count=count, require_all_m4_poses=True)
    for frame in animation["frames"]:
        dimensions = struct.unpack_from("<2H", atlas_data, 5 + 12 * frame["subtexture"])
        if (frame["width"], frame["height"]) != dimensions:
            raise ValueError("player.cvan frame dimensions differ from player.t3x")
    print(f"Shared atlas: {animation['clip_count']} poses, {animation['frame_count']} frames, {texture_bytes} bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("m5_zip", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.directory) as temporary:
        work = Path(temporary)
        package = work / "package"
        package.mkdir()
        copyfile(args.executable, package / "boot.3dsx")
        copy_m5(args.m5_zip, package)
        build_vestibule(work, package / "room-b")
        for name in ("room-a", "room-b"):
            print(name)
            verify_package(package / name)

        archive_path = work / "cvstodia-m6-fixture-sd.zip"
        with ZipFile(archive_path, "w", ZIP_DEFLATED) as archive:
            for path in sorted(package.rglob("*")):
                if path.is_file():
                    name = SD_ROOT / path.relative_to(package)
                    archive.writestr(ZipInfo(name.as_posix()), path.read_bytes(), ZIP_DEFLATED)

        sd = args.directory / "sd" / SD_ROOT
        for source in sorted(package.rglob("*")):
            if source.is_file():
                destination = sd / source.relative_to(package)
                destination.parent.mkdir(parents=True, exist_ok=True)
                source.replace(destination)
        archive_path.replace(args.directory / archive_path.name)


if __name__ == "__main__":
    main()
