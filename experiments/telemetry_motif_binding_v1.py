"""Bind Prolog-discovered structural paths to independently verified trial instances."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from experiments.experiment_batch import read, write
from experiments.repeated_motif_trials_v1 import require, review
from experiments.run_environment import file_sha256

ROOT = Path(__file__).resolve().parents[1]
DISCOVER = (
    "current_prolog_flag(argv, [Path]), "
    "with_output_to(string(_), ingest_telemetry(Path)), "
    "repeated_motif_types(Types), "
    "findall(_{signature:Text,paths:Paths}, "
    "(member(motif_type(Signature, Instances, _), Types), term_string(Signature, Text), "
    "findall(P, member(motif(_,P,_), Instances), Paths)), Groups), "
    "json_write_dict(current_output, _{groups:Groups}), nl"
)


def telemetry(evidence_paths):
    """Generate structural facts using instance-specific nodes and trial digests."""
    facts, candidates = [], {}
    next_id = 0
    for path in evidence_paths:
        data = read(path)
        graph = data["scope"]["graph"]
        target_slot = graph["output_slot"]
        anchors = (*graph["input_slots"], graph["bias_slot"])
        source = file_sha256(path)
        for seed in data["seeds"]:
            slots = list(range(next_id, next_id + graph["nodes"]))
            target = slots[target_slot]
            next_id += graph["nodes"]
            live = [row for row in data["rows"] if row["seed"] == seed and row["arm"] == "live"]
            for slot in anchors:
                facts.append(f"sensory_anchor({slots[slot]}).")
            for edge in graph["edges"]:
                facts.append(f"causal_edge({slots[edge['source']]},{slots[edge['target']]}).")
            high = sum(row["output"] for row in live)
            facts.append(f"traj_report({target},trial_output_counts({len(live)},{high})).")
            candidates[target] = {
                "artifact_sha256": source, "seed": seed, "state_sha256": live[0]["state"]["initial_state"],
                "target_slot": target_slot, "target_id": target,
                "graph_edges": {(slots[e["source"]], slots[e["target"]]) for e in graph["edges"]},
            }
    return "\n".join(facts) + "\n", candidates


def bind(evidence_paths, prolog):
    with tempfile.TemporaryDirectory(prefix="nsr-motif-") as directory:
        copied_paths = []
        for index, source in enumerate(evidence_paths):
            copy = Path(directory) / f"trial-{index}.json"
            copy.write_bytes(source.read_bytes())
            copied_paths.append(copy)
        revision = review(copied_paths)
        facts, candidates = telemetry(copied_paths)
        path = Path(directory) / "telemetry.pl"
        path.write_text(facts, encoding="utf-8")
        process = subprocess.run(
            [prolog, "-q", "-s", str(ROOT / "meta_inducer.pl"), "-g", "use_module(library(http/json))",
             "-g", DISCOVER, "-t", "halt", "--", str(path)], cwd=ROOT, check=True, capture_output=True,
            text=True, timeout=30,
        )
    groups = json.loads(process.stdout)["groups"]
    observed = set()
    evidence_groups = []
    for group in groups:
        bindings = []
        for path in group["paths"]:
            target = path[-1]
            require(target in candidates and target not in observed, "Unknown or repeated Prolog target")
            instance = candidates[target]
            require(set(zip(path, path[1:])) <= instance["graph_edges"], "Path crosses an unmeasured edge")
            observed.add(target)
            bindings.append({key: value for key, value in instance.items() if key != "graph_edges"} |
                            {"discovered_path": path})
        require(len(bindings) >= 2, "A scoped motif requires independently measured repeated paths")
        evidence_groups.append({"signature": group["signature"], "instances": bindings})
    require(observed == candidates.keys(), "Incomplete instance binding")
    return {"schema": "nsr.telemetry_motif_binding/1", "decision": revision["status"],
            "scope": "telemetry generated from the measured graphs and paired NAND trials",
            "scoped_review": revision, "groups": evidence_groups,
            "source_sha256": {name: file_sha256(ROOT / name) for name in
                              ("meta_inducer.pl", "experiments/telemetry_motif_binding_v1.py",
                               "experiments/repeated_motif_trials_v1.py")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("evidence", type=Path, nargs="+")
    parser.add_argument("--prolog", default=shutil.which("swipl") or "swipl")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a fresh output path")
    try:
        write(args.output, bind(args.evidence, args.prolog))
    except subprocess.CalledProcessError as exc:
        parser.error(exc.stderr.strip() or "Prolog could not discover repeated paths")
    except (KeyError, OSError, TypeError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
