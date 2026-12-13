"""Generate the CVZONE example with original art and timed test atlases."""

import argparse
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

from make_m3_clips import write_clip

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "build"))
from pack_m3_clips import pack_clips, run_tex3ds_atlas


ZONE = """CVZONE 1
start atrio
room atrio
room galeria
room refugio
entry atrio este 232 192 -1
entry galeria oeste 80 192 1
entry galeria este 232 192 -1
entry refugio oeste 80 192 1
door atrio 256 280 192 galeria oeste free
door galeria 40 64 192 atrio este free
door galeria 256 280 192 refugio oeste key
door refugio 40 64 192 galeria este free
enemy galeria vigia 176 192 -1
item atrio vial_1 tonic 120 192 always
item galeria llave_1 key 220 192 after_clear
finish refugio
"""

PLAYER = {
    "idle": (True, (150, 150)), "run": (True, (67, 67, 66)), "jump": (False, (85, 115)),
    "fall": (True, (100, 100)), "dash": (False, (70, 140, 140)), "windup": (False, (34, 33)),
    "active": (False, (34, 33, 33)), "recovery": (False, (67, 50, 50)), "down": (False, (85, 150)),
}
ENEMY = {
    "target_idle": (True, (175, 175)), "target_windup": (False, (135, 135, 130)),
    "target_active": (False, (50, 50, 33)), "target_recovery": (False, (100, 85, 82)),
    "target_hit": (False, (50, 50)), "target_down": (False, (100, 180)),
}
ROOMS = {
    "atrio": ((23, 38, 54), (46, 73, 86), (95, 199, 192), (268,)),
    "galeria": ((44, 28, 36), (114, 65, 62), (244, 163, 99), (52, 268)),
    "refugio": ((25, 41, 33), (47, 91, 66), (202, 233, 153), (52,)),
}


def draw_room(room):
    dark, mid, light, doors = ROOMS[room]
    wall, floor, left, right = 99, 260, 160, 480
    art = Image.new("RGBA", (640, 360), dark)
    d = ImageDraw.Draw(art)
    d.rounded_rectangle((left - 10, wall - 12, right + 10, floor + 30), radius=12, fill=mid)
    d.rectangle((left, wall, right - 1, floor - 1), fill=dark)
    for x in range(left + 10, right, 23):
        d.line((x, wall + 5, x, floor - 10), fill=mid, width=1)
        d.line((x, 286, x - 13, 358), fill=mid, width=1)
    for y in range(wall + 23, floor, 17):
        d.line((left, y, right - 1, y), fill=mid, width=1)
    d.rectangle((left, floor, right - 1, floor + 31), fill=mid)
    d.line((left, floor, right - 1, floor), fill=light, width=2)
    for x in doors:
        x += left
        d.rounded_rectangle((x - 17, floor - 62, x + 17, floor - 1), radius=11, fill=mid, outline=light, width=2)
        d.rectangle((x - 9, floor - 48, x + 9, floor - 6), fill=dark)
        d.polygon([(x, floor - 20), (x - 5, floor - 13), (x + 5, floor - 13)], fill=light)
    if room == "atrio":
        for x in (246, 321, 396):
            d.ellipse((x - 16, 127, x + 16, 161), outline=light, width=2)
            d.line((x - 10, 144, x + 10, 144), fill=light, width=2)
    elif room == "galeria":
        d.polygon([(320, 118), (280, 184), (360, 184)], outline=light, width=3)
        d.ellipse((310, 155, 330, 175), fill=light)
    else:
        for size in (49, 34, 19):
            d.ellipse((320 - size, 174 - size, 320 + size, 174 + size), outline=light, width=2)
        d.rectangle((295, 221, 345, 259), fill=mid)
    return art


