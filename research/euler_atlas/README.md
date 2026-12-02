# Euler theory atlas — independent research track

This isolated experiment does not modify NSR's runtime or promote symbolic results to physical contracts.

Run from this directory:
```sh
python atlas.py > atlas_result.json
python proofs.py
python -m unittest -v
swipl -q -s atlas_logic.pl
```
At the Prolog prompt:
```prolog
?- load_basis('atlas_result.json', Atlas), finite_closure(Atlas, [associative], Result).
```

## Mathematics

The finite context consists of all labelled binary operation tables on carriers of sizes two and three, with 11 predicates. For a property set P, closure(P) is the intersection of all matching property profiles. The pseudo-intent algorithm constructs a Duquenne–Guigues implication basis; all 2048 closures are independently compared with forward chaining. A two-element training basis is challenged by the three-element holdout, retaining concrete table witnesses. Table entries are row-major and zero-based.

The proof module searches bounded equational rewrites using explicit axiom names, direction and tree paths. Certificates are replayed without running search. The identity constant e denotes a chosen witness; these demonstrations use only one identity assumption at a time. A universal result requires a checked certificate, not finite support. The search is intentionally incomplete and does not handle arbitrary quantifiers or variable-introducing reverse rewrites.

## Local experiment evidence

19699 labelled tables, 87 property profiles, 30 nonvacuous pooled implications, 2048 verified closures; 16 of 19 training basis rules refuted on the holdout. The local Python experiment completed in approximately 0.42 s; machine dependent. Bounded proof search derived flexibility from associativity and idempotence from left identity plus right self-distributivity. These are rediscoveries, not new theorems. No claim about NSR physical behaviour.

## Next frontier

1. Property vocabulary induction via typed term enumeration, semantic fingerprinting and alpha-equivalence.
2. Adaptive countermodel selection, SMT and independently verified certificates, with explicit existential witnesses and typed signatures.
3. Theory interpretation/transport, finite algebra isomorphism and categorical composition.
4. A persistent research journal and worker protocol compatible with NSR's scoped evidence. Separate desired activation from actual verified plugin load; do not treat imported JSON as trusted mathematical evidence.
5. Cross-domain tests: Cayley–Dickson arithmetic, graph rewrites and temporal machines. Predictive transfer to physical NSR circuits requires independent experimental evidence.

The Prolog adapter is a scoped closure reader, not a proof checker or a validator of the truth of imported finite data. Treat its output as relative to the supplied file. SWI execution and full NSR regression suite are outstanding.