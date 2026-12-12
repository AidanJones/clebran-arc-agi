# Open-world adaptation on ARC — injection class 1 (primitive-semantics permutation)

**Date:** 2026-12-08 · **Rig:** `clebran-arc-agi` · **Spec:**
[`open-world-learning-spec.md`](../../open-world-learning-spec.md) (roadmap
Strand E, §E1–§E3) · **Budget:** 1M candidate-evaluations × 5 seeds × 5 arms

This is the first executed experiment of the open-world strand: what
happens to a program-synthesis agent when the *meaning of the world's
primitives changes* partway through its run, and whether the agent can
notice, work out what happened, and adapt without relearning.

> **Provenance note (2026-12-09).** These runs used the **stage-1** subset,
> not the frontier subset. The run logs record `pool_size: 69` — the
> stage-1 solver-derived pool; the frontier pool is 68 — and all ten tasks
> the null arm solves at 1M are stage-1 tasks, only one of which appears in
> `data/frontier_subset.json`. The rig reads the active subset from
> `CLEBRAN_SUBSET`, and `run_owl`'s `subset=` argument is not wired to it,
> so a sweep that does not export the variable runs on the default stage-1
> subset. Every occurrence of "frontier" below should therefore be read as
> "stage-1". Nothing else changes: the arms, the permutation, the gates and
> every number are as recorded.
>
> The same fingerprint that settles this is reproducible:
> `uv run python scripts/subset_provenance_audit.py` prints the pool size of
> each subset (stage-1 = 69, current frontier = 68, the pre-reweight frontier
> = 89) and the pool size recorded in every frozen log's `start` record. The
> Stage-0 gates are stage-1 too: all 15 task ids they report as affected are
> stage-1 tasks, only 3 of which appear in `data/frontier_subset.json`.

---

## The question

The discovery-bottleneck menu (paper 4) established that no mechanism
inside the current DSL, interpreter or fitness expands B5's reach at 1M.
One capability it never measured is whether the learner can notice that
**its model of how the world works has stopped holding** — the
open-world-learning literature's subject, and a different question from
#4's (novelty as a *reward* rather than novelty *detected*).

The experiment breaks the world on purpose and prices the recovery.

## The world change

**Class 1 — primitive-semantics permutation.** The DSL's primitives are
grouped by type signature; within each group of ≥ 2 members, a random
permutation is drawn (per seed) and installed at an unannounced point in
the run: from the switch onward, the name `n` performs the implementation
`perm[n]` used to perform.

Two properties make this the right injection, and both are checked
*before* any learning runs:

- **Nothing becomes unsolvable.** The permutation is a bijection *within
  each signature class*, so relabelling a reference solver's primitives by
  `perm⁻¹` gives a program that still solves the task under the new
  semantics. The experiment measures adaptation, not solvability.
- **Nothing is invisible.** Permutations that swap behaviourally
  indistinguishable primitives are rejected, so every changed primitive is
  distinguishable on the task grids.

Concretely, on seed 1 the permutation re-maps 16 of the 69 pool
primitives (`rot180 ↔ rot270 ↔ bottomhalf`, the four mirrors, the
`hconcat/vconcat`, `hfrontier/vfrontier`, `first/last/mostcommon`
triple, `replace/switch`, …), and 15 of the 30 frontier tasks (50 %) have
a reference solution that uses at least one changed primitive.

## The arms

| arm | detects? | adapts by | what it isolates |
|---|---|---|---|
| **B5** | no | — | the incumbent: its stored solutions break and it never notices |
| **B5DET** | yes | re-learn | noticing without understanding: un-solve the broken tasks and evolve them again |
| **B5R** | yes | local repair | patching each artifact against its own witness, with no global constraint |
| **B5C** | yes | joint context | inferring **one** global relabeling that explains every artifact at once |
| **B5NULL** | yes | — | the validity control: the same schedule, no world change |

Both adapting arms search the same space (relabelings of the same
positions) and are charged the same currency (candidate-evaluations).
They differ only in whether the repaired model has to be *coherent*.

## One world, five policies

**The arms must face the same world.** With the same seed, every arm runs
a bit-identical pre-switch phase: the same lineage, the same stored
programs, the same switch point, the same damage. The only thing that
differs is what each arm does *after* the change. This is what makes the
evals-to-recover comparison a comparison between adaptation policies
rather than between amounts of damage.

Two defects in the first revision of the harness broke this, and both are
now regression-tested:

* **The world leaked between runs.** The injection swaps the interpreter's
  module-level registry and was never uninstalled, so a reused sweep worker
  began its next job with the previous job's permuted world installed.
  Fixed by `injection.restore_world()`, called before and after every run.
* **The detector perturbed the shared pre-switch phase.** Polling costs one
  candidate-evaluation, which shifted every later draw. Fixed by polling
  only after the switch.

The first sweep is kept, with the diagnostics that found it, in
[`discarded_first_sweep/`](discarded_first_sweep/). It is not evidence for
anything.

## Measurement

- **The solve rate that counts is the *verified* one.** For each task the
  lineage claims to have solved, the stored solution is re-run on the
  task's demonstration pairs and counted only if it still reproduces them.
  Bookkeeping is not truth: under a changed world `pop.solved` stays set
  while the program behind it is broken, so an arm that never notices
  would otherwise look perfect. Verification runs on a separate evaluator
  and never feeds back into the agent's decisions.
- **Detection is nearly free here** (a stored program that stops
  reproducing its own witness is direct evidence), so the primary
  endpoint is **evals-to-recover**, not detection.
