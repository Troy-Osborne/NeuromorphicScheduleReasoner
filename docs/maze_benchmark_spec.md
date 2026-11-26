# Maze navigation benchmark: draft specification (v0)

Status: **DRAFT for review. No benchmark code exists yet.** Items marked **[DECIDE]** need a decision before implementation.

## 1. Purpose and claim limits

`benchmark_maze.py` is a small, measurable navigation benchmark. Its score is goal-reaching in held-out gridworld layouts. It is not a score for firing, onset detection, or node creation.

Results from this benchmark establish only performance on the specified layouts under the specified observation and action interface. They do **not** establish general navigation, specialist composition, scheduling, promotion evidence, or any shadow-twin result. The phase-scrambled shadow-twin comparison is a separate study with its own specification (section 11).

## 2. Readiness gates

Status is as of this draft.

| Gate | Status | Evidence / gap |
|---|---|---|
| G-delay: ring-buffer semantics, fork inheritance/mutation, fixed-random-delay control | **Met (synthetic motifs)** | `test_axonal_delay.py`: exact latency, matched vs control coincidence, fork bounds, reset on fork/kill, zero-delay equivalence, Prolog round-trip. Caveat: the random-control test only checks an upper bound. |
| G-readout (frequency task) | **Partial** | `decode_frequency` and its tests exist. The 54 Hz probe sits above the 42–48 Hz comb, so its readout depends on fork-created frequencies. The README states the task result is not yet established. |
| G-action: sensory-to-action readout | **Not started** | No action pools, decision window, or motor decoder exist. |
| G-interface: maze observation/action encoding with tests and no goal leakage | **Not started** | No environment module exists. |
| G-protocol: baselines, layouts and seeds fixed before comparison | **Not started** | Proposed below; must be frozen and hashed before any strategy is compared. |

Implementation starts only when G-action, G-interface and G-protocol are met. G-readout should be resolved or explicitly accepted as a limitation.

## 3. Environment

- Grid: rectangular, 7×7 interior for development, 9×9 for held-out evaluation. Four moves: N, E, S, W. A blocked move leaves the position unchanged and counts as a collision.
- Layouts are generated from a fixed seed list by depth-first carving with a connectivity check. Each layout has a unique ID and a SHA-256 of its wall grid.
- Dev layouts (4) are used for debugging and any training. Held-out layouts (8) are used only for evaluation. The two sets must share no wall-grid hash, and held-out start/goal pairs must not appear in dev.
- Episode limit: 40 decisions. Reaching the goal ends the episode with success. Hitting the limit ends it as failure.
- Each decision is one 100 ms substrate developmental tick, so the environment and substrate clocks are aligned. **[DECIDE]** confirm 100 ms per decision.
- Budgets, fixed per condition: node cap (`max_nodes`), energy budget (`initial_energy_budget`), fork cap per tick (`max_forks_per_tick`). These are held constant within each comparison except where the condition changes them explicitly.

## 4. Observation encoding (no goal leakage)

The organism sees only the following, and the environment exposes nothing else to the policy:

1. **Local walls**: the four wall bits adjacent to the agent, plus the four diagonal bits, for 8 bits total.
2. **Goal scent**: the goal is visible only within radius R = 3 (Chebyshev). Within that radius the scent encodes the goal's sign offset in x and y. Beyond R the scent is silent. A goal beyond R therefore cannot be located by the observation alone. **[DECIDE]** R, and whether the scent may be direction-only.

Channel budget is the constraint that matters here. The 42–48 Hz comb has three slots, so frequency-coded encoding gives at most three independent channels. Options:

- (a) One dedicated sensory anchor per channel, using the `per_clone` anchor layout. Needs about 11 anchors for 8 wall bits plus 2 scent channels plus a bias; this exceeds the current anchor scheme and needs a layout change.
- (b) Time-multiplex the channels inside the decision window. Simple, but it couples the encoding to the decision timing.
- (c) Use a wider comb or a different band. This changes the substrate's core band assumption and would need its own gate.

**[DECIDE]** choose one. Recommendation: (b) for the first version, because it needs no new substrate structure and the cost is documented.

Every observation must be produced by a function that takes only the local view and returns the encoding. Tests must check that the encoding is invariant to the goal's position when the goal is outside radius R, and that no byte of the policy input contains the absolute goal coordinates.

## 5. Action interface

- Four action pools, each a set of CON nodes at one carrier frequency, mapped one-to-one to N/E/S/W. **[DECIDE]** pool frequencies. They must not collide with the sensory channels chosen in section 4.
- Decision window: the last 50 ms of each 100 ms decision. The action is the pool with the highest alpha-weighted RMS amplitude, the same readout pattern as `decode_frequency`.
- Ties resolve to a fixed order (N, E, S, W). Ties are counted and reported. A window with no pool above a floor, say RMS < 1e-3, is recorded as **no-action** and the agent stays in place. No-action is reported separately, not silently converted to a move.
- The decoder reads only substrate state. The environment never supplies the action.

## 6. Learning protocol

The current substrate has no navigation learning rule. The only reward path is the dopamine term in `step_oscillators` and the metabolic rebate in `step_metabolism_and_rewrites`, and neither is connected to goal reaching. **[DECIDE]** one of:

