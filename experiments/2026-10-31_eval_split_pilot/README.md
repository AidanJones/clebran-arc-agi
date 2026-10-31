# Eval-split pilot — B5 on all 400 ARC-AGI-1 evaluation tasks (roadmap B1)

**Date:** 2026-10-31 · **Arm:** B5 · **Seed:** 1 · **Budget:** 4,000,000
candidate-evaluations · **Subset:** all 400 eval-split tasks
(`data/eval_split.json`) · **Pool:** full registry (160 primitives)

This is the diagnostic pilot for roadmap §B1 — not a headline result. It
answers one question before committing days of compute: *does the rig
have anything to do on the eval split at a feasible budget?*

## Results

| | |
|---|---|
| solved | **5 / 400** (1.25%), all 5 test-exact |
| — by phase-1 closure | 2 (`60c09cac`, `68b67ca3`) |
| — by evolution | 3 (`0c786b71`, `833dafe3`, `be03b35f`) |
| mean solution length | 3.4 |
| evals | 4,001,117 in 3,718 s → **1,076 evals/s** |
| library | 8 abstractions mined, 1 used (12.5%), **0 reused across tasks**, 0 received |
| primitive use | 55 distinct primitives; dominated by `branch` (150), `replace` (105) |

## What it says

**1. The eval split is far deeper than any training subset.** The
phase-1 closure — the deterministic depth-≤2 enumeration plus constant
sweeps — solved **2 of 400 (0.5%)**. On the training subsets the
closure closes roughly 30% (the D1 bucket: 10/30 on the stage-1 set).
So on the eval split nearly every solve has to come from evolution.

**2. The floor is not zero.** Evolution solved three unseen tasks at
only ~7.4k evals/task of evolution compute (2.97M evals after seeding).
There is a contested frontier here, and the rig can reach it — which is
exactly the regime the training split lacked at its 1M budget, where
the Stage-4 verdict found "no contested frontier" and every arm tied
on closure hits.

**3. This makes the B0-vs-B5 contrast *cleaner* here than on training.**
On the training stage-1 subset the arms were compared on a mix of free
closure solves and evolution solves, and the free solves swamped the
contrast. On the eval split ~99.5% of the signal is evolution, so the
comparison is between *evolution with the library* and *evolution without
it* — the mechanism's own question, with almost no contamination.

**4. Seeding is a real fixed cost.** Closing all 400 tasks took
1,032,669 evaluations (26% of a 4M budget) and ~790 s; each later epoch
costs ~150k evals (~140 s). Seeding scales with the subset, so a
100-task subsample spends ~258k evals seeding instead.

**5. The library did not transfer — yet.** 8 abstractions were mined and
only 1 was used, with **zero** cross-task reuse. On the training
frontier, B5's library showed 15% cross-task reuse and the README calls
it "real and reusable". This is n=1 seed, so it is anecdotal, but it is
the mechanism's own health check, and it is the thing to watch in the
real sweep: if the library cannot transfer on unseen tasks, the §B1
answer is about the *mechanism*, not about the task distribution.

## Honest scope

- One arm, one seed, the cheapest budget. Nothing here is a
  statistical claim; it is a feasibility and floor check.
- The eval split has no depth buckets — no reference solver exists for
  any eval task — so its difficulty mix is unknown and uncontrolled.
  These 5 solves are not a "depth band" claim.
- The 160-primitive pool is the leak-free choice for a split with no
  reference solvers, but it is ~2.5× more expensive per evaluation than
  the training pool (1,076 evals/s here vs ~2,700 on training).

## Cost model (measured, for planning)

wall-clock ≈ 790 s + (budget − 1.03M) / 1,076 evals/s, B5 on 400 tasks.

| budget | per task | seeding share | wall-clock/run |
|---|---|---|---|
| 4M | 10k | 26% | 1.0 h *(measured)* |
| 13M | 33k | 8% | ~3.4 h |
| 53M | 133k | 2% | ~13.7 h |

## Next

Run B0 + B5 at 13M evals/run (33k evals/task), 5 seeds, all 400 tasks.
At the pilot's solve rate that is ~12 evolution solves per seed for B5
against far fewer for B0 (on training, B5 solved 5.5× B0's count at
4M) — enough to separate the arms, at ~3.4 h per run. The pilot log is
`logs/eval_split_b5_4m_seed1.jsonl`.
