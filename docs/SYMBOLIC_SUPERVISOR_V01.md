# Symbolic supervisor and reciprocal organism interface — refactor proposal

Founding Vision §§3–5, 7–10; architecture objective / enabling mechanism.
Status: proposed long-term design with a bounded executable V0.1 slice.
No modification of native experimental producers, historical pins, frozen
campaigns, legacy transpiler, existing Workbench or compiler PR #67.

## Decisions and boundaries

The organism should be able to request symbolic services, discover the vocabulary
of a selected model, signal a researcher, propose changes to its own manifest or
to a protocol, and eventually participate in developing new reasoning domains.
The compiler is an external capability of the organism, not unrestricted
write access to the supervisor. A reciprocal peer can offer the same kind of
interface. Each peer's view of the other remains revisioned and partial.

| Boundary | Decision |
| --- | --- |
| Runtime vs self-model | Describe the supervisor's declared vocabulary, models, grants, grammar revisions, inference limits and evidence obligations. Runtime introspection is a separately measured adapter, never inferred from declarations. No completeness or self-proof assumption. |
| Observation vs rule | Raw receipts -> independent verification -> scoped observation -> explicit review -> signed fact. Candidate induction -> frozen rule proposal with reasons, counterexamples, finite domain and validation -> explicit review. A finite empirical table is not a universal necessary implication. |
| Unknown vs false | Explicit negative support; hypotheses do not enter definite-clause closure. Report supported/refuted/both/unknown, never infer false merely because Prolog fails to prove a statement. |
| Rules vs code | Declarative typed Horn AST and controlled interpreters; no untrusted consult, assert, call, directives, foreign predicates, shell, or arbitrary DCG source. Ground V0.1; range-restricted typed variables and tabled finite Datalog later. |
| S4 and stochastic models | Keep signed evidence closure separate from modal accessibility, epistemic alternatives, causal hypotheses and transitions. An S4 box must be qualified by model, relation and closure semantics. No automatic promotion from probabilistic or inductive evidence. |
| Organism communication | Host binds organism identity, compiled manifest, model and grammar revision. Frame decoding is an uncertain measurement process; abstain on ambiguous tokens. Native transport, identity authentication, sequencing, leases, budgets and replay protection remain future work. |
| Grammar and model growth | Grammar definitions are typed data compiled to bounded interpreters. Proposal does not activate anything. New grammar versions and model versions coexist and require tests, migration and review. |
| Physical changes | Candidate manifests are separate worlds. Independently verify invariants, viability, rollback and compatibility before any activation. No direct live self-modification. |
| Legacy code | meta_inducer, auditor, morpho_kernel and transpiler remain historical adapters, not the source of authority. In particular, legacy blackbox guarantees and promotion scores do not automatically become reviewed knowledge. |

## V0.1 interface

The host selects an immutable JSON snapshot and session. Prolog validates finite
types, predicate signatures, signed facts with review/evidence references,
ground Horn rules with nonempty bodies and review/reason/evidence fields,
hypotheses, and model-bound grammars. No arbitrary code evaluation.
The forward closure is bounded by at most 128 distinct rule heads plus the
base facts. Cycles do not create support without a seed. Contradictions retain
both polarities rather than permitting explosion. Rules are monotone evidence
support, not permission to act: a contested premise may yield conditional
support, and proof graph records reveal that contest. No authority to execute
actions follows from the truth labels.

The observation projection calls the existing pinned discovery registry's raw
verifier and checks a separately supplied, operator-reviewed artifact digest
and exact scoped table. It projects one candidate, one amplitude, one protocol
and live arm to signed decoded-row facts, carrying the full context and source
pins. It refuses unstable rows, mismatched tables and wrong artifact hashes.
It produces no learned universal rules or executable physical contracts. A
review record is an operator decision, not authenticated by its text. Neither
the original user evidence nor purported reviews are committed.

A grammar descriptor declares token prefixes and query vocabulary. A fixed DCG
interpreter parses ask/describe/signal/proposal intents. Alternate vocabularies
can be selected by a host session, without changing the interpreter. This is
not yet arbitrary user-defined DCGs. The count-window reference codec turns a
bounded sequence of synthetic channel counts into tokens, checking all session bindings
and the exact canonical codebook digest, refusing weak or
ambiguous winners. No claim that a real organism can currently emit such
frames, or that confidence margins are calibrated probabilities.

The reply includes request/model/manifest binding, finite support witnesses,
hypotheses and scope, or a draft user signal / blocked review proposal. The
self-description is a capability declaration, not live introspection.
All operations are pure/offline, with no persistent side effects. Model and
session files must come from a trusted local operator, not an organism.

## Try the teaching fixture

From the repo root:

    python -B -m unittest supervisor.test_supervisor -v
    python -B -m supervisor.neural_bridge supervisor/examples/session.json supervisor/examples/codebook.json supervisor/examples/frame.json

