"""CLI entry point for the Cvstodia3DS M0 synthetic converter prototype."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .formats import convert_room_manifest, convert_sprite_manifest, read_cvrm, read_cvsp
from .m1_sprite import convert_m1_sprite, generate_synthetic_m1_fixture, read_cvsm


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cvstodia3DS asset converter (M0 draft CVSP/CVRM + M1 CVSM/T3X)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("sprite", help="Convert sprite manifest JSON + PNGs to .cvsp")
    sp.add_argument("manifest", type=Path)
    sp.add_argument("output", type=Path)

    rm = sub.add_parser("room", help="Convert room manifest JSON to .cvrm")
    rm.add_argument("manifest", type=Path)
    rm.add_argument("output", type=Path)

    m1 = sub.add_parser("m1-sprite", help="Convert a cropped/un-cropped PNG + metadata JSON to M1 sprite.t3x + sprite.cvsm")
    m1.add_argument("image", type=Path, help="Input PNG image")
    m1.add_argument("metadata", type=Path, help="Input metadata JSON")
    m1.add_argument("output_dir", type=Path, help="Output directory where sprite.t3x and sprite.cvsm are written")
    m1.add_argument("--wsl-distro", default="Ubuntu", help="WSL distro providing tex3ds (default: Ubuntu)")

    m1s = sub.add_parser("m1-synthetic", help="Generate the M1 synthetic fixture PNG and metadata JSON")
    m1s.add_argument("output_dir", type=Path, help="Directory where synthetic_frame.png and synthetic_meta.json are written")

    ins = sub.add_parser("inspect", help="Inspect a .cvsp, .cvrm, or .cvsm binary file")
    ins.add_argument("file", type=Path)

    args = parser.parse_args(argv)
    if args.cmd == "sprite":
        blob = convert_sprite_manifest(args.manifest, out_path=args.output)
        print(f"Wrote {args.output} ({len(blob)} bytes)")
        return 0
    if args.cmd == "room":
        blob = convert_room_manifest(args.manifest, out_path=args.output)
        print(f"Wrote {args.output} ({len(blob)} bytes)")
        return 0
    if args.cmd == "m1-sprite":
        res = convert_m1_sprite(args.image, args.metadata, args.output_dir, wsl_distro=args.wsl_distro)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m1-synthetic":
        png_p, meta_p = generate_synthetic_m1_fixture(args.output_dir)
        print(f"Generated {png_p} and {meta_p}")
        return 0
    if args.cmd == "inspect":
        raw = args.file.read_bytes()
        magic = raw[:4]
        if magic == b"CVSP":
            info = read_cvsp(raw)
            info["pages"] = [{k: v for k, v in p.items() if k != "data"} | {"data_bytes": len(p["data"])} for p in info["pages"]]
        elif magic == b"CVRM":
            info = read_cvrm(raw)
        elif magic == b"CVSM":
            info = read_cvsm(raw)
            info["hex"] = raw.hex()
            info["size_bytes"] = len(raw)
        else:
            raise ValueError(f"Unknown binary magic: {magic!r}")
        print(json.dumps(info, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
