"""CLI entry point for the Cvstodia3DS M0 synthetic converter prototype."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .formats import convert_room_manifest, convert_sprite_manifest, read_cvrm, read_cvsp


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cvstodia3DS M0 converter prototype (CVSP/CVRM)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("sprite", help="Convert sprite manifest JSON + PNGs to .cvsp")
    sp.add_argument("manifest", type=Path)
    sp.add_argument("output", type=Path)

    rm = sub.add_parser("room", help="Convert room manifest JSON to .cvrm")
    rm.add_argument("manifest", type=Path)
    rm.add_argument("output", type=Path)

    ins = sub.add_parser("inspect", help="Inspect a .cvsp or .cvrm binary file")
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
    if args.cmd == "inspect":
        raw = args.file.read_bytes()
        magic = raw[:4]
        if magic == b"CVSP":
            info = read_cvsp(raw)
            info["pages"] = [{k: v for k, v in p.items() if k != "data"} | {"data_bytes": len(p["data"])} for p in info["pages"]]
        elif magic == b"CVRM":
            info = read_cvrm(raw)
        else:
            raise ValueError(f"Unknown binary magic: {magic!r}")
        print(json.dumps(info, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
