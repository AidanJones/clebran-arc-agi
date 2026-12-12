# Reproducing the evidence — Paper 5 (open-world adaptation)

Every quantitative claim in `paper.md` is regenerable from the commands below.
All arms are **matched compute** — 1M candidate-evaluations per seed, 5 seeds
each — on the same 30-task ARC-AGI-1 **stage-1** subset (10 D1 + 15 D2 + 5 D3,
69-primitive pool). The primary metric is the **verified** solve rate: for each
task the lineage claims to have solved, the stored solution is re-run on the
task's demonstration pairs and counted only if it still reproduces them.

> **Provenance (2026-12-09).** The frozen runs used the **default stage-1**
> subset, not the frontier subset. The rig reads the active subset from the
> `CLEBRAN_SUBSET` environment variable, `run_owl`'s `subset=` argument is not
> wired to it, and the sweep did not export the variable. Evidence: every
> `start` record in `logs/owl_*.jsonl` records `pool_size: 69` (stage-1's pool;
> the frontier pool is 68), and all 15 task ids the Stage-0 gates report as
> affected by the change are stage-1 tasks, only 3 of which appear in
> `data/frontier_subset.json`. Reproduce with the commands **as written below**
> — do not export `CLEBRAN_SUBSET`, or you will run a different substrate.
> `uv run python scripts/subset_provenance_audit.py` prints the pool fingerprint
> of each subset and of every frozen log.

The experiment is injection **class 1** (a permutation of primitive
semantics) only. Classes 2 and 3 are separate experiments and are *not*
pooled with this one; see [`open-world-learning-spec.md`](../../open-world-learning-spec.md)
§4.2–§4.4. Injection class 2 (task arrival) has since been run as its own
experiment — [`experiments/2026-12-09_owl_class2_1m/`](../../experiments/2026-12-09_owl_class2_1m/) —
with `--novelty-class 2`; its numbers are not pooled with the ones here.

| arm | detects? | adapts by | role |
|---|---|---|---|
| `B5` | no | — | the incumbent (floor) |
| `B5DET` | yes | re-learn | noticing without understanding |
| `B5R` | yes | local repair | witness-bound repair, no global constraint |
| `B5C` | yes | joint context | one global relabeling `σ` shared by all artifacts |
| `B5NULL` | yes | — | the schedule-only control (false-positive floor) |

## 0. Environment

```sh
sh scripts/fetch_third_party.sh        # michaelhodel/arc-dsl + fchollet/ARC-AGI
uv sync
uv run python -m pytest tests/test_open_world.py
```

## 1. The task subset (30 tasks, stage-1)

```sh
uv run python -m clebran.subset            # data/stage1_subset.json (10 D1 / 15 D2 / 5 D3)
```

The 30-task stage-1 subset is the substrate for every headline number in this
paper, and it is the rig's **default**: leave `CLEBRAN_SUBSET` unset. Exporting
`CLEBRAN_SUBSET=frontier_subset` selects a different 30-task subset (25 D2 +
5 D3, 68-primitive pool) and will not reproduce the numbers below.

## 2. Stage 0 — the validity gates (run *before* any learning)

```sh
uv run python -m clebran.open_world.gates --seeds 1 2 3 4 5 --budget 200000 \
    --out experiments/2026-12-08_owl_class1_1m/analysis/stage0_gates.json
```

| gate | requirement | expected |
|---|---|---|
| G1 solvability | every subset task still solvable under the change | 30/30, 0 failures |
| G2 observability | every changed primitive distinguishable on the task grids | 0 invisible |
| G3 non-triviality | the change touches a real share of the work | ≥ 30 % of tasks |
| G4 inertness | the schedule-only control changes nothing observable | 0 detections |

**A failed G4 makes the experiment void, not null.** The gates ran before the
sweep and all passed (`analysis/stage0_gates.json`).

## 3. The sweep

