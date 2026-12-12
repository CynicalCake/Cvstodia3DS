"""Unit and integration tests for M3 room.cvco v1 collision descriptor converter."""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import pytest

from converters.cvstodia_conv.cli import main as cli_main
from converters.cvstodia_conv.m3_collision import (
    CVCO_HEADER_STRUCT,
    CVCO_MAGIC,
    CVCO_RECORD_STRUCT,
    CVCO_TYPE_ONEWAY_PLATFORM,
    CVCO_TYPE_SLOPE,
    CVCO_TYPE_SOLID_BOX,
    convert_m3_collision,
    generate_synthetic_m3_fixture,
    pack_cvco,
    read_cvco,
    unity_to_cvco_px,
)


def test_cvco_binary_layout_and_roundtrip():
    shapes = [
        {"type": CVCO_TYPE_SOLID_BOX, "x0": 0.0, "y0": 192.0, "x1": 448.0, "y1": 224.0},
        {"type": CVCO_TYPE_ONEWAY_PLATFORM, "x0": 96.0, "y0": 136.0, "x1": 176.0, "y1": 136.0},
        {"type": CVCO_TYPE_SLOPE, "x0": 272.0, "y0": 192.0, "x1": 336.0, "y1": 160.0},
        {"type": CVCO_TYPE_SLOPE, "x0": 336.0, "y0": 160.0, "x1": 400.0, "y1": 192.0},
    ]
    blob = pack_cvco(64.0, 192.0, shapes)
    assert CVCO_HEADER_STRUCT.size == 20
    assert CVCO_RECORD_STRUCT.size == 20
    assert len(blob) == 20 + 4 * 20

    parsed = read_cvco(blob)
    assert parsed["magic"] == "CVCO"
    assert parsed["version"] == 1
    assert parsed["reserved"] == 0
    assert parsed["count"] == 4
    assert (parsed["spawn_x"], parsed["spawn_y"]) == (64.0, 192.0)
    assert [
        {"type": s["type"], "x0": s["x0"], "y0": s["y0"], "x1": s["x1"], "y1": s["y1"]}
        for s in parsed["shapes"]
    ] == shapes
    assert all(s["reserved"] == 0 for s in parsed["shapes"])


def test_cvco_synthetic_fixture_exact_spec_and_determinism(tmp_path: Path):
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    res_a = generate_synthetic_m3_fixture(dir_a)
    res_b = generate_synthetic_m3_fixture(dir_b)

    raw_a = (dir_a / "room.cvco").read_bytes()
    raw_b = (dir_b / "room.cvco").read_bytes()
    assert len(raw_a) == 120
    assert res_a["size_bytes"] == 120
    assert raw_a == raw_b
    assert res_a["sha256"] == res_b["sha256"]

    cvco = res_a["cvco"]
    assert cvco["count"] == 5
    assert (cvco["spawn_x"], cvco["spawn_y"]) == (64.0, 192.0)
    expected = [
        (0, 0.0, 192.0, 448.0, 224.0),
        (0, 448.0, 80.0, 464.0, 224.0),
        (1, 96.0, 136.0, 176.0, 136.0),
        (2, 272.0, 192.0, 336.0, 160.0),
        (0, 336.0, 160.0, 400.0, 224.0),
    ]
    actual = [(s["type"], s["x0"], s["y0"], s["x1"], s["y1"]) for s in cvco["shapes"]]
    assert actual == expected


def test_unity_to_cvco_px_d17z01s01():
    assert unity_to_cvco_px(-1006.0, 48.0) == (0.0, 0.0)
    assert unity_to_cvco_px(-988.0, 20.0) == (576.0, 896.0)
    assert unity_to_cvco_px(-946.0, 4.0) == (1920.0, 1408.0)
    with pytest.raises(ValueError, match="ppu"):
        unity_to_cvco_px(0.0, 0.0, ppu=0.0)


