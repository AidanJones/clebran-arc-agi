# Reproducing the evidence — Paper 3 (world modeling)

Every quantitative claim in `paper.md` is regenerable from the
commands below. The substrate is the clebran rig (typed programs
evolved under pure reward over Hodel's ARC DSL); the world-modeling
additions are the trace dataset, the L1 baseline, the L2 planner,
and the B5+planner arm.

> **Provenance (2026-12-09).** The runs behind this paper's numbers used the
> **stage-1** subset — 30 tasks (10 D1 + 15 D2 + 5 D3), 69-primitive pool —
> not the frontier subset (25 D2 + 5 D3, 68 primitives). The rig reads the
> active subset from `CLEBRAN_SUBSET`, and these sweeps did not export it, so
> they ran on the default stage-1 subset. Every `start` record in
> `logs/b5_4m_seed*.jsonl` and `logs/b5p_seed*.jsonl` records `pool_size: 69`.
> **Leave `CLEBRAN_SUBSET` unset to reproduce the frozen numbers**; exporting
> `frontier_subset` runs a different substrate. Audit: `STATUS.md` §M;
> `uv run python scripts/subset_provenance_audit.py`.
## 0. Environment

```sh
sh scripts/fetch_third_party.sh        # michaelhodel/arc-dsl + fchollet/ARC-AGI
uv sync
uv run pytest -q tests/test_world_model.py tests/test_b5_planner.py
```

## 1. The trace dataset

`data/traces.jsonl` is built by running all 400 Hodel reference
solvers through `interpreter.run_trace` and writing one row per
trace step (state, action, next_state).

```sh
uv run python scripts/build_traces.py
# -> 16,149 rows, 1,302 demo pairs, 6.3 MB
```

Inspect the dataset:

```sh
uv run python scripts/inspect_traces.py            # action head distribution
uv run python scripts/top_grid2grid_primitives.py  # top grid->grid primitives
```

## 2. The L1 baseline (k-NN)

`clebran/world_model/l1_baseline.py::KnnL1` is the wrong-model-class
baseline: index the trace data by `(action_head, arg_kinds)`, k-NN
over state grids, majority-vote next-state.

```sh
uv run python -m clebran.world_model l1
# -> 0% OOD exact-match, 5% in-distribution exact-match (99% coverage)
```

The result is the *floor* any learned L1 has to beat.

**Two programmatic learned L1s** (built and compared head-to-head
with the k-NN baseline in §3.2.5):

```sh
# Lookup-table L1: perfect cache over training rows, with
# interpreter fallback on miss.
uv run python -m clebran.world_model.l1_lookup
# -> 0% OOD hit rate, 25.5% OOD exact-match (via fallback),
#    33.6% in-distribution exact-match (coarse arg_kinds key),
#    0.6-1.2 us/pred lookup, 27-39 us/pred fallback
#    (~31-43x speedup at 0% hit rate)

# GP-evolved L1: clebran's own GP evolves a small program per
# primitive using GenomeOps random_program / mutate / crossover.
uv run python -m clebran.world_model.l1_gp
# -> evolves 33 primitives in ~10s, 18.7% OOD exact-match,
#    52.7% OOD shape-match, 108K pred/s, perfect on rot90 /
#    hmirror / vmirror / dmirror / cmirror (geometric primitives)

# Full head-to-head comparison (writes logs/l1_comparison.json):
uv run python scripts/compare_l1_approaches.py
```

## 3. The L2 planner (multi-pair, lookahead, loop-avoiding)

`clebran/world_model/l2_planner.py::L2Planner` is the perfect-L1
planner. The interpreter is the L1; the planner is a thin layer on
top that picks the candidate primitive whose multi-pair predicted
next-state has the minimum mean Hamming distance to the targets.

**Single-pair evaluation** (one (state, target) pair at a time, the
cleanest read of "does the planner pick a useful next primitive"):

```sh
uv run python -m clebran.world_model l2 --lookahead 1
# -> 35.9% improve over identity, 3.9% iterative solve, 28.2% Hodel match
```

**Multi-pair evaluation** (plan against ALL demo pairs simultaneously,
the metric that matters for the B5+planner integration):

```sh
uv run python scripts/evaluate_planner_multipair.py
# -> 9 / 263 tasks solved end-to-end (3.4%)

uv run python scripts/evaluate_planner_multipair.py --lookahead 2
# -> same ceiling (the iterative planner hits the 20-step cap
#    before lookahead can find longer programs)
```

## 4. The B5+planner arm (the integration test)

`clebran/baselines/b5_planner.py` is B5 (central library) plus a
planner-seeded individual in the initial population of every task.
The planner uses the multi-pair API and all of the task's demo
pairs as the planning target.

**3 seeds, 500K candidate-evaluations, stage-1 subset, lookahead=1:**

```sh
# leave CLEBRAN_SUBSET unset: the frozen runs used the default stage-1 subset
for s in 1 2 3; do
  uv run python -m clebran.baselines.b5_planner \
      --seed $s --budget 500000 --pop-size 100 --planner-lookahead 1
done
```

**3 seeds, 500K candidate-evaluations, stage-1 subset, lookahead=2:**

```sh
for s in 1 2 3; do
  uv run python -m clebran.baselines.b5_planner \
      --seed $s --budget 500000 --pop-size 100 --planner-lookahead 2
done
```

**3 seeds, 1M candidate-evaluations, stage-1 subset, lookahead=1:**

```sh
for s in 1 2 3; do
  uv run python -m clebran.baselines.b5_planner \
      --seed $s --budget 1000000 --pop-size 100 --planner-lookahead 1
done
```

**20 seeds, 4M candidate-evaluations, stage-1 subset, lookahead=1 (the
headline configuration):**

```sh
for s in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  uv run python -m clebran.baselines.b5_planner \
      --seed $s --budget 4000000 --pop-size 100 --planner-lookahead 1
done
```

Or use the idempotent sweep runner:

```sh
bash scripts/run_20seed_4m.sh 6 20
```

(Skips any seed that already has a complete summary log.)

**20 seeds, 4M candidate-evaluations, stage-1 subset, B5 baseline
(control):**

```sh
# frontier_sweep runs whatever subset is active: with CLEBRAN_SUBSET unset
# that is stage-1, which is what the frozen B5 control logs are.
for s in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  uv run python -m clebran.baselines.frontier_sweep \
      --run --arm B5 --seed $s --budget 4000000
done
```

Or use `clebran.baselines.arms` for the Stage-1 subset and B5
matched-compute control.

**Claims (500K-1M, starved-GP regime, 3 seeds):**
B5 (control, 500K, 3 seeds): 9.67 solved, 2.67 evo, 1.61 mean length.
B5+planner (L=1, 500K, 3 seeds): 10.00 solved, 3.00 evo, 2.03 mean length.
B5+planner (L=2, 500K, 3 seeds): 10.00 solved, 3.00 evo, 1.70 mean length.
B5+planner (L=1, 1M, 3 seeds): 10.00 solved, 3.00 evo, 2.03 mean length.
B5+planner solves 1 unique task (f76d97a5) that B5 misses in any of the 3 seeds.

**Claims (4M, headline configuration, 20 seeds):**

B5 (control, 4M, 20 seeds): **12.45 ± 1.15** solved, 4.65 ± 1.42 evo, 2.35 mean length.
B5+planner (L=1, 4M, 20 seeds): **12.35 ± 0.99** solved, 4.55 ± 1.28 evo, 2.42 mean length.
delta (B5+P − B5): mean = **-0.10**, sd = 1.71, SE = 0.38, t = **0.26** (not significant).
B5+planner solves 0 unique tasks that B5 doesn't also solve.
B5-only tasks (B5 solves, B5+planner never does): **`f25ffba3`** (1 task).

**The 4M headline is a null result at scale** — B5 and B5+planner
are tied. The 5-seed pilot's "B5 alone wins by 1.0 solve" was a
small-sample effect. The starved-budget positive result (B5+planner
ties B5 at the 10/30 ceiling with +0.33 evo and 1 unique task) is
the *only* positive comparison in the study, scoped to the
500K-1M regime.

Inspect the per-seed summary with `uv run python scripts/analyze_20seed.py`.

## 5. Frozen data

The exact runs behind the paper are archived (not regenerated) under:

- `clebran/world_model/` — the L1 baseline, L2 planner, and README.
- `clebran/baselines/b5_planner.py` — the integration arm.
- `logs/b5p_seed1.jsonl`, `logs/b5p_seed2.jsonl`, `logs/b5p_seed3.jsonl` —
  the 1M-budget B5+planner logs (start/solve/epoch/summary events).
- `logs/b5_seed1.jsonl`, `logs/b5_seed2.jsonl`, `logs/b5_seed3.jsonl` —
  the 500K-budget B5 baseline logs (stage-1; the `b5_500k_seed3` log present locally records pool 69).

## 6. Tests

```sh
uv run pytest tests/test_world_model.py tests/test_b5_planner.py -v
```

22 tests cover:
- L1 baseline (KnnL1 indexing, voting, unseen-action handling,
  OOD evaluation against the trace dataset).
- L2 planner (single-pair distance, candidate set, multi-pair
  primitive selection, candidate rejection on shape mismatch,
  2-step lookahead, loop avoidance, plan-to-program conversion,
  evaluation against the trace dataset).
- B5+planner (seed_with_planner individual insertion,
  plan-to-program round-trip, full arm end-to-end at 100K budget).

The full clebran test suite (53 tests) passes.

## 7. Build the PDF

```sh
uv run python papers/build_pdf.py papers/03-world-modeling
```

## 8. Next push (open work)

The §9f build order in `roadmap.md` lists the natural follow-ups:
20-seed 4M-eval B5+planner stage-1 sweep; top-K planner seeds;
re-arc generated trace candidates; object-aware distance metric;
the learned L1; ARCTraj integration; ARC-AGI-3 evaluation.
