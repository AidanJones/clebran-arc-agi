# Is "solved" the same as "test-exact"? A robustness re-score of paper 1's cost axis

**Status (2026-12-13):** re-score complete. No new runs — every number below is
read off frozen artefacts.

Script: [`scripts/analyze_test_exact_robustness.py`](../../scripts/analyze_test_exact_robustness.py).
Re-score, self-checking, re-runnable.

---

## The question

Paper 1's headline is a **cost** claim: B5 (one learner with a growing central
library) reaches a frontier task for fewer candidate-evaluations than any arm
that splits into divergent lineages. The cost axis is built on the run log's
`solved` count.

But `solved` and `test-exact` are **different questions**, and the reward only
asks the first one:

| | asks | code |
|---|---|---|
| `solved` (the reward) | does the program reproduce **every train pair**? | `Fitness.solved_all` |
| `test_exact` (held out) | does it also reproduce the **test pair**? | `Evaluator.test_exact` — "not part of the reward — used only for reporting" |

On ARC-AGI a program that fits the training pairs but misses the test output
is **not a solution**. So the question is: does paper 1's headline survive when
the denominator is counted the way ARC counts it?

This is the cheapest possible form of the user's second question ("do the
results we already hold on slightly different set of tasks or harder tasks?")
— before moving to new task sets, check whether the existing ones hold under
the stricter reading.

## The readings are not chosen here

They are **paper 1's own published claims**, read off the frozen table at
[`experiments/2026-08-29_cost_axis/analysis_frontier.txt`](../../experiments/2026-08-29_cost_axis/analysis_frontier.txt):
B5 most efficient; B0 second; B1 worst; B6 ≈ B7; B2 ≈ B8. The re-score either
preserves those or it does not. No threshold was chosen after seeing the
answer, because there was nothing to choose — the claims are already frozen.

## Method

**Re-score, no new runs.** Every arm's per-seed log already carries both
numbers (`solved_union`, `solved_evolution`, `test_exact` in the `summary`
record), so the two rules are two ways of reading the same 160 frozen logs.

The script **self-checks before it is trusted**: pointed at
`logs/frontier_b*_seed*.jsonl` it must reproduce the frozen
`analysis_frontier.txt` table exactly — every arm's `solved/30`, `evo-solved`
and `evals/solve` — or it exits non-zero without printing re-scored numbers.

```powershell
python scripts\analyze_test_exact_robustness.py                    # frontier (paper 1)
python scripts\analyze_test_exact_robustness.py --glob "eval_split_b0_13m_seed*.jsonl" --no-selfcheck
python scripts\analyze_test_exact_robustness.py --glob "b5_4m_seed*.jsonl" --no-selfcheck
```

Self-check: **PASS** — the frozen table reproduces to the digit (B5
1,920,053; B0 2,333,510; B7 2,579,205; B6 2,631,779; B9 2,649,320; B8
2,737,451; B2 2,748,344; B1 3,140,693 evals/solve).

## Result 1 — the headline survives

**Acquisition cost (evals/solve, the roadmap §9 endpoint), frontier, n = 20
seeds per arm:**

| arm | train-fit rule | test-exact rule | shift |
|---|---|---|---|
| B5 | **1,920,053** | **1,996,721** | +76,668 (1.040×) |
| B0 | **2,333,510** | **2,550,179** | +216,669 (1.093×) |
| B2 | 2,748,344 | 2,852,086 | +103,742 (1.038×) |
| B7 | 2,579,205 | 2,895,002 | +315,797 (1.122×) |
| B6 | 2,631,779 | 2,912,487 | +280,708 (1.107×) |
| B8 | 2,737,451 | 3,123,683 | +386,232 (1.141×) |
| B9 | 2,649,320 | 3,228,303 | +578,982 (1.219×) |
| B1 | **3,140,693** | **3,298,588** | +157,896 (1.050×) |

- **B5 is still the most efficient arm, B0 still second, B1 still last.** The
  headline claim — *the library buys the cheapest acquisition, and the
  curriculum/communication arms do not beat it* — is **unchanged**.
- Every arm's cost rises, so the claim is if anything **understated** under the
  stricter rule.

## Result 2 — the middle of the table does not survive

The full eight-arm ordering changes:

```
train-fit    : B5 > B0 > B7 > B6 > B9 > B8 > B2 > B1
test-exact   : B5 > B0 > B2 > B7 > B6 > B8 > B9 > B1
```

**B2 moves from 7th to 3rd; B9 moves from 5th to 7th.** Four rank positions
change.

Paired-by-seed contrasts (n = 20) — the sign is what a claim reads off:

