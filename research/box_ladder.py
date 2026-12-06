"""Offline extraction and reuse of a measured two-input spiking component."""
import argparse
import hashlib
import itertools
import json
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = (0, 1)
THRESHOLD = 6
COUNT_MARGIN = 2
SOURCES = ("research/box_ladder.py", "research/test_box_ladder.py",
           "research/physical_or_v1.py", "research/shadow_state.py", "symplectic_rf.py",
           "modal/composite_contract.py", "experiments/experiment_batch.py", "run_all_tests.py")


def rows(width):
    return ["".join(map(str, bits)) for bits in itertools.product(DOMAIN, repeat=width)]


def predictions(width, primitive, parent):
    result = {}
    for bits in rows(width):
        for arm in ("live", "cut"):
            if width == 2:
                first = int(bits[0]) if arm == "live" else 0
                result[bits + "-" + arm] = {"bit": first | int(bits[1])}
            else:
                upstream = parent[bits[:-1] + "-live"]["output_count"]
                first = int(upstream >= THRESHOLD) if arm == "live" else 0
                count = primitive[str(first) + bits[-1] + "-live"]["output_count"]
                result[bits + "-" + arm] = dict(bit=int(count >= THRESHOLD),
                                                 count=count, upstream=upstream)
    return result


def evaluate(expected, measures):
    if expected.keys() != measures.keys():
        raise ValueError("Incomplete live/cut input grid")
    failures = []
    for key, pred in expected.items():
        m = measures[key]
        if m["counts"][-1] != m["output_count"] or m["output_bit"] != int(m["output_count"] >= THRESHOLD):
            raise ValueError("Inconsistent output decoder at " + key)
        checks = dict(decoded_output=m["output_bit"] == pred["bit"],
                      recovery=m["recovery"][-1] < THRESHOLD,
                      unclamped=not any(m["clamp_ticks"]))
        if "count" in pred:
            checks.update(output_count=abs(m["output_count"] - pred["count"]) <= COUNT_MARGIN,
                          upstream_count=m["counts"][-2] == pred["upstream"])
        if not all(checks.values()):
            failures.append(dict(row=key, reasons=[k for k,v in checks.items() if not v],
                                 prediction=pred, observed_count=m["output_count"]))
    return failures


def physical(width, seed, amplitude, mode, expected):
    # The original physical screen uses sibling imports when launched as a script.
    sys.path.insert(0, str(ROOT / "research"))
    import physical_or_v1 as p
    if p.MIN_SPIKES != THRESHOLD:
        raise ValueError("Decoder changed")
    edges = []
    for i in range(width - 1):
        for port, pre in enumerate((0 if i == 0 else 3+i, i+1)):
            edges.append((pre, 4+i, "stage"+str(i), port))
    slots = list(range(4 + width - 1))
    substrate, gain = p.build(slots, edges, mode, seed)
    snapshot = p.ShadowSnapshot(substrate)
    pre, post, _, _ = edges[-2]

    def cut(s):
        s.W[post, pre] = s.G[post, pre] = s.elig[post, pre] = 0.

    def trial(key):
        bits, arm = key.split("-")
        inputs = [int(c) for c in bits.ljust(4, "0")]
        m, state = snapshot.execute(cut if arm == "cut" else lambda s: None,
            lambda s: p.measure(s, inputs, [amplitude]*4, [0.]*4, edges, gain))
        count = m["counts"][-1]
        return dict(**m, state=state, output_count=count, output_bit=int(count >= THRESHOLD))

    measured = {key: trial(key) for key in expected}
    replay = "1"*width + "-live"
    if trial(replay) != measured[replay]:
        raise RuntimeError("Driven replay differs at " + replay)
    return dict(edges=edges, cut_edge=[pre,post], replay=replay, measurements=measured)


def encoded(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode()


def atomic(path, data):
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)


def freeze(path, value):
    data = encoded(value)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"{path.name} changed. Keep this run and choose a new folder.")
    else:
        atomic(path, data)


def archive(folder):
    dest = folder / "return.zip"
    temp = folder / "return.zip.tmp"
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as z:
        hashes = {}
        for p in sorted(folder.iterdir()):
            if p.suffix in (".json", ".log"):
                data = p.read_bytes()
                hashes[p.name] = hashlib.sha256(data).hexdigest()
                z.writestr(p.name, data)
        z.writestr("sha256.json", encoded(hashes))
    os.replace(temp, dest)


