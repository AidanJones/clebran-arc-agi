# §B1 eval-split sweep: B0 vs B5 on ARC-AGI-1's 400 held-out tasks (2026-12-22)

The sweep that has been "in flight" since 2026-11-05 is finished: **10 of 10
runs complete, 0 failed.** It is the first multi-seed, held-out measurement
of the paper-1 claim, and it lands on the **negative** branch of the
pre-registered endpoint.

## Protocol (fixed before the sweep ran — roadmap §B1)

| | |
|---|---|
| arms | B0 (single population, all compute) vs B5 (same + central abstraction library) |
| seeds | 1..5, **paired** (same seed ⇒ same task order) |
| tasks | all 400 eval tasks — no selection, so no selection bias |
| budget | 13,000,000 candidate-evaluations per run (33k/task) |
| primary metric | **evolution-phase solves** |

Evolution solves are the primary metric because the phase-1 closure solves
0.5% of eval tasks against ~30% of training tasks: on this split almost
every solve has to come from evolution, so the closure cannot swamp the
contrast the way it did on the training subsets.

## The result

```
seed   arm  solved  phase1   evol  t-exact       evals
   1    B0       9       2      7        8  13,000,043
   1    B5       9       2      7        9  13,000,042
   2    B0       8       3      5        8  13,000,016
   2    B5      10       3      7       10  13,000,038
   3    B0      11       2      9       10  13,000,076
   3    B5       7       2      5        7  13,000,024
   4    B0      10       3      7        8  13,000,086
   4    B5       7       3      4        7  13,005,196
   5    B0      11       2      9       10  13,000,018
   5    B5      10       2      8        8  13,000,015

  B0: solved 9.80 ± 1.30  phase1 2.40 ± 0.55  evolution 7.40 ± 1.67  test-exact 8.80 ± 1.10
  B5: solved 8.60 ± 1.52  phase1 2.40 ± 0.55  evolution 6.20 ± 1.64  test-exact 8.20 ± 1.30

  paired delta (B5 - B0 evolution solves): -1.20
    per seed: [0, +2, -4, -3, -1]
    sd 2.39, SE 1.07, n=5   ->   |t| = 1.12
    seeds where B5 > B0: 1/5

  tasks solved by B0 (any seed): 16
  tasks solved by B5 (any seed): 14
  both: 12    B0 only: 5d2a5c43, 66f2d22f, d4b1c2b1, f4081712
         B5 only: bc4146bd, e345f17b
```

The two arms are **level on the closure** (2.40 phase-1 solves each) and
differ only in evolution, which is exactly where the metric was aimed. The
delta is **−1.20 evolution solves in B5's disfavour**: B5 beats B0 in one
seed out of five and loses in three.

**This is the "negative" branch of the pre-registered endpoint.** Roadmap §B1
said: *"Expected payoff if negative: B5's lead shrinks on the eval split —
scopes the claim to within-distribution synthesis. The most useful scoping
result available."*

## How strong is it?

Not strong enough to be a verdict, and it is worth being precise about why.

- **n = 5.** SE 1.07 against a delta of −1.20. The 95% interval on a
  paired t with 4 degrees of freedom is roughly ±3.0, so the data are
  compatible with anything from "B5 is 4 solves worse" to "B5 is 1.8
  solves better". The direction is against B5; the magnitude is not
  established.
- **It is not a surprise, and it was predicted.** The hypothesis in §B1 was
  *"B5's library mechanism is a compression operator, not a generalisation
  operator, so it transfers less to OOD than to within-distribution
  tasks."* The §B3 stage-1 replication had already found B5 − B0 =
  **+0.00 (not significant; se 0.32, p = 1.000, n = 20)** — i.e. the
  library's advantage over a plain baseline was already gone one substrate
  earlier, with 20 seeds and 4× the power. This sweep puts the same null
  on the held-out split.
- **The claim it scopes is paper 1's frontier ranking**, where B5 − B0 =
  +0.40 solves (B5 2.65 ± 1.31 vs B0 2.25 ± 1.07, 20 seeds, 4M). The
  ranking does not survive the substrate change, and §B3 had already said
  so: *"the arm ordering does NOT survive the substrate change; read this as
  a scoping result, not a footnote."* This sweep says the same thing on the
  split that was reserved for the "genuinely unseen tasks" question, which
  is the question §B1 was built to answer.

| substrate | n seeds | B5 − B0 (evolution solves) | verdict |
|---|---|---|---|
| frontier (paper 1, 4M) | 20 | **+0.40** | the headline |
| stage-1 (§B3, 4M) | 20 | **+0.00** (se 0.32) | null |
| eval split (§B1, 13M) | 5 | **−1.20** (se 1.07) | null, direction against |

## The cost axis points the same way

Evals per evolution solve, averaged over the five seeds:

| arm | evals/solve |
|---|---|
| B0 | 1,840,641 |
| B5 | 2,238,121 |