| contrast | train-fit | test-exact | sign kept |
|---|---|---|---|
| B6 − B1 | +0.350 | +0.300 | yes |
| B6 − B2 | +0.200 | +0.200 | yes |
| B6 − B7 | −0.050 | +0.000 | yes (both ~0) |
| B2 − B1 | +0.150 | +0.100 | yes |
| B5 − B0 | +0.400 | +0.450 | yes |
| B7 − B0 | −0.350 | −0.350 | yes |
| B2 − B0 | −0.600 | −0.550 | yes |
| B8 − B2 | +0.000 | −0.050 | yes (both ~0) |
| **B9 − B2** | **+0.050** | **−0.100** | **NO — sign flip** |
| B6 − B0 | −0.400 | −0.350 | yes |
| B7 − B1 | +0.400 | +0.300 | yes |

**Ten of eleven contrasts keep their sign.** The one that flips, B9 − B2, is
the one that was already ≈ 0 (+0.05) in the frozen table — B9 and B2 were
never separated by paper 1, and nothing in the published claims depends on
their order.

**So:** the claims paper 1 actually makes survive. The *ranking of the middle
five arms* does not, and should not be read off the table.

## Result 3 — the inflation grows with difficulty

This is the part that matters for the rest of the programme. The rate of
train-only claims is not constant across substrates:

| substrate | solves claimed | train-only | rate | cost shift |
|---|---|---|---|---|
| stage-1 (B5-4M, 15 seeds) | 182 | 3 | **1.6 %** | 1.014× |
| frontier (paper 1, 8 arms × 20 seeds) | 520 | 57 | **11.0 %** | 1.038–1.219× |
| eval split (B0-13M, seed 4) | 10 | 2 | **20.0 %** | 1.250× |

**The harder and more out-of-distribution the task set, the more the
train-fit count overstates capability.** On stage-1 the two counts are nearly
the same (12.13 vs 11.93 solved per seed); on the frontier they differ by a
fifth of a task per seed; on the eval split a quarter of the claims are not
ARC solutions.

Mechanism — and it is **not** a simple one. The per-arm cost inflation ranges
over 3.8 %–21.9 %, a **5.8× spread**, but it is *not* a function of how often
an arm claims train-only solves: the correlation between the per-arm train-only
rate and its cost inflation is weak (Pearson **r = +0.37**), because the
inflation also depends on *which seeds* the train-only claims land in (a
train-only claim in a seed that solved four tasks costs that seed far more
evals than one in a seed that solved a single task).

What the data does show is that **the train-fit rule flatters specific arms**:

| arm | train-fit rank | test-exact rank | train-fit cost | test-exact cost |
|---|---|---|---|---|
| B9 | 5th | **7th** | 2,649,320 | 3,228,303 |
| B8 | 6th | **7th** | 2,737,451 | 3,123,683 |
| B2 | 7th | **3rd** | 2,748,344 | 2,852,086 |

B9 is the cheapest of the three under the train-fit rule and the most
expensive under the test-exact rule; B2 moves the other way. **That is the
ranking shuffle** — and it is a property of the *counting rule*, not of the
arms' behaviour.

## What it changes

1. **The eval-split write-up (roadmap §B1 / spec §R4) must count test-exact
   solves.** At 20 % train-only on the eval split, a "solved" headline there
   would be wrong by a fifth. The number to report is 8 test-exact out of 400
   (B0 seed 4, 13M evals), not 10.
2. **The middle five arms of paper 1's table should not be ranked against each
   other.** Report the headline pairs (B5 vs B0 vs B1) and the contrasts with
   a sign; report the rest as a band.
3. **Any harder-or-different task set (§B4, §R2) must be scored under both
   rules from the start**, because the two rules separate more as the substrate
   gets harder. Scoring only the train-fit rule on a hard set would overstate
   capability by more than it does on stage-1.

## Honest scope

- **This is a re-score, not new evidence.** It cannot change what the arms did;
  it changes how they are counted. n = 20 seeds per arm, the same logs.
- **Train-only is a lower bound on non-solutions.** A train-only claim is not
  an ARC solution (it misses the held-out output), but "overfit" is the likely
  reading, not a proven one — a program may implement a rule that fits the
  train pairs and is simply wrong about the test pair. Either way it does not
  count as a solve.
- **The eval-split leg is n = 1 completed run** (B0 seed 4, frozen 2026-10-31).
  Its 20 % figure is a single observation and will be replaced by the sweep
  (B0 + B5 × 5 seeds). The frontier leg (n = 160 runs) and the stage-1 leg
  (n = 15 runs) are the solid ones.
- **The paper's published text is unchanged and stays unchanged.** This record
  is a caveat on how the table's middle rows should be read, not a
  correction of paper 1's headline.
- The paper-1 frozen artefacts are untouched; this reads them, it does not
  rewrite them.
