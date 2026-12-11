"""Bounded cross-project sensorimotor reference bench; no live control authority."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

from research import adapter_contract as A

ROOT = Path(__file__).resolve().parents[1]
LUANTI = "e1f0118c1f292b0784563ffa8b2f56cfe083ba7a"
PRISM = "5ecbd107e2c16a823bfe8c1380ffa74ea811ca06"
DRIVE = "games/luanti_ide_lab/mods/lab_machines/drive.lua"
SCHEMA = "nsr.embodiment_bench/1"
SCOPE = "offline_kinematic_and_procedural_visual_reference"
ACTIONS = ("left", "right", "forward", "back")
MODES = ("fixed", "adaptive", "idle", "oracle_adaptive")
MAX_STEPS = 60
TRAIN_SEED = 41
TEST_SEEDS = (42, 43)
DRIVES = (0.2, 0.8)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("xb") as f:
        f.write(A.canonical(value))


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   text=True, timeout=10).strip()


def pin(root, expected=None):
    revision = git(root, "rev-parse", "HEAD")
    require(expected is None or revision == expected, "Peer revision differs")
    require(not git(root, "status", "--porcelain", "--untracked-files=all"),
            "Use a clean dedicated source checkout")
    return revision


def command(args, cwd, deadline, limit=15):
    remaining = deadline - time.monotonic()
    require(remaining > 0, "Bench deadline exceeded")
    return subprocess.check_output(args, cwd=cwd, text=True,
                                   timeout=min(limit, remaining),
                                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))


def finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def parse_pose(raw):
    values = tuple(float(x) for x in raw.split())
    require(len(values) == 5 and all(finite(x) for x in values), "Invalid body observation")
    x, z, yaw, distance, bearing = values
    require(abs(x) <= 30000 and abs(z) <= 30000 and abs(yaw) <= math.pi+1e-9
            and 0 <= distance <= 60000 and abs(bearing) <= math.pi+1e-9,
            "Observation outside reference bounds")
    return dict(x=x, z=z, yaw=yaw, distance=distance, bearing=bearing)


class Body:
    """Adapter only: all motion and bearing computations come from Luanti Lua."""
    def __init__(self, source, lua, deadline):
        self.source, self.lua, self.deadline = source, lua, deadline

    def step(self, pose, goal, action):
        require(action in (*ACTIONS, "observe"), "Unsupported action")
        args = [self.lua, str(ROOT/"research/embodiment_drive.lua"),
                str(self.source/DRIVE), action,
                str(pose["x"]), str(pose["z"]), str(pose["yaw"]),
                str(goal[0]), str(goal[1])]
        return parse_pose(command(args, self.source, self.deadline, 3))


def applied(action, steering):
    require(steering in (-1, 1), "Invalid steering intervention")
    if steering == -1 and action in ("left", "right"):
        return "left" if action == "right" else "right"
    return action


def wrap(angle):
    return (angle+math.pi) % (2*math.pi)-math.pi


def infer_steering(probes):
    """Learn the actuator sign from two observed yaw changes, or abstain."""
    if len(probes) != 2 or [p["proposed"] for p in probes] != ["right", "left"]:
        return None
    votes = []
    for p in probes:
        delta = wrap(p["after"]["yaw"]-p["before"]["yaw"])
        if not 0.10 <= abs(delta) <= 0.20:
            return None
        votes.append((1 if delta > 0 else -1) * (1 if p["proposed"] == "right" else -1))
    return votes[0] if votes[0] == votes[1] else None


def calibrate(body, steering):
    goal = (0, 4)
    pose = body.step(dict(x=0, z=0, yaw=0), goal, "observe")
    probes = []
    for action in ("right", "left"):
        actual = applied(action, steering)
        after = body.step(pose, goal, actual)
        probes.append(dict(proposed=action, applied=actual, before=pose, after=after))
        pose = after
    return dict(probes=probes, learned_sign=infer_steering(probes))


def choose(observation, learned_sign):
    if learned_sign not in (-1, 1) or observation["distance"] <= .4:
        return "stop"
    bearing = observation["bearing"] * learned_sign
    if bearing > .12:
        return "right"
    if bearing < -.12:
        return "left"
    return "forward"


def episode(body, true_side, decoded_side, steering, calibration, mode):
    require(mode in MODES and true_side in (-1, 1) and decoded_side in (-1, 1),
            "Invalid episode")
    goal = (3*true_side, 3)
    selected = goal if mode == "oracle_adaptive" else (3*decoded_side, 3)
    sign = 1 if mode == "fixed" else calibration["learned_sign"]
    pose = body.step(dict(x=0, z=0, yaw=0), selected, "observe")
    trace = []
    for tick in range(MAX_STEPS):
        action = "stop" if mode == "idle" else choose(pose, sign)
        if action == "stop":
            break
        actual = applied(action, steering)
        after = body.step(pose, selected, actual)
        trace.append(dict(tick=tick, proposed=action, applied=actual,
                          before=pose, after=after))
        pose = after
    # Score against the intended goal, not the controller's decoded goal.
    truth = body.step(pose, goal, "observe")
    return dict(mode=mode, intended_goal=list(goal), selected_goal=list(selected),
                learned_sign=sign, steps=len(trace), trace=trace, final=truth,
                reached=truth["distance"] <= .4)


def verify_artifacts(folder, manifest, request, result):
    A.result(manifest, request, result)
    require(result["status"] == "complete", "PrismPulse study failed")
    names = {a["path"] for a in result["artifacts"]}
    require(names == {"study.json", "candidate-00.png"}, "Unexpected artifact inventory")
    for a in result["artifacts"]:
        path = folder/a["path"]
        require(not path.is_symlink() and path.is_file() and path.resolve().parent == folder.resolve(),
                "Unsafe artifact")
        require(path.stat().st_size == a["bytes"] and sha(path) == a["sha256"],
                "Artifact hash or size mismatch")
    study = A.read(folder/"study.json")
    require(study["schema"] == "prismpulse.study/1" and
            study["parameters"] == dict(request["parameters"], seed=request["seed"]),
            "Study parameters differ")
    rows = study["candidates"]
    require(len(rows) == 1 and rows[0]["seed"] == request["seed"] and
            rows[0]["image"] == "candidate-00.png", "Study candidate differs")
    m = rows[0]["metrics"]
    grid = m["grid"]
    require(m["scope"] == "procedural_reference_study_not_camera_or_full_director" and
            grid["width"] == 16 and grid["height"] == 9 and grid["encoding"] == "uint8-row-major" and
            len(grid["luma"]) == 144 and all(A.integer(v, 0, 255) for v in grid["luma"]),
            "Invalid visual receptor observation")
    # The controller uses the actual receptor grid, not the requested drive.
    return sum(grid["luma"])/(144*255)


def cue(prism, manifest, out, seed, drive, deadline):
    name = f"cue-{seed}-{int(drive*10)}"
    q = dict(schema=A.REQUEST, request_id=name, manifest_sha256=A.content_id(manifest),
             capability="visual.study", seed=seed,
             parameters=dict(style="interference", count=1, drive=drive, phase=0, hue=.5),
             limits=dict(seconds=10, memory_mib=128, artifact_bytes=65536))
    A.request(manifest, q)
    path = out/(name+".json")
    write(path, q)
    command([sys.executable, "-B", "-m", "station", "offline", str(path),
             "--out", str(out/"visual")], prism, deadline)
    folder = out/"visual"/name
    require(A.read(folder/"manifest.json") == manifest and A.read(folder/"request.json") == q,
            "Returned envelopes differ")
    r = A.read(folder/"result.json")
    luma = verify_artifacts(folder, manifest, q, r)
    return dict(request_id=name, seed=seed, drive=drive, intended_side=-1 if drive == DRIVES[0] else 1,
                receptor_mean=luma, result_sha256=A.content_id(r))


def threshold(training):
    require(len(training) == 2 and [x["intended_side"] for x in training] == [-1, 1],
            "Expected paired training cues")
    lo, hi = [x["receptor_mean"] for x in training]
    require(0 <= lo < hi <= 1, "Visual cue not separable in training; abstain")
    return (lo+hi)/2


def decode(value, boundary):
    require(finite(value) and finite(boundary) and 0 <= value <= 1 and 0 <= boundary <= 1,
            "Invalid cue")
    return -1 if value < boundary else 1


def run(luanti, prism, out, lua):
    deadline = time.monotonic()+180
    sources = dict(nsr=pin(ROOT), luanti=pin(luanti, LUANTI), prism=pin(prism, PRISM))
    require(not any(out == p or p in out.parents for p in (ROOT, luanti, prism)),
            "Output must be outside all source trees")
    out.mkdir(parents=True, exist_ok=False)
    manifest = json.loads(command([sys.executable, "-B", "-m", "station", "manifest"],
                                  prism, deadline))
    A.manifest(manifest)
    source_files = {"nsr_bench": ROOT/"research/embodiment_bench.py",
                    "nsr_contract": ROOT/"research/adapter_contract.py",
                    "lua_adapter": ROOT/"research/embodiment_drive.lua",
                    "luanti_drive": luanti/DRIVE,
                    "prism_study": prism/"station/study.py",
                    "prism_interop": prism/"station/interop.py"}
    hashes = {k: sha(v) for k,v in source_files.items()}
    config = dict(schema=SCHEMA, scope=SCOPE, source_revisions=sources, source_sha256=hashes,
                  lua_version=command([lua, "-v"], luanti, deadline).strip(),
                  python_version=sys.version.split()[0], train_seed=TRAIN_SEED,
                  test_seeds=list(TEST_SEEDS), drives=list(DRIVES), modes=list(MODES),
                  max_steps=MAX_STEPS, execution_authority="none", physical_status="unknown")
    write(out/"manifest.json", config)
    training = [cue(prism, manifest, out, TRAIN_SEED, d, deadline) for d in DRIVES]
    boundary = threshold(training)
    body = Body(luanti, lua, deadline)
    calibration = {s: calibrate(body, s) for s in (1, -1)}
    write(out/"calibration.json", dict(training=training, threshold=boundary,
                                      steering={str(k):v for k,v in calibration.items()}))
    heldout = []
    rows = []
    for seed in TEST_SEEDS:
        for d in DRIVES:
            c = cue(prism, manifest, out, seed, d, deadline)
            decoded = decode(c["receptor_mean"], boundary)
            c["decoded_side"] = decoded
            heldout.append(c)
            for s in (1, -1):
                for mode in MODES:
                    row = episode(body, c["intended_side"], decoded, s, calibration[s], mode)
                    row.update(cue_id=c["request_id"], steering_intervention=s)
                    rows.append(row)
                    write(out/f"episode-{len(rows):02}.json", row)
    require(hashes == {k:sha(v) for k,v in source_files.items()} and
            sources == dict(nsr=pin(ROOT), luanti=pin(luanti, LUANTI), prism=pin(prism, PRISM)),
            "Source drift")
    totals = {}
    for mode in MODES:
        selected = [r for r in rows if r["mode"] == mode]
        totals[mode] = dict(reached=sum(r["reached"] for r in selected), trials=len(selected),
                            actions=sum(r["steps"] for r in selected))
    report = dict(schema=SCHEMA, scope=SCOPE, manifest_sha256=A.content_id(config),
                  cue_correct=sum(c["decoded_side"] == c["intended_side"] for c in heldout),
                  cue_trials=len(heldout), heldout=heldout, totals=totals,
                  episodes=[dict(path=f"episode-{i:02}.json", sha256=sha(out/f"episode-{i:02}.json"))
                            for i in range(1,len(rows)+1)],
                  calibration_sha256=sha(out/"calibration.json"),
                  execution_authority="none", physical_status="unknown",
                  interpretation="Reference threshold and actuator-sign fitting, not a neural organism, camera, game world or physical experiment.")
    write(out/"report.json", report)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--luanti", type=Path, required=True)
    p.add_argument("--prism", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--lua", default="lua5.4")
    a = p.parse_args()
    try:
        report = run(a.luanti.resolve(), a.prism.resolve(), a.out.resolve(), a.lua)
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, TypeError) as e:
        p.exit(1, f"Bench incomplete: {e}\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
