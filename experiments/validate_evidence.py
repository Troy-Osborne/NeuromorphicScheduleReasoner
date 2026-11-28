#!/usr/bin/env python3
"""Validate G-action result records, their manifest and their summary.

Examples:
  python experiments/validate_evidence.py experiments/results/g_action_anchor_sweep.jsonl \
      --summary experiments/results/g_action_anchor_sweep.summary.json \
      --manifest experiments/manifests/g_action_anchor_sweep.v1.json

Exit status is 0 when no error-severity issue is found, 1 otherwise.
Nothing is written: validation is read-only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from evidence_validation import (  # noqa: E402
    Report,
    check_rows,
    check_source_drift,
    check_summary,
    read_jsonl,
    validate_against_manifest,
    G_ACTION_ERROR_TYPE,
    G_ACTION_RECORD_TYPE,
)


def current_source_fingerprints() -> dict[str, str]:
    """Fingerprints of the working-tree files that g_action records name."""
    paths = {
        "symplectic_rf.py": ROOT / "symplectic_rf.py",
        "test_substrate_fixes.py": ROOT / "test_substrate_fixes.py",
        "g_action_feasibility.py": HERE / "g_action_feasibility.py",
    }
    return {name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in paths.items() if path.exists()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("records", type=Path, help="JSONL trial records")
    parser.add_argument("--summary", type=Path, help="summary JSON to check against the records")
    parser.add_argument("--manifest", type=Path, help="experiment manifest the records must satisfy")
    parser.add_argument("--no-drift-check", action="store_true",
                        help="skip comparing recorded source fingerprints with the working tree")
    args = parser.parse_args(argv)

    report = Report()
    rows = read_jsonl(args.records, report)
    error_rows = sum(1 for _, rec in rows if rec.get("record_type") == G_ACTION_ERROR_TYPE)
    current = None if args.no_drift_check else current_source_fingerprints()

    if args.manifest:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        usable = validate_against_manifest(manifest, rows, report, current_source=current)
    else:
        usable = check_rows(rows, report)
        if current is not None:
            check_source_drift(usable, current, report)
        report.accepted = [line for line, _ in usable]

    if args.summary and not args.summary.exists():
        report.add("summary_missing", "error", f"no summary file at {args.summary}")
    elif args.summary:
        summary = json.loads(args.summary.read_text(encoding="utf-8"))
        # The summary aggregates every G-action record the run wrote, valid or not.
        typed = [(l, r) for l, r in rows if r.get("record_type") == G_ACTION_RECORD_TYPE]
        check_summary(summary, typed, report, error_count=error_rows)

    print(report.render())
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