def test_cvco_rejects_corrupt_binary_and_invalid_geometry():
    valid = pack_cvco(
        64.0,
        192.0,
        [{"type": CVCO_TYPE_SOLID_BOX, "x0": 0.0, "y0": 192.0, "x1": 448.0, "y1": 224.0}],
    )

    with pytest.raises(ValueError, match="too small"):
        read_cvco(valid[:19])

    with pytest.raises(ValueError, match="exact size mismatch"):
        read_cvco(valid[:-1])

    with pytest.raises(ValueError, match="exact size mismatch"):
        read_cvco(valid + b"\x00")

    with pytest.raises(ValueError, match="magic"):
        read_cvco(b"BAD!" + valid[4:])

    bad_ver = CVCO_HEADER_STRUCT.pack(CVCO_MAGIC, 2, 0, 1, 64.0, 192.0) + valid[20:]
    with pytest.raises(ValueError, match="version"):
        read_cvco(bad_ver)

    bad_hdr_res = CVCO_HEADER_STRUCT.pack(CVCO_MAGIC, 1, 7, 1, 64.0, 192.0) + valid[20:]
    with pytest.raises(ValueError, match="reserved"):
        read_cvco(bad_hdr_res)

    bad_count = CVCO_HEADER_STRUCT.pack(CVCO_MAGIC, 1, 0, 999, 64.0, 192.0) + valid[20:]
    with pytest.raises(ValueError, match="exact size mismatch"):
        read_cvco(bad_count)

    bad_rec_res = valid[:20] + CVCO_RECORD_STRUCT.pack(0, 1, 0.0, 192.0, 448.0, 224.0)
    with pytest.raises(ValueError, match="reserved"):
        read_cvco(bad_rec_res)

    bad_type = valid[:20] + CVCO_RECORD_STRUCT.pack(3, 0, 0.0, 192.0, 448.0, 224.0)
    with pytest.raises(ValueError, match="type invalid"):
        read_cvco(bad_type)

    nan_spawn = CVCO_HEADER_STRUCT.pack(CVCO_MAGIC, 1, 0, 1, math.nan, 192.0) + valid[20:]
    with pytest.raises(ValueError, match="finite"):
        read_cvco(nan_spawn)

    inf_coord = valid[:20] + CVCO_RECORD_STRUCT.pack(0, 0, 0.0, 192.0, math.inf, 224.0)
    with pytest.raises(ValueError, match="finite"):
        read_cvco(inf_coord)

    # Inverted / degenerate geometry per type
    with pytest.raises(ValueError, match="x0 < x1"):
        pack_cvco(0.0, 0.0, [{"type": 0, "x0": 10.0, "y0": 0.0, "x1": 10.0, "y1": 10.0}])
    with pytest.raises(ValueError, match="y0 < y1"):
        pack_cvco(0.0, 0.0, [{"type": 0, "x0": 0.0, "y0": 20.0, "x1": 10.0, "y1": 20.0}])
    with pytest.raises(ValueError, match="y0 == y1"):
        pack_cvco(0.0, 0.0, [{"type": 1, "x0": 0.0, "y0": 10.0, "x1": 10.0, "y1": 12.0}])
    with pytest.raises(ValueError, match="x0 < x1"):
        pack_cvco(0.0, 0.0, [{"type": 1, "x0": 20.0, "y0": 10.0, "x1": 10.0, "y1": 10.0}])
    with pytest.raises(ValueError, match="y0 != y1"):
        pack_cvco(0.0, 0.0, [{"type": 2, "x0": 0.0, "y0": 10.0, "x1": 10.0, "y1": 10.0}])
    with pytest.raises(ValueError, match="x0 < x1"):
        pack_cvco(0.0, 0.0, [{"type": 2, "x0": 20.0, "y0": 20.0, "x1": 10.0, "y1": 10.0}])


def test_cvco_cli_synthetic_convert_and_inspect(tmp_path: Path, capsys):
    syn_dir = tmp_path / "syn"
    assert cli_main(["m3-synthetic", str(syn_dir)]) == 0
    syn_out = json.loads(capsys.readouterr().out)
    assert syn_out["size_bytes"] == 120
    assert (syn_dir / "room.cvco").exists()
    assert (syn_dir / "manifest.json").exists()

    custom_manifest = tmp_path / "custom.json"
    custom_manifest.write_text(
        json.dumps(
            {
                "spawn": [12.5, 34.0],
                "shapes": [
                    {"type": 0, "x0": 0.0, "y0": 34.0, "x1": 100.0, "y1": 64.0},
                    {"type": 2, "x0": 50.0, "y0": 34.0, "x1": 82.0, "y1": 18.0},
                ],
            }
        ),
        encoding="utf-8",
    )
    custom_cvco = tmp_path / "custom.cvco"
    assert cli_main(["m3-collision", str(custom_manifest), str(custom_cvco)]) == 0
    conv_out = json.loads(capsys.readouterr().out)
    assert conv_out["size_bytes"] == 60
    assert conv_out["cvco"]["count"] == 2

    assert cli_main(["inspect", str(custom_cvco)]) == 0
    ins_out = json.loads(capsys.readouterr().out)
    assert ins_out["magic"] == "CVCO"
    assert ins_out["size_bytes"] == 60
    assert ins_out["sha256"] == conv_out["sha256"]
    assert ins_out["count"] == 2
