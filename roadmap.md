# Roadmap — open work, organised by research strand

Open bets for the `clebran-arc-agi` rig, organised by research strand.
Each item has a **hypothesis**, **expected payoff** (what the world
looks like if positive / if null), and **build** (rough scaffold). The
ordering within each strand is by priority for that strand; the
ordering across strands is by which strand has the highest expected
payoff if positive.

**What's been done:** [STATUS.md](STATUS.md). **Narrative:**
[FINDINGS.md](FINDINGS.md). **Publishable claims:** [papers/](papers/README.md).

Status as of 2026-10-16. The discovery-bottleneck menu is **0-for-6 of 7 at 1M × 5 seeds**;
the six closed pilots are #1 failure-mode dreaming, #2 heterogeneous
fitness, #3 task-subset specialization, #4 novelty search, #5
learned L1 as proposer (A1 + A3 attempts), and #6 operator
self-modification (A2). Only #7 (L3 evoker, world-modeling capstone)
remains. The four-axis pilots (#1–#4) are frozen in
`experiments/2026-08-31_*` and `experiments/2026-09-22_*` and
`experiments/2026-09-24_novelty_search/`; the structural-change
pilots (#5 A1, #5 A3, #6 A2) are frozen in
`experiments/2026-10-07_a1_l1_proposer/`,
`experiments/2026-10-12_a3_l1_rollout_planner/`, and
`experiments/2026-10-14_a2_operator_self_mod/`. Focused paper at
[`papers/04-discovery-bottleneck/`](papers/04-discovery-bottleneck/).

---

## Reading order

1. **[STATUS.md](STATUS.md)** — what's been done, structured by topic.
2. **This file** — what could be done next, organised by strand.
3. **[FINDINGS.md](FINDINGS.md)** — the narrative of how we got here.
4. **[papers/](papers/README.md)** — the publishable claims.

---

## The structural picture (as of 2026-09-24)

- **Transport is solved.** Paper 1: B5 is 7–10× more cost-efficient
  than every multi-agent arm on the cost axis (paper 1 §3.3); the
  recovered-primitive channel beats isolation but never reaches B0;
  dreaming (B5D) at 4M builds a library 2× larger / 13× more used /
  124× more cross-task-reused than B5, but the frontier remains tied.
  **The library mechanism is the asset; the channel/divergence
  framing is not.**
- **Discovery is open (closing).** The discovery-bottleneck menu is
  **0-for-6 of 7 at 1M × 5 seeds**. Six attacks from six different
  axes (practice pool, fitness signal, task pool, objective, primitive
  distribution, operator pool) all returned null. *No mechanism
  operating inside the current DSL/interpreter/fitness has expanded
  B5's reach at 1M, regardless of which axis you vary, and adding a
  new dimension the lineage can search (a learned L1, a self-modifying
  operator pool) also does not help.* Only the L3 evoker (#7,
  world-modeling capstone) remains — the last bet in the menu.
- **Generalisation is un-validated.** All headline numbers are
  training-split. The eval split and compositional-OOD split have
  never been evolved against.
- **Process / plugability is the loose end of the multi-agent
  premise.** Paper 2 showed content sharing is neutral/harmful at
  matched compute; the multi-agent premise has never been tested in
  the regime where it could pay off (amortisation across N students,
  cross-architecture transfer, curriculum-as-payload).

---

## Strand A — Discovery bottleneck (the structural-change bet)

The discovery-bottleneck menu has run #1–#6 (all null at 1M × 5
seeds). One bet remains — the L3 evoker (#7, world-modeling
capstone). All six closed items *change the substrate*, not the
distribution of budget across the same DSL.

### A3. #7 L3 evoker (9f.4, large, ~2 weeks) — the only remaining bet

**Question.** Can a learned world model that refines itself on
failed predictions (the L3 step of the Agentic World Modeling
literature, arXiv:2604.22748) improve over the perfect-L1 L2
planner?

**Hypothesis.** The B5+planner arm (paper 3) is *budget-conditional*:
useful at 500K-1M (ties B5 at 10/30, 1 unique task), null at 4M
(20 seeds, B5 12.45 ± 1.15 vs B5+planner 12.35 ± 0.99, mean delta
−0.10, t = 0.26). The 4M null is read as "B5 has enough budget
to do the work without the planner's head-start". An L3 evoker that
*practices inside its own simulator* and refines the model when
reality contradicts it could escape this — the dreaming loop over a
learned world model is what the clebran substrate is missing.

**Expected payoff if positive.** The world-modeling direction's
*capstone*: the substrate for studying ARC-AGI-3 (arXiv:2603.24621)
where *Modeling* is one of four required capabilities. Would also
upgrade B5+planner from a budget-conditional result (parity at
starved GP, null at 4M) to a positive integration at all budgets.

**Expected payoff if null.** The 4M null is structural, not a
small-sample effect; even a self-refining world model can't beat B5
at matched compute on this frontier. The world-modeling direction's
value stays in its *substrate* contribution (the trace dataset, the
planner-as-substrate), not in B5 expansion. **Either way — positive
or null — the menu is closed and the natural next move is a
genuinely new substrate (ARCTraj, ARC-AGI-3)**, per the discovery-
bottleneck decision rule.

**Build (rough).** Pick a learned L1 (the GPL1 baseline is the
natural choice — best OOD coverage), wrap it in an L3 wrapper that
rolls out a candidate program, compares predicted to actual, and
updates the L1's argument table on mismatch; compare B5 + L3-evoker
vs B5 at 4M × 20 seeds.

**Pre-conditions met:** trace dataset, KnnL1 / LookupTableL1 /
GPL1 baselines, L2 planner, B5+planner arm at 20 seeds × 4M.

### Strand A — completed items (the structural-change bet, closed null at 1M × 5 seeds)

| # | pilot | kind of attack | result | frozen data |
|---|---|---|---|---|
| 5 | A1 — learned L1 as proposer (B5L1) | add a *new primitive distribution* (L1-as-proposer, geometric-only v1) | **null**; B5L1 = 10.00 ± 0.32 vs B5 = 10.40 ± 0.51 (Δ −0.40) | [`experiments/2026-10-07_a1_l1_proposer/`](experiments/2026-10-07_a1_l1_proposer/) |
| 5 | A3 — L1-as-rollout-engine (B5L1P) | add a *new primitive distribution* (L1 in the planner's rollout, hybrid L1-then-interpreter) | **null**; B5L1P = 10.20 ± 0.20 vs B5 = 10.40 ± 0.51 (Δ −0.20). A3 v1 was a more sophisticated attempt; closing #5 to null | [`experiments/2026-10-12_a3_l1_rollout_planner/`](experiments/2026-10-12_a3_l1_rollout_planner/) |
| 6 | A2 — operator self-modification (B5A2) | add a *new operator pool* (adaptive sub-operator selection with shared credit) | **null**; B5A2 = 10.60 ± 0.51 vs B5 = 10.40 ± 0.51 (Δ +0.20, within SE). Same +0.20 on evo-solved and test-exact. Per-seed reshuffling, no frontier expansion | [`experiments/2026-10-14_a2_operator_self_mod/`](experiments/2026-10-14_a2_operator_self_mod/) |

**Reading the six closed structural-change attacks together**: no
mechanism that *changes the substrate* the lineage can search — a
learned L1 (two different attempts, #5), a self-modifying operator
pool (#6) — expands B5's reach at 1M × 5 seeds. The remaining
question on this rig is whether a *self-refining world model* (#7,
A3 in roadmap) can do what a fixed learned L1 and a self-modifying
operator pool cannot.

---

## Strand B — Generalisation (validating existing results on held-out data)

Independent of the discovery menu. Closes the "does this generalise?"
endpoint that Chollet argues is the *only* interesting one for ARC.

### B1. Stage-5 eval-split generalisation (medium, ~1 week)

**Question.** Do the clebran results — B5 is the cheapest and most
cost-efficient arm at 4M on the 30-task frontier subset — hold on
the **eval split** (the 400 tasks reserved by the spec for the
"genuinely unseen tasks" question)?

**Hypothesis.** All headline numbers are training-split. The eval
split has never been evolved against; the rig has the right hooks
(`CLEBRAN_SUBSET=eval_split` once the subset is built). The
expectation is partial transfer: B5's library mechanism is a
compression operator, not a generalisation operator, so it transfers
less to OOD than to within-distribution tasks.

**Expected payoff if positive.** Confirms the existing B5 result
generalises — the library mechanism is genuinely a generalisation
operator, not just an in-distribution compression operator.

**Expected payoff if negative.** B5's lead shrinks on the eval
split — scopes the claim to within-distribution synthesis. The most
useful scoping result available.

**Build (rough).** Build `data/eval_subset.json` (deterministic
recipe mirroring `subset.py`), run B0 / B5 / B5+planner at 4M × 5
seeds against it (smaller budget than the headline because the
eval split is 400 tasks × 5 seeds × 4 arms).

**Status (2026-10-31).** Built and committed: the eval manifest
(`data/eval_split.json`, all 400 tasks), split-aware task loading, a
solver-free primitive pool for the eval split, and the builder
(`python -m clebran.subset --eval`). Two findings change the recipe:

- **No reference solver exists for any eval task.** Hodel's
  `solvers.py` covers the 400 *training* tasks only, and upstream
  arc-dsl has not published eval solutions (checked at upstream HEAD
  `635de49`). The solver-derived depth proxy (Step A) and the
  reproduction gate (Step D) therefore cannot be computed for eval
  tasks. Rather than invent a proxy that would bias a selection, the
  manifest takes the **whole** split — no selection, no selection bias.
- **The primitive pool is the full registry** (160 primitives, versus
  the 69 derived from the training subset's solvers). That is the only
  leak-free choice, but it makes the planner arm ~10× slower
  (~777 evals/s versus ~8.3k for B5), which is the sweep's main cost
  driver.

Still open: the sweep's per-task budget and arm set. "4M × 5 seeds" is
ambiguous for a 400-task subset — 4M *total* is ~10k evals/task, below
the seeding cost, while per-task-matching the headline needs ~53M per
run.

**Pilot (2026-10-31), and the decision.** `experiments/2026-10-31_eval_split_pilot/`:
B5, seed 1, all 400 eval tasks, 4M evals → **5/400 solved, all
test-exact** (2 by the phase-1 closure, 3 by evolution), 1,076 evals/s,
seeding all 400 tasks cost 1,032,669 evals (26% of the budget). Two
findings shaped the design:

- **The eval split is far deeper than any training subset** — the
  closure solves 0.5% of eval tasks vs ~30% of training tasks (the D1
  bucket). So ~99.5% of an eval solve is an evolution solve, which
  makes the B0-vs-B5 contrast *cleaner* here than on the training
  subsets, where free closure hits swamped it (the Stage-4 verdict's
  "no contested frontier" at 1M). The argument that a cheap budget
  would merely reproduce the 1M null does **not** transfer to the eval
  split.
- **The floor is not zero** — evolution solved three unseen tasks at
  ~7.4k evals/task of evolution compute. At the pilot's solve rate,
  33k evals/task gives ~12 evolution solves per seed for B5 against far
  fewer for B0 (on training, B5 solved 5.5× B0's count at 4M).

**Running:** B0 + B5, 5 seeds, all 400 eval tasks, **13M evals/run
(33k/task)**, ~3.4 h per run, 4 workers (~10 h wall-clock). The 13M
budget is a measurement-driven choice, not the headline-matched 53M
(13.7 h/run): it is enough to separate the arms, and every run is
independent, so the 53M escalation stays available if B0 and B5 come
out level. B5+planner is deferred (it tied with B5 on training, and at
~780 evals/s on the eval pool it costs 19 h/run).

**Running as bounded-memory chunks (2026-11-01).** The first attempt at
this sweep was stopped: a run accumulates allocator memory it never
returns (~3-7 GB/hour per process, measured), and at 22.7 GB RSS with
44k pages/s of paging the machine was thrashing. Every planned run is now
executed as a series of bounded chunks, each in a **fresh process** — the
chunk stops at an epoch boundary, leaves its checkpoint, and the next
process resumes it, with an RSS ceiling as the backstop
(`--chunk-evals 1500000 --max-rss-mb 3500`). The checkpoint round-trip is
exact (`tests/test_chunked_runs.py`: a chunked run reproduces the
uninterrupted summary field for field), so this changes how a run is
*scheduled*, not what it *finds*. The parallel driver also dispatches
runs dynamically now, so the next run starts as soon as a worker frees up
instead of leaving one worker with three 4-hour runs and another with one.

At the point of relaunch: B0 seed 4 complete (10 solved), B0 seeds 1/3
and B5 seed 3 ~35-50% done and resumable, B0 seed 2 to restart from
scratch, five runs not started.

---

### B2. Compositional-OOD split (medium, ~1 week)

**Question.** Do the clebran results generalise across a
*compositional* OOD split (held-out compositions of known
primitives)?

**Hypothesis.** All headline numbers are training-split. Topsim
and cross-task reuse are the only compositional-generalisation
proxies in the rig. A held-out compositional split — same
primitives, different combinations — would close the
compositional-generalisation capability gap (STATUS §I) and
provide a clean test of whether the library mechanism
*recombines*.

**Expected payoff if positive.** The library mechanism is
genuinely compositional — abstractions transfer across
compositions, not just across the same compositions seen in
training.

**Expected payoff if negative.** B5 underperforms a no-library
control on the OOD split — the library mechanism hurts
generalisation. Important scoping result.

**Build (rough).** Build `data/compositional_ood_subset.json`
(same primitive coverage as the frontier subset, distinct
combinations). Run B5 vs B0 at 4M × 5 seeds on it.

---

## Strand C — Process / plugability (the multi-agent premise's loose end)

Paper 2 showed content sharing is neutral/harmful at matched compute;
the multi-agent premise has never been tested in the regime where it
could pay off.

### C1. #8b Negative-transfer test on the B5D library (medium, ~3 days)

**Question.** Does B5 with the B5D-library at 4M (17 abstractions,
12.4 cross-task reuse, topsim 0.22) underperform cold B5 on tasks
that need *disjoint* vocabulary? Is the dreaming harmful?

**Hypothesis.** Dreaming builds a richer library than B5 reaches,
but the dreaming's library is dominated by compositions of the
primitives B5 already had. An agent that internalises that library
may search worse than a naive agent on tasks needing disjoint
vocabulary — negative transfer / plasticity loss. The §8b
diagnostic generalises; this experiment is the concrete test on
the B5D 4M artifact.

**Expected payoff if positive (negative transfer found).** The
dreaming is harmful, the library should not be exported. Mechanism
story: the library biases the search distribution away from
compositions of the same primitives, and disjoint vocabulary falls
outside the biased distribution.

**Expected payoff if negative (taught ≤ cold).** The dreaming
library is uniform across tasks; safe to export and roll out as the
B5 default.

**Build (rough).** Pick 5 tasks disjoint from the dreaming's
seed set; run cold B5 vs B5 seeded with the B5D library at 1M × 5
seeds; compare on frontier / test-exact.

---

### C2. #8a Amortization gap (medium, ~1 week)

**Question.** At what N does a shared curriculum become cheaper
per-student than per-student cold B0?

**Hypothesis.** Per-student taught cost is `L + T` (learn curriculum
+ solve target); per-student untaught cost is `U` (solve target
without curriculum); teacher discovery cost is `C` (paid once).
Amortisation wins when `C + N(L + T) < N·U`, i.e. `N > C / (U −
L − T)`. The probe found ~2× (`L + T` ≈ `U / 2`); crossover is
`N > 2C / U`.

**Expected payoff if positive.** Validates the "leave a curriculum"
architecture for *many-agent* settings. The clebran rig is
inherently multi-agent; if amortisation kicks in at small N, the
B8/B9 curriculum channel becomes worth revisiting with a real
multi-student harness.

**Expected payoff if null.** The ~2× probe was a per-student
artefact that doesn't amortise. The transport layer (B5's library
mechanism) is the only scalable knowledge-sharing mechanism on the
rig.

**Build (rough).** Three arms (cold / shared-curriculum /
per-student-unique-curriculum) at N = 1, 2, 4, 8; compare total
compute to reach a fixed competence bar.

---

### C3. #7b Curriculum as a fourth channel payload (medium, ~1 week)

**Question.** Does sharing *tasks* (curriculum payload) cross the
channel better than sharing *code* (abstraction payload, B6/B7)?

**Hypothesis.** Sharing code assumes a shared substrate and can
transplant a subroutine the receiver can't contextualise. Sharing
*tasks* is substrate-agnostic and lets the receiver integrate the
concept in its own representation — plausibly more robust across
divergent lineages (the whole H1 premise). The constrained
curriculum — few, well-chosen tasks (bounded length = the
bandwidth knob) — is also the most information-bottleneck-pure
payload: a teacher is forced to compress what it knows into a
handful of maximally-instructive tasks.

**Expected payoff if positive.** A fourth channel payload with a
sharp mechanism story. If constrained-curriculum beats
unconstrained-curriculum, the H3 story (constraint-regime null)
re-opens on a new payload — a real surprise.

**Expected payoff if null.** The H3 null extends to the curriculum
payload too; the constraint story is robust across all four
payload types.

**Build (rough).** Build a curriculum-payload mode alongside
fragment/signal/abstraction; add B10 / B11 arms; run at matched
compute on the frontier subset.

---

## Strand D — Pluggability (cross-architecture transfer)

### D1. #9c Pluggable learners + cross-architecture curriculum transfer (large, ~2 weeks)

**Question.** Does a curriculum built for learner A speed up learner
B when learner A ≠ learner B?

**Hypothesis.** A curriculum is (input, output) grid pairs, with no
shared representation assumed. That makes a sharp test available
that no other payload allows: build a curriculum with learner A as
teacher, measure the acquisition-efficiency gain for learners B
and C. Gain transfers across architectures → curricula encode
*task structure*, and "how you learned it" is a property of the
material, not the student (strong). Gain is architecture-specific
→ teachers overfit their students (caution).

**Expected payoff if positive.** Curricula become a *reusable
artefact* — the sharpest way the clebran rig can say something
that generalises beyond its own learner.

**Build (rough).** Define a minimal `Learner` interface
(`solve(task, budget) -> program | None` + library/state). Back it
with ≥3 genuinely different learners: the existing typed GP, a
brute-force depth-bounded enumerator, a retrieval/nearest-neighbour
learner over seen solutions.

---

## Completed items (the discovery-bottleneck menu, 0-for-6 of 7 at 1M × 5 seeds)

| # | pilot | kind of attack | result | frozen data |
|---|---|---|---|---|
| 1 | failure-mode dreaming (B5D-NM-cons, B5D-NM-aggr) | change the *practice pool* (targeted) | **null**; B5D-NM-aggr regresses (−1.6, p = 0.007) | [`experiments/2026-08-31_b5d_nm_1m/`](experiments/2026-08-31_b5d_nm_1m/), [`experiments/2026-08-31_b5d_nm_aggressive_1m/`](experiments/2026-08-31_b5d_nm_aggressive_1m/) |
| 2 | heterogeneous fitness (B5-strongmdl, λ = 1.5) | change the *fitness signal* (parsimony pressure) | **null**; produces *shorter*, not *more compositional*, programs | [`experiments/2026-08-31_b5_heterogeneous_1m/`](experiments/2026-08-31_b5_heterogeneous_1m/) |
| 3 | task-subset specialization (B5-hard15, B5-random15) | change *what the lineage searches on* (subset) | **null**; hard subset out of reach at 1M, also at 4M | [`experiments/2026-09-22_task_subset_specialization/`](experiments/2026-09-22_task_subset_specialization/) |
| 4 | novelty search (B5N) | change the *objective* (behavioral diversity) | **null**; finds the same 6 easy tasks B5-1M also finds (100% overlap); novelty-as-objective degenerates | [`experiments/2026-09-24_novelty_search/`](experiments/2026-09-24_novelty_search/) |
| 5 | A1 + A3 — learned L1 as proposer (B5L1, B5L1P) | add a *new primitive distribution* (substrate) | **null**; A1: Δ −0.40, A3: Δ −0.20; both within noise | [`experiments/2026-10-07_a1_l1_proposer/`](experiments/2026-10-07_a1_l1_proposer/), [`experiments/2026-10-12_a3_l1_rollout_planner/`](experiments/2026-10-12_a3_l1_rollout_planner/) |
| 6 | A2 — operator self-modification (B5A2) | add a *new operator pool* (substrate) | **null**; Δ +0.20 on every metric, within SE; per-seed reshuffling, no frontier expansion | [`experiments/2026-10-14_a2_operator_self_mod/`](experiments/2026-10-14_a2_operator_self_mod/) |

Reading the six together, the cheapest is: **no mechanism operating
*inside* the current DSL/interpreter/fitness on the 30-task frontier
will expand B5's reach at 1M, regardless of which axis you vary, and
adding a *new dimension* the lineage can search (a learned L1, a
self-modifying operator pool) also does not help.** Only #7 (L3
evoker, world-modeling capstone) remains. Focused paper:
[`papers/04-discovery-bottleneck/`](papers/04-discovery-bottleneck/).

---

## Build order across strands

**Discovery-bottleneck strand** (the structural-change bet):
A3 (L3 evoker, ~2wk) is the only remaining bet — A1 (L1
proposer) and A2 (operator self-mod) have closed null. After A3
either way, the discovery menu is *structurally* closed and the
right next move is a new substrate.

**Generalisation strand** (independent of the menu, can run in
parallel): B1 (eval split, ~1wk), B2 (compositional OOD, ~1wk).
These validate the existing results on held-out data rather than
attempt new discoveries.

**Process / plugability strand** (the multi-agent premise's loose
end): C1 (B5D negative transfer, ~3d), C2 (amortization gap,
~1wk), C3 (curriculum payload, ~1wk), D1 (pluggable learners,
~2wk). These test the clebran's multi-agent premise in the regime
where it could actually pay off (amortisation across N students,
cross-architecture transfer, curriculum-as-payload).

**Cheapest first sweep:** C1 (3d) → B1 (1wk) → C2 (1wk) → B2 (1wk)
→ C3 (1wk) → D1 (2wk) → A3 (2wk). A1 and A2 have closed null.