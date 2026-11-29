"""Summarise a tempo readout results file into a table and a small JSON.

Usage (any machine, no torch needed):
    python experiments/summarize_tempo.py experiments/results/tempo_readout_fixed_drive0p05_win333.jsonl

Prints one row per SNR with mean accuracy over seeds for every method, plus per-seed node-readout values at each
SNR. Writes <input stem>.summary.json next to the input. Raw result files are small (one line per method per SNR
per seed), so keep them; this script just makes them readable.
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import itertools
import hashlib
from pathlib import Path

METHOD_ORDER = [
    "substrate_quadrature_readout",
    "substrate_pool_readout", "substrate_node_readout", "oracle_fourier_readout",
    "goertzel", "resonator", "majority_class",
]



def validate_rows(rows, manifest):
    shared = ("record_type", "protocol", "window_ms", "reservoir", "trials", "source_hashes",
              "source_sha256", "environment", "config", "config_sha256", "drive_amplitude")
    configuration = {name: rows[0].get(name) for name in shared}
    if type(configuration["window_ms"]) is not int or configuration["window_ms"] <= 0:
        raise ValueError("invalid tempo window")
    trials = configuration["trials"]
    if type(trials) is not int or trials <= 0:
        raise ValueError("invalid tempo trial count")
    grid = set()
    for row in rows:
        if any(row.get(name) != value for name, value in configuration.items()):
            raise ValueError("mixed tempo protocols, source, configurations or windows")
        seed, snr, method = row["seed"], row["snr_db"], row["method"]
        if (type(seed) is not int or type(snr) not in (int, float) or not math.isfinite(snr)
                or type(method) is not str or not method):
            raise ValueError("invalid tempo trial factors")
        key = (seed, float(snr), method)
        if key in grid:
            raise ValueError(f"duplicate tempo condition {key}")
        correct = row["correct"]
        if (type(correct) is not int or not 0 <= correct <= trials
                or type(row["accuracy"]) not in (int, float) or row["accuracy"] != correct / trials):
            raise ValueError(f"inconsistent tempo accuracy for {key}")
        grid.add(key)
    if manifest:
        planned = json.loads(manifest.read_text(encoding="utf-8"))
        types = (("seeds", (int,)), ("snrs", (int, float)), ("methods", (str,)))
        if not isinstance(planned, dict) or set(planned) != {name for name, _ in types}:
            raise ValueError("tempo manifest requires seeds, snrs and methods")
        axes = []
        for name, allowed in types:
            values = planned[name]
            if (not isinstance(values, list) or not values or
                    any(type(v) not in allowed for v in values) or len(values) != len(set(values))):
                raise ValueError(f"invalid tempo manifest {name}")
            axes.append(values)
    else:
        axes = [{row[i] for row in grid} for i in range(3)]
    expected = set(itertools.product(*axes))
    if grid != expected:
        raise ValueError(f"tempo coverage mismatch: {len(expected - grid)} missing, {len(grid - expected)} unexpected")
    return configuration, grid

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("path", type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--manifest", type=Path, help="prospective JSON with seeds, snrs and methods")
    args = p.parse_args(argv)
    rows = [json.loads(line) for line in args.path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        print("no records")
        return 1

    try:
        configuration, grid = validate_rows(rows, args.manifest)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        p.error(str(exc))
    by_key = collections.defaultdict(list)
    for row in rows:
        by_key[(float(row["snr_db"]), row["method"])].append(row)
    snrs = sorted({snr for _, snr, _ in grid}, reverse=True)
    seeds = sorted({seed for seed, _, _ in grid})
    observed = {method for _, _, method in grid}
    methods = [m for m in METHOD_ORDER if m in observed] + sorted(observed.difference(METHOD_ORDER))
    window, trials = configuration["window_ms"], configuration["trials"]
    summary = {
        "schema": "nsr.tempo_summary/2",
        "source": args.path.name, "window_ms": window, "test_trials_per_seed": trials,
        "configuration": configuration, "coverage": "prospective" if args.manifest else "observed_grid",
        "source_sha256": hashlib.sha256(args.path.read_bytes()).hexdigest(),
        "prospective_manifest_sha256": hashlib.sha256(args.manifest.read_bytes()).hexdigest() if args.manifest else None,
        "seeds": seeds, "rows": [],
    }
    print(f"window={window} ms  test trials per seed={trials}  seeds={seeds}")
    header = f"{'snr_db':>7} " + " ".join(f"{m[:16]:>17}" for m in methods)
    print(header)
    for snr in snrs:
        cells = {}
        for m in methods:
            vals = [r["accuracy"] for r in by_key[(snr, m)]]
            mean = sum(vals) / len(vals)
            sd = (sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)) ** 0.5 if len(vals) > 1 else None
            cells[m] = {"mean": mean, "sd_over_seeds": sd, "n_seeds": len(vals)}
        print(f"{snr:7.1f} " + " ".join(f"{cells[m]['mean']:17.3f}" for m in methods))
        summary["rows"].append({"snr_db": snr, "methods": cells})
    chance = 1.0 / 4.0
    summary["chance"] = chance
    node = {snr: [round(r["accuracy"], 3) for r in sorted(by_key[(snr, "substrate_node_readout")],
                                                          key=lambda r: r["seed"])] for snr in snrs}
    summary["node_readout_per_seed"] = node
    for snr in snrs:
        print(f"  node readout per seed at {snr:+.0f} dB: {node[snr]}")
    out = args.output or args.path.with_suffix(".summary.json")
    try:
        with out.open("x", encoding="utf-8") as handle:
            json.dump(summary, handle, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
    except OSError as exc:
        p.error(str(exc))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
