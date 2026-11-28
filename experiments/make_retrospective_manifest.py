#!/usr/bin/env python3
"""Declare a retrospective manifest for a complete set of G-action records.

  python experiments/make_retrospective_manifest.py RECORDS.jsonl OUT.json --id EXPERIMENT_ID

The manifest is marked provenance="retrospective": it documents what the
records contain and checks completeness, but it cannot show that the run was
planned in advance. The output path must not exist.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from evidence_validation import Report, read_jsonl, retrospective_manifest, write_new_text  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("records", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--id", required=True, dest="experiment_id")
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error(f"{args.output} exists; choose a new name")
    report = Report()
    rows = read_jsonl(args.records, report)
    if not report.ok:
        print(report.render(), file=sys.stderr)
        return 1
    try:
        manifest = retrospective_manifest(rows, args.experiment_id)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    write_new_text(args.output, json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
