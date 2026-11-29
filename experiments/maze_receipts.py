"""Prospective maze episode identity shared by the runner and analyzer."""
from __future__ import annotations

import itertools
import json
from pathlib import Path

from .experiment_batch import digest, require

SCHEMA = "nsr.maze_manifest/1"


def manifest_path(output):
    return Path(str(output) + ".manifest.json")


def read_rows(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON key in maze evidence")
        return result

    with path.open(encoding="utf-8") as source:
        return [json.loads(line, object_pairs_hook=unique) for line in source if line.strip()]


def factors(plan, arm, layout, seed):
    anchor = {"arm": arm, "layout_id": layout, "seed": seed, "protocol": plan["protocol"],
              "split": plan["split"], "layout_sha256": plan["layouts"][layout]["sha256"],
              "layout_size": plan["layouts"][layout]["size"], "config": plan["arms"][arm],
              "source_hashes": plan["source_hashes"], "environment": plan["environment"],
              "max_decisions": plan["max_decisions"]}
    anchor["config_hash"] = digest(anchor["config"])
    anchor["manifest_sha256"] = digest(plan)
    anchor["run_id"] = digest(anchor)
    return anchor


def verify_rows(plan, rows, *, complete):
    require(isinstance(plan, dict) and plan.get("schema") == SCHEMA, "invalid maze manifest")
    require(isinstance(plan["arms"], dict) and plan["arms"], "missing maze arms")
    require(isinstance(plan["layouts"], dict) and plan["layouts"], "missing maze layouts")
    require(isinstance(plan["seeds"], list) and plan["seeds"] and
            all(type(seed) is int for seed in plan["seeds"]) and
            len(set(plan["seeds"])) == len(plan["seeds"]), "invalid maze seeds")
    expected = set(itertools.product(plan["arms"], plan["layouts"], plan["seeds"]))
    found, run_ids = set(), set()
    for row in rows:
        require(isinstance(row, dict) and type(row.get("seed")) is int, "invalid maze episode")
        key = (row.get("arm"), row.get("layout_id"), row["seed"])
        require(key in expected and key not in found, f"duplicate or unexpected maze episode {key}")
        identity = factors(plan, *key)
        require(all(row.get(field) == value for field, value in identity.items()),
                f"maze trial provenance mismatch {key}")
        require(row["run_id"] not in run_ids, f"duplicate maze run ID {row['run_id']}")
        require(row.get("record_type") == "maze_episode" and row.get("status") in ("complete", "error"),
                f"invalid maze trial status {key}")
        if row["status"] == "complete":
            require(type(row.get("success")) is bool and all(type(row.get(k)) is int for k in (
                "decisions", "no_action_count", "collisions")), f"invalid maze episode metrics {key}")
        else:
            require(isinstance(row.get("error"), str) and row["error"], f"missing maze error detail {key}")
        found.add(key)
        run_ids.add(row["run_id"])
    if complete:
        require(found == expected, f"maze manifest missing {len(expected - found)} planned episode(s)")
        require(all(row["status"] == "complete" for row in rows), "maze manifest contains failed episodes")
    return found
