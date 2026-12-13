"""CLI entry point for the Cvstodia3DS M0 synthetic converter prototype."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from .formats import convert_room_manifest, convert_sprite_manifest, read_cvrm, read_cvsp
from .m1_sprite import convert_m1_sprite, generate_synthetic_m1_fixture, read_cvsm
from .m2_room import convert_m2_room, generate_synthetic_m2_fixture, read_cvly
from .m3_clips import SYNTHETIC_CLIP_POSES, generate_synthetic_m3_clips
from .m3_collision import convert_m3_collision, generate_synthetic_m3_fixture, read_cvco
from .m4_combat import generate_m4_combat_manifest, validate_m4_target_manifest
from .m5_artpack import generate_m5_art_sources, pack_m5_sd, read_cvan
from .m6_fixture import generate_m6_fixture_manifest, validate_m6_fixture_manifest
from .m6_two_room import generate_m6_art_sources, pack_m6_data, validate_m6_data
from .m7_local import audit_local_package, pack_local_cvan, pack_local_package
from .m8_assets import generate_m8_art_sources, generate_m8_pc_register, pack_m8_zone
from .m8_zone import generate_m8_flat_fixture, validate_zone_data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cvstodia3DS asset converter (M0 CVSP/CVRM + M1 CVSM + M2 CVLY/T3X + M3 CVCO + M4 combat)"
    )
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

    m2 = sub.add_parser("m2-room", help="Convert an M2 room manifest JSON + PNGs to room.cvly + page-*.t3x")
    m2.add_argument("manifest", type=Path, help="Input room manifest JSON")
    m2.add_argument("output_dir", type=Path, help="Output directory where room.cvly and page-*.t3x are written")
    m2.add_argument("--wsl-distro", default="Ubuntu", help="WSL distro providing tex3ds (default: Ubuntu)")

    m2s = sub.add_parser("m2-synthetic", help="Generate the shared M2 synthetic room.cvly + page-*.t3x package")
    m2s.add_argument("output_dir", type=Path, help="Output directory where room.cvly and page-*.t3x are written")
    m2s.add_argument("--fixture-dir", type=Path, default=None, help="Optional directory to keep source PNGs + manifest.json")
    m2s.add_argument("--wsl-distro", default="Ubuntu", help="WSL distro providing tex3ds (default: Ubuntu)")

    m3 = sub.add_parser("m3-collision", help="Convert an M3 collision manifest JSON to room.cvco")
    m3.add_argument("manifest", type=Path, help="Input collision manifest JSON")
    m3.add_argument("output", type=Path, help="Output room.cvco path")

    m3s = sub.add_parser("m3-synthetic", help="Generate the shared M3 synthetic room.cvco fixture")
    m3s.add_argument("output_dir", type=Path, help="Output directory where room.cvco (and manifest.json) are written")
    m3s.add_argument("--no-manifest", action="store_true", help="Do not write manifest.json alongside room.cvco")

    m3c = sub.add_parser("m3-synthetic-clips", help="Generate M3 synthetic animation clip manifests and PNG sheets")
    m3c.add_argument("output_dir", type=Path, help="Output directory where <pose>/clip_manifest.json and sheet.png are written")
    m3c.add_argument(
        "--pose",
        choices=[*SYNTHETIC_CLIP_POSES, "all"],
        default="all",
        help="Which pose to generate (default: all)",
    )

    m4m = sub.add_parser("m4-target-manifest", help="Generate the M4 combat target and counterattack manifest")
    m4m.add_argument("output_dir", type=Path, help="Output directory where target_manifest.json is written")

    m4v = sub.add_parser("m4-validate-manifest", help="Validate an M4 combat target_manifest.json file")
    m4v.add_argument("manifest", type=Path, help="Input target_manifest.json path")

    m5g = sub.add_parser("m5-generate-art", help="Generate original M5 external manifests and PNG sources")
    m5g.add_argument("output_dir", type=Path, help="Directory where pack_manifest.json, room/, and clips/ are written")
    m5g.add_argument(
        "--variant",
        choices=["minimal", "complete"],
        default="complete",
        help="Art variant to generate (default: complete)",
    )

    m5p = sub.add_parser("m5-pack-sd", help="Convert external manifests and PNGs into an M4-compatible SD package")
    m5p.add_argument("pack_manifest", type=Path, help="Input pack_manifest.json path")
    m5p.add_argument("output_dir", type=Path, help="Output directory where sd/ and the SD ZIP are written")
    m5p.add_argument("--executable", type=Path, default=None, help="Optional boot.3dsx executable to include")
    m5p.add_argument("--sd-subdir", default="3ds/cvstodia-m5", help="Relative directory inside sd/ and ZIP (default: 3ds/cvstodia-m5)")
    m5p.add_argument("--zip", dest="zip_path", type=Path, default=None, help="Optional output ZIP path")
    m5p.add_argument("--wsl-distro", default="Ubuntu", help="WSL distro providing tex3ds (default: Ubuntu)")

    m6f = sub.add_parser("m6-fixture-manifest", help="Generate the M6 two-room sentinel and door fixture manifest")
    m6f.add_argument("output_dir", type=Path, help="Output directory where m6-fixture.json is written")
    m6f.add_argument("--room-a-cvco", type=Path, default=None, help="Optional Room A room.cvco path for SHA-256/geometry cross-check")
    m6f.add_argument("--room-b-cvco", type=Path, default=None, help="Optional Room B room.cvco path for SHA-256/geometry cross-check")

    m6v = sub.add_parser("m6-validate-manifest", help="Validate an M6 m6-fixture.json manifest against CVCO geometry")
    m6v.add_argument("manifest", type=Path, help="Input m6-fixture.json path")
    m6v.add_argument("--room-a-cvco", type=Path, default=None, help="Optional Room A room.cvco path to cross-check")
    m6v.add_argument("--room-b-cvco", type=Path, default=None, help="Optional Room B room.cvco path to cross-check")

    m6g = sub.add_parser("m6-generate-art", help="Generate M6 Room A, Room B, and 47-frame actor art sources")
    m6g.add_argument("output_dir", type=Path, help="Output source directory for room-a/ and room-b/")
    m6g.add_argument("--m5-source", type=Path, default=None, help="Optional M5 pack_manifest.json to reuse unchanged clips")
    m6g.add_argument("--preview-dir", type=Path, default=None, help="Optional directory to write visual review PNGs")

    m6p = sub.add_parser("m6-pack-data", help="Convert M6 two-room sources into reproducible data/ directory")
    m6p.add_argument("src_dir", type=Path, help="Input source directory containing room-a/ and room-b/")
    m6p.add_argument("out_data_dir", type=Path, help="Output data/ directory alongside boot.3dsx")
    m6p.add_argument("--wsl-distro", default="Ubuntu", help="WSL distro providing tex3ds (default: Ubuntu)")

    m6d = sub.add_parser("m6-validate-data", help="Validate M6 data/ tree, T3X headers, CVAN/CVLY/CVCO, and fixture")
    m6d.add_argument("data_dir", type=Path, help="Input data/ directory to validate")
    m6d.add_argument("fixture_manifest", type=Path, help="Input m6-fixture.json path")

    m7a = sub.add_parser("m7-audit-local", help="Audit a local SD package, T3X/CVLY/CVCO/CVAN/CVSM binaries, and pose coverage")
    m7a.add_argument("package_dir", type=Path, help="Package directory containing room.cvco, room.cvly, page-*.t3x, etc.")
    m7a.add_argument("--raw-dir", type=Path, default=None, help="Optional raw YAML/PNG export directory")
    m7a.add_argument("--clip-manifest", action="append", default=[], type=Path, help="Optional clip_manifest.json to validate")

    m7c = sub.add_parser("m7-pack-cvan", help="Pack 1..15 clip manifests into player|enemy .cvan + .t3x without M4/M5 fixture locks")
    m7c.add_argument("output_dir", type=Path, help="Output directory where <stem>.cvan and <stem>.t3x are written")
    m7c.add_argument("--clip", nargs="+", action="append", required=True, metavar="MANIFEST [SHEET]", help="Clip manifest path and optional sheet PNG path")
    m7c.add_argument("--stem", choices=["player", "enemy"], default="player", help="Output atlas stem (default: player)")
    m7c.add_argument("--wsl-distro", default="Ubuntu", help="WSL distro providing tex3ds (default: Ubuntu)")

    m7p = sub.add_parser("m7-pack-local", help="Build a generic M7 single-room local package with optional fallback sprite, enemy atlas, and encounter")
    m7p.add_argument("manifest", type=Path, help="Local pack JSON manifest")
    m7p.add_argument("output_dir", type=Path, help="Output directory for SD files")
    m7p.add_argument("--wsl-distro", default="Ubuntu", help="WSL distro providing tex3ds (default: Ubuntu)")

    m8f = sub.add_parser("m8-generate-fixture", help="Generate the M8 first-crossover flat zone.txt fixture")
    m8f.add_argument("output_dir", type=Path, help="Output fixture directory")
    m8f.add_argument("--wsl-distro", default="Ubuntu", help="WSL distro providing tex3ds (default: Ubuntu)")

    m8v = sub.add_parser("m8-validate-zone", help="Validate an M8 zone directory (zone.txt, rooms/, player/enemy CVAN/T3X)")
    m8v.add_argument("zone_dir", type=Path, help="Input zone directory")
    m8v.add_argument("--strict-atlases", action="store_true", help="Require all 9 player poses and 6 enemy poses with M8 phase budgets")

    m8g = sub.add_parser("m8-generate-art", help="Generate M8 3-room zone.txt and 2 original actor atlas sources")
    m8g.add_argument("output_dir", type=Path, help="Output source directory")
    m8g.add_argument("--preview-dir", type=Path, default=None, help="Optional directory to write room & actor review PNGs")

    m8p = sub.add_parser("m8-pack-zone", help="Convert M8 sources into reproducible data/ tree and validate")
    m8p.add_argument("src_dir", type=Path, help="Input source directory")
    m8p.add_argument("out_data_dir", type=Path, help="Output data/ directory")
    m8p.add_argument("--wsl-distro", default="Ubuntu", help="WSL distro providing tex3ds (default: Ubuntu)")

    m8r = sub.add_parser("m8-pc-register", help="Emit M8 PC reference & timing evidence register JSON")
    m8r.add_argument("output_file", type=Path, help="Output JSON file path")
    m8r.add_argument("--pc-traces-summary", type=Path, default=None, help="Optional summary.json from local-assets/m3/pc-traces")

    ins = sub.add_parser("inspect", help="Inspect a .cvsp, .cvrm, .cvsm, .cvly, .cvco, or .cvan binary file")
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
    if args.cmd == "m2-room":
        res = convert_m2_room(args.manifest, args.output_dir, wsl_distro=args.wsl_distro)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m2-synthetic":
        if args.fixture_dir is not None:
            manifest_p = generate_synthetic_m2_fixture(args.fixture_dir)
            res = convert_m2_room(manifest_p, args.output_dir, wsl_distro=args.wsl_distro)
        else:
            with tempfile.TemporaryDirectory(prefix="m2_syn_src_") as tmp_dir:
                manifest_p = generate_synthetic_m2_fixture(Path(tmp_dir))
                res = convert_m2_room(manifest_p, args.output_dir, wsl_distro=args.wsl_distro)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m3-collision":
        res = convert_m3_collision(args.manifest, out_path=args.output)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m3-synthetic":
        res = generate_synthetic_m3_fixture(args.output_dir, write_manifest=not args.no_manifest)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m3-synthetic-clips":
        poses = SYNTHETIC_CLIP_POSES if args.pose == "all" else (args.pose,)
        res = generate_synthetic_m3_clips(args.output_dir, poses=poses)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m4-target-manifest":
        res = generate_m4_combat_manifest(args.output_dir)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m4-validate-manifest":
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
        res = validate_m4_target_manifest(data)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m5-generate-art":
        res = generate_m5_art_sources(args.output_dir, variant=args.variant)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m5-pack-sd":
        res = pack_m5_sd(
            args.pack_manifest,
            args.output_dir,
            executable=args.executable,
            sd_subdir=args.sd_subdir,
            zip_path=args.zip_path,
            wsl_distro=args.wsl_distro,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m6-fixture-manifest":
        res = generate_m6_fixture_manifest(
            args.output_dir,
            room_a_cvco=args.room_a_cvco,
            room_b_cvco=args.room_b_cvco,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m6-validate-manifest":
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
        res = validate_m6_fixture_manifest(
            data,
            room_a_cvco=args.room_a_cvco,
            room_b_cvco=args.room_b_cvco,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m6-generate-art":
        res = generate_m6_art_sources(
            args.output_dir,
            m5_source_manifest=args.m5_source,
            preview_dir=args.preview_dir,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m6-pack-data":
        res = pack_m6_data(
            args.src_dir,
            args.out_data_dir,
            wsl_distro=args.wsl_distro,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m6-validate-data":
        res = validate_m6_data(args.data_dir, args.fixture_manifest)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m7-audit-local":
        res = audit_local_package(
            args.package_dir,
            clip_manifests=args.clip_manifest,
            raw_dir=args.raw_dir,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m7-pack-cvan":
        clip_pairs = []
        for entry in args.clip:
            if len(entry) not in (1, 2):
                raise ValueError(f"--clip expects MANIFEST [SHEET], got {entry!r}")
            clip_pairs.append((Path(entry[0]), Path(entry[1]) if len(entry) == 2 else None))
        res = pack_local_cvan(
            clip_pairs,
            args.output_dir,
            output_stem=args.stem,
            wsl_distro=args.wsl_distro,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m7-pack-local":
        res = pack_local_package(
            args.manifest,
            args.output_dir,
            wsl_distro=args.wsl_distro,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m8-generate-fixture":
        res = generate_m8_flat_fixture(args.output_dir, wsl_distro=args.wsl_distro)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m8-validate-zone":
        res = validate_zone_data(args.zone_dir, require_full_atlases=args.strict_atlases)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m8-generate-art":
        res = generate_m8_art_sources(args.output_dir, preview_dir=args.preview_dir)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m8-pack-zone":
        res = pack_m8_zone(args.src_dir, args.out_data_dir, wsl_distro=args.wsl_distro)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "m8-pc-register":
        res = generate_m8_pc_register(args.output_file, pc_traces_summary=args.pc_traces_summary)
        print(json.dumps(res, indent=2))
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
        elif magic == b"CVLY":
            info = read_cvly(raw)
            info["size_bytes"] = len(raw)
            info["sha256"] = hashlib.sha256(raw).hexdigest().upper()
            if len(info["pieces"]) > 20:
                info["pieces_sample_head"] = info["pieces"][:5]
                info["pieces_sample_tail"] = info["pieces"][-5:]
                del info["pieces"]
        elif magic == b"CVCO":
            info = read_cvco(raw)
            info["size_bytes"] = len(raw)
            info["sha256"] = hashlib.sha256(raw).hexdigest().upper()
        elif magic == b"CVAN":
            info = read_cvan(raw)
            info["size_bytes"] = len(raw)
            info["sha256"] = hashlib.sha256(raw).hexdigest().upper()
        else:
            raise ValueError(f"Unknown binary magic: {magic!r}")
        print(json.dumps(info, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
