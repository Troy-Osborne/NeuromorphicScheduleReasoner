# Bounded composite synthesis V1

This advances M3/D5 and issues #17, #18 and #20 after the scoped registry
(PR #35). All new files are under modal/; no existing ECL source or plan
is changed. The search consumes arbitrary deterministic truth tables of
arity 0–4, not a catalogue of built-in gate names.

## Scope

The request declares the ordered registry, a 16-bit target table (row order
a,b,n,e), permitted external inputs, whether literal constants may be used,
a context, a maximum of 0–6 specialist instances and 1–50,000 candidate
evaluations. The exact single-output symbolic model has unlimited fanout,
no recurrence, delays, noise, resource limits or physical identity constraints.
Nullary specialists remain permitted if the registry includes them; disabling
literal constants does not exclude functions that compute constant outputs.

Breadth-first search grows a DAG by binding each ordered input of a specialist
to an already available function. A 16-bit mask represents each complete
function. Equivalent states have the same set of available functions; keep
one witness per state. Adding a duplicate function cannot help this pure
symbolic model, since its existing wire can be reused freely. Therefore this
quotient preserves minimum specialist count within the declared model; it
does NOT preserve different physical realizations, identities, costs, delays,
or behavioural contracts. The search never claims physical optimality.

- found: a minimum-node witness within the declared symbolic model, if the
  search reaches it before exhaustion.
- not_found_within_bound: complete exploration up to the stated node bound.
- budget_exhausted: incomplete exploration; no impossibility conclusion.

The returned candidate is checked on all 16 assignments by the separate
composite_contract evaluator, and physical validation obligations are
reconstructed. Physical status is always unknown. The Prolog checker
independently verifies a found witness using the original registry and
request, not the returned assertions. It does not verify minimum count or
negative search outcomes. Registry provenance remains the caller's
responsibility; a table supplied as a premise is not a measured capability.

## Run

    python modal/test_composite_synthesis.py
    python modal/test_composite_contract.py
    python modal/composite_synthesis.py modal/example_synthesis.json synthesis_result.json
    swipl -q -g run_tests -t halt modal/test_composite_synthesis.pl

The result is an exclusively created JSON artifact with the full request,
request and source SHA-256, search counters, candidate and obligations.
Use fresh output paths. The candidate uses the existing composite contract
schema.

## Prolog request and independent witness check

    ?- [modal/composite_synthesis].
    ?- R=[entry(or_v1,2,[0,1,1,1])],
       T=[0,0,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
       write_synthesis_request('request.json',demo,R,T,[a,b,n],
           limits(false,2,1000),demo_context).

    python modal/composite_synthesis.py request.json result.json

    ?- R=[entry(or_v1,2,[0,1,1,1])],
       T=[0,0,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
       synthesis_request(R,demo,T,[a,b,n],limits(false,2,1000),demo_context,Q),
       read_synthesis_witness(R,Q,'result.json',Witness).

This is an explicit offline handshake, not an automatic process invocation
or ECL batch adapter. Prolog's writer assumes a single writer per request
path. The Prolog checker uses the request context's serialized representation
and resolves opaque keys through the original registry, without interpreting
returned strings as code or terms.

## Local checks and next steps

Nine Python synthesis tests and eight existing contract tests passed against
the exact merged contract evaluator. Two OR specialists synthesize a
three-input OR after 21 candidate evaluations (one node cannot suffice).
NAND-only XOR requires four nodes in the bounded model (three-node
exhaustion after 191 evaluations; four-node witness after 561 evaluations).
These are exact symbolic demonstrations with supplied tables, NOT physical
NAND or XOR discoveries. Seven new PLUnit tests included; SWI-Prolog not
available locally, so Prolog execution and round-trip integration remain
unverified. No full regression suite executed.

Next: generate counterfactual variants and discriminating measurements from
witness bindings; connect to a typed physical graph executor, initially
OR-to-OR/OR-to-AND, with independent contexts and matched interventions.
Retain separate physical alternatives rather than applying the symbolic
quotient to physical worlds. Evidence promotion and dependency invalidation
remain outstanding.
