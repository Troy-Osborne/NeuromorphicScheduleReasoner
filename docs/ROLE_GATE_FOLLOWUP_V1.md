# Role-specific gate follow-up — issue #9

Run on a desktop/CI with CPU Torch and NumPy, not alongside multiple native
workers on the 1 GB VPS:

    python -B -m experiments.role_gate_followup run role-gate-01
    python -B -m experiments.role_gate_followup verify role-gate-01

The previous projection audit was deliberately limited to 45 and 60 Hz.
This wrapper reuses the original full anchor and synaptic calibration
producers across 45, 54, 57, 60, 63 Hz; 960 anchor cases (480/480) and
800 synaptic cases (200/200 per window, 100/333 ms). Anchor summary and
all synaptic raw projection/contrast calculations are checked independently.
Thresholds are fitted only on development and tested on disjoint public seeds.
Both the full anchor panel and the 100 ms synaptic local contrast panel
must pass before growth. A failed gate is a retained negative result,
not a software failure; no fallback tuning is allowed. If both pass,
run paired seed 7/11 diagnostic arms, single projection versus role-specific
margin, same anchor-only continuous 45→54 Hz input and 35+40 ticks.
Retain raw node-tick decisions and lineage events with hashes; independently
recompute the funnel, offspring and parent counts. Growth count is not
task quality, and recorded trace consistency is not independent execution.
No change to the engine, defaults or historical producers. Maze and
task-level developmental quality acceptance remain outstanding.

## Completed evidence

[CI evidence](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/actions/runs/48862862644): 960 anchor and 800 synaptic cases completed; the full anchor evaluation passed 480/480 and the 100 ms local contrast passed 200/200 (raw projection failed to separate development classes); both synaptic metrics passed at 333 ms. Four matched developmental runs (seeds 7,11) produced zero offspring and zero gate-pass node-ticks in both arms. Each had 1540 onset/shape first failures and 35 SNR first failures over 1575 recorded node-ticks. Calibration improved discrimination, not demonstrated growth. No threshold installed; issue #9 remains open for onset/shape and maze/task-quality diagnosis.
