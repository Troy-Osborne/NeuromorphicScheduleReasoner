# Fire-ant collective architecture — reference increment

Status: offline candidate, synthetic exact Boolean reference only. No real neural
signal, live modification, physical self-healing, or reviewed scientific claim.
The existing compiler and supervisor remain unchanged. The original zip is the
baseline; no claim about the current remote branch or pending PRs is made.

## Profile (proposed semantics)

| Mechanism | Computational definition | V0.1 coverage |
|---|---|---|
| Port | Typed endpoints, capacity, occupation interval, owner | Fixed bit and bit-pair interfaces, finite capacities, per-tick owners |
| Mix | Admit compatible candidate attachment; verify function separately | One spare and one shared anchor |
| CatchYield | Local load observation and binding persistence/release rule, units, hysteresis | Not implemented; predictive failure deadline is stipulated, not a load model |
| Exclude | Incompatible overlapping resource claims | Exclusive spare port with a named competing owner, output selector single owner |
| Phase | Joint function and membership turnover over a declared window | Five discrete snapshots; no emergent phase claim |

A collective's stable ID, function and service obligations are distinct from
its membership revision. Binding states include reserved, constructed, ready,
selected and released. No logical reflexive edge acts as a physical wait.

## Preregistered fixture

Same host-selected session, synthetic request and organism in four contexts.
Anchor inverts A, old and spare independently implement AND(anchor,B). Thus
expected output is [0,1,0,0] on inputs 00,01,10,11. A warning arrives before
the old worker stops being available, not after a catastrophic failure. A
single output selector stays on old until spare is ready. Capacity 3 permits
make-before-break. Time is abstract integer ticks; each tick is an atomic
boundary. No sub-tick or stateful equivalence is implied.

The existing supervisor dispatch validates the proposal grammar and identity;
its response remains a review-gated draft. The separate Prolog policy selects
one predefined route in the granted/free world, a named resource-conflict
witness in the committed world, an unresolved obligation in the unknown world,
and a rejection in the denied world. These are counterfactual host contexts,
not grants the organism can assign itself. No search optimality or general
infeasibility proof. An unexpected fixture fails rather than fabricating a plan.

The Python checker verifies the sealed proposal against trusted fixture and
source pins. It independently replays transitions and all four input rows at
all five ticks, including resource use and output selection. It does not
physically run an SNN. The checksum is integrity, not authentication. The
reference plan is intentionally non-executable. The fixture is trusted and fixed;
this is not a general user-supplied manifest validator.

## Run from repository root

```sh
python -B -m unittest compiler.collective.test_collective -v
python -B -m compiler.collective plan handover.json
python -B -m compiler.collective verify handover.json
```

The second command requires SWI-Prolog and refuses to overwrite a file. The
third verifies the proposal against unchanged sources. A separate CI workflow
installs SWI and exercises the actual cross-language boundary. No Python
fallback masquerades as Prolog. Local unit tests use a hand-authored expected
proposal; the cross-language test checks actual reply equality separately.

## Research progression

1. Replay the actual Prolog boundary in CI, confirm negative cases, and review.
2. Add general typed port identities and half-open lease intervals; include
   competing allocations and resource release/reuse by a second collective.
3. Replace the fixed schedule with bounded action search over original edges;
   separate environment outcomes, action feasibility, authority, and S4 closure.
4. Model state transfer, synchronization, delay, atomicity and rollback; test
   unexpected failures where make-before-break may be impossible.
5. Calibrate substrate-specific load/release conditions and compare local rules
   against a centralized planner, including negative/no-recruitment controls.
6. Add reviewed scoped evidence projections, preserving witness digest,
   actor, context, time window, and verifier version; do not automatically
   create scientific facts or expand organism authority.
7. Add organism-suggested test/proposal grammars, with environment-controlled
   budgets, revision checks and proof obligations. Reuse the research queue
   for investigations rather than treating it as a runtime assembly scheduler.

No change to amplitude classifier, holdout provenance, or historical pins.

## V0.2: two collectives, exclusive leases and layered worlds

The V0.1 fixture is retained intact. Its previous offline status is historical:
this patch is based on main `03f0e99bf7e969d41a771da9d1cfd819e12f1bf0`.
V0.2 models two persistent service identities A and B, initially using old and
base, with spare initially held by the environment. All three stateless workers
implement AND on the four bit-pair rows; this is a new fixture, not a claim that
the V0.1 failing member can be reused physically. A must release old by tick 5;
B must release base by tick 8. Each recruitment needs one tick to become ready.
An exclusive lease covers [start,end); remaining leases are clipped at horizon 9.
The six-action catalogue is fixed, but the CLP(FD) planner searches event times.
It chooses the lexicographically earliest feasible schedule within the catalogue,
not a globally optimal or general assembly plan. Events at the same tick are
not supported. Readiness is modeled by elapsed discrete time, not measurement.

Preregistered fixture predictions: early and late spare availability produce
candidate schedules; busy (spare released at tick 5) has no schedule in the
catalogue; unknown authority produces an obligation; denied authority blocks.
The checker independently enumerates all 28 timing tuples in the busy context,
replays ownership, readiness, capacity and both service tables at every tick
for successful schedules, and validates nonoverlapping exclusive leases.
A and B retain identity; old moves from A to B. Turnover counts are distinct
from function continuity. Environmental ownership counts toward capacity.

The modal adapter reuses `modal/modal_logic.pl`: structural candidates ignore
authority, temporal_selected is a selected finite path (not all possibilities),
epistemic alternatives are explicitly stipulated for the unknown context, and
authority(recruit) is a partial valuation. The separate function frame is
projected from a trusted Python receipt: exact reference-table equality gives
an equivalence relation over recorded tick/collective identities, not structural
identity or measured neural equivalence. That equality relation is reflexive,
symmetric and transitive on its finite scope. Other relations have no blanket
S4 axioms. Receipt projection is not a receipt authenticator; only locally
verified receipts should be passed to it. No executable self loops are added.

Run from repository root with SWI-Prolog on PATH:

```sh
python -B -m unittest compiler.collective.test_collective compiler.collective.test_leases compiler.test_temporal supervisor.test_supervisor -v
python -B -m compiler.collective.lease_verify lease-receipt.json
swipl -q -s compiler/collective/lease_planner.pl -- --receipt lease-receipt.json
```

The fixture and expected plan are assistant-authored. The local Python replay
uses the expected plan; actual Prolog output is checked by separate tests and CI.
The receipt includes origin, scope, hashes, observations, and explicit
unreviewed/unknown/blocked statuses. Its observation records are candidates for
review, not reviewed Horn facts. A host must separately authenticate receipts,
review scoped conclusions and grant authority. The fixture is trusted and
fixed; do not expose the planner as an unbounded arbitrary-input service.

Next: independently verify both cross-language paths; then replace the fixed
six-action catalogue with typed port/lease transitions, introduce competing
recruitment orders and an explicit observation-driven local release rule.
State transfer, continuity between discrete ticks, stochastic dynamics,
CatchYield, recursive collectives, and neural substrate transfer remain open.