def ladder(folder, context, simulator=physical):
    seed, amp, mode = context
    primitive = parent = None
    for width in (2, 3, 4):
        stem = f"s{seed}-a{amp}-{mode}-{width}in"
        path = folder / (stem + ".json")
        expected = predictions(width, primitive, parent)
        freeze(folder / (stem + "-prediction.json"), expected)
        print(stem, flush=True)
        if path.exists():
            receipt = json.loads(path.read_bytes())
            payload = receipt["payload"]
            if receipt["sha256"] != hashlib.sha256(encoded(payload)).hexdigest():
                raise ValueError("Damaged checkpoint: " + stem)
        else:
            payload = simulator(width, seed, amp, mode, expected)
        measurements = payload["measurements"]
        failures = evaluate(expected, measurements)
        payload.update(id=stem, failures=failures, advance=not failures)
        freeze(path, dict(payload=payload, sha256=hashlib.sha256(encoded(payload)).hexdigest()))
        if failures:
            return dict(last=stem, status="revise_prediction", first=failures[0])
        if width == 2:
            primitive = measurements
        parent = measurements
    return dict(last=stem, status="four_input_grid_passed")


def regressions(folder):
    """Run the canonical integration suite and the other repository test families."""
    suites = {"combined": [sys.executable, "run_all_tests.py", "--require-prolog", "--golden"]}
    for directory in ("workbench", "modal", "research", "research/euler_atlas", "tools",
                      "compiler", "compiler/collective", "supervisor"):
        suites[directory.replace("/", "-")] = [sys.executable, "-m", "unittest", "discover",
                                                "-s", directory, "-p", "test_*.py", "-v"]
    for directory in ("modal", "workbench"):
        for path in sorted((ROOT/directory).glob("test_*.pl")):
            suites[directory+"-"+path.stem] = ["swipl", "-q", "-g", "run_tests", "-t", "halt", str(path)]
    for name in ("http_smoke", "lifecycle_smoke"):
        suites[name] = [sys.executable, "-m", "workbench."+name]
    status = {}
    for name, command in suites.items():
        marker = folder/(name+"-passed.json")
        log = folder/(name+".log")
        if not marker.exists():
            print("Running", name, flush=True)
            with log.open("w", encoding="utf8") as stream:
                code = subprocess.run(command, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT).returncode
            if code == 0:
                freeze(marker, {"exit_code":0, "log_sha256": hashlib.sha256(log.read_bytes()).hexdigest()})
        else:
            freeze(marker, {"exit_code":0, "log_sha256": hashlib.sha256(log.read_bytes()).hexdigest()})
            code = 0
        status[name] = code
        atomic(folder/"test-status.json", encoded(status))
    return all(code == 0 for code in status.values())


def cross_seed_revision(folder, context, result):
    """Freeze the first discrepancy at seed zero, then check recurrence on later seeds."""
    seed, amplitude, mode = context
    key = f"revision-a{amplitude}-{mode}"
    path = folder/(key+".json")
    if seed == 0:
        if result["status"] != "revise_prediction":
            return
        width = int(result["last"].split("-")[-1][:-2])
        row = result["first"]["row"]
        source = json.loads((folder/(result["last"]+".json")).read_bytes())
        measured = source["payload"]["measurements"][row]
        freeze(path, dict(schema="nsr.box_revision/1", source=result["last"], row=row, width=width,
                          reasons=result["first"]["reasons"], original=result["first"]["prediction"],
                          hypothesis="same output count and recovery/clamping signature at another seed",
                          count=measured["output_count"], recovery=measured["recovery"][-1] >= THRESHOLD,
                          clamped=any(measured["clamp_ticks"]), count_margin=COUNT_MARGIN,
                          target_seeds=[1,2]))
    elif path.exists():
        proposal = json.loads(path.read_bytes())
        stage = folder/f"s{seed}-a{amplitude}-{mode}-{proposal['width']}in.json"
        outcome = dict(proposal=path.name, target_seed=seed, status="stage_not_reached")
        if stage.exists():
            m = json.loads(stage.read_bytes())["payload"]["measurements"][proposal["row"]]
            matched = (abs(m["output_count"]-proposal["count"]) <= COUNT_MARGIN
                       and (m["recovery"][-1] >= THRESHOLD) == proposal["recovery"]
                       and bool(any(m["clamp_ticks"])) == proposal["clamped"])
            outcome.update(status="matched" if matched else "counterexample", source=stage.name,
                           output_count=m["output_count"], recovery_count=m["recovery"][-1],
                           clamp_ticks=m["clamp_ticks"])
        freeze(folder/(key+f"-seed{seed}.json"), outcome)


