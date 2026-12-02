"""Bounded, offline organism/supervisor round trip; no execution or mutation authority."""
from __future__ import annotations
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from supervisor import neural_bridge as N

HERE = Path(__file__).resolve().parent
SCHEMA = "nsr.reciprocal_exchange/1"
CHANNELS = ("supported", "refuted", "both", "unknown", "described",
            "draft_only", "awaiting_review", "denied", "unresolved",
            "abstain", "rejected")
ACTIONS = ("query", "describe", "signal", "proposal")


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(canonical(obj).encode("utf-8")).hexdigest()


def authority(policy, session, context, action):
    """Host-supplied policy; deny overrides allow, no match is unresolved."""
    N.require(N.keys(policy, {"schema", "revision", "grants"})
              and policy["schema"] == "nsr.exchange_policy/1"
              and N.text(policy["revision"])
              and type(policy["grants"]) is list
              and len(policy["grants"]) <= 128, "Invalid policy")
    N.require(N.text(context) and action in ACTIONS, "Invalid context/action")
    matches = []
    seen = set()
    for g in policy["grants"]:
        N.require(N.keys(g, {"id", "binding", "context", "action", "decision", "reason"})
                  and N.text(g["id"]) and g["id"] not in seen
                  and N.keys(g["binding"], N.BINDINGS)
                  and all(N.text(v) for v in g["binding"].values())
                  and N.sha(g["binding"]["manifest_sha256"])
                  and N.text(g["context"]) and g["action"] in ACTIONS
                  and g["decision"] in ("allow", "deny")
                  and N.text(g["reason"], 512), "Invalid grant")
        seen.add(g["id"])
        if (g["binding"] == {k: session[k] for k in N.BINDINGS}
                and g["context"] == context and g["action"] == action):
            matches.append(g)
    decision = ("deny" if any(g["decision"] == "deny" for g in matches)
                else "allow" if matches else "unresolved")
    return dict(decision=decision, context=context, action=action,
                policy_sha256=digest(policy), witnesses=matches)


def classify(model, session, request):
    gs = [g for g in model["grammars"] if g["id"] == session["grammar"]]
    N.require(len(gs) == 1, "Unknown or ambiguous grammar")
    tokens = request["tokens"]
    hits = [a for a in ACTIONS if tokens[:len(gs[0][a+"_prefix"])] == gs[0][a+"_prefix"]]
    N.require(len(hits) == 1, "Unrecognized or ambiguous command")
    return hits[0]


def dispatch(model, session, request):
    """Run the actual existing SWI-Prolog interpreter on private snapshots."""
    exe = shutil.which("swipl")
    if not exe:
        raise RuntimeError("SWI-Prolog is required for an allowed exchange")
    with tempfile.TemporaryDirectory(prefix="nsr-exchange-") as tmp:
        m, s = Path(tmp)/"model.json", Path(tmp)/"session.json"
        m.write_text(canonical(model), encoding="utf-8")
        s.write_text(canonical(session), encoding="utf-8")
        result = subprocess.run(
            [exe, "-q", "-s", str(HERE/"protocol.pl"), "--", str(m), str(s)],
            input=canonical(request), capture_output=True, encoding="utf-8",
            timeout=15, check=True)
        N.require(len(result.stdout) <= 1048576, "Oversized supervisor reply")
        reply = json.loads(result.stdout)
        N.require(reply.get("schema") == "nsr.supervisor_reply/1", "Unexpected reply")
        return reply


def reply_status(reply, request, action):
    if reply.get("status") == "rejected":
        return "rejected"
    N.require(reply.get("status") == "ok"
              and all(reply.get(k) == request[k] for k in N.BINDINGS | {"request_id"}),
              "Reply binding mismatch")
    result = reply["result"]
    if action == "query":
        code = result.get("truth")
        N.require(code in CHANNELS[:4], "Unexpected truth status")
        return code
    if action == "describe":
        return "described"
    if action == "signal":
        N.require(result.get("status") == "draft_only", "Unsafe signal result")
        return "draft_only"
    N.require(result.get("status") == "awaiting_review"
              and result.get("execution_status") == "blocked", "Unsafe proposal result")
    return "awaiting_review"


def encode_reply(session, request_id, code):
    """Reference one-hot count encoding, not a trained neural encoder."""
    N.require(code in CHANNELS, "Unknown reply code")
    return dict(schema="nsr.reference_reply_frame/1",
                binding={k:session[k] for k in N.BINDINGS}, request_id=request_id,
                channels=list(CHANNELS), counts=[12 if x == code else 0 for x in CHANNELS],
                scope="synthetic_reference_encoding")


