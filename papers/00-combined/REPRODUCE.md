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

Each contains `summaries.jsonl` (one row per arm×seed) and an
`analysis.txt` with the headline numbers. World-modeling pilot
runs are in `logs/b5p_seed*.jsonl` and `logs/b5_seed*.jsonl`.
