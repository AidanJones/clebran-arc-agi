# Open-world adaptation on ARC — injection class 2 (task-stream regime switch)

**Date:** 2026-12-09 · **Rig:** `clebran-arc-agi` · **Spec:**
[`open-world-learning-spec.md`](../../open-world-learning-spec.md) §14
(roadmap Strand E, E4) · **Budget:** 1M candidate-evaluations × 5 seeds × 3 arms,
run twice — once per subset (see *Two configurations*)

This is the second executed experiment of the open-world strand. Class 1
changed what the primitives *mean*; class 2 changes nothing about the
primitives and instead changes **which situations arrive**: at an
unannounced point, ten tasks the agent has never worked on enter its pool.
Nothing is removed and the primitive pool is unchanged.

---

## The question

Class 1 measured adaptation to a broken *binding*. Class 2 asks the
distribution-shift question instead: when the world starts handing the
agent situations it has never seen, does its existing library carry over,
and what does the shift cost?

Spec §4.3 is explicit that this is a **weaker** test of adaptation than the
permutation, and §14.1 sharpened that on measurement: the only family absent
from the frontier subset is `geometry`, which exists solely at D1 — a depth
the deterministic phase-1 closure already closes. So on this rig class 2 is
a **frequency shift among families the agent has already seen**, not the
arrival of a new family.

## Two configurations

The rig reads the active subset from `CLEBRAN_SUBSET`, and `run_owl`'s
`subset=` argument is not wired to it. The frozen class-1 sweep did not
export the variable and therefore ran on the **stage-1** subset (see the
provenance note in
[`../2026-12-08_owl_class1_1m/README.md`](../2026-12-08_owl_class1_1m/README.md)).
§14's feasibility numbers were computed against the **frontier** subset. Both
were therefore run, with distinct log prefixes so they cannot collide:

| | **A — frontier** (the §14 configuration) | **B — stage-1** (the class-1 configuration) |
|---|---|---|
| subset | `data/frontier_subset.json` | `data/stage1_subset.json` |
| primitive pool | 68 | 69 |
| composition | 25×D2 + 5×D3 | 10×D1 + 15×D2 + 5×D3 |
| log prefix | `owl2_` | `owl2s1_` |

## The world change

At the switch, **K = 10** tasks are added, drawn deterministically from the
addable set (fixed seed `20261209`, quotas proportional to family, largest
remainder). A task is addable only if it is outside the subset, sits in the
D2 bucket, passes the Step-D reproduction gate, **and** its reference solver
uses only primitives already in the pool — extending the pool at the switch
would be a second, unannounced world change.

The regime is frozen, not resampled per seed: every seed faces the same ten
tasks, so seed-to-seed variation is search noise rather than regime
sampling.

## The arms

| arm | detects | what it does |
|---|---|---|
| **B5** | no | the incumbent: keeps its schedule, never notices |
| **B5NULL** | yes | the schedule-only control: the switch fires, **no tasks are added** |
| **B5DET** | yes | notices, then re-weights compute toward the arrived tasks (they take the maximum unsolved weight) |

There is no repair arm and no context arm: nothing is broken, so there is no
binding to re-bind and no relabeling to infer (§7, §14.4).

## Measurement

Detection is **Rule B** (§14.3): the agent observes that task ids it has
never worked on are in its pool. It costs no candidate-evaluations, so it
cannot perturb the shared pre-switch trajectory, and it cannot fire on the
null control. **Rule A** — §5.7's "drop in solve rate against expectation" —
is implemented as a diagnostic and never acted on.

Because nothing breaks, `evals-to-recover` is undefined. The endpoints are:

- **the tax** — verified solves on the *original* pool at equal total
  budget, injecting arm against the null control (paired by seed);
- **transfer** — verified solves on the *added* tasks, against the phase-1
  closure baseline.

## Stage 0 — the validity gates

`analysis/stage0_gates.json` (frontier) and
`analysis/stage0_gates_stage1.json` (stage-1). A failed gate makes the
experiment **void, not null**.

