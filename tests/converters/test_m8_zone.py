"""Unit and integration tests for M8 CVZONE 1 parser, reachability validator, and flat fixture."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from converters.cvstodia_conv.cli import main as cli_main
from converters.cvstodia_conv.m6_two_room import T3X_HEADER_STRUCT
from converters.cvstodia_conv.m8_zone import (
    flat_example_zone_txt,
    generate_m8_flat_fixture,
    parse_zone_txt,
    serialize_zone_txt,
    validate_zone_data,
)


def _fake_tex3ds_runner(png_paths: list[Path], out_t3x: Path, header_path: Path) -> dict[str, int]:
    header = T3X_HEADER_STRUCT.pack(len(png_paths), (5 << 3) | 5, 0, 0)
    payload = [header]
    mapping: dict[str, int] = {}
    hdr_lines: list[str] = []
    for idx, png in enumerate(png_paths):
        payload.append(hashlib.sha256(png.read_bytes()).digest())
        mapping[png.stem] = idx
        hdr_lines.append(f"#define {header_path.stem}_{png.stem}_idx {idx}")
    out_t3x.parent.mkdir(parents=True, exist_ok=True)
    out_t3x.write_bytes(b"".join(payload))
    header_path.parent.mkdir(parents=True, exist_ok=True)
    header_path.write_text("\n".join(hdr_lines) + "\n", encoding="utf-8")
    return mapping


def test_parse_and_serialize_zone_txt_roundtrip():
    raw = flat_example_zone_txt()
    parsed = parse_zone_txt(raw)
    assert parsed["version"] == 1
    assert parsed["start"] == "atrio"
    assert parsed["finish"] == "refugio"
    assert parsed["rooms"] == ["atrio", "galeria", "refugio"]
    assert len(parsed["entries"]) == 4
    assert len(parsed["doors"]) == 4
    assert len(parsed["enemies"]) == 1
    assert len(parsed["items"]) == 2
    assert parse_zone_txt(serialize_zone_txt(parsed)) == parsed


def test_parse_zone_txt_rejects_invalid_records():
    base = flat_example_zone_txt()

    with pytest.raises(ValueError, match="Unsupported CVZONE version"):
        parse_zone_txt("CVZONE 2\nstart atrio\nroom atrio\nfinish atrio\n")

    with pytest.raises(ValueError, match="CVZONE 1"):
        parse_zone_txt("BAD 1\nstart atrio\nroom atrio\nfinish atrio\n")

    with pytest.raises(ValueError, match="duplicate room"):
        parse_zone_txt(base + "room atrio\n")

    with pytest.raises(ValueError, match="duplicate item"):
        parse_zone_txt(base + "item atrio vial_1 tonic 120 192 always\n")

    with pytest.raises(ValueError, match="max 1 per room"):
        parse_zone_txt(base + "enemy galeria vigia_2 160 192 1\n")

    with pytest.raises(ValueError, match="after_clear"):
        parse_zone_txt(base.replace("item atrio vial_1 tonic 120 192 always", "item atrio vial_1 tonic 120 192 after_clear"))

    with pytest.raises(ValueError, match="does not exist"):
        parse_zone_txt(base.replace("galeria oeste free", "galeria norte free"))


def test_generate_m8_flat_fixture_and_validation_rejections(tmp_path: Path):
    fix_dir = tmp_path / "fixture"
    res = generate_m8_flat_fixture(fix_dir, tex3ds_atlas_runner=_fake_tex3ds_runner)
    assert res["valid"] is True
    assert res["reachability"]["round_trip_confirmed"] is True
    assert res["reachability"]["reachable_key_ids"] == ["llave_1"]
    assert set(res["rooms"].keys()) == {"atrio", "galeria", "refugio"}
    assert res["atlases"]["player"]["clip_count"] == 9
    assert res["atlases"]["enemy"]["clip_count"] == 6

    z_path = fix_dir / "zone.txt"
    orig_z = z_path.read_text(encoding="utf-8")

    # Entry overlapping door zone -> rejected
    bad_entry = orig_z.replace("entry galeria oeste 80 192 1", "entry galeria oeste 52 192 1")
    z_path.write_text(bad_entry, encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="overlaps door"):
            validate_zone_data(fix_dir, require_full_atlases=True)
    finally:
        z_path.write_text(orig_z, encoding="utf-8")

    # Key locked behind key door -> unreachable key rejected
    locked_key = orig_z.replace(
        "door atrio 256 280 192 galeria oeste free",
        "door atrio 256 280 192 galeria oeste key",
    )
    z_path.write_text(locked_key, encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="no key item is reachable"):
            validate_zone_data(fix_dir, require_full_atlases=True)
    finally:
        z_path.write_text(orig_z, encoding="utf-8")

    # Missing return door from refugio -> round-trip rejected
    no_return = "\n".join(
        ln for ln in orig_z.splitlines() if not ln.startswith("door refugio ")
    ) + "\n"
    z_path.write_text(no_return, encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="Round-trip back to start"):
            validate_zone_data(fix_dir, require_full_atlases=True)
    finally:
        z_path.write_text(orig_z, encoding="utf-8")

    # Unsupported enemy -> rejected
    bad_enemy = orig_z.replace("enemy galeria vigia 176 192 -1", "enemy galeria vigia 315 192 -1")
    z_path.write_text(bad_enemy, encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="lacks solid floor"):
            validate_zone_data(fix_dir, require_full_atlases=True)
    finally:
        z_path.write_text(orig_z, encoding="utf-8")


def test_m8_cli_validate_zone_on_stubbed_fixture(tmp_path: Path, capsys):
    fix_dir = tmp_path / "cli_fix"
    generate_m8_flat_fixture(fix_dir, tex3ds_atlas_runner=_fake_tex3ds_runner)
    assert cli_main(["m8-validate-zone", str(fix_dir), "--strict-atlases"]) == 0
    import json

    out = json.loads(capsys.readouterr().out)
    assert out["valid"] is True
    assert out["atlases"]["player"]["clip_count"] == 9
    assert out["atlases"]["enemy"]["clip_count"] == 6
