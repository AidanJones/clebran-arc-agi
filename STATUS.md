# Status — what has been done

The historical record of completed work on the `clebran-arc-agi` rig.
Structured by topic; for the narrative reading see
[FINDINGS.md](FINDINGS.md), for the open work see
[roadmap.md](roadmap.md), for the publishable claims see
[papers/](papers/README.md).

Status as of 2026-09-23. The 12-commit pre-history of the discovery-bottleneck
work (including #1, #2, #3 of the menu) is committed; no branch is in flight.

---

## A. Substrate

The clebran substrate — typed SSA-style linear-IR programs over Hodel's 160
grid primitives, with a deterministic exception-guarded interpreter
(399/400 Hodel reference solvers reproduce exactly), per-task RNG substreams,
audited candidate-evaluation budgets, and three Stage-0 mechanisms — was
built end-to-end in the first wave of work. The closed substrate is what
makes the matching-compute comparisons trustworthy and reproducible.

**Done**

- **Typed primitives + linear IR** (`clebran/dsl/registry.py`, `program.py`):
  union flow-through typing (`vmirror: Piece -> Piece` typed as `Grid -> Grid`),
  so that reference compositions like `vmirror(I)` feeding a Grid slot are
  reachable to typed mutation.
- **Deterministic interpreter** (`clebran/dsl/interpreter.py`): exception-
  guarded, size-capped, `run_trace()` returns every register for visualisation.
  Hodel's 400 solvers reproduce 399/400 (the 1 failure is order-sensitive
  upstream in his `arc-dsl`).
- **Pure-outcome fitness** (`clebran/fitness.py`): fraction of demo pairs
  solved exactly, tie-broken by foreground/background-balanced per-cell
  accuracy (a blank canvas must not outrank content), scaled by NEO's
  `λ_MDL^(-length)` with `λ = 1.05` as default.
- **Adaptive operator selection** (`clebran/genome.py`): mutate/crossover/
  fragment-splice chosen by recent child-vs-parent success with floors.
  Fragment injection self-suppresses where library material is irrelevant
  (it was poisoning 15% of offspring on needle tasks) and self-amplifies
  where it pays.
- **Progress-weighted task scheduling** (`clebran/orchestrator.py`):
  generations allocated by proximity-to-solution, not round-robin; avoids
  starving near-miss tasks in the budget tail.
- **Hall-of-fame restarts + best-per-signature re-injection**: stagnation
  restarts explore fresh space but re-inject the best individual per
  skeleton signature, so a restart can't destroy polishable partial-
  credit stubs.
- **Per-task RNG substreams** (`Random(f"{seed}:{task_id}")`): single-task
  probes *predict* full-run behaviour exactly.
- **Phase-1 systematic closure** (`clebran/lineage.py` seeding): exhaustive
  depth-1 enumeration over typed constants, depth-2 skeleton sweep,
  signature-niched population, then constant-polish (coordinate descent
  + bounded 2-D joint sweeps for two-coordinate needles) on the top stubs
  and compositions around the top families. Closes the depth-≤2 bucket
  deterministically at seeding.
- **Stage-1 subset** (`clebran/subset.py`, `data/stage1_subset.json`):
  10×D1/15×D2/5×D3, tag-stratified, gate-checked; deterministic.
- **Frontier subset** (`data/frontier_subset.json`): 25×D2/5×D3 (D3 was
  re-weighted after the 2M-eval reachability probe showed evolution
  reaches only D2). Stage-1 gate then runs the B0 baseline against this
  frontier subset as a structural test.

**Engine throughput** (commit `f47bdad`-era profiling): ~8.3k evals/s/process,
3× up from ~2.8k. The interpreter's per-cell grid-validation scan
(79.5M `isinstance` calls / 32s in profiling) was replaced with an
O(rows+width) structural + first-row check; reproduction unchanged
(399/400). A length-guarded fitness cache (only deep programs, len ≥ 4)
skips the ~27% duplicate evaluations transparently — every call still
counts as a candidate-evaluation, so budgets/compute-matching are
byte-identical and search is deterministic-identical.

**Still open** (carried into [roadmap §6](roadmap.md)): Stage-5 on the
full 400-task training split and eval-split generalisation runs
(never evolve against eval).

---

## B. The H1 / H2 / H3 falsification (Paper 1)

Paper 1 is the central falsification. The headline result, on a 30-task
frontier subset at 4M candidate-evaluations per run, matched to 0.10%:

> A central learner with a self-mined library (arm **B5**) significantly
> beats every multi-agent sharing variant. The only statistically
> significant comparison in the study is **B5 − B6 = +0.85 evolution-
> phase solves (~2.2 SE)**. Communication is a transport mechanism, not
> a discovery mechanism.

**Arm table** (current; the original H1/H2/H3 framing focused on B0–B4):

| arm | role |
|---|---|
| B0 | single population, all compute |
| B1 | N isolated lineages, union |
| B2 / B3 | constrained / unconstrained **fragment** channel |
| B4 | constrained **signal** channel |
| B5 | single population + **central abstraction library** (Stitch/DreamCoder) |
| B6 / B7 | constrained / unconstrained **recovered-primitive** channel |
| B8 / B9 | constrained / unconstrained **curriculum** channel |
| B5+planner | B5 augmented with a planner-seeded individual (paper 3) |
| B5D | B5 + dreaming (paper 3, self-directed task generation) |

**Frontier ranking, 20 seeds × 4M evals (Paper 1 §3.3):**

> **This ranking is substrate-bound** (§N, §U). On stage-1 (20 seeds) the same
> comparison gives B5 − B0 = **+0.00** (se 0.32, p = 1.000) and on the held-out
> eval split (5 paired seeds) **−1.20** (se 1.07). The library-vs-single-
> population lead does not survive a substrate change; the library-vs-diverging-
> channel contrast does (B5 − B6 = +0.85 on frontier, **+1.60** on stage-1,
> se 0.43, p = 0.000). The *falsification* is substrate-robust; the *lead* is a
> within-distribution result.

| arm | evolution solves /30 |
|---|---|
| **B5** | **2.65 ± 1.31** |
| B0 | 2.25 ± 1.07 |
| B7 | 1.85 ± 1.04 |
| B6 | 1.80 ± 1.06 |
| B9 | 1.65 ± 0.75 |
| B2 | 1.60 ± 0.99 |
| B8 | 1.60 ± 0.75 |
| B1 | 1.45 ± 0.94 |