- **Measures:** SAIL-ON's (Pinto et al. 2022) — CDT, IDN, FP%, NRP,
  ANRP, OTPI — instantiated on candidate-evaluations, plus the
  repo-native endpoints (evals-to-detect, evals-to-recover, adaptation
  tax, and the recognition-conditional split).

## Stage 0 — the validity gates

`analysis/stage0_gates.json`. Run before the sweep; a failed gate makes
the experiment **void, not null**.

| gate | requirement | result (5 seeds) |
|---|---|---|
| **G1 solvability** | every task still solvable under the change | ✅ 30/30 tasks, 0 failures, all seeds |
| **G2 observability** | every changed primitive is distinguishable | ✅ 0 invisible, all seeds |
| **G3 non-triviality** | the change touches a real share of the work | ✅ 15/30 tasks (50 %), all seeds |
| **G4 inertness** | the schedule-only control changes nothing observable | ✅ 388 checks, **0 detections**, no collapse |

A fifth measurement, added after the first sweep showed the arms' damage
was inconsistent, is **exposure**: how many of the agent's *own* pre-switch
stored programs the change actually broke. G3 measures the change against
the *reference* solvers (the right thing to check before any learning
runs); exposure measures it against the programs the agent actually found,
which is what the adaptation has to repair. See `analysis/exposure.py`.

## Results

`analysis/analysis.txt` (generated by `analyze_open_world.py`) holds the
full tables; headline numbers are in `paper.md` §5.

| arm | claimed | **verified** | detect | **evals-to-recover** | adaptation tax | NRP | restored |
|---|---|---|---|---|---|---|---|
| **B5** (incumbent) | 10.20 | **6.60** | 0 / 5 | *censored* (≥ 428,043) | *censored* | 0.68 | 0.0 |
| **B5DET** (re-learn) | 10.00 | **6.40** | 5 / 5 (230) | *censored* (≥ 427,966) | *censored* | 0.65 | 0.0 |
| **B5R** (local repair) | 10.40 | **10.40** | 5 / 5 (230) | **315 ± 125** | 390 ± 125 | **1.07** | 13.0 / 13.0 |
| **B5C** (joint context) | 10.40 | **10.20** | 5 / 5 (230) | **667 ± 181** | 1095 ± 288 | 1.05 | 12.6 / 13.0 |
| **B5NULL** (control) | 10.40 | 10.40 | 0 / 5 | 96 | 96 | 1.06 | 0.0 |

- The arms are **paired to the evaluation**: for every seed, all five
  switched at the same evaluation, on the same verified task set, with the
  same changed primitives, and took the same damage (20 of the 49
  pre-change verified tasks broke, in 5 of 5 runs of every injecting arm,
  0 of 5 of the null control). The pairing check is in
  `analysis/analysis.txt`.
- The null control made **18,667 checks with 0 detections**, so the
  detection latency is a measurement and not a formality.
- Adaptation by inference is **≥ 1,358× cheaper** than cold re-learning
  (and than doing nothing), against a pre-registered threshold of 5×.
- The context arm's inferred relabeling is **correct in 16 of 16 entries**
  across the five seeds (`analysis/context_check.txt`), so the context
  hypothesis closes null on *price* rather than on identifiability.

## Frozen data

- `analysis/stage0_gates.json` — the Stage-0 gate output.
- `analysis/analysis.txt` — the generated analysis tables.
- `analysis/sweep_summary.json` — the per-run summaries.
- `analysis/exposure.py`, `analysis/exposure.txt` — the per-run exposure
  analysis: how many of the agent's own pre-switch stored programs the
  change actually broke.
- `analysis/context_check.py`, `analysis/context_check.txt` — the inferred
  context against the true inverse of the injected permutation.
- `analysis/trajectory_diff.py` — the diagnostic that finds where two
  arms' trajectories part company.
- `discarded_first_sweep/` — the invalid first sweep, kept for the record
  (sweep summaries, stdout and a note on how the defects were found; its raw
  per-run JSONL is local-only, like every other raw log here).
- `../../logs/owl_<arm>_1000000_seed<N>.jsonl` — the raw per-run logs
  (epoch ticks, switch, detection, adaptation events, summary).

## Reproducing

```sh
uv run python -m clebran.open_world.gates --seeds 1 2 3 4 5 --budget 200000 \
    --out experiments/2026-12-08_owl_class1_1m/analysis/stage0_gates.json

uv run python -m clebran.open_world.sweep \
    --arms B5 B5DET B5R B5C B5NULL --seeds 1 2 3 4 5 --budget 1000000 --workers 5

uv run python analyze_open_world.py --budget 1000000
```

Tests: `uv run python -m pytest tests/test_open_world.py`

## Caveats

1. **Injected novelty is not discovered novelty.** The evaluator schedules
   the change; the agent is told nothing, but the *class* of change is
   the evaluator's. The claim is "detects and adapts to an unannounced
   change of a known class".
2. **The injection is a bijection and is invertible.** A primitive that
   stops working, or a rule that disappears, is strictly harder and
   untested.
3. **No safety claim.** ARC has no cost-of-error asymmetry; "safety cost
   during adaptation" is mapped to wasted compute.
4. **No perceptual novelty.** ARC has no sensorimotor channel to degrade.
   It *does* have situational perception (recognising what kind of task
   this is), which the recognition-conditional split measures.
5. **This is not a discovery mechanism.** Nothing here claims to expand
   B5's reach on the frontier, and the discovery-bottleneck tally is
   unaffected.