```sh
uv run python -m clebran.open_world.sweep \
    --arms B5 B5DET B5R B5C B5NULL --seeds 1 2 3 4 5 --budget 1000000 --workers 5
```

This writes one JSONL per run to `logs/owl_<arm>_1000000_seed<N>.jsonl` and a
per-run summary table to `logs/owl_sweep_1000000.json`. The parallel workers
change wall-clock only; the compute unit inside each run is the
candidate-evaluation, so no arm's budget varies with the number of workers.

**Do not pass `--subset` to reproduce these numbers.** The frozen sweep ran
with `CLEBRAN_SUBSET` unset, i.e. on stage-1; the driver's `--subset` flag
(which sets that variable) was added later, when the class-2 experiment needed
to run both subsets side by side. Passing `--subset frontier_subset` gives the
68-primitive frontier substrate and different numbers.

A single arm can also be run on its own:

```sh
uv run python -m clebran.open_world.arm --arm B5C --seed 1 --budget 1000000
```

## 4. Aggregation

```sh
uv run python analyze_open_world.py --budget 1000000
```

The script reads the frozen run logs and prints every table in `paper.md`:
the headline arm table, the detection table (CDT / IDN / FP%), the
recognition-conditional split, the paired comparisons, and the per-arm
mechanism detail. The script is deterministic; running it on the same frozen
logs reproduces the same tables byte-for-byte.

## 5. Building this paper

```sh
uv run python papers/build_pdf.py papers/05-open-world
```

## Frozen data

The frozen log files are the **ground truth**; `analyze_open_world.py` is a
thin wrapper over the log format, and any change to it is a paper-level edit,
not a re-run of the sweep.

* `experiments/2026-12-08_owl_class1_1m/analysis/stage0_gates.json` — the
  Stage-0 gate output (including the exact permutation drawn per seed).
* `experiments/2026-12-08_owl_class1_1m/analysis/analysis.txt` — the
  generated analysis tables.
* `experiments/2026-12-08_owl_class1_1m/analysis/sweep_summary.json` — the
  per-run summaries.
* `logs/owl_<arm>_1000000_seed<N>.jsonl` — the raw per-run logs (start,
  epoch ticks, switch, detection, adaptation, summary). `logs/` is
  gitignored, so these are **local-only**: they are the ground truth for the
  analysis but are not versioned. The `start` record's `pool_size` is what
  identifies the substrate a run used.

## Implementation notes

The open-world harness is `clebran/open_world/`:

| module | what it holds |
|---|---|
| `injection.py` | signature grouping, behavioural classes, the permutation draw, and the install/uninstall of the changed semantics |
| `detect.py` | the detector: re-runs stored solutions, one candidate-evaluation per check (class 1); `ArrivalDetector` for class 2, plus the reported-only `SolveRateDropDiagnostic` |
| `adapt.py` | the two mechanisms: witness-bound `local_repair` and the global `joint_context` |
| `metrics.py` | SAIL-ON's measures and the repo-native endpoints, plus `regime_metrics` for class 2 |
| `regime.py` | class 2 only: which tasks are addable, the frozen K = 10 regime (seed `20261209`), and the arrival injection |
| `arm.py` | the five class-1 arms, the three class-2 arms, and the run loop |
| `sweep.py` | the parallel sweep driver (`--novelty-class`, `--subset`, `--log-prefix`) |
| `gates.py` | the Stage-0 validity gates (`--novelty-class`) |

Two small changes to shared code were needed and are load-bearing:

* `clebran/fitness.py` — the `Evaluator` carries a `world_version`, which is
  part of the fitness cache key, plus `invalidate_world()`. Without this the
  evaluator's cache returns pre-switch fitnesses after the world changes, and
  every post-switch number is silently wrong.
* `clebran/dsl/interpreter.py` — `run_abstraction()` was made public so the
  repair machinery can evaluate a mined abstraction under the current world.