- (a) **No learning.** Topology and delays are fixed or grown by the existing rules, and the policy is whatever the readout gives. Growth is then unlikely to help navigation, which is a valid negative result. Simplest to interpret.
- (b) **Reward-modulated update on the action pathway during dev training only.** The reward is goal reached (+1), collision (−small), and the no-action flag (−small). Training uses dev layouts only. Evaluation is frozen, with all plasticity disabled.

Recommendation: (a) for the first run, then (b) as a separate, clearly labeled condition. Whatever is chosen, the evaluation phase must be frozen: no W, G, delay, or fork changes that depend on held-out episodes.

## 7. Conditions and the factorial design

Each learned cell differs only in the factors shown. Everything else is held constant: same initialization seed, same layouts and seeds, same budgets.

| Cell | Growth (`max_forks_per_tick`) | Delay init (`axonal_delay_init`) | Delay mutation (`delay_mutation_ms`) |
|---|---|---|---|
| C1 static, zero delay | 0 | zero | 0 |
| C2 static, fixed-random delay | 0 | uniform | 0 |
| C3 growth, zero delay | 4 | zero | 0 |
| C4 growth, fixed-random delay | 4 | uniform | 0 |
| C5 growth, inherited + mutated delay | 4 | uniform | **k** (proposed k = 2 ms) |

Non-learned controls:

- **Random policy**: uniform over N/E/S/W with a fixed seed per episode. Sanity floor.
- **Shortest-path oracle**: BFS on the true layout. Upper bound for reference only. It is not a competitor.

Design notes that affect interpretation:

- **Growth-off + mutation is not a valid cell.** With no forks, mutation never fires, so it equals C2. It is therefore omitted.
- **The adaptive-delay effect is identified only by C5 versus C4.** Those cells share initialization and growth, and differ only in mutation. C5 versus C3 mixes in the random delay; C4 versus C3 mixes in growth-plus-random-delay, so do not read them as the adaptive-delay effect.
- **Growth is also identified only by C3 versus C1 and C4 versus C2.** Each pair keeps the delay setting fixed.
- A zero-init mutated cell would start all delays at zero and drift only upward through clamping. That is a different and biased mechanism, so it is excluded.
- All five cells share the same per-seed initial substrate, so differences are paired.

## 8. Episode record and outputs

Each episode writes one JSONL line:

```
{seed, layout_id, layout_hash, split, condition, config_hash, code_version,
 start, goal, actions[], positions[], decisions, no_action_count, tie_count,
 collisions, success, steps_to_goal, oracle_steps,
 energy_spent, node_count_final, forks, fork_events[], delay_snapshot,
 coincidence_log[]}
```

- `delay_snapshot` is the configured delay per source at episode start and end.
- `coincidence_log` is the per-decision count of delayed spikes that arrived together at action-pool targets. It is recorded for verification (section 9) and is never used in the score.
- The config hash and code version make every result reproducible.

Aggregates are computed from the JSONL, not stored separately:

- Success rate per condition on held-out layouts, with a bootstrap 95% CI resampling **layouts** (the unit of generalization), and a secondary CI resampling seeds.
- Paired differences against C1 and against C4, using matched (layout, seed) pairs, with bootstrap CIs.
- Steps-to-goal among successes, collisions per episode, no-action rate, energy, node count, fork count.

## 9. Delay verification (reported, not scored)

Before any delay condition is interpreted, confirm that the manipulation did what it claims:

- Configured delays in `delay_snapshot` match the intended distribution (zero, or uniform in [0, max]).
- Arrival latency matches configuration. This is already covered by the synthetic gate and should be re-checked in-situ on a sample of episodes.
- Coincidence counts in `coincidence_log` differ between matched and control delays in the expected direction.

A failed verification invalidates the corresponding condition's interpretation. It does not change its score.

## 10. Sample size, cost, and order of work

- Dev: 4 layouts, used for debugging and for the optional training condition.
- Held-out: 8 layouts × 20 seeds = 160 episodes per cell. Five cells plus two controls gives about 1,100 episodes.
- Cost is unmeasured. **Before committing** to the full run, time a single episode per cell and report the projected wall time.
- Layouts, seeds, and the held-out hash list are written to a manifest and committed before the first held-out run. Any change after that requires a new manifest version and must be reported.

## 11. Shadow-twin study (separate)

Not part of this benchmark. It needs its own specification, because it requires:

- A definition of the phase-scrambled control that preserves each observation channel's spectrum while destroying its relation to the environment.
- Measured task outcomes for both the real and scrambled runs, under the same frozen protocol.
- Its own pre-registered comparison and decision rule.

Until that exists, nothing in this benchmark may be described as shadow-twin evidence.

## 12. Failure inspection

Each failure should be reproducible from its JSONL line. Debugging output should include the per-decision pool amplitudes, the wall view, the chosen action, and the oracle's next move. This output is for diagnosis only and is not part of the score.

## 13. Open decisions (summary)

1. Decision duration (100 ms proposed).
2. Scent radius R and whether the scent is direction-only.
3. Channel encoding: anchors, time-multiplexing, or wider comb (recommend time-multiplexing).
4. Action pool frequencies.
5. Learning: none first, or reward-modulated training as a separate condition (recommend none first).
6. Adaptive-mutation size k (proposed 2 ms).
7. Layout sizes and seed counts (proposed above).
8. Whether the frequency-task readout gate is resolved or accepted as a limitation.