def verify_return(path):
    """Recompute completed context decisions from the portable package, without Torch."""
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        hashes = json.loads(z.read("sha256.json"))
        if len(set(names)) != len(names) or set(names) != set(hashes) | {"sha256.json"}:
            raise ValueError("Return file inventory differs")
        for name, expected in hashes.items():
            if hashlib.sha256(z.read(name)).hexdigest() != expected:
                raise ValueError("Checksum differs: " + name)
        manifest = json.loads(z.read("manifest.json"))
        if manifest["schema"] != "nsr.black_box_ladder/1":
            raise ValueError("Unsupported return schema")
        summary = json.loads(z.read("summary.json")) if "summary.json" in hashes else {"outcomes": {}}
        rebuilt = {}
        for seed, amp, mode in manifest["contexts"]:
            parent = primitive = None
            for width in (2, 3, 4):
                stem = f"s{seed}-a{amp}-{mode}-{width}in"
                if stem+".json" not in hashes:
                    break
                expected = predictions(width, primitive, parent)
                if json.loads(z.read(stem+"-prediction.json")) != expected:
                    raise ValueError("Frozen prediction differs: " + stem)
                receipt = json.loads(z.read(stem+".json"))
                payload = receipt["payload"]
                failures = evaluate(expected, payload["measurements"])
                if (receipt["sha256"] != hashlib.sha256(encoded(payload)).hexdigest()
                        or payload["id"] != stem or payload["failures"] != failures
                        or payload["advance"] != (not failures)):
                    raise ValueError("Measured result differs: " + stem)
                if failures:
                    rebuilt[stem] = dict(last=stem, status="revise_prediction", first=failures[0])
                    break
                if width == 4:
                    rebuilt[stem] = dict(last=stem, status="four_input_grid_passed")
                parent = payload["measurements"]
                if width == 2:
                    primitive = parent
        # A caught interruption can package a finished grid before summary replacement.
        for stem, decision in summary["outcomes"].items():
            if rebuilt.get(stem) != decision:
                raise ValueError("Summary differs: " + stem)
        tests = json.loads(z.read("test-status.json")) if "test-status.json" in hashes else {}
        return dict(completed_contexts=len(rebuilt), planned_contexts=len(manifest["contexts"]),
                    decisions=rebuilt, test_exit_codes=tests)


def run(folder, profile):
    import numpy
    import torch
    from experiments.experiment_batch import lock
    torch.set_num_threads(1)
    folder.mkdir(parents=True, exist_ok=True)
    contexts = [(0,.85,"fixed8")] if profile == "smoke" else list(
        itertools.product((0,1,2), (.4,.6,.85), ("native2","fixed8")))
    git = subprocess.run(["git","rev-parse","HEAD"], cwd=ROOT, capture_output=True, text=True) if shutil.which("git") else None
    manifest = dict(schema="nsr.black_box_ladder/1", profile=profile, contexts=contexts,
                    scope="reset CPU simulation, 45 Hz, phase zero, quiet unused ports",
                    count_margin=COUNT_MARGIN, threshold=THRESHOLD, python=platform.python_version(),
                    platform=platform.platform(), numpy=numpy.__version__, torch=str(torch.__version__),
                    revision=git.stdout.strip() if git and git.returncode==0 else None,
                    sources={s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest() for s in SOURCES})
    with lock(folder):
        if not (folder/"manifest.json").exists() and any(p.name!="batch.lock" for p in folder.iterdir()):
            raise ValueError("Choose an empty run folder")
        freeze(folder/"manifest.json", manifest)
        summary = {}
        try:
            if profile == "overnight" and not shutil.which("swipl"):
                raise RuntimeError("Install SWI-Prolog and put swipl on PATH, then rerun.")
            green = profile == "smoke" or regressions(folder)
            for context in contexts:
                result = ladder(folder, context)
                if profile == "overnight":
                    cross_seed_revision(folder, context, result)
                summary[result["last"]] = result
                atomic(folder/"summary.json", encoded(dict(completed=len(summary),
                       planned=len(contexts), outcomes=summary)))
                archive(folder)
            if not green:
                raise SystemExit("Regression failure. Return the ZIP with test-status.json and logs.")
        finally:
            archive(folder)
            print("Return file:", folder/"return.zip", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--profile", choices=("smoke","overnight"), default="overnight")
    parser.add_argument("--verify", action="store_true", help="verify a returned ZIP without running tests")
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify_return(args.folder), indent=2))
    else:
        run(args.folder.resolve(), args.profile)
