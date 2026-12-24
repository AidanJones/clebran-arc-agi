# B3 — paper 1's eight-arm ranking, replicated on the stage-1 subset

**Roadmap §B3.** Design: [`subset-robustness-spec.md`](../../subset-robustness-spec.md)
§R1. Driver: [`scripts/run_b3_stage1_replication.ps1`](../../scripts/run_b3_stage1_replication.ps1).
Analysis: [`scripts/analyze_b3_stage1.py`](../../scripts/analyze_b3_stage1.py).

**Status (2026-12-19): complete — 160 of 160 runs, 0 failed.** The sweep
below was launched on 2026-12-16 and finished on 2026-12-19; the results are in
[*Results*](#results) below and in STATUS.md §N and §U.

**Status (2026-12-16, historical):** harness built and validated; the sweep
was **running** — 8 arms × 20 seeds × 4M evals, 3 workers, alongside the
eval-split sweep (roadmap §B1). No results yet.

The sweep was originally queued to start only when the eval-split sweep
finished. It was started early because the measured throughput of the
eval-split sweep (1,164 evals/s) put it about a day away rather than the
2–4 days previously estimated, so the two now run concurrently on an
8-core box. The compute unit is candidate-evaluations, never wall-clock,
and the arms seed deterministically, so running them together changes
only when things finish, not what they find.

It was interrupted by a machine restart on 2026-12-16 and resumed from
its checkpoints; the sweep driver is idempotent, so it picks each run up
at the epoch it reached rather than restarting it. The interpreter's
pre-call guards do not fire on stage-1 (the largest patch stage-1 hands
to a guarded primitive is 900 cells, a whole grid), so the restart
changed nothing about what the arms would find.

---

## The question

Does paper 1's verdict — *a single learner with a growing central library
(B5) beats every divergent lineage that communicates* — hold on **stage-1**?

## Why it is not a formality

Paper 1's headline ranking was measured on **frontier**. Papers 3, 4 and 5 ran
on **stage-1** while their text says "frontier" (STATUS.md §M). Those are not
two labels for the same substrate:

| | stage-1 | frontier |
|---|---|---|
| depth buckets | 10 D1 + 15 D2 + 5 D3 | 25 D2 + 5 D3 |
| primitive pool | 69 | 68 |
| phase-1 closure | ~30 % of tasks (the D1 bucket) | none |
| measured by | papers 3, 4, 5 (text says "frontier") | paper 1's headline |

Frontier is stage-1 **with the D1 bucket removed**, so the free-closure
fraction moves by ~33 percentage points. That is why the B5-vs-B6 contrast is
cleaner on frontier (no free closure swamping the evolution-phase signal) and
why the training subsets are where the "no contested frontier" problem of the
1M Stage-4 verdict lives.

So this is not a re-label. It is the same question on the other half of the
project's evidence.

## Setup

- **Arms:** the full paper-1 table, unchanged — **B0, B1, B2, B6, B7, B8, B9,
  B5** (B0/B1/B2/B6/B7 recovered-primitive sweep, B8/B9 curriculum-payload
  arms, B5 the central library).
- **Budget:** 4M candidate-evaluations per run, **n = 20 seeds**, paired by
  seed. 4M is the headline budget; 1M is known to be in the "no contested
  frontier" regime for training subsets and would be uninformative.
- **Compute unit:** candidate-evaluations, never wall-clock; the run's eval
  spread is audited and reported by the analysis script.
- **Runs as bounded-memory chunks** (1.5M evals per chunk, fresh process per
  chunk, 2.5 GB RSS ceiling) and **4 parallel workers** with dynamic
  dispatch, exactly like the eval-split sweep.
- **Subset:** `data/stage1_replication_subset.json` — see below.

## The subset, and why it is duplicated

stage-1 is the **default** subset, so `run_prefix()` returns `""` and the
logs would be named `b5_4m_seed<N>.jsonl`. That would **overwrite**
`logs/b5_4m_seed6..20.jsonl` — the 15 frozen stage-1 B5-4M logs that

- define the **hard15 subset** ("15 tasks B5-4M never solved"), and
- are the **matched-compute reference** for the #3 task-subset
  specialisation experiment (`experiments/2026-09-22_task_subset_specialization/`).

Overwriting them would destroy frozen evidence, so this experiment uses
`data/stage1_replication_subset.json`: a **byte-identical copy** of
`data/stage1_subset.json` under a distinct name. Same 30 tasks, same
69-primitive pool (verified), and the logs take their own
`stage1_replication_` prefix:

```
logs/stage1_replication_b5_4m_seed1.jsonl   ...   stage1_replication_b5_4m_seed20.jsonl
```

`scripts/subset_provenance_audit.py` reports the new manifest's fingerprint
(pool 69 → stage-1), so the replication is recorded as stage-1, not as a
mystery third substrate.

## Pre-registered readings

Written before the runs, so they cannot be edited afterwards.

| outcome | reading |
|---|---|
| B5 − B6 significant on **both** subsets | the verdict is **substrate-robust**; the §M provenance gap becomes moot |
| significant on frontier, **null on stage-1** | the verdict is **closure-dependent** — the library wins where the frontier is contested. This *reframes* paper 1's headline ("the library wins where the frontier is contested") and must be reported as such, not as a footnote |
| null on both | the paper-1 headline does not survive replication; treat it as a correction |
| arm ordering flips | a boundary case: the library's advantage is not uniform across substrates |

**Endpoint:** evolution-phase solves (paper 1's headline metric) **and** the
cost axis (evals per solve), both reported. Acquisition cost is the primary
metric per roadmap §9, and the analysis prints the frontier values side by
side with the stage-1 ones, because the question is whether the *ordering*
survives.

**Power:** the measured se of the frontier comparisons is 0.32–0.34 at n = 20,
so the rig resolves ≈ 0.65 solves at 2 se. If the stage-1 effect is smaller
than that, the result is a *scoping* result, not a null in the strong sense.

## Analysis

```powershell
python scripts/analyze_b3_stage1.py `
  --out experiments\2026-12-13_b3_stage1_replication\analysis.txt
```

The analysis script was **validated against the frozen frontier data before
use**: pointed at `logs/frontier_<arm>_seed*.jsonl` it reproduces paper 1's
published table exactly — B0 2.25 ± 1.07, B1 1.45 ± 0.94, B2 1.60 ± 0.99,
B6 1.80 ± 1.06, B7 1.85 ± 1.04 — and all four of paper 1's contrasts
(B6−B1 +0.35, B6−B2 +0.20, B6−B7 −0.05, B2−B1 +0.15). The script uses
**paired-by-seed** differences, which paper 1 did not; the paired se is
equal or smaller (e.g. B6−B7: 0.09 paired vs 0.33 unpaired), so the
replication is if anything more sensitive.

## Results

**160 of 160 runs complete, 0 failed** (8 arms × 20 seeds). Full output:
[`analysis.txt`](analysis.txt).

| arm | n | solved/30 | evo-solved | test-exact | reuse | evals/solve |
|---|---|---|---|---|---|---|
| B0 | 20 | 12.60 ± 0.82 | 4.80 ± 0.95 | 11.90 ± 0.64 | — | 318,792 ± 21,415 |
| B1 | 20 | 12.50 ± 1.19 | 4.10 ± 1.25 | 11.95 ± 1.05 | 0.00 ± 0.00 | 322,916 ± 32,157 |
| B2 | 20 | 12.30 ± 0.98 | 3.90 ± 1.45 | 11.85 ± 0.81 | 0.15 ± 0.08 | 327,286 ± 27,174 |
| B6 | 20 | 11.75 ± 1.29 | 3.20 ± 1.36 | 11.55 ± 1.19 | 0.24 ± 0.06 | 344,205 ± 35,958 |
| B7 | 20 | 12.20 ± 1.54 | 3.65 ± 1.93 | 11.75 ± 1.33 | 0.28 ± 0.06 | 332,660 ± 39,992 |
| B8 | 20 | 12.00 ± 1.08 | 3.60 ± 1.19 | 11.70 ± 1.03 | 0.00 ± 0.00 | 335,882 ± 29,913 |
| B9 | 20 | 11.70 ± 0.86 | 3.30 ± 1.17 | 11.60 ± 0.75 | 0.00 ± 0.00 | 343,673 ± 25,434 |
| B5 | 20 | 12.60 ± 1.27 | 4.80 ± 1.24 | 12.10 ± 0.79 | — | 320,513 ± 31,364 |

Compute audit: eval spread **0.01 %** (PASS ≤ 1 %).

**Paired-by-seed contrasts (evolution solves).**

| contrast | value | reading |
|---|---|---|
| **B5 − B6** | **+1.60** (se 0.43, p = 0.000) | the central library beats the recovered-primitive channel — **the headline**, and it survives |
| B5 − B0 | +0.00 (se 0.32, p = 1.000) | the central library does **not** beat the single agent without a library |
| B6 − B1 | −0.90 (se 0.35, p = 0.011) | recovered-primitive transfer helps |
| B6 − B2 | −0.70 (se 0.31, p = 0.023) | recovered beats given-primitive transfer |
| B6 − B7 | −0.45 (se 0.31, p = 0.149) | the constraint does not matter for a discovered vocabulary (H3) |
| B2 − B1 | −0.20 (se 0.30, p = 0.499) | given-primitive transfer does not help (H2) |

**Stage-1 vs frontier.**

| arm | stage-1 evo-solved | frontier evo-solved | Δ |
|---|---|---|---|
| B0 | 4.80 ± 0.95 | 2.25 ± 1.07 | +2.55 |
| B1 | 4.10 ± 1.25 | 1.45 ± 0.94 | +2.65 |
| B2 | 3.90 ± 1.45 | 1.60 ± 0.99 | +2.30 |
| B6 | 3.20 ± 1.36 | 1.80 ± 1.06 | +1.40 |
| B7 | 3.65 ± 1.93 | 1.85 ± 1.04 | +1.80 |
| B8 | 3.60 ± 1.19 | 1.60 ± 0.75 | +2.00 |
| B9 | 3.30 ± 1.17 | 1.65 ± 0.75 | +1.65 |
| B5 | 4.80 ± 1.24 | 2.65 ± 1.31 | +2.15 |

stage-1 order (best first): **B0 > B5 > B1 > B2 > B7 > B8 > B9 > B6**
frontier order (paper 1): **B5 > B0 > B7 > B6 > B9 > B8 > B2 > B1**

**Ordering preserved: NO.**

### Which pre-registered reading this lands on

Two of the four rows apply, and they apply to two different claims.

1. **B5 − B6 is significant on both subsets** (+0.85 on frontier, +1.60 on
   stage-1). That is the first row: *the verdict is **substrate-robust**; the
   §M provenance gap becomes moot.* The headline's one significant comparison
   — the central library beats the recovered-primitive channel — is the one
   that replicates. **The provenance question in STATUS §M is therefore
   settled: it does not matter which of the two subsets papers 3–5 ran on.**
2. **B5 − B0 is null on both** (+0.40 ns on frontier, +0.00 ns on stage-1),
   and the arm ordering flips (B0 > B5 on stage-1, B5 > B0 on frontier). That
   is the third and fourth rows: *the paper-1 headline does not survive
   replication; treat it as a correction* and *the library's advantage is
   not uniform across substrates*. **The ranking "B5 beats everything",
   including B0, does not replicate.** Only the B5-vs-B6 part does.

**The cost axis flips with it.** The pre-registration made evals-per-solve a
co-endpoint, and it is reported above: on stage-1 **B0 is nominally the
cheapest arm** (318,792 evals/solve) and B5 is 320,513 — a 0.5 % tie, where
on frontier B5 was **1.2× cheaper** than B0. The cost advantage does not
survive the substrate change either.

**What this is.** A scoping result, exactly as the pre-registration says it
should be read ("read this as a scoping result, not a footnote"). The
mechanism is real: the central library beats the recovered-primitive channel
on every substrate, and it builds a better vocabulary (topsim 0.33 against
0.14–0.15). What does not survive is the claim that the library beats a
single agent with no library at all — on stage-1 it ties, and on the held-out
eval split (roadmap §B1) it loses.

## Reproducing

```powershell
# waits for the eval-split sweep, then runs the sweep (4 workers)
powershell -ExecutionPolicy Bypass -File scripts\run_b3_stage1_replication.ps1

# or directly, with the subset exported
$env:CLEBRAN_SUBSET = "stage1_replication_subset"
python -m clebran.baselines.sweep --arms B0 B1 B2 B6 B7 B8 B9 B5 `
  --seeds 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 `
  --budget 4000000 --pop 100 --lineages 3 --parallel 4 `
  --chunk-evals 1500000 --max-rss-mb 2500 --plan logs\plan_b3_stage1_4m.json
```

The sweep is restartable: re-running the same command resumes each run from
its checkpoint (`python -m clebran.baselines.recover status --plan
logs\plan_b3_stage1_4m.json` reports what is left).

## Honest scope

- n = 20 seeds is the project's floor for an inferential claim, **not** a
  guarantee of one. Going 8 → 20 seeds on the frontier *shrank* the effects
  (B6−B1 +0.38 → +0.35; B6−B2 +0.50 → +0.20). More seeds do not rescue a
  small effect.
- The stage-1 B5-4M baseline already exists for 15 seeds (`b5_4m_seed6..20`);
  this replication runs 20 fresh seeds under a distinct prefix rather than
  reusing them, so that all eight arms are produced by one driver with one
  audit.
- This experiment says nothing about *harder* tasks; that is §B4 (difficulty
  bands), and it is a separate question from a different substrate.
- The eval-split sweep (roadmap §B1) is the third leg: it asks whether the
  verdict holds on 400 genuinely unseen tasks, where ~99.5 % of a solve is
  an evolution solve and the library's cross-task reuse is currently 0 %.
  **That sweep has since finished (2026-12-22)** and lands on the same
  scoping verdict: B5 − B0 = −1.20 (ns) on evolution solves, with B5 needing
  22 % *more* evals per solve than B0. See
  [`2026-12-22_eval_split_sweep/`](../2026-12-22_eval_split_sweep/README.md).
  (The cross-task reuse figure also moved: at 13M the eval-split library
  reuses 1.00 abstractions across tasks per seed, against 0 in the 4M pilot —
  the mechanism is alive on unseen tasks, it just buys no solves.)
