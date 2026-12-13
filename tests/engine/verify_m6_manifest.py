#!/usr/bin/env python3
"""Replay the research M6 manifest against the C engine and check its expectations."""

import argparse
import json
from pathlib import Path
import subprocess

ROOMS = ("room-a", "room-b")


def encode_case(manifest, case):
    initial = case["initial_state"]
    player = initial["player"]
    sentinel = initial.get("sentinel", {})
    player_hp = player.get("hp", manifest["player"]["max_hp"])
    sentinel_hp = sentinel.get("hp", manifest["sentinel"]["max_hp"])
    header = [ROOMS.index(initial["room"]), *player["feet"], player["facing"], int(player["grounded"]),
              player_hp, *sentinel.get("feet", manifest["sentinel"]["start_feet"]),
              sentinel.get("facing", manifest["sentinel"]["initial_facing"]), sentinel_hp]
    lines = [header]
    events = {event["step"]: event for event in case["events"]}
    for step in range(case["duration_steps"]):
        event = events.get(step, {})
        lines.append([int("move_to" in event), *event.get("move_to", (0, 0)),
                      int(event.get("press_up", False)), int(event.get("press_y", False)),
                      int(event.get("press_select", False))])
    return "\n".join(" ".join(map(str, line)) for line in lines) + "\n", player_hp, sentinel_hp


def decode_step(line):
    room, x, y, facing, hp, attack, invulnerability, sx, sy, sf, shp, state, locked = line.split()
    return dict(room=ROOMS[int(room)], player_feet=[float(x), float(y)], player_facing=int(facing),
                player_hp=int(hp), player_attack=attack, player_invulnerability=int(invulnerability),
                sentinel_feet=[float(sx), float(sy)], sentinel_facing=int(sf), sentinel_hp=int(shp),
                sentinel_state=state, door_a_open=int(shp) == 0,
                hud_message="Puerta cerrada" if int(locked) else None, last_hit_result=None)


def verify_case(command, manifest, case):
    inputs, player_hp, sentinel_hp = encode_case(manifest, case)
    result = subprocess.run(command, input=inputs, text=True, stdout=subprocess.PIPE, check=True)
    trace = [decode_step(line) for line in result.stdout.splitlines()]
    assert len(trace) == case["duration_steps"], case["id"]
    player_hits, sentinel_hits, transitions = [], [], []
    room = case["initial_state"]["room"]
    for step, frame in enumerate(trace):
        if frame["sentinel_hp"] < sentinel_hp:
            player_hits.append(step)
            frame["last_hit_result"] = "player_hit_sentinel"
        if frame["player_hp"] < player_hp:
            sentinel_hits.append(step)
            frame["last_hit_result"] = "sentinel_hit_player"
        if frame["room"] != room:
            transitions.append(dict(step=step, **{"from": room, "to": frame["room"]},
                                    entry_feet=frame["player_feet"], facing=frame["player_facing"],
                                    player_hp=frame["player_hp"]))
        player_hp, sentinel_hp, room = frame["player_hp"], frame["sentinel_hp"], frame["room"]

    actual = dict(player_hit_steps=player_hits, sentinel_hit_steps=sentinel_hits, transitions=transitions)
    actual.update({f"final_{key}": value for key, value in trace[-1].items()})
    expected = case["expected"]
    for key, value in expected.items():
        if key != "checkpoints":
            assert actual[key] == value, (case["id"], key, value, actual[key])
    for checkpoint in expected.get("checkpoints", []):
        for key, value in checkpoint.items():
            if key != "step":
                step = checkpoint["step"]
                assert trace[step][key] == value, (case["id"], step, key, value, trace[step][key])
    print(f"OK: {case['id']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("room_data", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    command = [args.executable.resolve(), *(args.room_data / room / "room.cvco" for room in ROOMS), "--replay"]
    for case in manifest["expected_cases"]:
        verify_case(command, manifest, case)


if __name__ == "__main__":
    main()
