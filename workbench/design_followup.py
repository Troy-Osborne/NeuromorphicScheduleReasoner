"""Compile a checked symbolic route into a non-executable physical test proposal."""
from copy import deepcopy
import hashlib
from pathlib import Path

from modal import composite_contract as contract
from workbench.property_lab import digest

SCHEMA = "nsr.design_followup/1"


def source_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def receipt_status(world, request, evidence):
    """Recompute the exact reference, never infer validity from a pass flag."""
    if evidence is None:
        return "awaiting_test"
    if not isinstance(evidence, dict):
        return "invalid_receipt"
    if evidence.get("source_sha256") != source_hash(contract.__file__):
        return "stale_evaluator"
    if (evidence.get("world") != world
            or evidence.get("scope") != "exact_boolean_reference_only"
            or evidence.get("request_sha256") != digest(request)):
        return "invalid_receipt"
    body = {k: v for k, v in evidence.items() if k != "id"}
    if evidence.get("id") != digest(body):
        return "invalid_receipt"
    # Compare canonical hashes, not Python equality (True == 1).
    if digest(evidence.get("result")) != digest(contract.execute(request)):
        return "invalid_receipt"
    return "verified"


def build(world, request, evidence):
    """All predictions are finite symbolic hypotheses, not observed physics."""
    if receipt_status(world, request, evidence) != "verified":
        raise ValueError("A current, reproducible symbolic receipt is required")
    result = evidence["result"]
    if not result["prediction_matches"]:
        raise ValueError("Revise the route against its symbolic counterexamples first")
    registry = contract.validate(request)
    live = result["observed_table"]
    instances = []
    cuts = []
    for node in request["nodes"]:
        entry = registry[node["key"]]
        instances.append(dict(instance=node["id"], component=node["key"],
                              arity=entry["arity"], expected_local_table=entry["table"],
                              component_sha256=digest(entry)))
        for port, source in enumerate(node["args"]):
            # A zero clamp is a prediction of what edge removal might do;
            # the physical backend must independently measure the intervention.
            variant = deepcopy(request)
            target = next(n for n in variant["nodes"] if n["id"] == node["id"])
            target["args"][port] = {"const": 0}
            predicted = contract.execute(variant)["observed_table"]
            changed = [i for i, (a, b) in enumerate(zip(live, predicted)) if a != b]
            cuts.append(dict(target=node["id"], port=port, source=source,
                             intervention="symbolic_zero_clamp",
                             expected_table=predicted, changed_rows=changed,
                             unchanged_rows=[i for i in range(16) if i not in changed],
                             discriminating=bool(changed)))
    plan = dict(
        schema=SCHEMA, world=world, receipt=evidence["id"],
        scope="exact_boolean_predictions_only",
        physical_status="unknown", execution_status="design_only",
        request=deepcopy(request), request_sha256=digest(request),
        sources=dict(evaluator=source_hash(contract.__file__),
                     planner=source_hash(__file__)),
        input_order=list(contract.PORTS), domain=[list(row) for row in contract.DOMAIN],
        expected_live_table=list(live), isolated_instances=instances,
        binding_interventions=cuts,
        output=request["output"],
        prerequisites=[
            "G0: verify the local apparatus and complete the quick-check receipts.",
            "G1-G3: review scoped physical function, relay and OR evidence.",
            "Choose measured implementations and freeze fresh contexts, seeds, margins and recovery limits.",
            "Provide and validate a backend for every instance and binding; do not substitute decoded bits."
        ],
        required_measurements=[
            "Isolated instance response for every local input row.",
            "Paired live and physical cut trials for every declared binding and all 16 external rows.",
            "Matched initial state and RNG, independent replay, raw signal and delivered-current traces.",
            "Output margin, delay, recovery, resource scope and unaffected-node checks.",
            "Report negative outcomes; preserve counterexamples and source/context fingerprints."
        ],
        limitations=[
            "The zero clamp is a symbolic model of a cut, not a guarantee of physical removal.",
            "Unchanged rows are controls; an entirely unchanged table cannot establish causal necessity.",
            "No physical backend, numeric acceptance thresholds or fresh context grid selected by this proposal.",
            "Do not queue or promote a physical contract from this artifact alone."
        ])
    return dict(id=digest(plan), **plan)
