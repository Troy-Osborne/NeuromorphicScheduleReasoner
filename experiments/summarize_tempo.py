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
from pathlib import Path

METHOD_ORDER = [
    "substrate_quadrature_readout",
    "substrate_pool_readout", "substrate_node_readout", "oracle_fourier_readout",
    "goertzel", "resonator", "majority_class",
]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("path", type=Path)
    args = p.parse_args(argv)
    rows = [json.loads(line) for line in args.path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        print("no records")
        return 1

    by_key: dict[tuple[float, str], list[dict]] = collections.defaultdict(list)
    for r in rows:
        by_key[(float(r["snr_db"]), r["method"])].append(r)
    snrs = sorted({float(r["snr_db"]) for r in rows}, reverse=True)
    seeds = sorted({int(r["seed"]) for r in rows})
    methods = [m for m in METHOD_ORDER if any(m == r["method"] for r in rows)]
    window = rows[0].get("window_ms")
    trials = rows[0].get("trials")

    summary: dict = {
        "source": args.path.name, "window_ms": window, "test_trials_per_seed": trials,
        "seeds": seeds, "rows": [],
    }
    print(f"window={window} ms  test trials per seed={trials}  seeds={seeds}")
    header = f"{'snr_db':>7} " + " ".join(f"{m[:16]:>17}" for m in methods)
    print(header)
    for snr in snrs:
        cells = {}
        for m in methods:
            vals = [r["accuracy"] for r in by_key[(snr, m)]]
            mean = sum(vals) / len(vals) if vals else math.nan
            sd = (sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)) ** 0.5 if len(vals) > 1 else math.nan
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
    out = args.path.with_suffix("").with_name(args.path.stem + ".summary.json")
    out.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
