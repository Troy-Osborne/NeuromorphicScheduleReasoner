"""Validation of experiment manifests, trial records and summaries.

Nothing in this module runs a substrate. It checks that recorded evidence is
complete, internally consistent and attributable to a declared experiment,
and that summaries agree with the raw records they claim to summarise.

Every value that can be derived from stored fields is recomputed here
(config hash, gate pass flag, budget flag, summary aggregates) rather than
trusted. Failed or invalid rows are reported and quarantined, never dropped.

Issue severity:
  error   the affected record or summary must not be used as evidence;
  warning usable only with the stated provenance caveat.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional

MANIFEST_SCHEMA = "nsr.experiment_manifest/1"
G_ACTION_RECORD_TYPE = "g_action_feasibility"
G_ACTION_SUMMARY_TYPE = "g_action_feasibility_summary"
G_ACTION_ERROR_TYPE = "g_action_feasibility_error"
# Versions 1 (historical runs) and 2 (current writer). Version 2 adds
# protocol.probe_protocol and protocol.trial_state; both are required for it.
G_ACTION_SCHEMA_VERSIONS = (1, 2)
G_ACTION_SCHEMA_VERSION = 2  # what the current writer emits
V2_REQUIRED_PROTOCOL_KEYS = ("probe_protocol", "trial_state")

REQUIRED_RECORD_KEYS = (
    "schema_version", "record_type", "seed", "routing", "snr_mode", "strategy",
    "config_hash", "config", "protocol", "software", "source_hashes", "growth",
    "carrier_inventory", "readout", "budget", "g_action_pass",
)
REQUIRED_MANIFEST_KEYS = (
    "schema", "experiment_id", "record_type", "schema_version", "provenance",
    "dimensions", "paired_on",
)
DIMENSION_KEYS = ("seed", "routing", "snr_mode", "strategy", "probe_protocol", "fork_wiring")
TRIAL_KEY_FIELDS = DIMENSION_KEYS
MEASUREMENT_TOL = 1e-9


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str
    message: str
    line: Optional[int] = None


@dataclass
class Report:
    issues: list[Issue] = field(default_factory=list)
    # Line numbers of records that may be used as evidence.
    accepted: list[int] = field(default_factory=list)

    def add(self, code: str, severity: str, message: str, line: Optional[int] = None) -> None:
        self.issues.append(Issue(code, severity, message, line))

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def codes(self) -> set[str]:
        return {i.code for i in self.issues}

    def render(self) -> str:
        lines = []
        for issue in self.issues:
            where = f" line {issue.line}" if issue.line is not None else ""
            lines.append(f"[{issue.severity.upper()}] {issue.code}{where}: {issue.message}")
        lines.append(
            f"accepted records: {len(self.accepted)}; "
            f"errors: {len(self.errors)}; warnings: {len(self.warnings)}"
        )
        return "\n".join(lines)


# ---------------------------------------------------------------- file safety

def refuse_existing(*paths: Path) -> None:
    """Raise before any computation if an output path already exists."""
    existing = [str(p) for p in paths if Path(p).exists()]
    if existing:
        raise FileExistsError(
            "refusing to overwrite existing artifact(s): " + ", ".join(existing)
            + " (choose a new output name; historical artifacts are never overwritten)"
        )


def write_new_text(path: Path, text: str) -> None:
    """Create a file exclusively; never replaces an existing artifact."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        handle.write(text)


# ------------------------------------------------------------------ reading

def _reject_constant(name: str):
    raise ValueError(f"non-finite constant {name}")