| gate | requirement | A — frontier | B — stage-1 |
|---|---|---|---|
| **G1 addability** | every added task passes the gate and needs no new primitive | ✅ 16 addable, regime 10 | ✅ 12 addable, regime 10 |
| **G2 absence** | the regime is disjoint from the starting pool | ✅ 0 overlap | ✅ 0 overlap |
| **G3 closure baseline** | how much of the regime the phase-1 closure already solves | **0 of 10** (81,548 evals) | **0 of 10** (33,022 evals) |
| **G4 inertness** | the schedule-only control detects nothing | ✅ 444 checks, **0 detections** | ✅ 392 checks, **0 detections** |

G3 is not pass/fail: it is the reference the transfer endpoint is reported
against. In both configurations the closure solves **none** of the regime,
so any added-task solve is work the search did.

## Results — configuration B (stage-1, the powered one)

`analysis/stage1/analysis.txt`; 1M evals × 5 seeds × 3 arms.

| arm | original /30 | added /10 | detect (evals) | false positives | Rule A fired |
|---|---|---|---|---|---|
| **B5** | 10.20 ± 0.45 | 3.00 ± 0.00 | — | 0 | 5 / 5 |
| **B5NULL** | 10.40 ± 1.14 | 0.00 | — | 0 | 5 / 5 |
| **B5DET** | 9.80 ± 0.84 | 3.80 ± 0.84 | 748 | 0 | 5 / 5 |

**The tax is not distinguishable from zero.** Paired by seed against the
null control: B5 − B5NULL = **−0.20** (sd 1.10, t = −0.41, p = 0.68);
B5DET − B5NULL = **−0.60** (sd 0.89, t = −1.50, p = 0.13). Per seed
(B5 vs null): 10/10, 11/11, 10/9, 10/12, 10/10.

**Transfer is real.** 3.0 (B5) and 3.8 (B5DET) of the 10 added tasks are
solved, against a closure baseline of **0 of 10**. The pre-switch library
does carry into a regime the agent had never seen — the shift is not free
of novelty, but the agent is not starting from nothing either.

**Prioritising the new regime is a trade, not a free win.** B5DET buys
+0.8 added solves over B5 at a cost of −0.4 original solves. At n = 5 that
trade is not resolvable; it is reported as a direction, not a result.

