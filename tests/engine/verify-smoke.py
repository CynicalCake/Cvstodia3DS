#!/usr/bin/env python3
"""Check an ARM homebrew ELF and its 3DSX package without embedded assets."""

import argparse
from pathlib import Path
import struct


def verify_elf(path):
    elf = path.read_bytes()
    if len(elf) < 52 or elf[:7] != b"\x7fELF\x01\x01\x01":
        raise ValueError(f"{path.name}: expected a little-endian ELF32 header")
    machine, version, entry = struct.unpack_from("<HII", elf, 18)
    if machine != 40 or version != 1 or entry == 0:
        raise ValueError(f"{path.name}: expected an ARM ELF with an entry point")


def verify_3dsx(path):
    # Header and extended SMDH/RomFS fields as emitted by devkitPro 3dsxtool.
    package = path.read_bytes()
    header = struct.Struct("<4sHH9I")
    if len(package) < header.size:
        raise ValueError(f"{path.name}: truncated header")
    (magic, header_size, reloc_size, version, _flags, code, rodata, data, bss,
     smdh_offset, smdh_size, romfs_offset) = header.unpack_from(package)
    if magic != b"3DSX" or header_size != header.size or version != 0:
        raise ValueError(f"{path.name}: invalid 3DSX header")
    if not code or not reloc_size or bss > data:
        raise ValueError(f"{path.name}: invalid code, relocation or data sizes")
    segments_end = header_size + 3 * reloc_size + code + rodata + data - bss
    if smdh_offset < segments_end or smdh_size != 0x36C0:
        raise ValueError(f"{path.name}: invalid SMDH location or size")
    smdh_end = smdh_offset + smdh_size
    if package[smdh_offset:smdh_offset + 4] != b"SMDH" or smdh_end != len(package):
        raise ValueError(f"{path.name}: missing or malformed SMDH")
    if romfs_offset != 0:
        raise ValueError(f"{path.name}: expected no embedded RomFS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--target", default="cvstodia-m0")
    args = parser.parse_args()
    try:
        verify_elf(args.output_dir / f"{args.target}.elf")
        verify_3dsx(args.output_dir / f"{args.target}.3dsx")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print("OK: ARM ELF32, 3DSX and embedded SMDH, no embedded RomFS")


if __name__ == "__main__":
    main()
