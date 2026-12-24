# Reproducing the evidence — Combined paper

This combined paper is a **summary** of three focused papers. Every
quantitative claim is traceable to one of the focused papers below;
each focused paper has its own `REPRODUCE.md` with the exact,
matched-compute commands to regenerate the evidence.

## The three focused papers

| paper | directory | one-line thesis |
|---|---|---|
| **1. Communication cost** | [`../01-communication-cost/`](../01-communication-cost/) | at matched compute, a single agent with a central library significantly beats divergent agents communicating over a constrained channel |
| **2. How you learned it** | [`../02-how-you-learned-it/`](../02-how-you-learned-it/) | teaching content between agents is neutral/harmful, but the *order* of acquisition significantly changes capability |
| **3. World modeling** | [`../03-world-modeling/`](../03-world-modeling/) | the clebran interpreter is a perfect L1; an L2 multi-pair planner + B5 seed ties B5 at matched compute — the first positive integration result on the rig |

To reproduce the evidence behind this combined paper, run each
focused paper's `REPRODUCE.md` in order.

## Long-form archive

The long-form write-up that ties every experiment together
(sections `00-abstract` → `08-conclusion`, with the full related
work, design, methods, and per-experiment results) is archived at
[`paper-source/`](paper-source/). The long-form is the source the
focused papers were extracted from, and is kept for reference.

## The eval-split pilot (§B1, 2026-10-31)

The first run of the rig against ARC-AGI-1's held-out **evaluation
split** — the 400 tasks the spec reserves for the "does this generalise
to genuinely unseen tasks" question. Every other number in these papers
is a training-split number. The pilot is one arm, one seed, the
cheapest budget: a feasibility and floor check, not a result. It is
reported in the combined paper, §5.5.

```sh
# build the eval manifest (all 400 tasks, deterministic, committed)
uv run python -m clebran.subset --eval

# the pilot: B5, seed 1, all 400 eval tasks, 4M candidate-evaluations
CLEBRAN_SUBSET=eval_split uv run python -m clebran.baselines.sweep \
    --arms B5 --seeds 1 --budget 4000000
```

On PowerShell, set the subset first: `$env:CLEBRAN_SUBSET = "eval_split"`.

Frozen: [`experiments/2026-10-31_eval_split_pilot/`](../../experiments/2026-10-31_eval_split_pilot/) —
`README.md` (setup, results, cost model), `summaries.jsonl` (the run
summary), `solves.jsonl` (the five solved tasks with their programs).

## The eval-split sweep (§B1, 2026-12-22)

The multi-seed B0-vs-B5 sweep that the pilot anticipated has since landed:
5 paired seeds × 13M candidate-evaluations per run, all 400 eval tasks, the
full 160-primitive registry. **10 of 10 runs, 0 failed.** It is reported in the
combined paper, §5.6, and it is the first matched-compute contrast on
genuinely unseen tasks.

```sh
# build the eval manifest (all 400 tasks, deterministic, committed)
uv run python -m clebran.subset --eval

# B0 vs B5, 5 paired seeds, 13M evals per run
CLEBRAN_SUBSET=eval_split uv run python -m clebran.baselines.sweep \
    --arms B0 B5 --seeds 1 2 3 4 5 --budget 13000000

# the analysis
uv run python scripts/analyze_b1_eval_split.py
```

On PowerShell, set the subset first: `$env:CLEBRAN_SUBSET = "eval_split"`.

Frozen: [`experiments/2026-12-22_eval_split_sweep/`](../../experiments/2026-12-22_eval_split_sweep/).
**Result:** B5 − B0 = **−1.20** evolution solves (per seed [0, +2, −4, −3, −1],
sd 2.39, SE 1.07, n = 5) — a null whose direction is against the library — and
B5 needs **22% more** evaluations per solve than B0. The stage-1 replication
of the same contrast (20 seeds × 4M) is at
[`experiments/2026-12-13_b3_stage1_replication/`](../../experiments/2026-12-13_b3_stage1_replication/)
(`uv run python scripts/analyze_b3_stage1.py`): B5 − B0 = **+0.00** (se 0.32),
B5 − B6 = **+1.60** (se 0.43, p = 0.000).

**Long runs are crash-resumable.** Every arm checkpoints its full state
after each epoch, so a crash costs at most that epoch of compute;
re-running the same sweep command skips finished runs, resumes the
interrupted ones from their checkpoint, and retries the ones that
failed. After a crash or reboot:

```sh
uv run python -m clebran.baselines.recover status --plan logs/plan_b5_4m.json
uv run python -m clebran.baselines.recover resume --plan logs/plan_b5_4m.json
```

`status` also works without a plan (it scans `logs/` for in-flight
checkpoints) and prints the exact command to resume each run.

## Build the PDFs

```sh
uv run python papers/build_pdf.py --all
```

## Frozen data

The exact runs behind the three papers are archived (not regenerated) under:

- `experiments/2026-07-20_b3_dose_response/`
- `experiments/2026-07-20_stage4_b0-b4_matched_compute/`
- `experiments/2026-07-22_b5_central_library/`
- `experiments/2026-07-22_frontier_recovered_scaled/`
- `experiments/2026-07-23_amortization/`
- `experiments/2026-07-23_frontier_curriculum/`
- `experiments/2026-07-23_transfer_probe/`
- `experiments/2026-07-24_order_process/`
- `experiments/2026-10-31_eval_split_pilot/` (the §B1 eval-split pilot)
- `experiments/2026-12-13_b3_stage1_replication/` (the §B3 stage-1 replication of the ranking)
- `experiments/2026-12-22_eval_split_sweep/` (the §B1 eval-split sweep)

Each contains `summaries.jsonl` (one row per arm×seed) and an
`analysis.txt` with the headline numbers. World-modeling pilot
runs are in `logs/b5p_seed*.jsonl` and `logs/b5_seed*.jsonl`.

`logs/` is **gitignored and local-only** — it is neither committed nor
complete (see `STATUS.md` §M, "Data completeness"). The frozen aggregates
under `experiments/` are the record.
