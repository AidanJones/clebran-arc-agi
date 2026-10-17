# 2026-10-14 — A2, #6 Operator self-modification (1M × 5 seeds)

The last structural-change bet in the discovery-bottleneck menu
(roadmap §A2). Hypothesis:

> "The clebran adaptive operator selection (AOS) does a primitive
> version of this already — fragment injection self-suppresses /
> self-amplifies by recent success. Operator self-modification
> extends AOS from 'weight operator k by recent success' to
> 'rewrite operator k based on the patterns in its recent
> successes'."

A2 v1 implements the *re-weight* form: each within-mutation
sub-operator's probability is its exponentially-decayed win
rate (fraction of recent children that matched or improved on
their parent), scaled by the operator's base weight and
floored at 2% so no operator is starved. The credit is shared
across tasks via a shared credit dict on the `Lineage`.

## Setup

* The 6 within-mutation sub-operators: `swap_fn`, `mut_arg`,
  `mut_grow`, `mut_insert`, `mut_delete`, `mut_const`.
* Base weights: 0.25, 0.25, 0.20, 0.10, 0.10, 0.10 (the
  legacy hard-coded probabilities).
* Credit: `win_rate = sum_improvement / count`, exponentially
  decayed at 0.99 (so the lookback is ~100 samples).
* Weight update: `weight[op] = max(0.02, base * (1 + win_rate - 0.5))`
  — when win_rate = 0.5 (random), weight = base. Higher win
  rates get more weight; lower win rates get less (but
  floored at 0.02).
* Cold start (n < 5 samples): use base weights unchanged.
* Cross-task sharing: yes (`share_sub_op_credit=True`) —
  credit is summed across all tasks, so a sub-op that fails
  on task A and succeeds on task B gets the right combined
  credit.

## Arms

* **B5A2** (new) — B5 + adaptive sub-operator selection,
  shared credit. Logs at `logs/b5a2_seed{1..5}.jsonl`.
* **B5** (control) — B5 with hard-coded sub-operator
  probabilities. Logs at `logs/b5_1m_seed{1..5}.jsonl`.
* **B5L1** (A1 control) — B5 + L1-as-proposer, null at
  1M × 5 seeds. Logs at `logs/b5l1_seed{1..5}.jsonl`.
* **B5L1P** (A3 control) — B5 + L1-as-rollout-engine, null
  at 1M × 5 seeds. Logs at `logs/b5l1p_seed{1..5}.jsonl`.

## Commands

```sh
# B5A2 1M × 5 seeds
for s in 1 2 3 4 5; do
    uv run python -m clebran.baselines.b5_a2 --seed $s --budget 1000000
done

# Aggregation
uv run python -m scripts.aggregate_a2
```

## Resume

Each `run_single` writes a `logs/<run_name>.ckpt.pkl` at the end of
every epoch with a pickle of the full mutable state (Lineage,
Evaluator, scheduler RNG, epoch counter). On startup the runner
auto-loads a matching checkpoint and continues from the next epoch;
if none is found (or its version / identity doesn't match), it starts
fresh. A successful run clears its own checkpoint at the end so a
later run with the same arm/seed/budget doesn't accidentally inherit
it.

```sh
# Resume an interrupted run (default behaviour):
uv run python -m clebran.baselines.b5_a2 --seed 4 --budget 1000000

# Force a clean restart even if a checkpoint exists:
uv run python -m clebran.baselines.b5_a2 --seed 4 --budget 1000000 --fresh
```

The atomic-write checkpoint (temp file + rename) means a SIGKILL
mid-write can't leave a half-written file that fails to unpickle.

## Frozen data

* B5A2 logs: `logs/b5a2_seed{1..5}.jsonl`.
* B5 (control) logs: `logs/b5_1m_seed{1..5}.jsonl` (frozen
  2026-08-31 to 2026-09-24 from the discovery-bottleneck
  menu pilots).
* B5L1 (A1) logs: `logs/b5l1_seed{1..5}.jsonl` (2026-10-07).
* B5L1P (A3) logs: `logs/b5l1p_seed{1..5}.jsonl` (2026-10-12).
* Source: `clebran/baselines/b5_a2.py`, `clebran/genome.py`
  (added `mutate_with_op`, `sub_op_weight`, `sub_op_credit`),
  `clebran/lineage.py` (added `adaptive_sub_ops` and
  `share_sub_op_credit` parameters, plumbed sub-op credit
  through `step_generation`).

## Hypothesis

The legacy `mutate` picks the sub-operator with hard-coded
probabilities (0.25, 0.25, 0.20, 0.10, 0.10, 0.10). A2
makes these adaptive: the lineage observes its own mutation
history and re-weights the sub-operators that are working.
If a particular sub-operator (e.g. `mut_arg` — argument
tweaks) consistently produces high-fitness offspring, A2
gives it more probability mass; if a sub-operator (e.g.
`mut_grow` — adding new statements) consistently produces
low-fitness offspring, A2 gives it less. The expected effect
is a small positive on evo-solved tasks: B5 spends more of
its budget on the operators that work, less on the ones that
don't.

## Expected result

The smoke test (3 generations × 30 tasks) showed `mut_arg`
at 62% win rate and `mut_grow` at 1.2% — a strong signal
that the adaptive weights *do* find a useful distinction.
If the pattern holds at 1M × 5 seeds, B5A2 should beat B5
on evo-solved (because B5 spends less of its budget on
`mut_grow`'s wasted 20% probability) without regressing
on frontier solves (the cold-start base weights are
identical to B5's).

If the adaptive weights *mis-rank* the sub-operators
(e.g. `swap_fn` looks great on short programs but bad on
long programs, and the shared credit averages across
both), B5A2 may regress on some tasks. The shared-credit
mechanism is the v1 design's most likely failure mode.

## Decision rule

* **If positive (B5A2 > B5):** A2 is the unlock. The
  discovery-bottleneck menu closes with 0-for-3 (A1 null,
  A3 null) + 1 (A2 positive) = a discovery mechanism that
  works. Scale up to 4M × 20 seeds to confirm.
* **If null (B5A2 ≈ B5):** A2 is a no-op. The discovery-
  bottleneck menu is 0-for-6 of 7 items at 1M (#1–#4 closed
  2026-09-24, #5 closed via A1 + A3, #6 closed via A2). Per
  paper 4, after #7 the right next move is a new substrate
  (ARCTraj, ARC-AGI-3).
* **If negative (B5A2 < B5):** A2 actively hurts — the
  shared credit averages across tasks in a way that's worse
  than no sharing. v2 would be per-task-only credit, or a
  different re-weight rule.