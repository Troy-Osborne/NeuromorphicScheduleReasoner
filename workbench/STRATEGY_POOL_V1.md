# Guided strategy laboratory V1

The overnight native runner (PR #62) and the strategy laboratory are distinct.
A research strategy is a policy, not an experiment result. The first policy
encoding is three bounded integer weights: importance, uncertainty, cheapness.
The synthetic benchmark supplies 24 tasks with visible features, cost and a
hidden Bernoulli reward. Three benchmark families change reward correlations.
This is an executable teaching apparatus, not a model of NSR physical utility.

## Guided lessons

1. Declare multiple policies with a named baseline and rationale; start with
   importance-only, uncertainty-only and balanced candidates. Change one factor
   at a time to learn the effect of a policy.
2. Freeze benchmark families, development seeds, budget and objective before
   evaluation. Match tasks and budget for every candidate. Report within-seed
   differences per benchmark; don't interpret repeated synthetic observations
   as independent physical measurements.
3. Interpret gain, group coverage, efficiency and spending. The scalar objective
   rewards the first three and penalises budget use. Inspect the Pareto front
   when objectives disagree. Avoid choosing weights after inspecting results
   and then claiming independent validation.
4. Enable bounded grid or genetic search, inspect the parent lineage and compare
   candidate vectors. Search uses the same development suite, so its best score
   is subject to selection bias. No holdout is accessed.
5. Export the pool and results. For preregistration on disk use the CLI:
   `python -m workbench.strategy_pool strategy-pool.json ../strategy-pool-01`.
   It writes a frozen pool event and intent before each evaluation, then full
   trial traces and a result. The browser evaluates only bounded development
   tasks and can export its report; it does not persist a preregistration ledger.
6. Design a new independent validation suite before claiming improvement.
   Freeze candidate(s), measurement semantics, seeds and review criteria;
   separate tuning and evaluation. This V1 does not execute independent holdouts.

## Next iterations

Typed policy grammar: rule priorities, confidence thresholds, action choice,
cost estimates, dependencies and possible-world branching. Extend adapters to
record native apparatus outcomes, counterexamples and evidence quality under
matched budgets. Optimisers must propose only legal policy parameters, never
modify experiment acceptance gates. PSO for continuous weights; gradient
methods only on differentiable objectives or justified surrogates; ACO for
discrete paths; combinatorial search for rule ordering; genetic search for
mixed encodings. Compare optimisers against random/grid baselines using equal
evaluation budgets, multiple search seeds, held-out tasks and wall-clock cost.
Add independent validation, atomic checkpoint/resume, actual overnight mode
selection, and calibrated resource bounds before native adaptive scheduling.

No real research work is queued by this module. No existing native source pins,
historical artifacts, holdouts or simulator behavior are modified.

The visual editor can add/remove candidates, edit weights, select the baseline, choose benchmarks, set seeds and metric weights, and configure search without editing raw JSON. Every edit invalidates the prior validation and comparison. Additional guided lessons cover objective design and native overnight preparation. Equivalent weight ratios are explicitly reported (useful negative controls, not independent strategies).

## V2: optimiser tournament and conditional policy

Open the advanced **Compare and validate optimisers** guide. Random, deterministic combinatorial, genetic and quantised PSO use identical starting policies, task budgets and development evaluation counts, with two extra typed rules (unvisited group bonus, late-budget cheapness bonus). Each search seed produces a winner. All winners freeze before the disjoint evaluation seeds are evaluated. The evaluation is synthetic and not proven fresh; repeated searches share task seeds, so search replicates are not independent evaluation data. Compare fallback counts and paired per-family metrics. The CLI writes complete candidate and evaluation receipts: `python -m workbench.strategy_tournament strategy-tournament.json ../strategy-study-01`. No native strategy promotion. ACO, gradient-based methods, native benchmark adapters and resumable execution remain future work.

## Durable tournament session

`python -m workbench.tournament_session start strategy-tournament.json ../strategy-study-01` freezes the study on disk. `resume ../strategy-study-01` reconstructs the optimiser state by replaying exact decisions, reusing completed evaluation checkpoints and evaluating only the missing outcomes. `verify ../strategy-study-01` recomputes all synthetic evaluations and compares the published result without writing new events. Source/environment mismatch or changed checkpoints stop recovery. An incomplete evaluation is deterministic and can be recomputed; native attempts have stricter operator confirmation. The session does not turn synthetic validation into native research evidence.