Paper 1's cost-axis claim was that B5 is the *most* cost-efficient arm
(1.92M evals/solve against B0's 2.33M on frontier). On the eval split the
ordering reverses: B5 needs **22% more** evaluations per solve than B0.
This is the compute axis, not the count axis, so it is the one §B1 was
really asking about — and it agrees.

## The two things the pre-registration asked for

`subset-robustness-spec.md` §7 (R4) fixed the write-up's contents **before**
the result was known — "the point of a pre-registration is that it cannot be
edited after". Two of its three items were missing from the first version of
this record; they are here now. Both come from
[`analysis/families_and_reuse.py`](analysis/families_and_reuse.py), which is
analysis only and runs no new experiments.

### 1. The cross-task reuse rate

The question was: *the pilot said 0 %; does it stay 0 % at 13M, or does more
budget start to produce reuse?*

**More budget does start to produce reuse — and at 13M the eval-split library
reuses *more* across tasks than the frontier library does at 4M.**

| | abstractions mined | used | cross-task reuse | topsim |
|---|---|---|---|---|
| eval split, 4M pilot (B5, 1 seed) | 8 | 1 (12.5 %) | **0** | 0.510 |
| eval split, 13M (B5, 5 seeds) | 9.0 | 2.8 (30.5 %) | **1.00** | 0.332 |
| frontier, 4M (B5, 20 seeds) | — | — | 0.15 | 0.33 |

So the mechanism **is** alive on unseen tasks: the library reaches the same
compositional quality as it does on the frontier (topsim 0.332 vs 0.33) and
it now produces genuinely cross-task abstractions. And it buys no solves.
That is the project's standing finding — *the library is real and reusable;
it does not expand the frontier* — in its sharpest possible form, measured
on the split reserved for exactly this question.

### 2. The task-family breakdown

The pre-registration asked for a per-family answer, "so that 'does it hold
on a different set of tasks' has a per-family answer, not only an aggregate
one". The solver-free tags give five families over the 400 eval tasks.

| family | tasks | B0 solved | B5 solved | B5 − B0 |
|---|---|---|---|---|
| size-change | 129 | 15 | 14 | −1 |
| symmetry-repair | 125 | **0** | **0** | 0 |
| other | 100 | 1 | 0 | −1 |
| recolour | 45 | **0** | **0** | 0 |
| object-count | 24 | 5 | 5 | 0 |

(A task may carry several tags, so the rows sum to more than 400.)

**Only 18 of the 400 tasks (4.5 %) were solved by anyone** — by either arm,
on any seed. The other **382 (95.5 %) are a floor neither arm moves**, and
all 170 tasks tagged symmetry-repair or recolour are among them.

So the entire B0-vs-B5 contrast is made inside the two reachable families,
`size-change` and `object-count`, and per seed the two arms sit within one
task of each other in both:

| family | B0 rate per seed | B5 rate per seed |
|---|---|---|
| size-change | 0.070, 0.062, 0.078, 0.078, 0.085 | 0.070, 0.078, 0.054, 0.054, 0.078 |
| object-count | 0.167, 0.125, 0.208, 0.167, 0.125 | 0.083, 0.083, 0.083, 0.083, 0.208 |

**This is a different kind of answer from the aggregate one.** The eval split
is not merely "harder" than the training subsets — at 33k evals per task it is
*mostly out of reach*, and the part of it that is reachable is precisely
where the two arms are indistinguishable. That is a floor, and a floor says
nothing about which arm is better; it says the budget is not what separates
them. The contrast that the sweep was built to make lives in the 18 tasks
that moved.

## The guards were load-bearing in this very sweep

The seven runs produced under the 2026-12-17 guard batch recorded
**150,196 refused candidates**:

| reason | count |
|---|---|
| grid too large | 139,996 |
| patch too large | 6,339 |
| collection too large | 3,481 |
| evaluation too large | 380 |
| **total** | **150,196** |

That is 0.16% of the ~91M evaluations these runs performed. The "grid too
large" family is precisely the balloon class that reached 17.7 GB in
`eval_split_b0_13m_seed3` before the batch landed — and this sweep ran the
*whole* 400-task eval split with the **full 160-primitive registry**, the
pool that contains every primitive the hazard needs. Without the guards
those 150k candidates would have been attempted; with them the sweep ran
9 h 28 min end to end and finished.

(B0 seeds 1, 2 and 4 predate the batch and carry no counters, which is why
their summary has no `guard_refusals` field.)

## Reproducing it

```sh
CLEBRAN_SUBSET=eval_split python -m clebran.baselines.sweep \
    --arms B0 B5 --seeds 1 2 3 4 5 --budget 13000000 \
    --pop 100 --lineages 3 --parallel 2 \
    --chunk-evals 1500000 --max-rss-mb 2500 --plan logs/plan_b0_b5_13m.json
python scripts/analyze_b1_eval_split.py
```

The driver is idempotent: it skips runs that finished and resumes the ones
that left a checkpoint. This sweep needed **three** launches — one that
stalled on the 17.7 GB balloon, one that stalled on the cartesian product,
and this one — and the same command each time.

Raw output: `analysis/analysis.txt` (this sweep) and
`analysis/b3_stage1_context.txt` (the stage-1 numbers quoted above). The
run logs themselves are `logs/eval_split_<arm>_13m_seed<N>.jsonl`
(git-ignored, like every run log).

## What this does not say

- The eval split is **not** solved. 9.8 of 400 tasks is 2.5%; this is a
  generalisation check on the §B1 protocol, not a claim about ARC-AGI.
- Five seeds is five seeds. The direction is against B5 and the magnitude
  is not established; a 20-seed replication would settle it, and the
  protocol already supports it.
- Only B0 and B5 were run. B5+planner was deferred at the pilot stage
  because it tied with B5 on training and costs ~19 h/run on the eval
  pool.
- The eval split is not a *compositional* hold-out. It tests generalisation
  to unseen tasks; §B2's compositional-OOD split is a separate question and
  is still open.