def draw_frame(actor, pose, index):
    art = Image.new("RGBA", (88, 56))
    d = ImageDraw.Draw(art)
    x, y = 30, 46
    enemy = actor == "enemy"
    color = "#da855c" if enemy else "#78d9cb"
    edge = "#ffdf85" if enemy else "#e3f9f1"
    bob = (0, 2, 1)[index]
    if pose.endswith("down"):
        d.ellipse((x - 16, y - 12 + bob, x + 14, y - 1), fill=color, outline=edge)
    elif pose == "dash":
        d.polygon([(x - 18, y - 1), (x - 9, y - 15), (x + 14, y - 15), (x + 20, y - 1)], fill=color)
        d.line((x - 22 - bob, y - 8, x - 12, y - 8), fill=edge, width=2)
    else:
        head = y - (39 if enemy else 32) - bob
        shift = (-3, 2, 0)[index] if pose == "run" else 0
        d.rectangle((x - 8 + shift, y - 13, x - 4 + shift, y - 1), fill=edge)
        d.rectangle((x + 4 - shift, y - 13, x + 8 - shift, y - 1), fill=edge)
        d.polygon([(x - 10, head + 12), (x + 9, head + 9), (x + 12, y - 9), (x - 12, y - 9)], fill=color)
        d.polygon([(x - 7, head + 13), (x - 3, head + 2), (x + 5, head), (x + 11, head + 10)], fill=edge)
        d.line((x + 2, head + 8, x + 10, head + 8), fill="#223342", width=2)
        if pose.endswith("windup"):
            d.line((x + 4, y - 17, x - 16, y - 34 - bob), fill=edge, width=3)
        elif pose.endswith("active"):
            reach = (44, 41, 35)[index] + (4 if enemy else 0)
            d.polygon([(x + 5, y - 19), (x + reach - 8, y - 28 + 3 * index),
                       (x + reach, y - 17 + 3 * index), (x + 18, y - 10)], fill=edge)
            d.line((x + 18, y - 8, x + reach - 4, y - 12 + 3 * index), fill=color, width=2)
        elif pose.endswith("recovery"):
            d.line((x + 8, y - 17, x + 17 - bob, y - 5), fill=edge, width=3)
        elif pose.endswith("hit"):
            d.line((x - 14, y - 28, x - 20 + bob, y - 31), fill=edge, width=2)
    return art


def write_room(root, work, room):
    directory = root / "rooms" / room
    directory.mkdir(parents=True, exist_ok=True)
    shapes = ((0, 0, 192, 320, 224), (0, -16, 31, 0, 224), (0, 320, 31, 336, 224))
    collision = pack("<4sHHIff", b"CVCO", 1, 0, len(shapes), 80, 192)
    (directory / "room.cvco").write_bytes(collision + b"".join(pack("<HHffff", kind, 0, *rect) for kind, *rect in shapes))
    png = work / f"{room}.png"
    draw_room(room).save(png)
    subtextures = run_tex3ds_atlas([png], directory / "page-0.t3x", work / f"{room}.h")
    visual = pack("<4s4HI6f", b"CVLY", 1, 1, 1, 0, 1, 160, 112, 160, 112, 160, 112)
    layer = pack("<2f2I", 1, 1, 0, 1)
    piece = pack("<2f2H", -160, -68, 0, subtextures[png.stem])
    (directory / "room.cvly").write_bytes(visual + layer + piece)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory.resolve()
    root.mkdir(parents=True, exist_ok=True)
    (root / "zone.txt").write_text(ZONE, encoding="ascii", newline="\n")
    with TemporaryDirectory(dir=root.parent) as temporary:
        work = Path(temporary)
        for room in ROOMS:
            write_room(root, work, room)
        for actor, poses in (("player", PLAYER), ("enemy", ENEMY)):
            inputs = []
            for pose, (loop, durations) in poses.items():
                frames = [draw_frame(actor, pose, i) for i in range(len(durations))]
                inputs.append(write_clip(work, pose, loop, durations, frames, (30, 46)))
            packed = work / actor
            pack_clips(inputs, packed)
            for ext in ("cvan", "t3x"):
                (packed / f"player.{ext}").replace(root / f"{actor}.{ext}")


if __name__ == "__main__":
    main()