def _nonfinite_paths(obj: Any, prefix: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(obj, float) and not math.isfinite(obj):
        found.append(prefix or "<root>")
    elif isinstance(obj, Mapping):
        for key, value in obj.items():
            found.extend(_nonfinite_paths(value, f"{prefix}.{key}" if prefix else str(key)))
    elif isinstance(obj, (list, tuple)):
        for i, value in enumerate(obj):
            found.extend(_nonfinite_paths(value, f"{prefix}[{i}]"))
    return found


def read_jsonl(path: Path, report: Report) -> list[tuple[int, dict]]:
    """Parse a JSONL file. Malformed lines are reported, not silently skipped."""
    rows: list[tuple[int, dict]] = []
    with Path(path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line, parse_constant=_reject_constant)
            except ValueError as exc:
                code = "non_finite" if "non-finite" in str(exc) else "malformed_json"
                report.add(code, "error", str(exc), line_no)
                continue
            if not isinstance(obj, dict):
                report.add("malformed_json", "error", "record is not a JSON object", line_no)
                continue
            rows.append((line_no, obj))
    return rows


# ------------------------------------------------------- recomputed values

def recompute_config_hash(rec: Mapping[str, Any]) -> str:
    """Mirror of the hash in g_action_feasibility.py: SHA-256 of the stored fields."""
    payload = {
        "seed": rec["seed"],
        "routing": rec["routing"],
        "snr_mode": rec["snr_mode"],
        "strategy": rec["strategy"],
        "substrate_config": rec["config"],
        "protocol": rec["protocol"],
        "software": rec["software"],
        "source_hashes": rec["source_hashes"],
    }
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def recompute_budget_respected(rec: Mapping[str, Any]) -> bool:
    growth, budget = rec["growth"], rec["budget"]
    return bool(
        growth["peak_live_con_nodes"] <= budget["max_nodes"]
        and growth["max_forks_in_one_tick"] <= budget["max_forks_per_tick"]
    )


def recompute_gate_pass(rec: Mapping[str, Any]) -> bool:
    inv, readout = rec["carrier_inventory"], rec["readout"]
    return bool(
        inv["all_four_pools_reached"]
        and readout["all_phases_correct"]
        and readout["phase_consistent_by_target"]
        and readout["tie_count"] == 0
        and readout["no_action_count"] == 0
        and rec["budget"]["respected"]
    )


def dimension_value(rec: Mapping[str, Any], name: str) -> Any:
    """Value of one experimental dimension, read from wherever the record stores it."""
    if name == "probe_protocol":
        return (rec.get("protocol") or {}).get("probe_protocol")
    if name == "fork_wiring":
        return (rec.get("config") or {}).get("fork_wiring")
    return rec.get(name)


def trial_key(rec: Mapping[str, Any]) -> tuple:
    """Condition identity of a trial, independent of code or result values."""
    protocol = rec.get("protocol") or {}
    config = rec.get("config") or {}
    return (
        rec.get("seed"),
        rec.get("routing"),
        rec.get("snr_mode"),
        rec.get("strategy"),
        protocol.get("probe_protocol"),
        config.get("fork_wiring"),
    )


# ----------------------------------------------------------- record checks

def check_record(rec: Mapping[str, Any], line: Optional[int], report: Report) -> bool:
    """Return True if the record is internally consistent and usable."""
    if rec.get("record_type") == G_ACTION_ERROR_TYPE:
        report.add("failed_trial", "error",
                   f"seed {rec.get('seed')} {rec.get('routing')} {rec.get('strategy')} "
                   f"failed: {rec.get('error_type')}: {rec.get('error')}", line)
        return False

    missing = [k for k in REQUIRED_RECORD_KEYS if k not in rec]
    if missing:
        report.add("missing_field", "error", f"missing fields {missing}", line)
        return False

    ok = True
    if rec["record_type"] != G_ACTION_RECORD_TYPE:
        report.add("unexpected_record_type", "error", f"record_type {rec['record_type']!r}", line)
        ok = False
    if rec["schema_version"] not in G_ACTION_SCHEMA_VERSIONS:
        report.add("schema_version_mismatch", "error",
                   f"schema_version {rec['schema_version']!r}, expected one of {G_ACTION_SCHEMA_VERSIONS}", line)
        ok = False
    elif rec["schema_version"] == 2:
        absent = [k for k in V2_REQUIRED_PROTOCOL_KEYS if k not in rec["protocol"]]
        if absent:
            report.add("missing_field", "error", f"schema 2 record lacks protocol fields {absent}", line)
            ok = False
    bad = _nonfinite_paths(rec)
    if bad:
        report.add("non_finite", "error", f"non-finite values at {bad[:5]}", line)
        ok = False
    if recompute_config_hash(rec) != rec["config_hash"]:
        report.add("config_hash_mismatch", "error",
                   "stored config_hash does not match the stored configuration", line)
        ok = False
    if recompute_budget_respected(rec) != rec["budget"]["respected"]:
        report.add("budget_mismatch", "error",
                   "budget.respected disagrees with growth counts", line)
        ok = False
    if recompute_gate_pass(rec) != rec["g_action_pass"]:
        report.add("pass_flag_mismatch", "error",
                   "g_action_pass disagrees with the stored inventory, readout and budget", line)
        ok = False
    ba = rec["readout"].get("balanced_accuracy")
    if not isinstance(ba, (int, float)) or isinstance(ba, bool) or not 0.0 <= float(ba) <= 1.0:
        report.add("invalid_measurement", "error", f"balanced_accuracy {ba!r} outside [0, 1]", line)
        ok = False
    return ok


def check_rows(rows: list[tuple[int, dict]], report: Report) -> list[tuple[int, dict]]:
    """Per-record checks plus collection-level checks. Returns usable rows."""
    usable = [(line, rec) for line, rec in rows if check_record(rec, line, report)]

    keys = Counter(trial_key(rec) for _, rec in rows)
    duplicated = {key for key, n in keys.items() if n > 1}
    for line, rec in rows:
        if trial_key(rec) in duplicated:
            report.add("duplicate_trial", "error",
                       f"condition {trial_key(rec)} appears {keys[trial_key(rec)]} times; "
                       "all copies quarantined", line)
    usable = [(line, rec) for line, rec in usable if trial_key(rec) not in duplicated]

    sources = {json.dumps(rec.get("source_hashes"), sort_keys=True) for _, rec in rows if "source_hashes" in rec}
    if len(sources) > 1:
        report.add("mixed_source_fingerprints", "error",
                   f"{len(sources)} different source fingerprint sets in one collection; "
                   "incompatible experiments must not be combined")
        usable = []

    software = {json.dumps(rec.get("software"), sort_keys=True) for _, rec in rows if "software" in rec}
    if len(software) > 1:
        report.add("mixed_software", "error",
                   f"{len(software)} different software environments in one collection")
        usable = []
    return usable


def check_source_drift(rows: list[tuple[int, dict]], current: Mapping[str, str], report: Report) -> None:
    """Warn when recorded source fingerprints differ from the current working tree."""
    for name, digest in current.items():
        seen = {rec["source_hashes"].get(name) for _, rec in rows if "source_hashes" in rec}
        seen.discard(None)
        if seen and digest not in seen:
            report.add("source_drift", "warning",
                       f"{name}: working tree ({digest[:12]}) is not the revision recorded "
                       f"in these results ({', '.join(sorted(s[:12] for s in seen))}); "
                       "results are reproducible only at the recorded revision")


# --------------------------------------------------------------- manifests

def validate_manifest(manifest: Mapping[str, Any], report: Report) -> bool:
    missing = [k for k in REQUIRED_MANIFEST_KEYS if k not in manifest]
    if missing:
        report.add("manifest_incomplete", "error", f"missing manifest fields {missing}")
        return False
    ok = True
    if manifest["schema"] != MANIFEST_SCHEMA:
        report.add("manifest_schema", "error", f"schema {manifest['schema']!r}, expected {MANIFEST_SCHEMA!r}")
        ok = False
    if manifest["provenance"] not in ("prospective", "retrospective"):
        report.add("manifest_incomplete", "error", "provenance must be 'prospective' or 'retrospective'")
        ok = False
    dims = manifest["dimensions"]
    for name in ("seed", "routing", "snr_mode", "strategy"):
        values = dims.get(name)
        if not values or len(set(map(json.dumps, values))) != len(values):
            report.add("manifest_incomplete", "error", f"dimension {name!r} must be non-empty and unique")
            ok = False
    unknown = set(dims) - set(DIMENSION_KEYS)
    if unknown:
        report.add("manifest_incomplete", "error", f"unknown dimensions {sorted(unknown)}")
        ok = False
    if not set(manifest["paired_on"]) <= set(DIMENSION_KEYS):
        report.add("manifest_incomplete", "error", "paired_on must name dimension fields")
        ok = False
    return ok


def expected_trials(manifest: Mapping[str, Any]) -> set[tuple]:
    dims = manifest["dimensions"]
    probes = dims.get("probe_protocol", [None])
    wirings = dims.get("fork_wiring", [None])
    keys = set()
    for seed in dims["seed"]:
        for routing in dims["routing"]:
            for snr in dims["snr_mode"]:
                for strategy in dims["strategy"]:
                    for probe in probes:
                        for wiring in wirings:
                            keys.add((seed, routing, snr, strategy, probe, wiring))
    return keys


def validate_against_manifest(manifest: Mapping[str, Any], rows: list[tuple[int, dict]],
                              report: Report, current_source: Optional[Mapping[str, str]] = None) -> list[tuple[int, dict]]:
    """Check a result collection against a declared experiment. Returns usable rows."""
    if not validate_manifest(manifest, report):
        return []
    expected = expected_trials(manifest)

    unexpected = []
    for line, rec in rows:
        if rec.get("record_type") == G_ACTION_ERROR_TYPE:
            continue  # reported as failed_trial by check_record
        if trial_key(rec) not in expected:
            report.add("unexpected_condition", "error",
                       f"condition {trial_key(rec)} is not in the declared experiment", line)
            unexpected.append(line)

    usable = check_rows([(l, r) for l, r in rows if l not in unexpected], report)

    present = {trial_key(rec) for _, rec in rows}
    for key in sorted(expected - present, key=repr):
        report.add("missing_trial", "error", f"declared trial {key} has no record")

    if "expected_source_hashes" in manifest:
        want = manifest["expected_source_hashes"]
        kept = []
        for line, rec in usable:
            if rec["source_hashes"] != want:
                report.add("source_mismatch", "error",
                           "source fingerprints differ from the manifest's declared experiment", line)
            else:
                kept.append((line, rec))
        usable = kept

    if "expected_config_fixed" in manifest:
        # Keys that must hold one value across the whole experiment. Keys that
        # define a condition (fork_wiring, ...) are declared as dimensions instead.
        fixed = manifest["expected_config_fixed"]
        kept = []
        for line, rec in usable:
            wrong = sorted(k for k, v in fixed.items() if rec["config"].get(k) != v)
            if wrong:
                report.add("config_mismatch", "error",
                           f"fixed configuration keys differ from the manifest: {wrong}", line)
            else:
                kept.append((line, rec))
        usable = kept

    paired_fields = tuple(manifest["paired_on"])
    strategies = set(manifest["dimensions"]["strategy"])
    groups: dict[tuple, set] = defaultdict(set)
    for _, rec in usable:
        groups[tuple(dimension_value(rec, f) for f in paired_fields)].add(rec["strategy"])
    for group, arms in sorted(groups.items(), key=repr):
        absent = strategies - arms
        if absent:
            report.add("incomplete_pair", "error",
                       f"comparison {dict(zip(paired_fields, group))} lacks arms {sorted(absent)}")

    if current_source is not None:
        check_source_drift(usable, current_source, report)

    report.accepted = [line for line, _ in usable]
    return usable


# ---------------------------------------------------------------- summaries

def group_key(rec: Mapping[str, Any]) -> tuple:
    """Grouping used by the summary builder in g_action_feasibility.py."""
    return (rec["routing"], rec["snr_mode"], rec["strategy"],
            rec["protocol"].get("probe_protocol"), rec["config"].get("fork_wiring"))


def reconstruct_summary(rows: list[tuple[int, dict]]) -> dict[str, Any]:
    """Recompute the aggregate summary from raw records, as g_action_feasibility.py does."""
    records = [rec for _, rec in rows]
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for rec in records:
        grouped[group_key(rec)].append(rec)
    groups = []
    for key, group in sorted(grouped.items(), key=repr):
        routing, snr, strategy, probe_protocol, fork_wiring = key
        accuracies = [float(r["readout"]["balanced_accuracy"]) for r in group]
        groups.append({
            "routing": routing,
            "snr_mode": snr,
            "strategy": strategy,
            "probe_protocol": probe_protocol,
            "fork_wiring": fork_wiring,
            "run_count": len(group),
            "seeds": sorted({r["seed"] for r in group}),
            "mean_balanced_accuracy": sum(accuracies) / len(accuracies),
            "all_four_pools_reached_runs": sum(int(r["carrier_inventory"]["all_four_pools_reached"]) for r in group),
            "g_action_pass_runs": sum(int(bool(r["g_action_pass"])) for r in group),
        })
    return {
        "run_count": len(records),
        "pass_count": sum(int(bool(r["g_action_pass"])) for r in records),
        "groups": groups,
    }


def check_summary(summary: Mapping[str, Any], rows: list[tuple[int, dict]], report: Report,
                  error_count: Optional[int] = None) -> None:
    """Compare a stored summary with values recomputed from raw records."""
    try:
        want = reconstruct_summary(rows)
    except (KeyError, TypeError, ValueError) as exc:
        report.add("summary_unverifiable", "error",
                   f"records lack fields needed to recompute the summary ({type(exc).__name__}: {exc})")
        return

    for name in ("run_count", "pass_count"):
        if summary.get(name) != want[name]:
            report.add("summary_mismatch", "error",
                       f"{name}: summary says {summary.get(name)}, records give {want[name]}")

    if error_count is not None:
        if "error_count" not in summary:
            report.add("summary_field_missing", "warning",
                       "summary has no error_count (written by an older builder); "
                       f"records contain {error_count} failed trial(s)")
        elif summary["error_count"] != error_count:
            report.add("summary_mismatch", "error",
                       f"error_count: summary says {summary['error_count']}, records give {error_count}")

    def key_of(g: Mapping[str, Any]) -> tuple:
        # Older summaries omit probe_protocol and fork_wiring; None then matches
        # records that carry no such condition.
        return (g["routing"], g["snr_mode"], g["strategy"],
                g.get("probe_protocol"), g.get("fork_wiring"))

    stored = {key_of(g): g for g in summary.get("groups", [])}
    recomputed = {key_of(g): g for g in want["groups"]}
    for key in sorted(set(recomputed) - set(stored), key=repr):
        report.add("summary_group_missing", "error", f"no summary group for {key}")
    for key in sorted(set(stored) - set(recomputed), key=repr):
        report.add("summary_group_unsupported", "error", f"summary group {key} has no supporting records")
    for key in sorted(set(stored) & set(recomputed), key=repr):
        for name, value in recomputed[key].items():
            if name not in stored[key]:
                continue
            got = stored[key][name]
            if isinstance(value, float):
                same = isinstance(got, (int, float)) and abs(float(got) - value) <= MEASUREMENT_TOL
            else:
                same = got == value
            if not same:
                report.add("summary_mismatch", "error",
                           f"group {key}: {name} is {got}, records give {value}")


# ------------------------------------------------------ retrospective manifests

FIXED_CONFIG_EXCLUDE = ("fork_wiring",)


def retrospective_manifest(rows: list[tuple[int, dict]], experiment_id: str) -> dict[str, Any]:
    """Declare the experiment that a complete set of records appears to form.

    Provenance is 'retrospective': dimensions, fixed configuration and source
    fingerprints are copied from the records themselves, so this establishes
    completeness and internal consistency, not that the run was planned in
    advance. Refuses to declare a grid that the records do not fill exactly.
    """
    records = [rec for _, rec in rows if rec.get("record_type") == G_ACTION_RECORD_TYPE]
    if not records:
        raise ValueError("no G-action records to describe")
    if len(records) != len(rows):
        raise ValueError("records include failed or foreign rows; repair or quarantine them first")

    versions = {r["schema_version"] for r in records}
    if len(versions) != 1:
        raise ValueError(f"records mix schema versions {sorted(versions)}; declare them separately")

    dims = {
        "seed": sorted({r["seed"] for r in records}),
        "routing": sorted({r["routing"] for r in records}),
        "snr_mode": sorted({r["snr_mode"] for r in records}),
        "strategy": sorted({r["strategy"] for r in records}),
        "probe_protocol": sorted({r["protocol"].get("probe_protocol") for r in records},
                                 key=lambda v: "" if v is None else str(v)),
        "fork_wiring": sorted({r["config"].get("fork_wiring") for r in records},
                              key=lambda v: "" if v is None else str(v)),
    }
    manifest_probe = dims["probe_protocol"]
    manifest_wiring = dims["fork_wiring"]
    manifest_dims = {k: v for k, v in dims.items() if k in ("seed", "routing", "snr_mode", "strategy")}
    if manifest_probe != [None]:
        manifest_dims["probe_protocol"] = manifest_probe
    if manifest_wiring != [None]:
        manifest_dims["fork_wiring"] = manifest_wiring

    expected = expected_trials({"dimensions": manifest_dims})
    observed = {trial_key(r) for r in records}
    if expected != observed or len(records) != len(expected):
        raise ValueError(
            f"records fill {len(observed)} of {len(expected)} grid cells; "
            "not a complete grid, so no retrospective manifest is declared")

    sources = {json.dumps(r["source_hashes"], sort_keys=True) for r in records}
    if len(sources) != 1:
        raise ValueError("records carry more than one source fingerprint set")

    keys = set().union(*(r["config"].keys() for r in records))
    fixed = {}
    for key in sorted(keys - set(FIXED_CONFIG_EXCLUDE)):
        values = {json.dumps(r["config"].get(key), sort_keys=True) for r in records}
        if len(values) == 1:
            fixed[key] = records[0]["config"].get(key)

    return {
        "schema": MANIFEST_SCHEMA,
        "experiment_id": experiment_id,
        "record_type": G_ACTION_RECORD_TYPE,
        "schema_version": records[0]["schema_version"],
        "provenance": "retrospective",
        "provenance_note": "Declared from existing records after the fact; fingerprints and "
                           "fixed configuration are copied from those records.",
        "dimensions": manifest_dims,
        "paired_on": ["seed", "routing", "snr_mode"] if manifest_probe == [None] and manifest_wiring == [None]
                     else ["seed", "routing", "snr_mode", "probe_protocol", "fork_wiring"],
        "expected_source_hashes": json.loads(next(iter(sources))),
        "expected_config_fixed": fixed,
    }


# ------------------------------------------------- cross-file environment

def check_environment_consistency(collections: Mapping[str, list[tuple[int, dict]]], report: Report) -> None:
    """Warn when records with identical source fingerprints ran in different environments.

    Same code in a different environment is not the same experiment: the
    measurements may differ. This check is across files, which is where the
    reproduction check found the discrepancy that per-file checks missed.
    """
    by_source: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for name, rows in collections.items():
        for _, rec in rows:
            if "source_hashes" not in rec or "software" not in rec:
                continue
            source = json.dumps(rec["source_hashes"], sort_keys=True)
            environment = json.dumps(rec["software"], sort_keys=True)
            by_source[source][environment].add(name)
    for source, environments in by_source.items():
        if len(environments) > 1:
            detail = "; ".join(f"{env} in {sorted(files)}" for env, files in sorted(environments.items()))
            report.add("environment_divergence", "warning",
                       f"records with identical source fingerprints ran in {len(environments)} "
                       f"environments ({detail}); measurements may differ between them")
