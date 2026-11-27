# Physical cascade V1 — exploratory composition benchmark

This isolated track addresses D2 and issue #18 while #16/#20 are being developed elsewhere. It adds only new files and does not replace the common experiment validator, change the substrate, or modify any prior artifact or test runner. Integrate with the common infrastructure after its interface stabilises.

## Why

V0 direct identity produced 9–24 spikes with A active, but relay insertion left downstream output at 2–8 spikes. Six of sixteen identity trials and three of sixteen OR trials changed decoded bits. A physical cascade must regenerate a useful signal, not merely cross a Boolean decision threshold at the first stage.

## Protocol

Use the existing 45 Hz bandwidth-damped RF engine, one driven anchor, nine allocated CON nodes, all other input currents zero. Path lengths are 1, 2, 4 or 8 synaptic stages with the same source and final output slot. Unused live slots have no connections; no police, reward, metabolism or rewrites. First edge W=2 with native gain across every candidate. Downstream edges compare W=2,4,8 under native eligibility gain and W=4,8 with G=.5 fixed immediately before delivery. The latter is an explicit experimental control, not a learned gain policy. No external decoded-bit injection between nodes.

Each trial starts from a fresh instance. Drive is absent for 300 ms, then 45 Hz for 500 ms, then absent for 500 ms. Measure all 300 quiet ms and the last 300 ms of both active and recovery periods. Six spikes is the unchanged V0 decision threshold. A live trial passes iff the output is 0,1,0. A paired cut removes the middle edge (last of two for depth two), with no direct stimulation of the output; expected 0,0,0. This detects direct-drive leakage and persistence in the tested window. It is not a comprehensive non-interference contract.

Save per-stage counts, state RMS, absolute delivered synaptic current, first observed spike latency and near-clamp tick counts. First spike is not proof of decoded response latency; recovery window is not an upper bound on transients. Clamp counts and signal margin remain separate from pass/fail. No metabolic resource claims: no developmental tick is run. Seed changes mostly affect initial unused phasor basis under this deterministic configuration; independent input conditions are the substantive variation.

## Execute

Run from repository root with PyTorch:

    python tests/test_physical_cascade_v1.py
    python experiments/physical_cascade_v1.py --split smoke --depths 1 2 --candidates native2 native4 fixed4 --output experiments/results/cascade_smoke_v1.json

Smoke: 24 trials plus 6 driven replays. Development:

    python experiments/physical_cascade_v1.py --split dev --depths 1 2 4 8 --candidates native2 native4 native8 fixed4 fixed8 --output experiments/results/cascade_dev_v1.json

Development: 320 trials plus 20 replays. Rank candidates by complete live/cut success at depth two first, then depth four/eight, then fewer clamp ticks, larger on/off count margin and smaller weight; preserve all ties and failures. Freeze one candidate and settings before opening holdout. Example only (replace native4 with selected candidate, do not assume it wins):

    python experiments/physical_cascade_v1.py --split holdout --depths 1 2 4 8 --candidates native4 --output experiments/results/cascade_holdout_v1.json

Holdout: 96 trials plus 4 replays, distinct amplitude/phase tuples and seeds. No re-selection using holdout. CLI enforces one candidate in holdout, not previous dev provenance; shared validator will own that later. The minimal exploratory completeness/replay checks are not a general manifest system.

## Acceptance and next step

A candidate that passes every held live and cut trial at depth two with clear output margin, no near-clamp saturation and reliable recovery is a provisional usable relay over this stimulus domain. Depth four/eight measure scaling, not required for the first milestone. If none passes, retain failure data and examine actual delivered current, phase and gain; consider recurrent amplification or population encoding in a new protocol. Passing identity cascades is not yet proof of heterogeneous gate composition. The next isolated experiment should combine an independently characterised relay with OR/AND and then reroute an actual downstream consumer after forking an intermediate node.

No experiment result is asserted by this implementation; run focused tests before the smoke. Full scientific promotion requires the separate #16/#20 work.