def decode_reply(frame, session, request_id):
    N.require(N.keys(frame, {"schema", "binding", "request_id", "channels", "counts", "scope"})
              and frame["schema"] == "nsr.reference_reply_frame/1"
              and frame["binding"] == {k:session[k] for k in N.BINDINGS}
              and frame["request_id"] == request_id and frame["channels"] == list(CHANNELS)
              and frame["scope"] == "synthetic_reference_encoding"
              and type(frame["counts"]) is list and len(frame["counts"]) == len(CHANNELS)
              and all(N.integer(x, 0, 100000) for x in frame["counts"]), "Invalid reply frame")
    order = sorted(range(len(CHANNELS)), key=lambda i:frame["counts"][i], reverse=True)
    a,b = order[:2]
    return (CHANNELS[a] if frame["counts"][a]>=8
            and frame["counts"][a]-frame["counts"][b]>=4 else "abstain")


def exchange(model, session, book, frame, policy, context):
    """Retain every interpretation; permission authorizes lookup, never an action."""
    # Validate the existing neural frame before considering permission.
    decoded = N.decode(session, book, frame)
    N.require(model.get("domain")==session["domain"]
              and model.get("model")==session["model"]
              and model.get("revision")==session["revision"], "Model binding mismatch")
    decision, reply = None, None
    if decoded["status"] == "abstain":
        code = "abstain"
    else:
        req = decoded["request"]
        try:
            action = classify(model, session, req)
        except ValueError:
            code = "rejected"
        else:
            decision = authority(policy, session, context, action)
            if decision["decision"] == "allow":
                reply = dispatch(model, session, req)
                code = reply_status(reply, req, action)
            else:
                code = "denied" if decision["decision"] == "deny" else "unresolved"
    encoded = encode_reply(session, frame["request_id"], code)
    N.require(decode_reply(encoded, session, frame["request_id"]) == code,
              "Reference reply round trip failed")
    record = dict(schema=SCHEMA, scope="offline_reference_exchange",
                  physical_status="unknown", execution_status="not_authorized",
                  model_sha256=digest(model), session=session, codebook=book,
                  raw_frame=frame, raw_windows_sha256=digest(frame["windows"]),
                  context=context, interpretation=decoded, authority=decision,
                  policy_sha256=digest(policy), reply=reply, reply_frame=encoded,
                  received_code=code)
    return dict(id=digest(record), **record)


def reinterpret(original, session, book, request_id):
    """Explicitly rebind the same raw count windows; never pretend a new emission."""
    N.require(original["schema"]==SCHEMA and original["id"]==digest(
        {k:v for k,v in original.items() if k!="id"}), "Changed parent record")
    N.require(session["organism"]==original["session"]["organism"]
              and session["manifest_sha256"]==original["session"]["manifest_sha256"],
              "Reinterpretation must preserve organism and manifest identity")
    return dict(schema="nsr.neural_frame/1", request_id=request_id,
                **{k:session[k] for k in N.BINDINGS}, codebook=book["id"],
                codebook_sha256=N.codebook_digest(book),
                windows=original["raw_frame"]["windows"])


def demo():
    from copy import deepcopy
    model, session, book, frame = [N.read(HERE/"examples"/(x+".json"))
                                  for x in ("model","session","codebook","frame")]
    policy = dict(schema="nsr.exchange_policy/1", revision="reference-1", grants=[])
    for grammar in ("demo_v1","alternate_v1"):
        for context, decision in (("lab","allow"),("restricted","deny")):
            policy["grants"].append(dict(
                id=grammar+"-"+context, binding={k:(grammar if k=="grammar" else session[k])
                                                 for k in N.BINDINGS},
                context=context, action="query", decision=decision,
                reason="Synthetic host policy fixture, not a runtime privilege."))
    parent = exchange(model,session,book,frame,policy,"lab")
    records = [parent, exchange(model,session,book,frame,policy,"restricted"),
               exchange(model,session,book,frame,policy,"unspecified")]
    alternate = dict(session,grammar="alternate_v1")
    altbook = dict(book,id="alternate-codebook-v1",grammar="alternate_v1",
                   channels=["inspect","supports","beta","about","report","suggest"])
    reframe = reinterpret(parent,alternate,altbook,"reinterpretation-1")
    revised = exchange(model,alternate,altbook,reframe,policy,"lab")
    ambiguous = deepcopy(frame); ambiguous["windows"][0][1] = 12
    records.append(exchange(model,session,book,ambiguous,policy,"lab"))
    records.append(revised)
    return dict(schema="nsr.exchange_demo/1", policy=policy, model=model,
                records=records, reinterpretations=[dict(parent=parent["id"],child=revised["id"],
                raw_windows_sha256=parent["raw_windows_sha256"],
                method="host_rebinding_not_new_emission")],
                scope="synthetic_reference_only")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.output and a.output.exists(): p.error("Output exists")
    report=demo()
    encoded=json.dumps(report,indent=2,allow_nan=False)
    if a.output:
        with a.output.open("x",encoding="utf-8") as f: f.write(encoded+"\n")
    else: print(encoded)


if __name__=="__main__": main()
