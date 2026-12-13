"""Align the M8 host replay with the archived M3 PC model at 60 Hz."""

import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path


CASES = {
    "release_axis": ("braking", "pc_60hz"),
    "air_reverse": ("air_reverse", "pc_60hz"),
    "short_jump_1_step": ("jump_short_hold", "pc_60hz_tap_1frame"),
    "short_jump_4_steps": ("jump_short_hold", "pc_60hz_tap_4frames"),
    "held_jump": ("jump_short_hold", "pc_60hz_hold_full"),
    "dash_from_rest": ("dash_from_rest", "pc_60hz"),
}
FIELDS = {"x": "feet_x_px", "y": "feet_y_px", "vx": "vx_px_s", "vy": "vy_px_s"}


def read_rows(path, by):
    groups = defaultdict(list)
    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            groups[row[by]].append(row)
    return groups


def aligned(name, model, replay):
    by_sample = {int(row["step"]) + 1: row for row in replay}
    before = by_sample[0]
    for i, pc in enumerate(model):
        assert abs(pc["t"] - i / 60) < 0.000001
        row = by_sample[i]
        result = {"case": name, "sample": i, "event_time_s": round(i / 60, 9)}
        for key, field in FIELDS.items():
            if key not in pc:
                continue
            # The jump model reports the velocity after applying the impulse at t=0.
            if i == 0 and key == "vy" and "jump" in name:
                continue
            engine = float(row[field])
            if key == "x":
                engine -= float(before[field])
            result[f"engine_{key}"] = round(engine, 6)
            result[f"pc_model_{key}"] = pc[key]
            result[f"delta_{key}"] = round(engine - pc[key], 6)
        yield result


def movement_metrics(name, model, aligned_rows, replay):
    def times(row):
        return row["event_time_s"]

    values = {
        "compared_samples": len(aligned_rows),
        "max_abs_error": {axis: max(abs(r.get(f"delta_{axis}", 0)) for r in aligned_rows)
                          for axis in FIELDS if f"pc_model_{axis}" in aligned_rows[-1]},
    }
    if name == "release_axis":
        stop = next(r for r in aligned_rows[1:] if r["engine_vx"] == 0)
        reference = next(r for r in aligned_rows[1:] if abs(r["pc_model_vx"]) < 1)
        values.update(stop_engine_s=times(stop), stop_engine_px=stop["engine_x"],
                      stop_pc_model_s=times(reference), stop_pc_model_px=reference["pc_model_x"])
    elif name == "air_reverse":
        cross = next(r for r in aligned_rows if r["engine_vx"] <= 0)
        values.update(velocity_cross_s=times(cross), engine_overshoot_px=max(r["engine_x"] for r in aligned_rows),
                      pc_model_overshoot_px=max(r["pc_model_x"] for r in aligned_rows),
                      engine_landing_x_px=aligned_rows[-1]["engine_x"], pc_model_landing_x_px=model["x_at_landing_px"],
                      landing_after_reversal_s=times(aligned_rows[-1]))
    elif "jump" in name:
        engine_apex = min(aligned_rows, key=lambda r: r["engine_y"])
        landing = next(r for r in replay if int(r["step"]) >= 0 and r["grounded"] == "1")
        values.update(engine_apex_px=-engine_apex["engine_y"], engine_apex_s=times(engine_apex),
                      engine_landing_s=float(landing["sample_time_s"]), pc_model_apex_px=model["apex_height_px"],
                      pc_model_apex_s=model["apex_time_s"], pc_model_landing_s=model["air_time_s"])
    else:
        last_impulse = next(r for r in aligned_rows if r["sample"] == 21)
        coast = next(r for r in aligned_rows if r["sample"] > 22 and r["engine_vx"] == 0)
        reference = next(r for r in aligned_rows if r["sample"] > 21 and r["pc_model_vx"] < 1)
        values.update(impulse_compare=last_impulse, engine_first_sample_without_dash_number=22,
                      pc_model_first_sample_without_dash_number=21,
                      engine_first_sample_without_dash=aligned_rows[22],
                      engine_stop_s=times(coast), pc_model_below_1_px_s=times(reference),
                      engine_total_px=aligned_rows[-1]["engine_x"], pc_model_total_px=aligned_rows[-1]["pc_model_x"],
                      total_delta_px=aligned_rows[-1]["delta_x"],
                      pc_model_control_lock_s=0.78, pc_model_early_cancel_after_s=0.39, engine_release_input_s=0.35)
    return values


def phases(rows, column, pose, frame):
    result = {}
    for phase in (1, 2, 3, 4):
        steps = [r for r in rows if int(r[column]) == phase]
        if steps:
            result[str(phase)] = {
                "first_step": int(steps[0]["step"]), "count": len(steps),
                "start_s": float(steps[0]["input_time_s"]), "end_exclusive_s": float(steps[-1]["sample_time_s"]),
                "poses": sorted({int(r[pose]) for r in steps}), "subtextures": sorted({int(r[frame]) for r in steps}),
            }
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("replay", type=Path)
    p.add_argument("pc_models", type=Path)
    p.add_argument("attacks", type=Path)
    p.add_argument("directory", type=Path)
    args = p.parse_args()
    groups = read_rows(args.replay, "case")
    report = {"cadence_hz": 60, "distance_unit": "reference_px", "time_unit": "s", "movement": {}, "combat": {}}
    rows = []
    for name, (file, key) in CASES.items():
        source = args.pc_models / f"{file}.json"
        model = json.loads(source.read_bytes())[key]
        samples = list(aligned(name, model["trace"], groups[name]))
        rows.extend(samples)
        report["movement"][name] = {
            "source": source.name, "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "ref": key,
            "evidence": "M3 bytecode model of Steam BuildID 20206233; direct PC measurement pending",
            **movement_metrics(name, model, samples, groups[name]),
        }

    report["combat"] = {
        "source": "M4/M7 engine/combat.c, project/docs/M8.md and research M8 CVAN v1 atlases",
        "pc_damage_window": None,
        "pc_evidence": "PC attack AnimationClip and hitbox event timings pending; no direct comparison of combat windows",
        "phase_ids": {"1": "react", "2": "windup", "3": "active", "4": "recovery"},
        "swings": [{"attack": int(attack), "direction": int(samples[0]["direction"]),
                    "player": phases(samples, "player_phase", "player_pose", "player_frame"),
                    "enemy": phases(samples, "enemy_phase", "enemy_pose", "enemy_frame")}
                   for attack, samples in read_rows(args.attacks, "attack").items()],
    }
    fields = ["case", "sample", "event_time_s"] + [f"{source}_{key}" for key in FIELDS
                                                   for source in ("engine", "pc_model", "delta")]
    with (args.directory / "movement-comparison.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    (args.directory / "timing-comparison.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
