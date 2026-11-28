#!/usr/bin/env python3
"""Compare a re-executed G-action run with the stored records it reproduces.

  python experiments/compare_rerun.py STORED.jsonl RERUN.jsonl [--label TEXT]

Conditions are matched on (seed, routing, snr_mode, strategy). Measured fields
(readout, carrier inventory, growth, budget, pass flag) are compared exactly.
Metadata differences (code fingerprints, software versions, schema version,
config hash, protocol additions) are counted separately, so a metadata change
is never mistaken for a change in measurement. Read-only: writes nothing.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

MEASURED = ("readout", "carrier_inventory", "growth", "budget", "g_action_pass")


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def condition(rec: dict) -> tuple:
    return (rec["seed"], rec["routing"], rec["snr_mode"], rec["strategy"])


def field_diffs(a: Any, b: Any, prefix: str = "") -> list[tuple[str, Any, Any]]:
    out: list[tuple[str, Any, Any]] = []
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(set(a) | set(b)):
            out += field_diffs(a.get(key, "<absent>"), b.get(key, "<absent>"),
                               f"{prefix}.{key}" if prefix else key)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            out += field_diffs(x, y, f"{prefix}[{i}]")
    elif a != b and not (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b)):
        out.append((prefix, a, b))
    return out


def compare(stored: list[dict], rerun: list[dict], label: str = "") -> dict[str, Any]:
    by_condition = {condition(r): r for r in stored if r.get("record_type") == "g_action_feasibility"}
    identical, largest, measured_diffs, metadata = 0, 0.0, [], Counter()
    unmatched = []
    for rec in rerun:
        other = by_condition.get(condition(rec))
        if other is None:
            unmatched.append(condition(rec))
            continue
        diffs = [d for name in MEASURED for d in field_diffs(other[name], rec[name], name)]
        if not diffs:
            identical += 1
        for path, a, b in diffs:
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                largest = max(largest, abs(a - b))
            measured_diffs.append((condition(rec), path, a, b))
        for path, _, _ in field_diffs(other, rec):
            if not any(path == m or path.startswith((m + ".", m + "[")) for m in MEASURED):
                metadata[path] += 1
    return {
        "label": label,
        "compared": len(rerun) - len(unmatched),
        "identical": identical,
        "largest_numeric_difference": largest,
        "measured_differences": measured_diffs,
        "metadata_differences": dict(metadata),
        "unmatched_conditions": unmatched,
    }


def render(result: dict[str, Any]) -> str:
    lines = [f"== {result['label'] or 'comparison'}: {result['identical']}/{result['compared']} "
             f"conditions identical in every measured field; largest numeric difference "
             f"{result['largest_numeric_difference']}"]
    for cond, path, a, b in result["measured_differences"][:20]:
        lines.append(f"   measured {cond} {path}: stored={a} rerun={b}")
    if len(result["measured_differences"]) > 20:
        lines.append(f"   ... {len(result['measured_differences']) - 20} more measured differences")
    for path, n in sorted(result["metadata_differences"].items()):
        lines.append(f"   metadata {path}: {n} condition(s)")
    for cond in result["unmatched_conditions"]:
        lines.append(f"   no stored counterpart for {cond}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stored", type=Path)
    parser.add_argument("rerun", type=Path)
    parser.add_argument("--label", default="")
    args = parser.parse_args(argv)
    print(render(compare(load(args.stored), load(args.rerun), args.label)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