**Detection is immediate and free, as pre-registered.** 5/5 runs detected,
latencies 95, 95, 95, 532, 2922 evals (the long ones are a seeding step
between the switch and the agent's next look), **0 false positives**.

**Rule A is unusable, and this run shows it decisively.** It fired in
**5 of 5 runs of every arm — including the null control** — at identical
epochs (95, 151, 88, 99, 81). The solve rate decays naturally in the budget
tail, so a statistical detector fires on a world that never changed. Had
§5.7's rule been pre-registered as the detector, this stage would have been
**void** rather than informative. That is the measurement §14.3 asked for.

**Sanity check against class 1:** the null control here (10.40 ± 1.14)
reproduces the frozen class-1 null arm (10.40) on the same subset — the
class-2 arms are the same search, minus the witness recording that class 2
does not need.

## Results — configuration A (frontier, the §14 configuration)

`analysis/analysis.txt`. Same protocol, frontier subset.

| arm | original /30 | added /10 | detect | false positives | Rule A fired |
|---|---|---|---|---|---|
| **B5** | 0.80 ± 0.45 | 0.80 ± 0.45 | — | 0 | 1 / 5 |
| **B5NULL** | 0.60 ± 0.55 | 0.00 | — | 0 | 1 / 5 |
| **B5DET** | 1.00 ± 0.71 | 0.80 ± 0.45 | 95 | 0 | 1 / 5 |

Tax: B5 − B5NULL = +0.20 (p = 0.32); B5DET − B5NULL = +0.40 (p = 0.10).

**This configuration is underpowered, and that is the honest verdict.** On
the frontier subset at 1M the arms solve about one task per run, so the tax
contrast is a difference of fractions of a solve and cannot resolve
anything. The regime, the gates and the pairing all behave correctly here —
the stage simply cannot see the endpoint at this budget on this subset.

## Verdict

- **The tax: null.** The regime's cost on the original pool is not
  distinguishable from zero in either configuration (§14.6's null
  condition). At 1M on stage-1 the point estimate is −0.2 to −0.6 solves out
  of 30.
- **Transfer: positive, small.** 3.0–3.8 of 10 added tasks solved against a
  0/10 closure baseline.
- **The detector question is settled empirically.** Rule A fires on the
  null control in 5 of 5 runs; Rule B detects in 5 of 5 with 0 false
  positives.
- **Class 2 is a transfer measurement, not an adaptation test** — as §4.3
  and §14.1 both predicted. It does not extend the class-1 result, and it
  should not carry the strand's headline.

## Frozen data

- `analysis/stage0_gates.json`, `analysis/stage0_gates_stage1.json` — the
  Stage-0 gate outputs.
- `analysis/analysis.txt`, `analysis/sweep_summary.json` — configuration A.
- `analysis/stage1/analysis.txt`, `analysis/stage1/sweep_summary.json` —
  configuration B.
- `../../logs/owl2_*.jsonl` (frontier) and `../../logs/owl2s1_*.jsonl`
  (stage-1) — the raw per-run logs. `logs/` is gitignored, so these are
  local-only; regenerate with the commands below.

## Reproducing

```sh
# gates
CLEBRAN_SUBSET=frontier_subset uv run python -m clebran.open_world.gates \
    --novelty-class 2 --seeds 1 --budget 200000 \
    --out experiments/2026-12-09_owl_class2_1m/analysis/stage0_gates.json

uv run python -m clebran.open_world.gates --novelty-class 2 --seeds 1 \
    --budget 200000 \
    --out experiments/2026-12-09_owl_class2_1m/analysis/stage0_gates_stage1.json

# sweeps
uv run python -m clebran.open_world.sweep --novelty-class 2 \
    --arms B5 B5NULL B5DET --subset frontier_subset \
    --seeds 1 2 3 4 5 --budget 1000000 --workers 5

uv run python -m clebran.open_world.sweep --novelty-class 2 \
    --arms B5 B5NULL B5DET --seeds 1 2 3 4 5 --budget 1000000 --workers 5 \
    --log-prefix owl2s1

# analysis
uv run python analyze_open_world_class2.py --budget 1000000 \
    --gates experiments/2026-12-09_owl_class2_1m/analysis/stage0_gates.json \
    --out-dir experiments/2026-12-09_owl_class2_1m/analysis

uv run python analyze_open_world_class2.py --budget 1000000 --prefix owl2s1 \
    --gates experiments/2026-12-09_owl_class2_1m/analysis/stage0_gates_stage1.json \
    --out-dir experiments/2026-12-09_owl_class2_1m/analysis/stage1
```

Tests: `uv run python -m pytest tests/test_open_world.py`

## A defect the first sweep found

The first class-2 sweep lost **8 of its 10 injecting runs** to a
`KeyError` on an added task id, while every null run completed. The
solve-event logger and the verifier still indexed the task dict captured at
the start of the run, which by definition has no entry for a task that
arrived at the switch. Fixed, and pinned by
`test_class2_solving_an_added_task_does_not_crash`. The failed runs are not
kept: they were overwritten by the corrected sweep, and they carried no
results worth preserving.

## Caveats

1. **Injected novelty is not discovered novelty** — as in class 1.
2. **The regime is frozen.** Every seed faces the same ten tasks, so the
   stage measures one regime, not a sample of regimes.
3. **The shift is mild by construction.** Every added task is solvable with
   primitives the agent already has (§14.1); this is a frequency shift among
   known families, not the arrival of a new one.
4. **n = 5 seeds.** The tax contrast is underpowered at this sample size in
   both configurations; the frontier configuration is underpowered on
   budget as well.
5. **Not a discovery mechanism.** Nothing here expands B5's reach on the
   frontier, and the discovery-bottleneck tally is unaffected.