Plus the cost-axis re-score (roadmap §9a, `experiments/2026-08-29_cost_axis/`).
The table this section used to carry was **cross-subset** — its B5 and
B5+planner rows came from stage-1 runs while the B0–B9 rows came from the
frontier sweep — so the claims it supported ("7–10× more cost-efficient",
"on top of solving 6× more tasks", "B5 is the cheapest arm in the study") were
artefacts and are **withdrawn** (`STATUS.md` §M, item 3). The matched frontier
re-score is: **B5 2.65 ± 1.31 solves, 1,920,053 evals/solve — the most
cost-efficient arm, 1.2× B0 and 1.6× B1** (`clebran/metrics/cost.py --subset
frontier`). The cost axis is a **co-endpoint and it moves with the substrate**:
on stage-1 B0 is nominally cheapest (318,792 vs B5's 320,513 evals/solve), and
on the held-out eval split B5 needs **22% more** evaluations per solve than B0
(§U). **The B5-vs-B0 contrast is a null on both substrates** (§N, §U); the
B5-vs-B6 contrast is not (+0.85 frontier, +1.60 stage-1).

**Vocabulary metrics** (Paper 1 §3.4): B5's mined library is more
compositional (topographic similarity 0.33 vs 0.14–0.15) and more cross-task
reused (0.15 vs 0.05). Divergence — the premise of H1 — is precisely what
degrades the shared vocabulary.

**Constraint-regime null** (Paper 1 §3.5): adaptive operator selection
self-regulates a failing channel regardless of bandwidth, so the constraint
neither helps nor hurts across all four payload types (fragments, signals,
recovered primitives, curricula).

**Frozen data** (20-seed 4M-eval sweep): `experiments/2026-07-22_b5_central_library/`,
`experiments/2026-07-22_frontier_recovered_scaled/`,
`experiments/2026-07-20_b3_dose_response/`,
`experiments/2026-07-20_stage4_b0-b4_matched_compute/`.

Full paper: [`papers/01-communication-cost/paper.md`](papers/01-communication-cost/paper.md).

---

## C. The "how you learned it" reorientation (Paper 2)

Paper 2 reports three matched-compute experiments on a teach→test protocol
with cost-to-solve as the primary endpoint:

1. **The curriculum channel engages but does not transfer.** Peers solve
   70–78% of the tasks they are taught (in prerequisite order, as designed)
   — the mechanism *works*. But on the real tasks, B8 −B1 = +0.15 (ns).
   *Acquiring* a taught concept is not the same as *transferring* it.
2. **The teach→test probe needed a cold baseline.** A controlled probe
   (taught vs control, 34 paired runs) appeared to show a 2× acquisition
   speedup from a relevant curriculum. Adding a *cold* (no-teaching)
   baseline reversed the reading: relevant teaching is neutral
   (−986 evals, permutation p = 0.97); irrelevant teaching is harmful.
   No amortisation across N students can rescue a per-student loss.
3. **Order significantly changes capability, with content held fixed.**
   Forward (foundations-first) beats reverse (foundations-last) on
   paired McNemar p = 0.021 — a dependency-violating order halves how
   much of the same curriculum is acquired (23% vs 47%). Forward also
   beats *cold* (p = 0.021). Fine-grained ordering is not the active
   ingredient (forward vs shuffled is ns, p = 0.18) — the learner
   self-orders when the material is merely available. Strict gating
   matters mainly when it can do *harm* (reverse). The effect is on
   *capability* (which targets solve at all), not on the cost endpoint
   (all order-vs-order evals-to-solve contrasts are null).

The capability audit (roadmap §9d) is the substantive deliverable:
self-directed practice / dreaming, active choice of what to practise,
retention without rigidity, compositional generalisation to genuinely
unseen tasks, meta-learning, and reflection on how something was learned
are *all* missing on the clebran rig — and the order experiment is the
proof of concept that the *axis* is measurable.

**Frozen data**: `experiments/2026-07-24_order_process/`. Full paper:
[`papers/02-how-you-learned-it/paper.md`](papers/02-how-you-learned-it/paper.md).

---

## D. The world-model direction (Paper 3, partial)

Build order (Paper 3 / roadmap §9f, items 1–3 of 6):

1. **Trace dataset** ✅ `data/traces.jsonl` — 16,149 `(state, action,
   next_state)` triples from the 400 Hodel solvers, recorded by
   `interpreter.run_trace`. 1,302 demo pairs, 6.3 MB, all from the
   existing substrate (no new external data). Build with
   `uv run python scripts/build_traces.py`.
2. **L1 baseline** ✅ `clebran/world_model/l1_baseline.py::KnnL1` — k-NN
   over the trace dataset: 0% out-of-distribution exact-match, 5% in-
   distribution (99% coverage). The k-NN is the *wrong model class* — `(state,
   action) → next_state` is too state-specific for Hamming-distance
   neighbours — and establishes the floor for any learned L1. **Two
   programmatic learned L1s** also done: `LookupTableL1` (25.5% exact,
   memoriser not learner, 0% OOD hit) and `GPL1` (18.7% exact, 52.7%
   shape, clebran's own GP evolves a small program per primitive).
3. **L2 planning arm** ✅ `clebran/world_model/l2_planner.py::L2Planner`
   — multi-pair, lookahead, loop-avoiding greedy planner over the
   clebran interpreter (a perfect L1). 35.9% one-step improve rate;
   3.4% multi-pair iterative solve rate — the *ceiling* any learned L1
   has to recover. `clebran/baselines/b5_planner.py` integrates the
   planner as a seed for B5's central-library search.
4. **L3 evoker** ❌ pending (roadmap §9f.4).
5. **ARCTraj integration** ❌ pending (roadmap §9f.5).
6. **ARC-AGI-3 evaluation** ❌ pending (roadmap §9f.6).

**B5+planner arm headline** (Paper 3 abstract): **budget-conditional**,
not a clean win. At 500K and 1M evals (3 seeds, stage-1 subset),
B5+planner *ties* B5 at 10.00 vs 9.67 mean solves with +0.33 evolution-
phase solves and 1 unique task (f76d97a5) that B5 misses — the *only*
positive comparison in the study, scoped to starved-GP budgets. At the
headline 4M budget (20 seeds), B5 and B5+planner are **tied** (12.45 ±
1.15 vs 12.35 ± 0.99, mean delta −0.10, t = 0.26, well below 2 SE).
B5 has 1 unique-to-it task (f25ffba3), B5+planner has zero unique-to-it
tasks. The 5-seed pilot's "B5 alone wins by 1.0" was a small-sample
effect.

**Reading**: the world-model direction is *useful at starved-GP budgets*
and *null at the headline 4M budget*. The planner seed is *exactly what
ARC-AGI-3 was designed to test* (arXiv:2603.24621: *Modeling* is one of
four required capabilities), and the clebran typed-IR substrate and library-
mining mechanism transfer directly.

**Frozen data**: `experiments/2026-08-29_cost_axis/` (cost-axis rescore
that includes B5+planner at 20 seeds × 4M); earlier pilots in
`clebran/world_model/`. Full paper:
[`papers/03-world-modeling/paper.md`](papers/03-world-modeling/paper.md).

---

## E. Dreaming and B5D (paper 3, supplementary)

**B5D arm**: B5 + dreaming. After every B5 solve, the lineage calls
`generate_task(sol.prog, rng, abstractions=lin.abstractions)` to
synthesise a variant task and adds it to its task pool (`auxiliary=False`,
no prerequisite gating). The dream generation itself is free (it calls
`run_safe` directly); the synthetic task costs real candidate-evaluations
when the lineage works on it — matched compute vs B5.

**1M pilot** (`experiments/2026-08-29_dreaming_pilot/`):

| metric (1M, 5 seeds) | B5 | B5D |
|---|---|---|
| solves /30 (stage-1) | 10.40 ± 1.14 | 10.40 ± 0.55 |
| evals/solve | 97,077 | 96,457 (welch p = 0.905) |
| library size | 5.4 | 9.2 (+70%) |
| library used rate | 3.3% | 70.2% (+21×) |
| library cross-task reuse | 0.0 | 5.0 |
| library topsim | 0.264 | 0.047 (−5×) |

**4M escalation** (`experiments/2026-08-30_b5d_4m/`): 9 B5D-4M seeds vs
the 15-seed B5-4M baseline. B5D 12.33 vs B5 12.13, well within B5's
SD = 1.06. Library: B5D 2× larger, 13× more used, 124× more cross-task
reused. **Topsim is still lower** (0.22 vs 0.34) but the gap is
narrower at 4M than at 1M (0.05 vs 0.26). **Frontier remains tied.**

**Reading**: dreaming builds a *working library of what was already
known*; it does not invent new things. The dreaming builds a transportable
library (the headline result) but the transport doesn't expand the
frontier — consistent with the broader clebran finding (Paper 1) that
the system is good at *transporting* competence, not at *creating* it.

**B5D as a teacher / export-the-library** (roadmap §9b-4): design done
in the dreaming-pilot README, not built. Would test whether the
dreaming's library is *transportable* across lineages.

---

## F. Discovery-bottleneck menu — four concrete nulls at 1M (2026-09-24)

The transport side of clebran is solved (Paper 1: B5 is 7–10× more
cost-efficient than every multi-agent arm, +0.85 SE-significant vs the
recovered-primitive channel; dreaming builds libraries 2×/13×/124×
richer than B5 at 4M). The discovery side is the open problem: every
arm in the rig runs the same DSL, the same interpreter, the same pure-
outcome fitness, on the same 30 frontier tasks. **Six concrete
attacks on the discovery-bottleneck menu have returned null at 1M
pilots. The seventh — and last — bet is the L3 evoker.**

| # | mechanism | kind of attack | result |
|---|---|---|---|
| 1 | failure-mode dreaming (B5D-NM-cons, B5D-NM-aggr) | change the *practice pool* (targeted) | **null** — aggressive variant 8.80 vs 10.40, **p = 0.007**; conservative 9.80, ns |
| 2 | heterogeneous fitness (B5-strongmdl, λ = 1.5) | change the *fitness signal* (parsimony pressure) | **null** — 9.60, ns; produces *shorter*, not *more compositional*, programs |
| 3 | task-subset specialization (hard15, random15) | change *what the lineage searches on* (subset) | **null** — hard subset: 0 test-exact (B5-4M also 0 at 2× per-task compute); random subset: gain = 2× per-task compute |
| 4 | novelty search (B5N) | change the *objective* (behavioral diversity) | **null** — finds 6 tasks (overlap = 100% with B5-1M); mean 2.0 vs B5-1M 10.2; novelty degenerates in evolution phase |
| 5 | learned L1 as proposer (A1 = L1-as-proposer, A3 = L1-as-rollout-engine) | add a *new primitive distribution* (substrate) | **null** — A1: B5L1 = 10.00 vs B5 = 10.40 (−0.40); A3: B5L1P = 10.20 (−0.20). Both within noise; neither expands B5's reach |
| 6 | operator self-modification (B5A2, A2) | add a *new operator pool* (substrate) | **null** — B5A2 = 10.60 vs B5 = 10.40 (+0.20, within SE = 0.51); same +0.20 on evo-solved and test-exact; small per-seed reshuffling, no frontier expansion |

**Reading**: the six attack the same search space from six different
angles (practice pool, fitness signal, task pool, objective, primitive
distribution, operator pool); all six return null at 1M. **No
mechanism operating inside the current DSL/interpreter/fitness on
this frontier will expand B5's reach at 1M, regardless of which axis
you vary, and adding a *new dimension* the lineage can search also
does not help.** Only one menu item remains — the L3 evoker (#7), the
world-modeling capstone — and the natural next move after it (per
Paper 4's decision rule, regardless of its outcome) is a genuinely
new substrate (ARCTraj, ARC-AGI-3), not more mechanism on the current
rig.

**Frozen data**:
- `#1`: `experiments/2026-08-31_b5d_nm_1m/`,
  `experiments/2026-08-31_b5d_nm_aggressive_1m/`.
- `#2`: `experiments/2026-08-31_b5_heterogeneous_1m/`.
- `#3`: `experiments/2026-09-22_task_subset_specialization/`
  (cost-axis loader at `clebran/metrics/cost.py` now picks up the
  B5-hard15 / B5-random15 arms so the menu pilots roll into the cost
  ranking).
- `#4`: `experiments/2026-09-24_novelty_search/`. **Note**: the 1M ×
  5 seeds runs did not finish — novelty scoring as primary doesn't
  reward accuracy-improving mutations, so once the per-task archive
  fills, the eval rate collapses. The data of record is from the
  seeding phase + early evolution (see the README's "Honest scope"
  for details).
- `#5` (A1 + A3 attempts): `experiments/2026-10-07_a1_l1_proposer/`
  (B5L1, L1-as-proposer) and
  `experiments/2026-10-12_a3_l1_rollout_planner/` (B5L1P,
  L1-as-rollout-engine). A1 v1 was deliberately narrow (geometric-only);
  A3 v1 was a hybrid L1-then-interpreter. Both null, closing #5.
- `#6` (A2): `experiments/2026-10-14_a2_operator_self_mod/` (B5A2,
  adaptive sub-operator selection with shared credit). Null at 1M × 5
  seeds (delta +0.20, within SE = 0.51 on every metric).

---

## G. Curriculum generation (paper 2, deferred direction)

A planned direction scoped in the original roadmap (§7) for generating
*ordered task sequences* that would lead a fresh learner to build a
target DSL — the symbolic cousin of automatic curriculum learning in
RL.

**Done (in support of paper 2)**: the curriculum channel payload (B8/B9)
is built and frozen; the teach→test probe is built and frozen; the
order-vs-order probe is built and frozen; the teach→test cold baseline
is built and frozen. All three are reported in Paper 2.

**Not done (still on the roadmap)**:
- **Generators/learners split** (§7a): prerequisite-ordered forward
  generation vs regret/learning-progress-driven vs adversarial/co-evolved
  teacher policies — comparison is unrun.
- **Curriculum as a payload** (§7b): the fourth channel payload
  (alongside fragment/signal/abstraction) where knowledge crosses the
  channel as *problems to solve*, not as code. Not built.
- **Amortization gap** (§8a): total compute to bring N agents to a
  competence bar, with vs without a shared curriculum, sweeping N.
  Predicted crossover ≈ 2–4 agents if the probe's ~2× holds. Not run.
- **Negative transfer / novelty gap** (§8b): teach concept family A →
  test on tasks needing disjoint family B → compare against untaught
  control. Design done; not run.
- **8b-3** (specific to dreaming): B5 + B5D-library on tasks needing
  disjoint vocabulary. Not run.
- **Pluggable learners** (§9c): `Learner` interface + cross-
  architecture curriculum transfer. Not built.

---

## H. Generalisation and held-out evaluation

**First touch (2026-10-31)**: the eval split has now been run against
once, as a pilot. B5, seed 1, all 400 eval tasks, 4M evals → **5/400
solved, all test-exact** (2 by the phase-1 closure, 3 by evolution);
frozen at [`experiments/2026-10-31_eval_split_pilot/`](experiments/2026-10-31_eval_split_pilot/).
All headline numbers (frontier subset, 20 seeds × 4M evals) remain
training-split. The pilot's two structural findings: the eval split is
much deeper than any training subset (the closure closes 0.5% of eval
tasks vs ~30% of training tasks), and it is not floor-zero (evolution
solves unseen tasks at ~7.4k evals/task).

**Not done** (all on the roadmap):
- Compositional-OOD splits (no held-out split exists yet; topsim and
  cross-task reuse are the proxies).
- The teaching/transfer loop never iterated (`curriculum₁ → agents₂ →
  curriculum₂ → …`); competence-compounding across generations is the
  actual open-endedness question.

**The multi-seed B0-vs-B5 eval-split sweep is now done** (2026-12-22): 10 of
10 runs complete, 0 failed. B0 9.80 ± 1.30 solved vs B5 8.60 ± 1.52; the
paired delta on evolution solves is **−1.20 in B5's disfavour** (se 1.07,
n=5) and the cost axis reverses with it (B5 needs 22% more evals/solve).
That is the **negative** branch of the §B1 endpoint — the same null §B3 had
already found on stage-1 with 20 seeds — and it scopes paper 1's frontier
ranking to within-distribution synthesis. Record:
[`experiments/2026-12-22_eval_split_sweep/`](experiments/2026-12-22_eval_split_sweep/README.md),
§U below.

---

## I. Capability audit (roadmap §9d, status snapshot)

The honest assessment of what the clebran rig has vs. what it would need
to study "how you learned it" richly. (Verified against the published
papers and the experiments directory.)

| capability | status here |
|---|---|
| core-knowledge priors (objectness, geometry, number, agentness) | **have** (via the DSL; agentness weakest) |
| abstraction / compression (MDL, library learning) | **have** (miner, Stitch-style antiunification) |
| communication & teaching | **have** (4 payloads: fragment, signal, recovered-abstraction, curriculum) |
| honest measurement (matched compute, baselines, seeds) | **have** — the repo's real asset |
| acquisition efficiency as the objective | **have** — `clebran/metrics/cost.py`, `evals/solve` column in every arm summary |
| self-directed practice / dreaming | **have the loop, not the agent-driven version** — B5D dreams from solved programs; L3 evoker (paper 3 §9f.4) is open |
| active learning — *choosing* what to practise next | **missing** (learning-progress teacher; on roadmap as part of curriculum §7a) |
| continual learning without rigidity (plasticity) | **missing**, and possibly already violated (the §8b negative-transfer test is the diagnostic) |
| compositional generalisation to novel combinations | **partial** — topsim and cross-task reuse exist; held-out compositional split does not |
| generalisation to genuinely unseen tasks | **scoped, not solved** — the eval split was first run against on 2026-10-31 (B5, 1 seed, all 400 tasks): 5/400 solved test-exact, 3 by evolution. The 5-seed B0-vs-B5 sweep finished on 2026-12-22: B0 9.80 ± 1.30 vs B5 8.60 ± 1.52 solved, paired delta **−1.20** on evolution solves (se 1.07, n=5). The library mechanism does not transfer to OOD; paper 1's B5 > B0 does not survive the substrate change (§B3 already found +0.00 on stage-1 with 20 seeds). §U |
| meta-learning — adapting the *learning algorithm* itself | **null at 1M** — `Operator self-modification` (#6) closed null on 2026-10-16; the L3 evoker (#7) is the last menu bet |
| reflection — credit assignment over *how* it learned | **missing**, and the least-explored anywhere |

The last row is the sharpest form of the thesis and is largely open in
the literature: systems that model *their own acquisition process* and
improve it.

---

## J. Build-order decisions resolved

**One repo or several** (roadmap §9e): *one repo, pluggable interfaces* —
factor along capability boundaries inside the repo
(`core`: tasks/curricula, the protocol, metrics, baselines, honest
reporting; `plugins`: learners, teachers/curriculum generators, payload
types, world models). Splitting is justified only when a direction needs a
genuinely different substrate *and* has already shown a result worth
porting. Prove it here first behind the `Learner` interface; split later
if and only if the interface stops fitting.

**Substrate-only world-modeling** (roadmap §9f): the world-modeling
direction brought in **no new external data or code**. The trace dataset
is built from the 400 Hodel reference solvers already vendored from
[michaelhodel/arc-dsl](https://github.com/michaelhodel/arc-dsl); the L1
baseline, L2 planner, and B5+planner arm are built on existing clebran
APIs. The closest external resources the direction *should* engage with
next — ARCTraj, ARC-AGI-3, Hodel's *re-arc*, CATER — are listed in the
[roadmap §9f.5–6](roadmap.md) and the README's *World modeling direction*
section.

---

## K. Frozen experiment index

All experiments are frozen under `experiments/<date>_<name>/` with the
verdict, raw per-arm-seed summaries, gate output, and commit hash. The
ones relevant to the published claims:

| experiment | paper | verdict |
|---|---|---|
| `2026-07-20_stage4_b0-b4_matched_compute` | paper 1 | Stages 0–4 complete; H1 supported, H2 null, H3 directionally supported |
| `2026-07-20_b3_dose_response` | paper 1 | B3 degradation absent (AOS self-regulates); H3 null on stage-1 |
| `2026-07-22_b5_central_library` | paper 1 | B5 baseline; the central-library control |
| `2026-07-22_frontier_recovered_scaled` | paper 1 | 20-seed 4M-eval frontier ranking; B5 > B6/B7 |
| `2026-07-24_order_process` | paper 2 | Order significantly changes capability (p = 0.021) |
| `2026-08-29_cost_axis` | paper 1 / paper 3 | Cost-axis rescore; B5 cheapest, B5+planner tied at 4M |
| `2026-08-29_dreaming_pilot` | paper 3 (supp.) | B5D 1M pilot; frontier tied, library 1.7× larger |
| `2026-08-30_b5d_4m` | paper 3 (supp.) | B5D 4M; frontier tied, library 124× more reused |
| `2026-08-31_b5d_nm_1m` | STATUS §F #1 | B5D-NM-cons 9.80 vs B5 10.40, ns |
| `2026-08-31_b5d_nm_aggressive_1m` | STATUS §F #1 | B5D-NM-aggressive 8.80 vs B5 10.40, **p = 0.007** |
| `2026-08-31_b5_heterogeneous_1m` | STATUS §F #2 | B5-strongmdl 9.60 vs B5 10.40, ns |
| `2026-09-22_task_subset_specialization` | STATUS §F #3 | hard15 arm: 0 test-exact (B5-4M also 0); random15: gain = 2× per-task compute |
| `2026-10-31_eval_split_pilot` | STATUS §H / §B1 | Eval-split pilot (B5, 1 seed, 4M): 5/400 solved, all test-exact; the closure closes 0.5 % of eval tasks against ~30 % of training |
| `2026-12-08_owl_class1_1m` | paper 5 | Open-world class 1: the incumbent claims 10.20 solves and verifies 6.60; repair costs 315 evals (≥1,358× cheaper) |
| `2026-12-09_owl_class2_1m` | STATUS §L.2 | Open-world class 2: the adaptation tax is null (B5 − NULL = −0.20, p = 0.68); the arrived tasks are picked up (3.0–3.8 of 10) |
| `2026-12-13_b3_stage1_replication` | STATUS §N / §B3 | Stage-1 replication of paper 1's ranking: **the ordering does not survive the substrate change**; B5 − B0 = +0.00 (ns), B5 − B6 = +1.60 (significant) |
| `2026-12-13_eval_split_stall` | STATUS §P | Hazard 1: a 4 h 51 min stall inside one evaluation — diagnosed, fixed, verified |
| `2026-12-13_test_exact_robustness` | STATUS §O | "Solved" is not "test-exact": the harder the task set, the more the train-fit count overstates capability |
| `2026-12-16_cartesian_stall` | STATUS §Q | Hazard 2: the cartesian primitives `product` / `prapply` — diagnosed, fixed, verified |
| `2026-12-16_quadratic_cost` | STATUS §R | Hazard 3: the quadratic primitives were slow, not just unguarded — made fast rather than policed |
| `2026-12-17_memory_guards` | STATUS §S | Hazard 5: the guard batch — an *escapable* guard, not a missing one; frozen replay 14,600 comparisons, 0 outcomes differ |
| `2026-12-22_eval_split_sweep` | STATUS §U | §B1 eval-split sweep: 10 of 10 runs, 0 failed; B5 − B0 = **−1.20** (ns) on evolution solves — the negative branch of the pre-registered endpoint |

---

## L. Open-world learning — the capability the menu never measured (2026-12-07)

**Built and run: the first experiment of the strand.** The design
([`open-world-learning-spec.md`](open-world-learning-spec.md)) is now
implemented as `clebran/open_world/` and executed. Injection **class 1**
(primitive-semantics permutation) has been run at 1M candidate-evaluations ×
5 seeds × 5 arms, with the Stage-0 validity gates G1–G4 all passing first.
The result is in §L.1 below; the paper is
[`papers/05-open-world/`](papers/05-open-world/).

**The literature position.** Open-World Learning (OWL) is the
established strand addressing exactly this question — detecting,
characterising and adapting to structurally unexpected environmental
changes. The entry points, verified:

- Kejriwal, Kildebeck, Steininger & Shrivastava (2024), *Challenges,
  evaluation and opportunities for open-world learning*, **Nature
  Machine Intelligence** 6, 580–588 — three forms of OWL (weak,
  semi-strong, strong) and the argument that a mature OWL system should
  be **antifragile** rather than merely robust.
- Cruz, Doctor, Funk & Scheirer (2025), *Open issues in open world
  learning*, **AI Magazine** 46(2), e70001 — the eight open issues
  across *Theory of Novelty / Agent Design / Agent Evaluation*,
  identified through DARPA's **SAIL-ON** programme.
- Pinto, Renz, Xue, Doctor & Aha (2022), *Measuring the Performance of
  Open-World AI Systems* — the domain-independent measures this
  direction instantiates: **CDT** (correctly detected trials), **IDN**
  (instances to detect novelty), **FP%** (trials with a false positive),
  and the reaction measures **NRP / ANRP / OTPI / ATPI**. Their
  warning matters here: accuracy, precision, recall, F1, AUC and MCC
  are limited to classification and are *inadequate* for open-world
  learning.
- The rapid-adaptation line (**RMA**, Kumar et al. 2021; **PEARL**,
  Rakelly et al. 2019) and the world-model line (**V-JEPA 2**, Assran et
  al. 2025), which the context-variable mechanism comes from.

**The distinction the menu never measured.** The discovery-bottleneck
menu's #4 (novelty search, arm B5N) varied the **objective** — programs
scored for behavioural novelty instead of task accuracy — and returned
null at 1M × 5 seeds, degenerating once the per-task novelty archive
filled. That is a finding about **novelty as a reward**. It is *not* a
finding about **novelty as something to detect**, which is a different
mechanism in a different place in the agent, and which this rig has
never measured at all. The distinction is the one the OWL literature
treats as load-bearing: **encountering an unfamiliar state of the world
is not discovering that your model of how the world works is wrong.**
Conventional supervised learning is far better equipped for the first
than the second — and a system can detect novelty and still fail to
exploit it, which is exactly the degeneration B5N shows about *rewarding*
novelty.

**What it changes in #7.** The L3 evoker (roadmap A3) currently
specifies "update the L1's argument table on mismatch" — a *patch*. The
mechanism this direction contributes is an **adaptive context variable**
`c_t`: the world model becomes `ẑ_{t+1} = f_θ(z_t, a_t, c_t)`, with
`c_t` inferred from the mismatch pattern, so the agent re-plans under a
new context instead of re-fitting the same arguments. In the repo's
L1/L2/L3 taxonomy this is a **contextual L1** — the perfect interpreter
L1 with a context input. The two directions are one mechanism seen from
two ends: Strand E's E3 builds the context inference, #7's evoker
builds the refinement loop.

**How it would be measured.** Inject a change into the world the agent's
programs live in — a random permutation of the *semantics* of a family
of DSL primitives, applied at an unannounced point — so every stored
abstraction binding a permuted primitive starts producing wrong output,
while every task stays solvable (the change is a bijection on a known
family). The primary endpoint is **not detection**, which is nearly free
on this substrate and would be a lookup dressed as a result; it is
**evals-to-recover**, with **second-novelty cost** as the antifragility
endpoint. The schedule-only null-injection arm is mandatory: if it
produces detections, the harness is **void, not null**.

**Scope of the claim.** This measures adaptation to an unannounced change
*of a known class*. It does not measure the discovery of a novel
mechanism (the case where no value of `c_t` explains the observations);
it says nothing about *sensorimotor* perceptual novelty, because ARC has
no sensorimotor channel to degrade — though it does have a
*situational* perception (recognising what kind of task this is), which
is the repo's discovery bottleneck and which this strand treats as a
first-class phenomenon; and it makes no safety claim (ARC has no
cost-of-error asymmetry). The design does not attempt to expand B5's
reach on the frontier subset, and it does not add to the
discovery-bottleneck tally.

**Frozen data:** [`experiments/2026-12-08_owl_class1_1m/`](experiments/2026-12-08_owl_class1_1m/).
**Paper:** [`papers/05-open-world/`](papers/05-open-world/).

## L.1 Open-world adaptation, class 1 — the world changes mid-run (2026-12-08)

**The experiment.** A random permutation of the *semantics* of the DSL
primitives is installed at an unannounced point in the run, by the evaluator
and not the agent. Because the permutation is a bijection within each type
signature class, every task stays solvable; because behaviourally
indistinguishable swaps are excluded, every change is observable; and because
the permutation is drawn per signature class, 16 of the 69 primitives in the
active subset change, touching 15 of the 30 frontier tasks' reference
solutions (50 %). All four Stage-0 gates passed before any learning ran.

**The arms.** `B5` (the incumbent: never notices), `B5DET` (notices, re-learns
from scratch), `B5R` (notices, repairs each artifact against its own
witness), `B5C` (notices, infers one global relabeling shared by every
artifact), `B5NULL` (the schedule-only control).

**The measurement.** The **verified** solve rate, not bookkeeping: for each
task the lineage claims to have solved, the stored solution is re-run on the
task's demonstration pairs and counted only if it still reproduces them.
Verification runs on a separate evaluator and never feeds back into the
agent's decisions — because under a changed world the lineage's `pop.solved`
flags stay set while the programs behind them are broken, so an arm that
never notices would otherwise look perfect.

**The result, in one line.** The incumbent never recovers (6.60 of 10.20
claimed solves still work; NRP 0.68; censored at ≥ 428,043 evals). The arm
that notices and re-learns does not recover either (6.40 of 10.00; NRP
0.65; censored at ≥ 427,966). The arm that repairs its world model against
its own witnesses is back to its pre-change solve rate in **315
candidate-evaluations** (SD 125), having restored 65 of 65 artifacts — at
least **1,358×** cheaper than cold re-learning, against a pre-registered
threshold of 5×. The joint-context arm gets there in 667 evaluations
(2.12× *more* than local repair, p < 0.001) with a relabeling that is
**correct in 16 of 16 entries** across the five seeds: the context variable
is identifiable by inference; it is not worth its price when every witness
is locally unambiguous. The null control made 18,667 checks with **0
detections**.

**The recognition account holds.** Tasks the agent had solved before the
switch are restored completely, in 315 evaluations; tasks it had not cost
~360,000 evaluations for their first new solve. Adaptation cost is a
function of recognition, not a constant of the learner.

**One correction was needed before the result meant anything.** The first
sweep was discarded: the injected permutation was never uninstalled, so a
reused sweep worker leaked the previous job's permuted world into the next
one, and the detector's polling shifted the detecting arms' pre-switch
trajectories. The arms were therefore facing different worlds. Fixed, and
regression-tested; the discarded run and the diagnostics that found it are
kept at `experiments/2026-12-08_owl_class1_1m/discarded_first_sweep/`.

**Scope.** Injection class 1 only; classes 2 and 3 are separate experiments
and are not pooled with it. Class 3 additionally requires the L3 evoker to
exist (its detector is world-model prediction error). Injected novelty is not
discovered novelty. No safety claim. Nothing here expands B5's reach, so the
discovery-bottleneck tally is unaffected.

**Frozen data:** [`experiments/2026-12-08_owl_class1_1m/`](experiments/2026-12-08_owl_class1_1m/).
**Paper:** [`papers/05-open-world/`](papers/05-open-world/).

## L.2 Open-world adaptation, class 2 — the task stream changes mid-run (2026-12-09)

**The experiment.** Nothing about the primitives changes. At an unannounced
point, **ten tasks the agent has never worked on** enter its pool (K = 10,
drawn deterministically from the addable set: outside the subset, depth D2,
passing the Step-D gate, and solvable with primitives already in the pool —
extending the pool would be a second world change). Nothing is removed.
Arms: **B5** (never notices), **B5NULL** (schedule-only control), **B5DET**
(notices and prioritises the arrived tasks). 1M candidate-evaluations × 5
seeds × 3 arms, run on **both** subsets — the frontier subset §14 was written
against, and the stage-1 subset the frozen class-1 sweep actually used.

**What it found.** On stage-1 (the powered configuration): the **tax is
null** — B5 − B5NULL = −0.20 (p = 0.68), B5DET − B5NULL = −0.60 (p = 0.13),
paired over 5 seeds — so a regime of ten new tasks costs nothing measurable
on the original pool at this budget. **Transfer is real but small**: 3.0
(B5) and 3.8 (B5DET) of the 10 added tasks are solved, against a phase-1
closure baseline of **0 of 10**. **Rule B detects in 5 of 5 runs with 0
false positives**, free of charge. And **§5.7's statistical detector is
unusable**: Rule A fired in **5 of 5 runs of every arm, including the null
control**, at identical epochs — had it been pre-registered as the detector,
the stage would have been void rather than informative.

**The frontier configuration is underpowered.** On the frontier subset at 1M
the arms solve about one task per run, so the tax contrast is a difference of
fractions of a solve (+0.20, p = 0.32; +0.40, p = 0.10). The gates, the
pairing and the regime all behave correctly there; the stage simply cannot
see its endpoint at that budget.

**Two defects found and fixed.** The first sweep lost 8 of its 10 injecting
runs to a `KeyError` on an added task id — the solve-event logger and the
verifier still indexed the task dict captured at the start of the run. Fixed
and pinned by `test_class2_solving_an_added_task_does_not_crash`. Separately,
the class-1 sweep's "frontier" label is wrong: its logs record a 69-primitive
pool and stage-1 task ids, because `run_owl`'s `subset=` argument is not
wired to `CLEBRAN_SUBSET`. A provenance note is now on the class-1 README and
the trap is documented on `run_owl`.

**Scope.** Class 2 is a *transfer* measurement, not an adaptation test, as
§4.3 and §14.1 both predict: every added task is solvable with the agent's
existing vocabulary, so the shift is mild by construction. It does not extend
the class-1 result and does not carry the strand's headline. The
second-novelty (antifragility) test — the strand's strongest claim — is still
unrun.

**Frozen data:** [`experiments/2026-12-09_owl_class2_1m/`](experiments/2026-12-09_owl_class2_1m/).

## M. Subset provenance audit (2026-12-09) — which runs were on which subset?

The rig reads the **active task subset** from the `CLEBRAN_SUBSET` environment
variable (`clebran/subset.py::active_subset_path`), and several drivers accept a
`subset=` argument that is **not** wired to it. A run that meant to use the
frontier subset but did not export the variable silently ran on the default
stage-1 subset. Every baseline run records `pool_size` in its `start` record —
the size of the solver-derived primitive pool of the active subset — and that
fingerprints the subset. `uv run python scripts/subset_provenance_audit.py`
reproduces both tables below from the manifests and the frozen logs.

| subset | composition | pool |
|---|---|---|
| `data/stage1_subset.json` (**the default**) | 10 D1 + 15 D2 + 5 D3 | **69** |
| `data/frontier_subset.json` (current, since the 2026-07-20 reweight) | 25 D2 + 5 D3 | **68** |
| frontier before the reweight (`c62c9be^:data/frontier_subset.json`) | 15 D2 + 15 D3 | **89** |
| eval split (no reference solvers → full registry) | 400 tasks | 160 |
| `hard15_subset` / `random15_subset` | 15 tasks | 54 / 44 |

**What the frozen logs record.**

| log family | pool | subset |
|---|---|---|
| `frontier_b0_seed*`, `frontier_b5_seed*` (4M × 20) | 68 | frontier ✅ |
| `frontier_b1/b2/b3/b4/b6/b7/b8/b9_seed*` (4M × 20) | not recorded; `frontier_` prefix, same sweep | frontier ✅ |
| `b5_4m_seed*`, `b5p_seed*` (4M) | 69 | **stage-1** ❌ labelled frontier |
| `b5_1m_*`, `b5_2m_*`, `b5_500k_*`, `b5-strongmdl_1m_*` | 69 | **stage-1** |
| `b5d_*`, `b5d-nm-*`, `b5a2_*`, `b5l1_*`, `b5l1p_*`, `b5n_*` (paper 4's attacks) | 69 | **stage-1** ❌ labelled frontier |
| `owl_*` (paper 5, injection class 1) | 69 | **stage-1** ❌ labelled frontier (corrected 2026-12-09) |
| `owl2_*` / `owl2s1_*` (class 2) | 68 / 69 | frontier / stage-1, as labelled ✅ |
| `hard15_*`, `random15_*` | 54 / 44 | their own subsets ✅ |
| `eval_split_*`, `_eval_smoke_*` | 160 | eval split ✅ |

**Claims that do not match the evidence.** No number changes; the substrate
label does — and in one case the comparison itself.

1. **Paper 3** ([`papers/03-world-modeling/`](papers/03-world-modeling/)) — the
   4M × 20-seed headline (B5 **12.45 ± 1.15** vs B5+planner **12.35 ± 0.99**)
   and the 500K/1M 3-seed claims are **stage-1** runs, not the "30-task frontier
   subset" the paper and its REPRODUCE name. `b5_4m_seed*` / `b5p_seed*` record
   pool 69; the paper's own unique-to-B5 task `f25ffba3` is a stage-1 task that
   appears in **no** frontier log and in neither version of
   `frontier_subset.json`. Its REPRODUCE exports
   `CLEBRAN_SUBSET=frontier_subset`, which would not reproduce the frozen
   numbers. (The B5 500K control log present locally also records pool 69; the
   planner's 500K/1M logs are not in `logs/`, so their subset is inferred from
   the arm's default rather than verified.)
2. **Paper 4** ([`papers/04-discovery-bottleneck/`](papers/04-discovery-bottleneck/)) —
   all six attacks (practice pool / dreaming, fitness signal, task pool,
   objective / novelty, primitive distribution / L1, operator pool) ran on
   **stage-1** (pool 69) while the paper describes its substrate as the
   "frontier subset (30 tasks: 25 D2 + 5 D3)" and its `meta.json` subtitle says
   "the 30-task frontier". Its `hard15` / `random15` arms are their own
   subsets, as the paper says.
3. **Paper 1 §3.3, the cost-axis table**
   ([`papers/01-communication-cost/paper.md`](papers/01-communication-cost/paper.md)) —
   the **B5** and **B5+planner** rows (12.45, 12.32 solved/30) came from the
   **stage-1** log families, while the B0/B1/B2/B6/B7/B8/B9 rows came from the
   frontier sweep's summaries (`clebran/metrics/cost.py` loads them from
   different sources). The table was therefore **not** a matched-subset
   comparison, and "re-scoring the same 20-seed 4M sweep" was not what it did.
   On the frontier at 4M × 20 seeds B5 solves **2.65/30**
   ([`experiments/2026-07-22_b5_central_library/analysis.txt`](experiments/2026-07-22_b5_central_library/analysis.txt)),
   not 12.45, so the claims resting on that table — "7–10× more cost-efficient",
   "6× more tasks", "≈ 40× per-cell" — were artefacts and are **withdrawn**.
   **Fixed:** the table is now the matched frontier one (B5 2.65 solves,
   1.92M evals/solve, 1.2× B0 and 1.6× B1), frozen at
   [`experiments/2026-08-29_cost_axis/analysis_frontier.txt`](experiments/2026-08-29_cost_axis/analysis_frontier.txt)
   and regenerated by `uv run python -m clebran.metrics.cost --subset frontier`.
   **Paper 1's headline ranking is unaffected**: it is frontier throughout
   (B5 2.65 > B0 2.25 > B7 ≈ B6 > B2 > B1).
4. **Paper 5** — class 1 ran on stage-1; corrected in place on 2026-12-09, with
   a provenance note on the experiment README.
5. **Restatements** — `papers/00-combined/`, this file's §D and §F,
   [`roadmap.md`](roadmap.md) and the root [`README.md`](README.md) repeated
   paper 3's and paper 4's numbers as frontier results; all relabelled.

**Correct as written.** Paper 1's headline ranking, its stage-1 H1/H2/H3 first
test and its stage-1 dose-response; paper 2's B8/B9 curriculum runs (frontier);
the class-2 experiment on both configurations.

**Not assessed.** Paper 2's teach→test probes
(`2026-07-23_transfer_probe`, `2026-07-24_order_process`) are task-level
protocols whose logs carry no `start`/pool record: nothing contradicts their
labelling, and nothing confirms it.

**Data completeness.** `logs/` is gitignored and local-only, and it is not
complete: the cost-axis analysis recorded n = 20 B5 runs at 4M, but only 16
`b5_4m_seed*` logs remain (seeds 6–20). The frozen aggregates in
`experiments/` are the record; the raw logs are not all recoverable.

**What was done about it (2026-12-09).** No experiment was re-run. The labels
were corrected in place across papers 1, 3, 4, 5 and 00-combined, this file,
`roadmap.md` and the root `README.md`; paper 1's cost-axis table was replaced
with the matched frontier re-score above. The two underlying bugs are fixed:

* **`run_owl(subset=...)` was accepted and ignored.** It now selects the
  subset for the duration of the run and restores the environment afterwards,
  the sweep driver passes `--subset` through, the arm CLI has `--subset`, and
  every run records `subset` and `pool_size` in its `start` record. Pinned by
  `test_subset_argument_selects_the_subset_and_is_restored`.
* **`clebran/metrics/cost.py` compared arms across subsets silently.** Each arm
  now carries its subset (from `pool_size` / `subset`, or the documented
  provenance of a frozen summary file), the table shows it, a mixed table says
  so in the output, and `--subset` restricts the analysis to one substrate. The
  frontier B5 logs (`frontier_b5_seed*`) are now loaded, which is what makes
  the matched frontier table possible. Pinned by
  `tests/test_cost_provenance.py`.

**Still open.** Whether papers 3 and 4 should be *re-run* on the frontier
subset — rather than relabelled as the stage-1 results they are — is a research
decision. Nothing here changes any number in them.

---

## N. Two new directions specified (2026-12-13) — specialist teachers, and subset robustness

**No experiment was run for this section.** It records two design specs
written from a request to explore (a) many task-specialist learners teaching
one fresh learner, and (b) whether the existing results hold on different or
harder task sets.

| spec | strand | what it specifies |
|---|---|---|
| [`specialist-teaching-spec.md`](specialist-teaching-spec.md) | **Strand F** | A panel of specialists teaches one fresh learner, versus one learner with a library. Seven arms (including the mandatory order-shuffle and generalist-teacher controls), five gates (void, not null), acquisition cost as the primary endpoint, n = 20 seeds, pre-registered thresholds |
| [`subset-robustness-spec.md`](subset-robustness-spec.md) | **§B3, §B4, and §B2 promoted** | Stage-1 replication of paper 1's ranking; harder-but-learnable difficulty bands; the compositional-OOD split promoted from "scoped" to **prerequisite**; the write-up protocol for the running eval-split sweep |

**What the two questions have in common.** Both point at the same missing
artifact: a **compositional split**. The specialist-teacher strand needs
decomposable tasks, a measurable specialisation signal and shared vocabulary
before it is testable at all; the subset-robustness battery needs a
composition test because it is the only clean measure of whether the library
*recomposes*. So §B2 is now a prerequisite rather than a parallel item.

**Why the specialist-teacher strand is not testable today.** Three of the
project's own results bear on it and all lower the prior: teaching *content*
is neutral and *order* is the active ingredient (paper 2); task-subset
specialisation was null, and its recombination half was never run (#3); and
the library mechanism is real but does not expand reach (papers 1 and 3). On
top of that, the eval split — the obvious place to look for task families —
**fails the decomposability requirement**: 0 cross-task reuse there vs 15 % on
the frontier means there is nothing to compose, so a specialist curriculum
could not help a student even in principle.

**The cheapest open question in the project is now §B3.** Paper 1's ranking
(`B5 2.65 > B0 2.25 > B7 1.85 > B6 1.80 > B9 1.65 > B8 = B2 1.60 > B1 1.45`;
B5 − B6 = +0.85, ~2.2 se) has only ever been measured on **frontier** (25 D2
+ 5 D3, no free closure), while papers 3–5 ran on **stage-1** (10 D1 + 15 D2
+ 5 D3, ~30 % free closure). Re-running the same eight arms on stage-1
closes §M's open question empirically from the other side — and it is hours
of compute, not weeks.

**B3 was built on 2026-12-13 and ran 2026-12-16 → 2026-12-19.** The harness exists:
`scripts/run_b3_stage1_replication.ps1` (8 arms × 20 seeds × 4M evals, 4
workers, chunked with an RSS ceiling) and `scripts/analyze_b3_stage1.py`.
**The analysis script was validated against the frozen frontier data before
use**: pointed at `logs/frontier_<arm>_seed*.jsonl` it reproduces paper 1's
published table exactly (B0 2.25 ± 1.07, B1 1.45 ± 0.94, B2 1.60 ± 0.99,
B6 1.80 ± 1.06, B7 1.85 ± 1.04) and all four of its contrasts
(B6−B1 +0.35, B6−B2 +0.20, B6−B7 −0.05, B2−B1 +0.15). The replication uses
**paired-by-seed** differences, which paper 1 did not; the paired se is equal
or smaller (B6−B7: 0.09 paired vs 0.33 unpaired).

**One hazard was found and avoided before the run.** stage-1 is the *default*
subset, so `run_prefix()` returns `""` and the logs would be named
`b5_4m_seed<N>.jsonl` — **overwriting** `logs/b5_4m_seed6..20.jsonl`, the 15
frozen stage-1 B5-4M logs that define the hard15 subset and are the
matched-compute reference for the #3 task-subset specialisation experiment.
B3 therefore runs against `data/stage1_replication_subset.json`: a
**byte-identical copy** of `data/stage1_subset.json` under a distinct name
(same 30 tasks, same 69-primitive pool — confirmed by
`scripts/subset_provenance_audit.py`), so the logs take their own
`stage1_replication_` prefix and the frozen baseline is untouched.

**The result (completed 2026-12-19; launched 2026-12-16).** **160 of 160
runs, 0 failed** (8 arms × 20 seeds × 4M evals); compute audit passed at 0.01 %
eval spread. The **ordering does not survive the substrate change**: stage-1
orders `B0 > B5 > B1 > B2 > B7 > B8 > B9 > B6`, against paper 1's frontier order
`B5 > B0 > B7 > B6 > B9 > B8 = B2 > B1`. The two pre-registered readings:

| contrast | frontier (paper 1) | stage-1 (§B3) | reading |
|---|---|---|---|
| **B5 − B6** | +0.85 (~2.2 se) | **+1.60** (se 0.43, p = 0.000, n = 20) | **significant on both → substrate-robust** |
| B5 − B0 | +0.40 (ns) | **+0.00** (se 0.32, p = 1.000, n = 20) | null |

So the pre-registration's *positive* branch is the one that happened: the
falsification — a central library beats a diverging constrained channel — holds
on both substrates, and **§M's provenance gap is moot** (§M asked whether the
ranking would survive a substrate change; the ranking does not, but the
*falsification* does, which is the claim the paper makes). The corollary is the
scoping result: the library's *lead over a plain single population* is
within-distribution, and its advantage over a *diverging channel* is not.
The cost axis also moves with the substrate — on stage-1 B0 is nominally
cheapest (318,792 vs B5's 320,513 evals/solve).

Record: [`experiments/2026-12-13_b3_stage1_replication/`](experiments/2026-12-13_b3_stage1_replication/README.md).
Frozen analysis: [`analysis.txt`](experiments/2026-12-13_b3_stage1_replication/analysis.txt).
Analysis script: `scripts/analyze_b3_stage1.py`.

**Also recorded: the eval-split sweep (roadmap §B1) was restarted on
2026-12-13.** It had been parked at **1 of 10 runs complete** since
2026-11-05 (B0 seed 4 done, 10 solved; three runs checkpointed and
resumable, two to restart, four not started). The restart exposed a real
backward-compatibility bug: checkpoints written before December carry no
`Evaluator.world_version` key, and unpickling restores `__dict__` without
calling `__init__`, so every resumed run died with
`AttributeError: 'Evaluator' object has no attribute 'world_version'`.
Fixed by `Evaluator.__setstate__` defaulting the attribute to 0 (those runs
never changed the world), pinned by
`tests/test_fitness_checkpoint_compat.py`. The sweep now resumes past epoch
100 on `eval_split_b0_13m_seed1` with `CLEBRAN_SUBSET=eval_split` set
explicitly — without it the child processes would inherit the default
stage-1 subset and write eval-split-named logs over stage-1 data, which is
the provenance failure this section exists to prevent.

**The sweep finished on 2026-12-22** — 10 of 10 runs, 0 failed, after three
launches (one stalled on the 17.7 GB balloon, one on the cartesian product,
one clean). The result is §U.


## O. The counting rule: "solved" is not "test-exact" (2026-12-13)

**The reward and the held-out check ask different questions.** `solved` asks
whether a program reproduces **every train pair**; `Evaluator.test_exact` asks
whether it also reproduces the **test** pair, and its own docstring says
"not part of the reward — used only for reporting". On ARC-AGI a program that
fits the train pairs but misses the test output is not a solution. Paper 1's
cost axis is built on the first count.

Re-scoring the 160 frozen frontier logs under the second count
(`scripts/analyze_test_exact_robustness.py`, self-checking: it reproduces
`analysis_frontier.txt` to the digit before printing anything):

| | train-fit rule | test-exact rule |
|---|---|---|
| best arm | B5, 1,920,053 evals/solve | B5, 1,996,721 |
| second | B0, 2,333,510 | B0, 2,550,179 |
| worst | B1, 3,140,693 | B1, 3,298,588 |
| middle five | ordered B7 > B6 > B9 > B8 > B2 | ordered B2 > B7 > B6 > B8 > B9 |
| paired contrasts keeping their sign | — | **10 of 11** (the flip is B9 − B2, +0.05 → −0.10, already ~0) |

**Paper 1's headline stands**: the library buys the cheapest acquisition and
the divergent-lineage arms do not beat it, and every arm's cost *rises* under
the stricter rule. What does not stand is the **ranking of the middle five
arms** — four rank positions move — so those should be reported as a band.

**The gap widens with difficulty**, which is the operational consequence:

| substrate | claimed | train-only | rate | cost shift |
|---|---|---|---|---|
| stage-1 (B5-4M, 15 seeds) | 182 | 3 | 1.6 % | 1.014x |
| frontier (8 arms x 20 seeds) | 520 | 57 | 11.0 % | 1.038-1.219x |
| eval split (B0-13M, seed 4) | 10 | 2 | 20.0 % | 1.250x |

**Rules that follow, and apply to every arm still to be run:**

1. The eval-split write-up (§B1 / §R4) counts **test-exact** solves. The
   headline for B0 seed 4 is **8 test-exact out of 400**, not 10.
2. Every harder-or-different task set (§B4 / §R2) is scored under **both**
   rules from the start, because the rules separate more as the substrate gets
   harder.
3. `clebran/metrics/cost.py` still reports the train-fit rule. That is
   unchanged — it is the frozen table's definition — but any *new* table must
   carry the test-exact column beside it.

**This is a re-score, not a correction.** No run was executed, no published
text changed, and the frozen artefacts are untouched. Record:
[`experiments/2026-12-13_test_exact_robustness/`](experiments/2026-12-13_test_exact_robustness/).

**Live operational state (2026-12-13, ~16:50).** The eval-split sweep is
running at a **measured 1,164 evals/s** wall-clock (150 s sample; instantaneous
epoch rate ~1,600 evals/s). That corrects an earlier estimate of "~370
evals/s" that put the sweep 2-4 days out: the real figure is **~19-27 h** for
the remaining 9 runs (106.8M evals), not days. B3 remains queued behind it
(`scripts/run_b3_stage1_replication.ps1`, waiting on the sweep's PID). Running
B3 concurrently is *methodologically safe* — the compute unit is
candidate-evaluations, there is no wall-clock cutoff in the search path, and
the arms seed deterministically — so the only constraint is RAM: the sweep
holds ~1.1 GB, and B3's 4 workers are capped at 2.5 GB each (13.6 GB free).

> **Update (2026-12-24).** This is a snapshot of 2026-12-13, not the current
> state. B3 ran **2026-12-16 → 2026-12-19** and is complete (§N); the eval-split
> sweep finished **2026-12-22** (§U).


## P. The interpreter guards: a five-hour stall, found and fixed (2026-12-13)

**The eval-split sweep stalled for 4 h 51 min on one candidate.** It made
progress to `eval_split_b0_13m_seed2` epoch 8 (1,737,748 evals) and then
wrote nothing for nearly five hours while burning a core at 100 %. The
checkpoint machinery was fine and the plan status was correct. The crash is
**reproducible from the run's checkpoint**, so every retry of that chunk was
a guaranteed stall.

**Two hazards, both in the guard on candidate programs** (found by running
the chunk under `faulthandler`):

1. **Memory.** The size guard ran *after* the primitive had materialised
   its output. `upscale` factors compose across statements, so a
   nine-statement program can ask for a grid far larger than the machine
   can allocate -- and the allocation kills the process with a Windows
   access violation before the guard sees it.
2. **Time.** `manhattan` compares every cell of one patch with every cell
   of the other, and `gravitate` calls it up to 42 times. The stalling
   candidate was `upscale(in, SEVEN)` -> `asobject` -> `gravitate`: a
   44,100-cell object compared against itself ~8e10 times **per
   evaluation**.

**The fix** (`clebran/dsl/interpreter.py`): both guards now run *before*
the primitive. `_check_projected` computes the size a primitive is about
to produce and refuses the call when it exceeds the same cap the old
post-call guard applied -- so the accept/reject set is unchanged, the
allocation just never happens. `_check_quadratic` refuses `manhattan`,
`adjacent` and `gravitate` when either patch has more than 1,000 cells (an
ARC object has at most as many cells as the grid it came from, <= 900).

**It does not change any frozen result.** The projection reproduces the
post-call metric exactly; the work bound bites only where the old code
hung (a frozen run managed ~0.4 ms per evaluation, so a candidate costing
hours cannot have been in it); and no frozen run ever solved a task with
`manhattan`, `adjacent` or `gravitate`. A direct stage-1 measurement
(B0, 300k evals) found the largest patch handed to the quadratic family
was 900 cells -- a whole grid -- and no quadratic call at all.

**Verified end to end:** the chunk that had stalled for five hours was
re-run under the fix, **reached epoch 9** (1,795,785 evals) and went on to
epoch 11, where the old run never got. The stalling candidate is now
refused in 19 ms. The guards are free (4,000 programs: 0.151 s with the
projection, 0.180 s without -- within noise).

Reproduction: [`scripts/repro_interpreter_blowup.py`](scripts/repro_interpreter_blowup.py).
Tests: `tests/test_interpreter_size_guard.py` (7 tests). Record:
[`experiments/2026-12-13_eval_split_stall/`](experiments/2026-12-13_eval_split_stall/README.md).

**A correction to an earlier figure.** I reported the sweep running at
~370 evals/s and finishing in 2-4 days. The measured wall-clock rate is
**1,164 evals/s** (150-second sample), so the sweep was always about a
day out, not four. That corrected figure is what makes running B3 and the
sweep at the same time worth considering.

**What is affected by the version change.** The eval-split sweep's first
two runs (B0 seed 1 and seed 4) were completed under the old interpreter;
the rest are being produced under the new one. The comparison the sweep
exists to make -- B0 vs B5 at matched compute -- is between arms, and both
arms of the remaining runs are produced under the same interpreter. B3 is
unaffected: it runs on stage-1, where neither guard fires.


## Q. The same sweep stalled again, on a cartesian product (2026-12-16)

**The December fix was necessary but not sufficient.** With the 2026-12-13
guards in place the eval-split sweep ran another five hours and then stopped
dead the same way: `eval_split_b0_13m_seed2` wrote epoch 241 and nothing
for two hours and forty-five minutes, while the process grew to **18 GB**
of resident memory.

**The hazard was a third one, in a family the December fix did not cover.**
Re-running the chunk under `faulthandler` put 19 of 182 stack dumps inside
`clebran/dsl/_vendor/dsl.py:420 in product` --

```python
def product(a: Container, b: Container) -> FrozenSet:
    return frozenset((i, j) for j in b for i in a)
```

The candidate was `upscale(in, SEVEN)` -> `asobject` -> `product(obj, obj)`:
a 44,100-cell object multiplied by itself, **1.9 billion pairs**, built
before anything could refuse them. `_check_projected` covers the primitives
that *grow a grid*; `_check_quadratic` covers the primitives that *compare
two patches cell by cell*. `product` does neither -- it is a **cartesian**
primitive, and it was unguarded. `prapply(fn, a, b)` has the identical
shape and was equally unguarded.

**The fix** (`clebran/dsl/interpreter.py`): a third guard, `_check_cartesian`,
again running before the primitive.

- For `product` the refusal is **exact**. The number of distinct pairs is
  exactly `distinct(a) x distinct(b)`, because `(i, j)` equals `(i', j')`
  exactly when `i` equals `i'` and `j` equals `j'`. The pre-call
  projection therefore reproduces the post-call collection guard's decision
  for every possible input -- the accept/reject set is unchanged, the set is
  simply never built.
- For `prapply` the bound is on the cartesian *iteration* rather than on
  the result (the function may collapse distinct pairs), which is the same
  kind of work bound as `_check_quadratic`.

The stalling candidate is now refused in **48 ms**.

**No frozen result changes.** `scripts/verify_guards_against_frozen.py`
replays every program a frozen run actually solved -- every `solve` event in
`logs/*.jsonl`, against the task's own input grid -- and compares the
outcome with the guards on and off:

```
solve events found in frozen logs : 642
program x grid comparisons run    : 2062
outcomes that differ              : 0
```

For `product` the guard is algebraically exact, so no candidate anywhere can
change its decision. For `prapply` (a work bound) the census over those
642 frozen solved programs shows **0** uses -- and the bound only refuses
calls that iterate more than 500,000 times, i.e. over half a second of work
per evaluation, which a frozen run averaging 0.4 ms per evaluation cannot
have contained.

**Verified**: `tests/test_interpreter_size_guard.py` -> 11 passed.
Reproduction: `scripts/repro_interpreter_blowup.py` (now three hazards).
Record: [`experiments/2026-12-16_cartesian_stall/`](experiments/2026-12-16_cartesian_stall/README.md).


## R. The third stall: the quadratic primitives were slow, not just unguarded (2026-12-16)

**The eval-split sweep stalled a third time**, and this one exposed a
mistake in the December fix's reasoning.

With both guards in place, `eval_split_b0_13m_seed3` resumed from epoch 60,
wrote epoch 61, and then grew to **10.6 GB** of resident memory over three
minutes. The chunk's own 2,500 MB ceiling never fired: it is checked
between tasks, and the memory went up inside one of them.

**The measurement that justified the December guard could not have observed
what it claimed.** It read:

> A direct measurement on stage-1 (B0, 300k evals, instrumented) found ...
> no `manhattan`/`adjacent`/`gravitate` call at all.

But stage-1's primitive pool is **69 primitives**, and those three are **not
in it** -- "no call at all" was guaranteed by the pool, not by the search.
The eval split's pool is **all 160 primitives**, so it had all three in
reach throughout, and the guard's 1,000-cell ceiling allowed the very case
that mattered: a **900-cell object**, which is an ordinary 30x30 ARC task's
worth of cells, not an artefact.

**What that costs.** `adjacent(a, b)` is defined as `manhattan(a, b) == 1`,
which compares every cell of `a` with every cell of `b`; `gravitate` calls
it up to 42 times. Measured:

| | vendored |
|---|---|
| `gravitate`, 625-cell object | 7.95 s per evaluation |
| `gravitate`, 900-cell object | **18.4 s per evaluation** |

The eval split evaluates every candidate on **400 tasks**, so one such
candidate costs about two hours -- and churns through enough transient
allocation to push the process into gigabytes. That is both the stall and
the 10.6 GB.

**The fix is a speedup, not a guard.**
[`clebran/dsl/fast.py`](clebran/dsl/fast.py) reimplements `adjacent`,
`manhattan` and `gravitate` with the **same answers** and a fraction of the
cost; the vendored `clebran/dsl/_vendor/dsl.py` (Hodel's arc-dsl) is left
unmodified and the registry substitutes the local versions.

- `adjacent`: "is the minimum L1 distance exactly 1?" is answered by "do
  the patches share no cell, and does some cell of `a` have a 4-neighbour
  in `b`?" -- O(|a| + |b|) instead of O(|a| x |b|).
- `manhattan`: identical, except `toindices(b)` is computed once.
- `gravitate`: identical line for line, using the fast adjacency. (Needed
  on its own: the vendored `gravitate` resolves `adjacent` from its own
  module globals, so replacing the registry's `adjacent` alone would have
  left the 18-second cost in place.)

**18.4 s per evaluation becomes 47 ms** (435x). The accept/reject set is
untouched: the same calls are accepted and refused, they just cost less.

**Verified:**

| check | result |
|---|---|
| `adjacent` vs vendored, 6,000 random shapes (incl. 327 empty-patch errors) | **0 mismatches** |
| `manhattan` vs vendored, 2,000 random shapes | **0 mismatches** |
| `gravitate` vs vendored, 2,500 random shapes | **0 mismatches** |
| 400-solver reproduction gate, fast vs vendored | **399/399 identical, 0 differ** |
| frozen solved programs replayed (`scripts/verify_guards_against_frozen.py`) | 675 programs, 2,163 comparisons, **0 differ** |

The first draft of the `adjacent` rewrite was wrong -- it answered True for
overlapping patches, because the vendored definition is "the minimum
distance is exactly 1" and a shared cell makes it 0. The equivalence test
caught it on 2,736 of 4,000 random pairs, and it is now pinned by
`test_overlapping_patches_are_not_adjacent`.

**Live measurement on the eval split** (the chunk that used to stall): the
quadratic family is called 192 times per window with a maximum product of
608,400 cells, and costs **1.2 s in total** with the fast implementations.
The same chunk reaches epoch 61 in 48 s, against 71 s before the fix.

Record: [`experiments/2026-12-16_quadratic_cost/`](experiments/2026-12-16_quadratic_cost/README.md).
The December record carries a correction.

## S. A batch of guards: the fifth hazard was an ESCAPABLE guard (2026-12-17)

`eval_split_b0_13m_seed3` was resumed from its checkpoint (epoch 60) and
grew to **17.7 GB** of resident memory in about four minutes. The chunk's own
2,500 MB ceiling could not fire: the ceiling is checked between tasks, and
the memory went up inside a single one.

**The candidate**, reconstructed by tracing every primitive call to a flushed
file and freezing the trace when the process ran out of memory:

```
x0 = height(I)
x1 = hsplit(I, x0)
x2 = power(asobject, x0)      # asobject applied 30 times
x4 = valmax(x1, x2)           # called once per split, plus once more
```

`asobject` enumerates its container and then enumerates **each element of
it**. For a grid that is one entry per cell; for an **object**, each element
is a `(value, (row, col))` pair, so it yields **two** entries per cell.
`asobject` applied to an object therefore doubles it, and applied *n* times
asks for `2**n` times the memory. `power(asobject, 30)` on a 30-cell strip
asks for `30 * 2**30` elements.

**Why the guards did not catch it.** Every check the interpreter had ran on
the *outermost* call, inside `_invoke`. But `valmax` is
`compfunc(max(container, key=compfunc, default=0))` — the call to `compfunc`
happens **inside** the primitive, and `compfunc` is a closure built out of
the **raw** primitive function. The interpreter never saw one of the thirty
`asobject` calls. Every higher-order primitive in the DSL (`lbind`, `rbind`,
`compose`, `chain`, `fork`, `power`, `matcher`, `apply`, `valmax`, `argmax`,
...) called back into user code **unguarded**.

The hazard class is reachable from stage-1 too: its 69-primitive pool
contains `apply`, `argmax`, `argmin`, `compose`, `lbind`, `mapply`, `papply`
and `rbind`. Only this particular candidate is eval-split-only, because
`asobject`, `power` and `valmax` are not in that pool.

### The batch

1. **The guarded primitive.** A primitive handed to another primitive is
   handed over as a wrapper that re-runs the pre-call checks with the
   arguments it is really called with, and checks the result before it can
   be kept. The wrapper keeps the primitive's **arity**, because `lbind` and
   `rbind` read `function.__code__.co_argcount` to decide how many arguments
   they fix — a wrapper with the wrong arity would change what a candidate
   *means*, which would be a change to the search space rather than a safety
   improvement.
2. **An exact `asobject` projection.** `asobject(value)` produces exactly
   `sum(len(e) for e in value)` elements, with no deduplication possible, so
   the pre-call projection reproduces the post-call guard's decision call for
   call. The doubling chain is refused where it crosses the collection cap:
   the 17.7 GB balloon becomes a **3.2-second refusal**. Also added: an
   exact `cellwise` projection and a peak-memory `merge` projection.
3. **A per-evaluation budget.** Each value was capped; their **sum** was
   not. The budget counts the cells materialised by one evaluation
   (4,000,000) and the primitive calls it makes (1,000,000).
4. **A corrected size metric.** The grid metric was `rows x (width of the
   first row)`, so a ragged grid hid behind a short first row. Grids tall
   enough to be ragged are now measured exactly.
5. **The loader guard.** A task file whose grid is over 100x100 (10,000
   cells), or that is ragged or empty, is refused at load time with a
   message naming the file, the grid and the limit. ARC-AGI-1's largest grid
   across all 800 task files is 30x30 (900 cells), so no real task is
   affected.
6. **The feedback channel.** A refused candidate is an ordinary outcome — it
   scores zero — so without a counter a search grinding against a wall looks
   exactly like a healthy one. Every refusal is counted by reason and the
   counts ride along on **every record the run log writes**, so differencing
   consecutive records gives the refusals of any single epoch. The run's
   **total** is kept in the evaluator, which travels with the checkpoint, so
   a chunked run reports the same total as an uninterrupted one — the
   chunk-equivalence contract (`tests/test_chunked_runs.py`) demands exactly
   that.

Every refusal explains itself: `collection too large: 983040 elements (cap
500000)`.

**Verified:**

| check | result |
|---|---|
| frozen solved programs replayed, whole batch on vs off | 4,779 programs, 14,600 comparisons, **0 differ** |
| guard refusals raised while replaying | none |
| higher-order programmes, guarded vs unguarded register traces | identical |
| all 800 real ARC task files under the loader guard | load, largest 30x30 |
| new guard tests | 20 |
| earlier guard tests | 14 + 7, green |
| interpreter overhead (interleaved, min of 5) | **+1.4% to +1.6%** |

**Two bugs the verification caught**, both of them in the new code and both
of them found by comparing against the old behaviour on real data rather
than by reading the code:

- a **stale wrapper cache** — the registry is replaceable (the open-world
  experiment swaps it to change the world's semantics), and a cache keyed by
  name alone kept handing out the wrapper built around the old
  implementation, so the world change silently did not happen for any
  primitive reached through a closure. Caught by
  `test_injection_keeps_tasks_solvable`.
- an **empty row** — the new size metric indexed a grid's first row without
  checking it had one, so a grid with zero-width rows (which `hsplit`
  produces when the split count exceeds the width) raised `IndexError`
  instead of being measured. Caught by the frozen replay, on a program a
  frozen run had actually solved.

The batch adds refusals, so it is *stricter* than the code it replaces; the
argument that it changes no result is therefore empirical, and it is checked
by replaying every program the frozen runs actually solved with the whole
batch on and off.

Record: [`experiments/2026-12-17_memory_guards/`](experiments/2026-12-17_memory_guards/README.md).

## T. Logging: every run leaves a timestamped log behind (2026-12-21)

The ask was plain: logs to files, timestamps in the filenames, git-ignored,
for any script (bash, Python, PowerShell), plus a way to get rid of the old
ones. The machinery is `clebran/run_log.py`; the cleanup tool is
`scripts/prune_logs.py`.

**The rule.** A run's output goes to `logs/<name>_YYYYMMDD-HHMMSS.log` *and*
still shows on the console as it happens. The name says what ran and when;
two runs of the same script never share a file. `logs/` was already
git-ignored, and root-level `*.log`, `*.out`, `*.err` and `*.fifo` now are
too.

**What is wired.** 43 scripts in `scripts/`, 24 entry points in `clebran/`,
5 shell scripts, 9 PowerShell scripts and the sweep driver — 80 call sites.
`tests/test_run_log.py` fails if a new script is added without wiring, so the
property cannot rot.

**Three shells, three different mechanisms**, because each one's obvious tool
was wrong:

- **Python** — `run_with_log("name", main)` tees stdout and stderr into the
  file. The log file is created *exclusively* (`O_CREAT|O_EXCL`) to reserve
  the name: the scripts start several seeds at once, and two of them starting
  in the same second would otherwise interleave their output into one file.
- **Shell** — a FIFO plus `wait`, not `exec > >(tee ...)`. With a process
  substitution bash forgets the tee when the script exits and the last lines
  of the log are lost; with a FIFO the script waits for it. Measured: 10/10
  runs wrote all 500 lines, before and after.
- **PowerShell** — `Start-RunLog` re-runs the script with the output
  captured. `Start-Transcript` was the obvious tool and is **not** usable
  here: in PowerShell 5.1 it does not capture the output of *native*
  commands, and these scripts are mostly a wrapper around
  `python -m clebran...`, so the native output is exactly the output worth
  keeping. (`Tee-Object` was the second dead end: it writes UTF-16, which
  the usual tools cannot grep. The helper writes UTF-8 without a BOM.)

**Getting rid of the old ones.** `scripts/prune_logs.py` reports by default
and deletes only with `--apply`. It treats the three kinds of file in
`logs/` differently, because they are not equally precious:

| kind | files | rule |
|---|---|---|
| console logs | `.log`, `.out`, `.err` | pruned by age, newest few of each name kept |
| checkpoints | `.ckpt.pkl`, `.ckpt.json` | pruned **only** for a run whose log already carries a summary |
| evidence | `.jsonl`, `plan_*.json` | **never** pruned unless `--include-evidence` is passed |

The checkpoint rule is the one that matters for space: a finished eval-split
run leaves a 450 MB checkpoint that can never be resumed.

**Three bugs the work found**, all in the new code:

- a **wrong relative-import depth** — the codemod that wired the package
  entry points computed the number of dots from the file's path one level too
  shallow, so `clebran/baselines/b0.py` asked for `clebran.baselines.run_log`
  instead of `clebran.run_log`. Found by importing every module in the
  package and checking the name resolved; 61 modules, all green now.
- a **dropped import** — the same codemod decided an import was unnecessary
  because the rewritten text already contained the name it was importing.
- a **`SystemExit` carrying a list** — `python -m clebran.run_log` exited 1
  with the list of pruned files as its "exit code". The reporting now lives in
  `clebran/run_log.py` and both entry points share it, so they cannot drift.

| check | result |
|---|---|
| new logging tests | 29, green |
| every module in `clebran/` imports and resolves `run_with_log` | 61/61 |
| every script in `scripts/` is wired | 43/43 |
| shell scripts with a complete log | 10/10 runs, 500/500 lines |
| PowerShell log | UTF-8, no BOM, native output captured |
| `logs/` and root-level log files git-ignored | yes |

## U. The eval-split sweep is done, and the library does not transfer (2026-12-22)

The §B1 sweep — B0 vs B5, 13M evaluations per run, all 400 ARC-AGI-1 eval
tasks, 5 paired seeds — is **complete: 10 of 10 runs, 0 failed**, after
three launches (2026-11-05, 2026-12-13, 2026-12-21; the middle two were
stopped by the memory hazards of §P, §Q and §R).

| arm | solved | phase-1 | evolution | test-exact | evals/solve (evo) |
|---|---|---|---|---|---|
| B0 | 9.80 ± 1.30 | 2.40 ± 0.55 | **7.40 ± 1.67** | 8.80 ± 1.10 | 1,840,641 |
| B5 | 8.60 ± 1.52 | 2.40 ± 0.55 | **6.20 ± 1.64** | 8.20 ± 1.30 | 2,238,121 |

Paired delta (B5 − B0, evolution solves): **−1.20**, per seed
[0, +2, −4, −3, −1], sd 2.39, SE 1.07, n = 5. B5 is ahead in **one seed of
five**. The two arms are exactly level on the phase-1 closure (2.40 each),
which is what makes the evolution contrast the right one to read: the
closure solves 0.5% of eval tasks against ~30% of training tasks, so on
this split almost every solve has to come from evolution.

**This is the negative branch of the pre-registered endpoint.** Roadmap §B1:
*"Expected payoff if negative: B5's lead shrinks on the eval split — scopes
the claim to within-distribution synthesis. The most useful scoping result
available."* The cost axis agrees: paper 1 had B5 as the *most*
cost-efficient arm on frontier (1.92M vs B0's 2.33M evals/solve), and here
B5 needs **22% more** evaluations per solve than B0.

**It was predicted, and §B3 had already said it.** §B1's own hypothesis was
that B5's library is a *compression* operator and not a *generalisation*
operator. The §B3 stage-1 replication, with 20 seeds and four times the
power, found B5 − B0 = **+0.00 (se 0.32, p = 1.000)**. The three
substrates now read:

| substrate | n seeds | B5 − B0 (evolution solves) | verdict |
|---|---|---|---|
| frontier (paper 1, 4M) | 20 | **+0.40** | the headline |
| stage-1 (§B3, 4M) | 20 | **+0.00** (se 0.32) | null |
| eval split (§B1, 13M) | 5 | **−1.20** (se 1.07) | null, direction against |

**What it is not.** n = 5 with SE 1.07: the 95% interval on the paired
delta is roughly ±3.0, so the data are compatible with "B5 is 4 solves
worse" and with "B5 is 1.8 solves better". The direction is against B5;
the magnitude is not established, and a 20-seed replication would settle
it. The eval split is also not *solved* — 9.8 of 400 tasks is 2.5% — and
§B2's compositional-OOD split is a separate question, still open.

**The pre-registered write-up items.** `subset-robustness-spec.md` §7 fixed
the write-up's contents before the result was known. Two of its three items
were missing from the first version of the record and are now in it:

- **The cross-task reuse rate.** The pilot (4M, one seed) mined 8
  abstractions, used 1, and reused **0** across tasks. At 13M the eval-split
  library mines 9.0, uses 2.8 (30.5 %) and reuses **1.00** across tasks — more
  than the frontier library's 0.15 at 4M, with the same compositional quality
  (topsim 0.332 vs 0.33). So the mechanism *is* alive on unseen tasks, and it
  buys no solves: the library is real and reusable, and it does not expand
  the frontier.
- **The task-family breakdown.** Only **18 of the 400 eval tasks (4.5 %)** were
  solved by anyone, by either arm, on any seed; 382 (95.5 %) are a floor
  neither arm moves, and all 170 tasks tagged symmetry-repair or recolour are
  among them. The whole B0-vs-B5 contrast is made inside the two reachable
  families (`size-change`, 129 tasks; `object-count`, 24), where the two arms
  sit within one task of each other per seed.

The eval split is therefore not merely "harder" than the training subsets —
at 33k evals per task it is *mostly out of reach*, and the part that is
reachable is where the arms are indistinguishable. A floor says nothing about
which arm is better; it says the budget is not what separates them.

**The guards were load-bearing in this very sweep.** The seven runs produced
under the §S guard batch recorded **150,196 refused candidates** (0.16% of
the ~91M evaluations they performed): 139,996 "grid too large", 6,339
"patch too large", 3,481 "collection too large", 380 "evaluation too
large". The "grid too large" family is exactly the balloon class that
reached 17.7 GB in `eval_split_b0_13m_seed3` before the batch landed, and
this sweep ran the whole 400-task split with the **full 160-primitive
registry** — the pool that contains every primitive the hazard needs.
Without the guards those 150k candidates would have been attempted; with
them the sweep ran 9 h 28 min end to end and finished. (B0 seeds 1, 2 and 4
predate the batch and carry no counters.)

Record: [`experiments/2026-12-22_eval_split_sweep/`](experiments/2026-12-22_eval_split_sweep/README.md).
Analysis: `scripts/analyze_b1_eval_split.py`.

---

## V. Paper and documentation audit (2026-12-24) — were the papers up to date?

**No. They were not, and the gaps are now closed.** This section records an
audit of every paper and every always-current document against the December
results, what it found, and what was changed. **No experiment was re-run and no
number in any paper changed** — every fix is a *scope*, a *label*, or a
*status* correction, in the shape §M established on 2026-12-09.

**The headline finding: the papers' central claim was true but unqualified.**
Paper 1's ranking (B5 2.65 > B0 2.25 > …) was reported as *the* verdict. It
is a **frontier-subset** result, and §N and §U now scope it:

| substrate | n | B5 − B0 | B5 − B6 | verdict |
|---|---|---|---|---|
| frontier (paper 1) | 20 | +0.40 | **+0.85** (~2.2 se) | the headline; the falsification |
| stage-1 (§N) | 20 | **+0.00** (se 0.32) | **+1.60** (se 0.43, p = 0.000) | B5−B0 null; B5−B6 holds |
| eval split (§U) | 5 | **−1.20** (se 1.07) | not measured | B5−B0 null, direction against |

Two verdicts, not one: **the library-vs-diverging-channel falsification is
substrate-robust; the library-vs-single-population lead is not.** The cost axis
is a co-endpoint and moves with the substrate (B5 22% more expensive per solve
on the eval split; B0 nominally cheapest on stage-1).

**What the audit found, by category.**

- **Material scoping gaps.** Paper 1's abstract, §3.3 cost axis, §3.6, §4 and
  §5; the combined paper's abstract, §3, §6 and §7 item 5; paper 3's
  "library-mining mechanism transfer directly" (×2) and §5's substrate scope;
  paper 5's eval-split sentence. All now carry the scope.
- **Status errors.** "In flight" / "run once" / "currently running in the
  background (6 of 30 runs)" for work that finished — in `papers/README.md`,
  papers 1, 2, 3, 5, the combined paper, and the combined paper's `meta.json`.
- **Residual §M mislabels.** The 2026-12-09 correction did not reach every
  spot: paper 4's abstract and §4 still said "on this frontier" for runs that
  were **stage-1** (§M item 2), and the combined paper still said
  "frontier-subset ceiling" for paper 3's stage-1 runs (§M item 1). Paper 4's
  `REPRODUCE.md` was **never** corrected at all.
- **Reproduction commands that would not reproduce.** Paper 4's `REPRODUCE.md`
  passed `--subset frontier` for every command, which would have run the
  **68-primitive frontier pool** instead of the frozen **69-primitive stage-1
  pool** — and it listed five of six pilot log filenames wrongly
  (`b5_heterogeneous_1m_seed*.jsonl` for the real `b5-strongmdl_1m_seed*.jsonl`,
  and so on). Paper 3's `REPRODUCE.md` said "used the **stage-1** subset — not
  the stage-1 subset", a copy-paste slip. Both are fixed.
- **A claim `logs/` was committed.** Paper 4's `REPRODUCE.md` said "every
  pilot's logs are committed to `logs/`". `logs/` is **gitignored and
  local-only** — and, per §M, not complete either. Fixed.
- **Counts that had drifted.** The combined paper's `meta.json` still said
  "0-for-4 sweep" (the menu closed at **0-for-6 of 7** on 2026-10-16) and
  "the **four** focused papers" (there are **five**; the combined paper
  summarises three).
- **An evidence-chain gap.** `experiments/2026-12-13_b3_stage1_replication/`
  held a README and **no frozen analysis** — the weakest link in the §N chain.
  `analysis.txt` is now frozen there, regenerated by
  `scripts/analyze_b3_stage1.py`.

**PDF drift.** `papers/build_pdf.py` renders from `paper.md` + `meta.json` and
embeds **no build stamp**, so freshness could only be judged by mtime. Only
`02-how-you-learned-it/paper.pdf` lagged (by ~3 months, with two concrete
content differences: it still asserted "eval split untouched"), but all six
predated the December results. Fixes: every paper's `meta.json` now carries a
`revised` field, the builder prints it on the title page, and all six PDFs were
rebuilt.

**The archive is marked, not rewritten.** `papers/00-combined/paper-source/` is
a frozen July-2026 long-form whose statements ("the eval split has not been
touched", the 5-seed "B5 alone wins by 1.0 solve", pre-relabelling "frontier"
labels) are now false. It is **kept as an archive** with a dated
"superseded" banner at the head of its README rather than rewritten.

**What did not need changing, and why.** Paper 1's *falsification* is
confirmed by §N, not contradicted (+1.60 on stage-1). The discovery-bottleneck
menu status (0-for-6 of 7, only #7 left) was current everywhere. Paper 5's
threats-to-validity, paper 2's §3.1–§3.4 content results, and paper 4's
headline null are all unaffected: §N and §U compare **B5 vs B0**, not
mechanism vs B5, and §M records paper 2's teach→test probes as "not assessed"
for provenance. `README.md` was already correct — it is the in-repo precedent
for the wording the papers now use.

**Convention used.** The five-part one from §M: a dated blockquote at the head
of the affected document; an inline dated block at the withdrawn claim; a
matching `REPRODUCE.md` provenance block; a `STATUS.md` section and a §K index
row; a dated caveat in `papers/README.md`; and a PDF rebuild. **No
pre-registration was edited** — `subset-robustness-spec.md` §R1 and §7 keep
their hypotheses verbatim; only their status lines moved.

