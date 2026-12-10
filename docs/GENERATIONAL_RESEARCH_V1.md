# Generational research V1

This bounded experiment studies improving a research-policy generator, not
arbitrary self-modifying code or general recursive self-improvement. It reuses
the existing strategy_pool synthetic tasks and three-feature integer policy
grammar. Both lineages begin with the same priority policy. In each generation:

- Prolog chooses one of local, axis or wide candidate search using only
  previous independently replayed acceptance outcomes, with scheduled exploration.
- Each lineage evaluates four distinct proposals on the same six development
  seeds across three benchmark profiles. The comparator always uses local.
- Freeze one challenger per lineage, evaluate against its parent on twelve
  different matched public seeds, and accept only if the fixed objective improves
  by at least 0.005 and no profile declines by more than 0.01.
- Record parent, candidate search method, full selected task IDs/rewards, exact
  rational scores, policy version and parent receipt hash. Rejections retain
  the parent. The retained policy and method history guide the next generation.
- After the requested generations, compare both final policies and the initial
  baseline on a separate 32-seed public evaluation panel (96 episodes each).
  Do not use final results to choose candidates in the same campaign.

Independent replay reconstructs choices without the producer trial/evaluate
functions. It shares the frozen task generator and ranking semantics; hashes
are integrity aids, not attestations. Prolog decision is replayed with pinned
source. The acceptance guard and task fixture are immutable within the run.
This is finite adaptive search-method selection, not learning new search code,
a neural experiment, or proof of open-ended improvement. There is no automatic
deployment, permission escalation, or live fleet policy replacement. The
benchmark is synthetic and all seeds are public; final panel is not blind.
A single run cannot establish statistically reliable generalization. Negative
results are meaningful, and the run may stagnate or finish quickly.

From repository root with Python and SWI-Prolog (no Torch/LLM/network):

    python -B -m research.generational_research run ../nsr-generations --generations 24 --hours 8
    python -B -m research.generational_research status ../nsr-generations
    python -B -m research.generational_research verify ../nsr-generations

Use an independent folder and --seed 1 for a second matched campaign.
Up to 64 generations, eight-hour per-invocation wall budget checked between
generations, one worker, 128 MiB free-disk guard, atomic receipt writes and
OS lock. STOP prevents the next generation; remove it and resume with the
same generation count, seed and source checkout. A killed in-flight
generation is deterministic and rerun, never accepted without verification.
Replay on restart is bounded but takes time. The campaign exits when exhausted;
no artificial work is added to fill hours. The status file is a checkpoint,
not a live heartbeat. Preserve all receipts, not just final scores.
