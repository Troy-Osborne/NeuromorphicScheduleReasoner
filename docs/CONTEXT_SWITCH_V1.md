# Contextual reconfiguration V1 — development discriminator

Founding vision: schedule the formation of computational architecture, not just
work on a fixed graph. A component's persistent identity must be distinguished
from the function it realizes in a particular context. Context selection and
structural recruitment are candidate routes, not interchangeable proven actions.

## Frozen question

The human-provided exploratory repertoire archive has SHA-256
fc85000da162623f5251fb447ae819c467f96a2261bff8e932a563db7b342351.
At amplitudes .3/.6/1.0 its live c03 tables were AND/OR/OR,
c04 zero/A-and-not-B/XOR and c06 OR/OR/OR on seeds 3–8.
These are predictions for a new development screen, not reviewed facts.

Test a single allocated frozen network with source -> target -> source amplitude
epochs, all nine ordered pairs (including sham transitions), each of four held
input rows, seeds 9,10,11. No growth, learning, reward, rewiring or reset within
the continuous trajectory. Compare the second and third decoded epochs with
fresh controls at their respective amplitudes and with the original source
epoch. The reset control starts from the same snapshot. 800 ticks/epoch, 45 Hz,
dt=.001 s, exactly 36 cycles; bins of 100 ticks, final 400-tick decode with
original threshold of 8 spikes. Early bins are descriptive; not a validated
transition latency. The continuous and reset arms have different ages by design.
All input bits are fixed per trajectory; varying bits and other stimulus factors
is a later discriminator. The c06 invariant candidate is a control, not assumed
robust outside the prior grid.

Nine resumable candidate/seed shards, each 36 three-epoch trajectories and
12 cached fresh controls, plus one complete local replay. The first smoke shard
is part of this development grid; do not describe it as untouched validation.
Record full state hashes at boundaries, RNG hashes, per-bin counts and matched
fresh/prefix checks. Verifier recomputes classifications; mismatches remain in
the results. State receipts are internal consistency evidence, not execution
attestation. No automated Horn promotion, permission, physical contract or
claim of a useful switching cost. No source changes to existing campaigns.

## Commands (after review; preserve prior experiment checkout)

    python -B -m unittest research.test_context_switch_evidence -v
    python -m research.context_switch_v1 run runs/context-smoke-01 --split smoke
    python -m research.context_switch_v1 pack runs/context-smoke-01 --split smoke --zip context-smoke-01.zip
    python -m research.context_switch_v1 run runs/context-dev-01
    python -m research.context_switch_v1 pack runs/context-dev-01 --zip context-dev-01.zip

Resume using the identical command and environment. A failed/interrupted shard
is recomputed; completed shards are checked and skipped. Keep separate folders
for smoke and dev. Status/pack require same environment and lock, so do not
invoke during active run. Run one campaign initially on the reference machine.
The smoke shard duplicates a dev shard, not an independent observation.
Use no old run directory for this campaign.

## Subsequent research DAG

1. Review new observations at exact scope, including failures, reset mismatch,
   history dependence and reversibility. Only with explicit review import
   candidate context contracts into the symbolic supervisor. Unknown stays unknown.
2. Map independent input amplitudes, phase, frequency, noise, input history and
   transition windows; select a frozen confirmation protocol with unseen seeds.
3. Define compiler action catalogue: allocate, configure, wait-until-ready,
   bind, release, recruit, catch/yield. Record costs, state lifetime, failure
   alternatives and authority independently. Compare contextual switching with
   separate specialists and structural replacement under matched accounting.
4. Use existing temporal compiler/collective leases and modal models; distinguish
   candidate reachability, measured transitions, belief and authority. Verify
   schedule and substrate separately. Test continuity of an external service,
   not merely endpoint truth tables. No general S4 closure over physical steps.
5. Let the supervisor propose discriminating experiments via declared grammar,
   with reviewed evidence, explicit alternatives, bounded resource admission
   and no direct organism write access to executable code.
6. Subordinate optional operational instrument: start only as an isolated
   adapter exposing existing measured controls and recording user-scoped
   interactions with time/provenance, replay and dropped-sample accounting.
   Observations suggest hypotheses; never modify the core experiment schedule
   or conflate visual effects with validated mechanisms. Instrument work may
   proceed in tandem after repertoire data review, but must not block core work.

No live instrument, runtime optimizer, distributed assembly or new Prolog
capability is implemented in this increment. Existing review gates remain.
