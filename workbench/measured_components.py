"""Conservative evidence lookup for proposed Boolean composite components.

Only raw discovery artifacts are accepted by the public registry builder.
Matching a finite table never certifies a physical interface or composition.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from modal import composite_contract as contract, discovery_registry as discovery

SCHEMA = "nsr.measured_component_index/1"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def _index(reports):
    # Group only the same candidate, producer revision and complete observed
    # context. Never pool unrelated implementations or silently broaden scope.
    groups = {}
    seen = set()
    for report in reports:
        artifact = report["artifact_sha256"]
        if artifact in seen:
            continue
        seen.add(artifact)
        context, sources = report["context"], report["sources"]
        for obs in report["observations"]:
            identity = dict(candidate=obs["candidate"], sources=sources, context=context)
            key = digest(identity)
            group = groups.setdefault(key, dict(id=key, **identity, observations=[]))
            group["observations"].append(dict(
                artifact_sha256=artifact, key=obs["key"], status=obs["status"],
                stable_rows=obs["stable_rows"], consistent_tables=obs["consistent_tables"],
                intervention_changes=obs["intervention_changes"]))
    entries = []
    for key in sorted(groups):
        group = groups[key]
        obs = sorted(group["observations"], key=lambda x:x["artifact_sha256"])
        possibilities = {tuple(t) for t in obs[0]["consistent_tables"]}
        for other in obs[1:]:
            possibilities &= {tuple(t) for t in other["consistent_tables"]}
        complete = [o for o in obs if o["status"] == "provisional_observation"
                    and len(o["consistent_tables"]) == 1]
        # Partial observations cannot be stitched into a measured total table.
        if not possibilities:
            status, table = "conflicting_observations", None
        elif not complete:
            status, table = "unresolved", None
        elif len(complete) != len(obs):
            status, table = "mixed_complete_and_unresolved", None
        elif len(possibilities) == 1:
            status, table = "observed_table", list(next(iter(possibilities)))
        else:
            status, table = "unresolved", None
        entries.append(dict(group, observations=obs, status=status, arity=2,
                            table=table, consistent_tables=[list(t) for t in sorted(possibilities)],
                            physical_status="unknown"))
    return dict(schema=SCHEMA, entries=entries, artifact_sha256=sorted(seen),
                scope="raw_discovery_observations_only", physical_status="unknown")


def build_index(paths):
    """Import raw files through existing pinned discovery verification.

    Reject the entire import if any artifact fails verification. This is
    consistency/provenance checking, not authentication or fresh replication.
    """
    return _index(discovery.import_artifact(Path(p)) for p in paths)


def assess_request(request, paths, required_context=None, required_sources=None):
    """Map symbolic instances to observed candidates, never to executable nodes.

    The optional complete context and producer pin map must both match exactly
    for a scoped table match. No default protocol or cross-context equivalence.
    """
    registry = contract.validate(request)
    if (required_context is None) != (required_sources is None):
        raise ValueError("Provide both the complete context and producer source pins, or neither")
    if required_context is not None and (type(required_context) is not dict or type(required_sources) is not dict):
        raise ValueError("Context and source pins must be objects")
    index = build_index(paths)
    items = []
    for node in request["nodes"]:
        ref = registry[node["key"]]
        exact, other, warnings = [], [], []
        for entry in index["entries"]:
            if entry["arity"] != ref["arity"]:
                continue
            same_scope = (required_context is not None
                          and canonical(entry["context"]) == canonical(required_context)
                          and canonical(entry["sources"]) == canonical(required_sources))
            if entry["status"] == "observed_table" and entry["table"] == ref["table"]:
                (exact if same_scope else other).append(entry["id"])
            elif entry["status"] != "observed_table":
                warnings.append(dict(id=entry["id"], status=entry["status"],
                                     in_requested_scope=same_scope,
                                     target_consistent=ref["table"] in entry["consistent_tables"]))
        status = ("scoped_table_match" if exact else "other_scope_candidates" if other
                  else "measurement_needed")
        items.append(dict(instance=node["id"], component=node["key"],
                          arity=ref["arity"], expected_table=ref["table"],
                          status=status, scoped_candidates=exact,
                          other_candidates=other, unresolved_or_conflicting=warnings,
                          physical_status="unknown"))
    result = dict(schema="nsr.measured_component_assessment/1",
                  request_sha256=digest(request), required_context=required_context,
                  required_sources=required_sources, instances=items, evidence=index,
                  binding_status="unmeasured", execution_status="blocked",
                  physical_status="unknown",
                  limitations=["Discovery provides two-input held-carrier observations only.",
                               "A matching table is not a measured interface, substitution proof or executable backend.",
                               "No automatic promotion; freeze and measure instance, binding and joint behavior."])
    return dict(id=digest(result), **result)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("request", type=Path)
    p.add_argument("artifacts", nargs="+", type=Path)
    p.add_argument("--scope", type=Path, help="JSON with exact context and sources")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args(argv)
    scope = discovery.decode(a.scope.read_bytes()) if a.scope else {}
    if a.scope and (type(scope) is not dict or set(scope) != {"context","sources"}):
        p.error("scope must contain context and sources")
    result = assess_request(contract.read(a.request), a.artifacts,
                            scope.get("context"), scope.get("sources"))
    with a.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
