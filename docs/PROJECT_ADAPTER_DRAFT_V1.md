# Shared project adapter — draft v1

Status: proposed offline contract and executable envelope validator, not a deployed
ChatGPT connector, live control channel or permission to execute generated code.
NSR is one participant, not a mandatory dependency. Keep projects independently
runnable. An assistant can prepare a reviewed request and interpret a returned
bundle; a human-operated local launcher executes the approved handler.

## Minimal offline workflow

1. Project exports adapter-manifest.json describing its revision, named operations,
   typed ports and maximum resource budgets.
2. Researcher/assistant proposes request.json, pinned to the manifest SHA-256,
   with a stable request ID, selected capability, seed, domain-specific parameters
   and requested resource ceilings. The operator approves and runs it.
3. Local runner verifies the exact manifest/request, independently validates the
   capability's parameter schema, enforces limits, writes artifacts into a dedicated
   output directory, and produces result.json. Same request ID + same digest should
   resume or return the same receipt; same ID + different digest must be rejected.
4. Return a ZIP with the three JSON envelopes, logs, selected raw observations,
   provenance, and an artifact inventory. No credentials or private unrelated files.
   A reviewer recomputes decisions, checks coverage and promotes evidence separately.

The stdlib validator in research/adapter_contract.py defines the envelope and
canonical serialization. Its tests show complete example requests and results.
A production adapter must additionally enforce budgets, verify actual artifact
bytes/hash and directory containment (including symlinks), validate capability
parameters and implement idempotence. The validator alone does none of those.
Canonical JSON: UTF-8, sorted keys, compact separators, no NaN/infinity; digest
is SHA-256 of these bytes. Cross-language canonical numeric serialization must
match this implementation until a portable canonicalization profile is agreed.

## Ports and observations

Each port has an ID, direction, encoding (bool/int/float/bytes/json/spikes),
fixed shape (empty for scalar), unit, clock and missing-data policy. Define
coordinate frame, axis ordering, normalization, spike encoding, latency,
range, sample rate, overflow and quality flags in capability-specific schemas.
A sample stream must include session ID, port ID, sequence, clock domain,
timestamp/tick and explicit validity; zero and missing are different. Never
infer units or spatial axes. Bulk arrays should be NPZ without pickle or a
documented raw binary format; large trace data stays in files, with hashes,
shape, dtype and byte order in JSON. CSV is convenient for small scalar traces.

## Transport and authority

Offline file exchange is the first interoperability target. Later use a local
loopback, bounded UTF-8 newline-delimited JSON transport with a per-session
token, timeouts, sequencing, acknowledgements, negotiated schema versions,
port ownership and backpressure. Preserve existing PrismPulse protocol 1
rather than breaking its working client; translate through an adapter.
No remote listener, arbitrary shell, eval, generated Prolog directives, or
unreviewed plugin activation in v1. The project owns the allowlist, path
sandbox, timeout, memory/disk policy, stop control and approval boundary.
Unknown capabilities, malformed messages, stale inputs and source drift fail
closed. Tokens are entered locally, never included in evidence. Separate
simulation time from wall time. Realtime control must continue safely without
the assistant. Acknowledgement does not imply that a physical action occurred.

## First candidate adapters (proposals, not installed)

| Project | Suggested capabilities | Data boundary |
| --- | --- | --- |
| NSR | describe, probe, test, composite evaluation | work order, source-pinned evidence, counterexamples |
| Spiking Microcircuit Composites | train bounded candidate, replay, measure ports | topology, seed, spike/event trace, measured scoped contract |
| Fly-Brained | reset, step, replay episode | typed sensors, actuator bounds, body state and timebase |
| PrismPulse | describe channels, publish, record replay | existing local JSONL bridge; renderer receipts distinct from ACK |
| Luanti research environment | reset scene, step, collect observations | coordinate frames, game ticks, action limits; server owns the world |
| ATLAS-chem | query evidence, compare model predictions | cited facts, conditions, units, uncertainty; no automated lab actions |

Prefer interface adaptation over copying whole repositories. New code import
needs source revision, license/provenance, isolated tests and an explicit
reason. No external code is vendored by this change.

## Next gates

Implement one NSR adapter that maps allowlisted requests onto existing runner
commands; validate the full result bundle independently. Then use a synthetic
external participant and malformed requests to test replay, missing data,
budget rejection and stop behavior. Only then add live transport or other
projects. An online assistant cannot directly reach a user's local listener
from an ordinary chat; use user-mediated files or an explicitly supported,
authenticated connector later.
