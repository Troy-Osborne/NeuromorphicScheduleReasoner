# Reciprocal exchange V1 — first bounded return channel

This is an increment of the original Proxy, Authority, Extensions and Volition
milestones, not an autonomous organism. See docs/NSR_Development_Plan.md.

The existing neural_bridge decoded count windows into a request. The existing
SWI-Prolog protocol answered scoped queries and returned blocked proposals.
This adapter connects them and returns a reference count frame. The host
supplies an exact session, model, codebook, context and contextual policy.
No matching grant means unresolved, not permission; deny overrides allow.
Permission is only to consult the immutable supervisor, never to execute an
organism change or enact a proposal. Prolog still validates its own grammar and
model. No generated source, network listener, persistent mutation or global
keyboard capture.

## Run
    python -B -m unittest supervisor.test_reciprocal_exchange -v
    python -m supervisor.reciprocal_exchange --output reciprocal-demo.json

Requires SWI-Prolog for actual allowed exchanges. No Torch dependency for the
new standalone adapter. The report is a data-only JSON document; its IDs are
canonical content hashes, not digital signatures. It embeds the synthetic model
and policy and records raw frames, codebooks, binding, interpretation, authority
witnesses, complete reply and returned code. It does not authenticate the host,
protect against replay attacks, or attest physical execution. The reply encoder
is a one-hot teaching reference, not a learned or measured neural channel.

## Expected demo
| Context | Returned reference status |
|---|---|
| lab, original codebook | supported |
| restricted | denied |
| unspecified | unresolved |
| ambiguous token | abstain |
| lab, alternate interpretation | unknown |

The last exchange explicitly rebinds the same raw windows to another host-selected
grammar/codebook. Its channel assignment maps alpha to beta; the original
grammar maps the signal to supports(alpha), the alternate to supports(beta).
This is a deliberately synthetic example of two interpretations, not a change
in the actual organism or an empirical claim about human intent. The stable
organism and manifest identity and raw-window hash are preserved. Both records
and their relationship coexist. A grant does not follow from an OWL-like
entailment, positive truth value, or a decoded proposal.

## Earlier goals audit
- Baseline/Evidence: implemented scoped raw observation and review projection;
  wider automatic promotion still inappropriate.
- Worlds: existing finite modal and counterfactual reference models; physical
  transition semantics and contingent execution are incomplete.
- Planning: context-switch campaign now exists; integration with evidence-guided
  planning and experimental cost model still open.
- Assembly: exact temporal compiler and leased reference collectives exist;
  actual heterogeneous neural assembly with measured ports remains unfinished.
- Authority/Proxy: this increment adds a contextual lookup gate and reference
  round trip; compiled-organism native communication, authenticated transport,
  time budgets and peer discovery remain open.
- Extensions/Volition: alternate interpretation trace only. User-authored
  typed domain/model/grammar proposals, their review and version management,
  and substantive volition model are still open.
- Colony/Evaluation: local cue and collective lease references do not establish
  autonomous substrate assembly. Need matched organism-vs-supervisor route
  experiment and observable real state transitions.
- Instrumentation: optional subordinate track, separate PR #77. No dependency
  on it for the above milestones.

Next priority: a versioned extension proposal ledger with finite validation,
review, and replay, then measured channel bindings from compiled substrate
states. The reference result must not be used as a physical communication
contract. In-bench integration should share the existing supervisor and show
the whole trace, not create another independent inference engine.

## Grammar extension and Workbench inspection

    python -B -m unittest supervisor.test_extension_review -v
    python -m supervisor.extension_review --output grammar-demo.json

The new proposal API permits only an appended declarative grammar descriptor
with a fresh ID and model revision. It preserves the entire prior model and
all previous grammars; it cannot introduce executable Prolog. Existing query
predicates may be selected, not invented. Both original and candidate snapshots
are submitted to the actual Prolog validator through describe requests. Review
revalidates the proposal and records a human attribution and decision; even a
retain decision is not activation, permission or a reviewed scientific fact.
The supplied demo leaves review null. Domain/model definitions, arbitrary DCG
constructs, durable registry and signed reviews remain future work.

Open Workbench → Interfaces → Reciprocal exchange inspector to import either
JSON report. The browser displays records locally, with no POST, scheduler or
database side effect. This inspector is not an independent verifier. Use the
CLI tests for reference validation. All sample data are synthetic.
