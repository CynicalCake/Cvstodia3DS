import argparse
from pathlib import Path
from struct import pack


def write_fixture(directory, extra_shapes=()):
    shapes = (
        (0, 0, 192, 448, 224),
        (0, 448, 80, 464, 224),
        (1, 96, 136, 176, 136),
        (2, 272, 192, 336, 160),
        (0, 336, 160, 400, 224),
    ) + extra_shapes
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "room.cvco").open("wb") as fixture:
        fixture.write(pack("<4sHHIff", b"CVCO", 1, 0, len(shapes), 64, 192))
        for kind, x0, y0, x1, y1 in shapes:
            fixture.write(pack("<HHffff", kind, 0, x0, y0, x1, y1))


def main():
    parser = argparse.ArgumentParser(description="Write the M3 reference collision fixture")
    parser.add_argument("directory", type=Path)
    write_fixture(parser.parse_args().directory)


if __name__ == "__main__":
    main()
