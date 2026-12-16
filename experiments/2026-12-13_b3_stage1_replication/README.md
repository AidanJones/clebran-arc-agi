# B3 — paper 1's eight-arm ranking, replicated on the stage-1 subset

**Roadmap §B3.** Design: [`subset-robustness-spec.md`](../../subset-robustness-spec.md)
§R1. Driver: [`scripts/run_b3_stage1_replication.ps1`](../../scripts/run_b3_stage1_replication.ps1).
Analysis: [`scripts/analyze_b3_stage1.py`](../../scripts/analyze_b3_stage1.py).

**Status (2026-12-16):** harness built and validated; the sweep is
**running** — 8 arms × 20 seeds × 4M evals, 3 workers, alongside the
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