The second command prints a decoded request envelope (inside a report).
To send it, extract the request field and supply JSON to:

    swipl -q -s supervisor/protocol.pl -- supervisor/examples/model.json supervisor/examples/session.json

The cross-language tests do this automatically. Expected teaching answers:
supports(alpha) supported; ready(beta) refuted; blocked(alpha) both;
supports(beta) unknown with a hypothesis; an unseeded cyclic rule unknown.
All fixture evidence hashes are synthetic placeholders, not real reviews.
To project actual evidence, supply an operator-reviewed JSON document of
schema nsr.scoped_observation_review/1 with artifact_sha256, candidate,
amplitude, table (00,01,10,11), review_id and reason:

    python -B -m supervisor.review_projection RAW.json REVIEW.json NEW_MODEL.json

Choose an unused output filename; do not commit private raw evidence.

## Evolution programme

1. **R01 authority inventory.** Enumerate existing mutable predicates, compiled
   outputs, side effects and sources. Make trusted operator configuration,
   observed snapshots, candidate knowledge and executable capabilities distinct.
   Preserve historical artifacts and tests.
2. **R02 evidence and knowledge ledger.** Versioned review receipts, explicit
   observation/refutation/contradiction and supersession; provenance to raw
   trial and independent analyzer; review identity, source pins and freshness.
   Render statements in plain, formal and scientific views. Review revoked
   evidence by rebuilding a new snapshot, not silently retracting history.
3. **R03 typed induction.** Finite range-restricted Horn templates, mode
   declarations, typed variables, bounded induction, negative examples and
   counterexamples. Distinguish proof of finite entailment from statistical
   support. Select discriminating observations over explicit alternative
   hypotheses; keep probabilities calibrated and separate. Independent proof
   checker and proof witness provenance; test cyclic and inconsistent models.
4. **R04 model/grammar registry.** Domain types, representation mappings,
   semantics adapters and typed grammar ASTs with checked parameter bindings,
   interpretation and version. Add Prolog DCG compiler for a safe subset;
   inspect parse ambiguity, finite input/recursion limits and semantic actions.
   New inference calculi require separately reviewed code adapters, not only
   grammar declarations. Candidate domain and grammar records can be requested
   by organisms and researchers through a shared proposal workflow.
5. **R05 actual bidirectional bridge.** Calibrated encoder and decoder for
   temporal signals, framing/handshake, error detection, explicit abstention,
   request IDs, idempotence, queue and deadlines, session identity and replay
   controls. Return typed symbolic answers and uncertainty through a bounded
   response channel; compare against reference transcripts, corrupted frames,
   delayed/duplicated messages, disconnected supervisor and null controls.
   Measure latency, resource overhead and task benefit.
6. **R06 assistance and Workbench integration.** Persistent research task
   context; one action registry for both human and organism proposals; inspect
   self-model, statement proofs, conflicting evidence, proposed changes,
   grammar definitions and simulated consequences. Preview/diff/review before
   execution; same guards through CLI and UI. Protocol proposals remain
   drafts until explicitly approved. No new top-level tab until the shell
   refactor defines a shared context and navigation system.
7. **R07 compiled organism services.** Compiler adapter to existing temporal
   manifest and backend contracts. Request new capability, compare construct/
   retain/reconfigure alternatives, bounded plan, independent check, staged
   activation, health/viability and rollback. A failed request must not halt
   the organism's essential operation. Gate on verified physical interfaces.
8. **R08 plural reasoning and peer exchange.** Explicit typed relations between
   domain models; transformations declare preserved/lost semantics; S4
   accessibility separate from action/epistemic relations; bounded stochastic
   possible-world planning, observation-guided replanning. Peer capability
   negotiation and provenance; do not confuse mutually consistent twins
   with independent validation.
9. **Far horizon.** Reciprocal executable partial twins, complementary
   modalities, governed joint compilation and viability-constrained
   symbiogenesis. Investigate bounded metacircularity by proxy; no claim of
   exhaustive self-prediction, life or consciousness.

## Research acceptance

The V0.1 tests exercise finite support, explicit refutation, conflicting
evidence, unknown, unseeded cycles, proof references, alternate grammars,
session/revision mismatches, unrecognised commands, proposals that cannot
execute, uncertain frame abstention and review/table mismatch. The projection
unit fixture mocks the pinned verifier boundary; actual raw artifact replay
remains the existing verifier's responsibility. The first future bridge test
must compare a real encoded stream against a known transcript under noise,
then compare matched organism trials with and without symbolic assistance.

Do not expand the compiler, build a general plugin loader or migrate the
database on the strength of this prototype. It is a narrow seam to review
during the refactor. A trusted model loader, authenticated transport, persistent
review workflow, variables, new calculi, actual neural messaging and
autonomous domain construction are not yet implemented.
