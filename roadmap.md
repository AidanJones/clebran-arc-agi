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

**Added 2026-12-07 — Strand E (open-world adaptation).** A new strand
sits alongside the menu: it asks whether the learner can detect that
its model of the world is wrong, characterise the change, and adapt
without relearning — a capability the menu has never measured (#4 varied
the *objective*, not detection). Specified in
[`open-world-learning-spec.md`](open-world-learning-spec.md); nothing
built or run yet. It also supplies the `c_t` context mechanism that A3
(#7 L3 evoker) is missing, so A3 and E3 are one mechanism seen from
two ends.

**Added 2026-12-13 — Strand F (specialist teachers) and the subset-robustness
battery.** Two new directions, both specified but not built:
[`specialist-teaching-spec.md`](specialist-teaching-spec.md) (Strand F: many
specialists teach one fresh learner, versus one learner with a library) and
[`subset-robustness-spec.md`](subset-robustness-spec.md) (B3/B4 plus the
promotion of B2 to a prerequisite). The two share one artifact — a
**compositional split** — which is the substrate the specialist-teacher
strand needs and the cleanest available test of whether the library
*recomposes*. The central-library verdict has never been measured on the
stage-1 subset that papers 3–5 actually ran on, and that is the cheapest
open question in the project (B3).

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
- **Open-world adaptation is specified, not built.** The rig has never
  measured whether the learner can detect that its model of the world
  is *wrong* — only whether novelty can serve as a *reward* (#4, null).
  Strand E specifies that measurement, on a substrate change that needs
  no new external data or code: break the world's rules mid-run and
  price the adaptation. See
  [`open-world-learning-spec.md`](open-world-learning-spec.md).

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

**Mechanism, specified (2026-12-07).** "Update the L1's argument table
on mismatch" is a *patch*. The mechanism this bet actually wants is a
**context variable** `c_t` — the action-conditioned world model
`ẑ_{t+1} = f_θ(z_t, a_t, c_t)`, where `c_t` is inferred from the
mismatch pattern rather than written into by hand, so the evoker can
*re-plan under a new context* instead of re-fitting the same
arguments. Strand E below is the same mechanism seen from the other
end: E3 builds the context inference that this evoker needs, and this
evoker builds the refinement loop that E3's context needs. **One
mechanism, two views — not two bets.** Full design, metrics and
validity gates: [`open-world-learning-spec.md`](open-world-learning-spec.md).

**The dependency, stated plainly.** Strand E's class-3 arm (a task
family's rule changes — E4) *requires* this evoker: in that case there
is no broken binding to notice, so the only authentic detector is the
world model's own prediction error — the same signal this bet refines
on. Building A3 therefore buys a second, independent test of #7, and
running A3 first is not a detour from Strand E but its prerequisite.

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

**Launched 2026-11-01, completed 2026-12-22:** B0 + B5, 5 seeds, all 400
eval tasks, **13M evals/run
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

**Done (2026-12-22).** 10 of 10 runs complete, 0 failed, after three
launches (the December ones were stopped by the memory hazards of §P/§Q/§R;
the guards of §S made the third one run clean). B0 9.80 ± 1.30 solved vs
B5 8.60 ± 1.52; paired delta on evolution solves **−1.20** (se 1.07, n=5),
and the cost axis reverses with it (B5 needs 22% more evals/solve). This is
the **negative** branch of the endpoint — and §B3 had already found the same
null on stage-1 with 20 seeds (+0.00, se 0.32) — so paper 1's B5 > B0
ranking is now scoped to within-distribution synthesis rather than
generalisation to unseen tasks. A 20-seed replication would fix the
magnitude; the protocol supports it unchanged. Record:
`experiments/2026-12-22_eval_split_sweep/`.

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

**Promoted to prerequisite (2026-12-13).** B2 is now also the **substrate**
the specialist-teacher strand needs — see
[`specialist-teaching-spec.md`](specialist-teaching-spec.md) §3.3, and the
full design in [`subset-robustness-spec.md`](subset-robustness-spec.md) §R3.
Two changes to the recipe above: build **two** splits with different
primitive inventories (one split can encode one author's intuition about
what composes), and run at **n ≥ 20 seeds**, not 5 — the project's noise
floor (§2 of the robustness spec) cannot resolve a library advantage at
n = 5.

### B3. Stage-1 replication of the paper-1 ranking (small, ~hours)

**Question.** Does paper 1's verdict — the central library beats every
gossiping arm — hold on **stage-1**, the subset papers 3/4/5 actually ran on?

**Why it matters.** The two training subsets are materially different
regimes, not relabels of each other: stage-1 is **10 D1 + 15 D2 + 5 D3**
with ~30 % free closure, frontier is **25 D2 + 5 D3** with none. So paper 1's
headline (`B5 2.65 > B0 2.25 > B7 1.85 > B6 1.80 > B9 1.65 > B8 = B2 1.60 >
B1 1.45`; B5 − B6 = +0.85, ~2.2 se) has **never** been measured on the
substrate half the project ran on. This closes the STATUS §M provenance gap
*empirically* rather than by relabelling.

**Hypothesis.** The ordering is preserved, but the **effect shrinks** on
stage-1, because ~30 % of tasks are given away by the phase-1 closure and
the arms are compared mostly on the easy remainder.

**Build (rough).** The same eight arms (B0, B1, B2, B6, B7, B8, B9, B5),
4M evals, **n = 20 seeds**, paired by seed, with a new plan file (never reuse
the frontier plan — the log prefix must not be ambiguous).

**Status (2026-12-13).** Harness built and **queued** behind the eval-split
sweep: `scripts/run_b3_stage1_replication.ps1` (the driver) and
`scripts/analyze_b3_stage1.py` (the analysis, validated against the frozen
frontier table before use). It runs against
`data/stage1_replication_subset.json` — a byte-identical copy of stage-1
under a distinct name — because stage-1 is the *default* subset and would
otherwise write `b5_4m_seed<N>.jsonl`, overwriting the 15 frozen stage-1
B5-4M logs that define the hard15 subset. Record:
[`experiments/2026-12-13_b3_stage1_replication/`](experiments/2026-12-13_b3_stage1_replication/).

**Completed 2026-12-19** (launched 2026-12-16). 160 runs (8 arms × 20 seeds ×
4M evals), compute audit
passed at 0.01 % eval spread. **The ordering does not survive the substrate
change.** The stage-1 order is `B0 > B5 > B1 > B2 > B7 > B8 > B9 > B6`, against
paper 1's frontier order `B5 > B0 > B7 > B6 > B9 > B8 = B2 > B1`. Read as the
pre-registration framed it:

| contrast | frontier (paper 1) | stage-1 (§B3) | reading |
|---|---|---|---|
| **B5 − B6** | +0.85 (~2.2 se) | **+1.60** (se 0.43, p = 0.000) | **significant on both → the verdict is substrate-robust** |
| B5 − B0 | +0.40 (ns) | +0.00 (se 0.32, p = 1.000) | the *library-vs-single-agent* lead is null |

So the falsification (a central library beats a diverging channel) holds, and
the **§M provenance gap is moot**. The corollary is the scoping result the
pre-registration predicted: the *ranking* is not the claim; the **B5 − B6**
contrast is. Frozen analysis:
[`experiments/2026-12-13_b3_stage1_replication/analysis.txt`](experiments/2026-12-13_b3_stage1_replication/analysis.txt);
`STATUS.md` §N.

**Expected payoff if positive.** The headline is substrate-robust, and the
§M provenance gap becomes moot. *(This branch is the one that happened.)*

**Expected payoff if null on stage-1.** The verdict is **closure-dependent**
— the library wins where the frontier is contested. A scoping result that
reframes paper 1's headline, to be reported as such. *(Not the branch that
happened: B5 − B6 was significant on both substrates.)*

### B4. Harder-but-learnable bands (medium, ~days)

**Question.** Do the results hold on **harder** tasks — harder in a way that
still leaves signal?

**Hypothesis.** The arm *ordering* is preserved into the mid-difficulty band
and then compresses toward the floor as the band hardens; the cost axis
separates the arms earlier than the solve count does.

**Build (rough).** Bin the training tasks by **how many seeds solved them**
(the rig's only difficulty measure): E ≥ 13/15, **M 3–12/15** (the
informative band), H 1–2/15, X 0/15. **X is excluded** — hard15 is beyond
reach (0 test-exact in B5-4M across 15 seeds at 133k/task), so a null there
would distinguish nothing. Also build **family-homogeneous** subsets from
the solver-free tag taxonomy (`size-change`, `object-count`,
`symmetry-repair`, `recolour`, `other`) and depth-graded subsets
(`depth ≥ 4` vs `depth ≤ 2`). Each admissible subset needs a solve-rate
gate: at least one arm must score ≥ 1 test-exact, or the comparison is
vacuous. Full design: [`subset-robustness-spec.md`](subset-robustness-spec.md)
§R2.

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

## Strand E — Open-world adaptation (the novelty-detection direction)

Specified in [`open-world-learning-spec.md`](open-world-learning-spec.md).
**E1–E3 are built and have run** (injection class 1, 1M evals × 5 seeds ×
5 arms; Stage-0 gates G1–G4 passed first). Verdicts are at the end of each
item below; frozen data in
[`experiments/2026-12-08_owl_class1_1m/`](experiments/2026-12-08_owl_class1_1m/),
paper in [`papers/05-open-world/`](papers/05-open-world/).

**Design rule, added after the first execution.** *The arms must face one
world.* Every arm runs a bit-identical pre-switch phase from the same seed —
same lineage, same stored programs, same switch point, same damage — so the
only difference between arms is the post-switch policy. The first Stage-2
sweep violated this twice (the detector's polling shifted the detecting
arms' trajectories; and the injected permutation was never uninstalled, so
a reused sweep worker leaked the previous job's world into the next one),
which made the arms' damage inconsistent and the comparison meaningless.
Both are fixed and regression-tested; see the spec's §13 and
`experiments/2026-12-08_owl_class1_1m/discarded_first_sweep/`.

**The question.** Can the learner tell that its model of how the world
works is wrong, characterise the change, and adapt without relearning?
This is the capability the discovery-bottleneck menu has *never
measured*. #4 (novelty search) varied the *objective* — novelty as a
*reward* — and returned null; that is a statement about rewarding
novelty, not about *detecting* it. The distinction is the load-bearing
one: **encountering an unfamiliar state of the world is not discovering
that your model of the world is wrong**, and conventional ML is far
better equipped for the first than the second.

**Why now.** The decision rule says that after #7 the natural next move
is a genuinely new substrate (ARCTraj, ARC-AGI-3). This strand names a
*third* option that is cheaper and rig-native: **keep ARC and change the
world's rules mid-run.** It needs no new external data and no new
external code — the standard the world-modeling direction held itself to
(STATUS §J). It is not a substitute for ARCTraj or ARC-AGI-3 (those add
*sensorimotor* perception and continuous control, which ARC lacks), but
it is the one substrate change buildable on this rig today.

**What ARC's perception actually is.** ARC has no *sensorimotor*
perception — the grid is handed over, the interpreter is a perfect L1 —
but it has a harder, more interesting one: **the agent must recognise
what kind of problem it is looking at** (size-change? geometry?
recolour? symmetry-repair? count?) before it can apply anything. The
repo already implements that recognition by hand —
`clebran/subset.py::tag_task` derives coarse task-type tags from grid
statistics alone, solver-free, which is why the eval split carries tags
even though it has no solvers. Two consequences: the notes' *perceptual*
novelty class is testable here in situational form rather than absent;
and **the discovery bottleneck is already that problem in its static
form** — the agent faces task types it cannot recognise on every run,
which is why six discovery attacks return null. Strand E adds the
*dynamic* version: the situation changes under an agent that was coping.
That also yields the strand's sharpest prediction: **adaptation cost
should be a function of whether the learner recognised the situation** —
cheap where recognition succeeded, expensive where it did not — with its
own falsification condition in the stopping rule.

**What the substrate change is.** Inject a random permutation of the
*semantics* of a family of DSL primitives at an unannounced point, so
every stored abstraction binding a permuted primitive starts producing
wrong output — while every task stays solvable, because the change is a
bijection on a known family. The ARC instance of the black-ice example:
*you do not need to relearn driving; you need to update a small part of
your internal world model and replan.*

**The primary endpoint is not detection.** On this substrate detection
is nearly free — a stored program that stops reproducing its witness
output is direct evidence — so "the agent can detect novelty" would be
a lookup dressed as a result. The pre-registered primary endpoint is
**evals-to-recover**, with **second-novelty cost** as the antifragility
endpoint (does adaptation *compound*?). The measures are SAIL-ON's (CDT,
IDN, FP%, NRP, ANRP, OTPI, ATPI), instantiated on the repo's compute
unit.

**Pre-registered stopping rule.** The strand closes null if, at E2, the
adapted arms' evals-to-recover is not **≥ 5× better** than B5's cold
re-learning; the context hypothesis closes null if, at E3, B5+C is not
≥ 20 % better than B5+R *and* the repair-witness failure rate was near
zero; antifragility is claimed only if the second-novelty
evals-to-recover is strictly lower than the first's across ≥ 10 seeds.
The **recognition account** closes null if the recognised and
unrecognised task groups show no meaningful difference in
evals-to-recover — adaptation would then be a constant of the learner
rather than a function of whether it recognised the situation. A failed
validity gate (E1's G4) makes the experiment **void, not null**.

### E1. Injection harness + validity gates (small, ~3 days)

**Question.** Can the world be broken mid-run in a way that (a) keeps
every task solvable, (b) is observable by the agent, (c) breaks a
non-trivial fraction of the library, and (d) cannot be detected by a
trivial schedule-reading heuristic?

**Hypothesis.** The permutation injection satisfies all four —
*provided* the switch point is drawn per seed and the interpreter
reports only that a program failed its witness, never which primitive
misbehaved.

**Expected payoff if positive.** A rig where adaptation cost is
measurable at all — the prerequisite for every other item in this
strand.

**Expected payoff if null.** The injection is either unobservable or
trivially detectable. If unobservable (too subtle), fall back to
injection class 3 (the rule change). If trivially detectable (the agent
reacts to the schedule), the harness is **void, not null**, and the
strand needs a different leakage control.

**Build (rough).** `clebran/open_world/` — the injection machinery
(permutation, regime switch, rule change), the null-injection control
(schedule fires, nothing changes), gates G1–G4, and the arms'
plumbing. No learning in this stage.

**Verdict (2026-12-08): positive — the harness is valid.** All four gates
passed on all five seeds, before any learning ran: G1 30/30 tasks solvable
under the change (0 failures), G2 0 invisible of 16 changed primitives, G3
15/30 tasks affected (50 %), G4 415 checks with **0 detections** in the
schedule-only control. The experiment was therefore *not* void, and the
injection has the three properties it needs: solvable, observable, and
non-trivial. Built as `clebran/open_world/{injection,detect,adapt,metrics,
arm,sweep,gates}.py` with `tests/test_open_world.py` (15 tests).

### E2. Repair-only arm (B5+R) (medium, ~1 week)

**Question.** Can the learner repair a broken abstraction by re-binding
its primitive against its own witness pairs — and at what cost?

**Hypothesis.** The repair is witness-bound and cheap: ≤ |pool|
evaluations per broken abstraction — the pool being the active subset's
solver-derived union (at most the 69 primitives from the training
split's solvers; the full 160-strong registry on the eval split) —
against cold re-learning at 1M+ evals. So repair should beat cold
re-learning by two to three orders of magnitude on evals-to-recover.
**This is the expected-trivial arm**; its value is as the precondition
for E3, not as a headline.

**Expected payoff if positive.** The black-ice result in miniature:
*update a small part of the internal world model and replan* is real,
and the adaptation tax of not doing it is quantified.

**Expected payoff if null.** Repair does not generalise from its
witnesses — the abstraction stays broken — which means adaptation
requires wholesale re-learning and the direction collapses to
"retrain".

**Build (rough).** B5 / B5+R at 1M × 5 seeds, permutation injection,
switch at a per-seed random point. Endpoints: evals-to-detect,
evals-to-recover, adaptation tax, repair-witness failure rate, and the
**recognition-conditional split** — evals-to-recover reported separately
for tasks the agent had solved before the switch (it recognised the
situation) and tasks it had not (it did not). The split keys on the
*generalising* pre-switch solve (`test_exact`), not on any solve: a
solution that reconstructed one demonstration pair without capturing the
rule is not recognition. That split is the strand's central claim and
it is falsifiable: if the two groups do not differ, adaptation cost is a
constant of the learner rather than a function of whether it recognised
the situation.

**Verdict (2026-12-08): positive, and by a wide margin.** At 1M evals × 5
seeds, the repair arm's **evals-to-recover** is **315 ± 125** — against
**censored at ≥ 427,966** for the arm that notices and re-learns from
scratch, and **censored at ≥ 428,043** for the incumbent that never
notices. That is an **≥ 1,358×** saving against the pre-registered 5×
threshold. The adaptation tax is **390 ± 125**, and the artifacts restored
**65 / 65** — the repair-witness failure rate is zero. The mechanism-level
prediction was right: witness-bound repair is cheap, because the witness
*is* the evidence and the search space is the pool's same-signature classes
(52–101 evaluations per run for the whole model). This is the ARC instance
of the black-ice result: *you do not need to relearn driving; you need to
update a small part of your internal world model and replan.*

### E3. Context-conditioned L1 (B5+C) (medium, ~1 week)

**Question.** Can the learner infer a *global context* `c_t` that
explains all the mismatches jointly and re-plan under it — and does that
beat witness-bound repair?

**Hypothesis.** Yes, and by a wide margin: a context inferred jointly
fixes abstractions whose witnesses are ambiguous, and it transfers to
permutations never seen in training, which a local repair cannot do.
The mechanism-level prediction is that the repair-witness failure rate
is non-trivial (E2), so there is something for the context to fix that
repair cannot.

**Expected payoff if positive.** The world model is genuinely
*context-dependent* rather than patched — the substrate-level version of
#7's evoker. The two are **one mechanism, not two bets** (A3).

**Expected payoff if null.** Either the context cannot be inferred from
mismatches alone, or patching suffices and there was nothing contextual
about it. The second case is the informative one: it would say that on
this substrate "adaptation" is repair, and #7 needs a different
mechanism.

**Build (rough).** B5+R / B5+C / B5+RC at 1M × 5 seeds, same injection
and schedule as E2; identical endpoints; add the context-vs-repair
contrast at ≥ 20 % on evals-to-recover.

**Scope: class 1 only.** The repair arm (B5+R) is only meaningful when
the change is a *binding* change — re-binding a primitive cannot fix a
changed rule, and there is nothing to re-bind when the change is in the
task stream itself. **Class 3 needs a predictive world model**: there is
no broken binding to notice, so the detector must be the model's own
prediction error, which is A3's machinery (spec §5.7). The class-3 arm
is therefore deferred until A3 exists rather than approximated with a
witness-re-run proxy — a proxy would measure the class-1 detector
wearing class 3's label, which is precisely the confusion this strand
exists to avoid.

**Verdict (2026-12-08): the context hypothesis closes null, with a
mechanism.** The joint-context arm's evals-to-recover is **667 ± 181**
against **315 ± 125** for local repair — it is **2.12× *slower***, not
20 % better (paired difference −352, SD 113, t = −3.58, p < 0.001), so the
first clause of the stopping rule fires. The second clause fires too: the
repair-witness failure rate was **zero** (65 / 65 artifacts repaired by the
local arm) — every artifact was recoverable from its own witness without
ambiguity, so there were no locally-confusing witnesses for a global
context to resolve. The mechanism is therefore *identified* rather than
merely absent, and the null is sharper than "context does not help": **on
this substrate the local repair was already sufficient, because the evidence
was unambiguous.** The claim to carry forward is conditional — a global
context should earn its keep on a world change whose evidence is *locally
ambiguous*, which class 1 (permutations within signature classes) is not.

And the context is not missing: comparing each seed's inferred `σ` against
the true inverse of the injected permutation, **16 of 16 entries across the
five seeds are exactly correct**
(`experiments/2026-12-08_owl_class1_1m/analysis/context_check.py`). The
notes' adaptive context variable `c_t` **is** recoverable by pure inference
from the mismatch pattern. What it costs here is 276–560 evaluations per
run against 52–101 for the local repair, because a global relabeling has to
explain every artifact at once and so re-evaluates the whole model on every
probe.

**A note on what "B5+C" is here.** In this experiment the context arm is a
*global relabeling σ* shared by every artifact, inferred by coordinate ascent
on total witness agreement — the discrete, pure-symbolic instance of the
notes' `ẑ_{t+1} = f_θ(z_t, a_t, c_t)`. It is not yet the *contextual L1* of
the spec's §5.2 in full (a context input threaded through the interpreter
rather than a relabeling of the model's artifacts), and the difference matters
for E4 and for #7: the relabeling is a *post-hoc* correction of a model whose
parts are patched, while a contextual L1 would re-plan *under* the inferred
context from the start.

### E4. Generality and antifragility (medium, ~1 week)

**Question.** Does the advantage survive when the change is *not* a
permutation (injection classes 2 and 3)? And — the strongest claim this
strand can make — does adaptation **compound**: after novelty 1 is
absorbed, is novelty 2 cheaper than novelty 1?

**Hypothesis.** Adaptation *compounds*. The first novelty teaches the
agent that its world model can be wrong and how to check it, so the
second novelty is detected sooner and adapted to more cheaply. Flat
would mean robustness; falling would mean antifragility (Kejriwal et
al.'s sense: better at handling subsequent encounters).

**Expected payoff if positive.** The strand's strongest claim, and the
one that connects it to the "how you learned it" thesis of Paper 2:
adaptation is a *process* that can be learned, not a per-novelty patch.

**Expected payoff if null.** Each novelty is independent. The value
collapses to one-off repair, which caps how much this direction can
matter — and the honest report is robustness, not antifragility.

**Build (rough).** 5 seeds × injection class 2 (schedule-only mechanism,
all arms); 5 seeds × injection class 3 with the class-appropriate arms
(B5 cold vs a context arm on A3's evoker — **class 3 is deferred until
A3 exists**, see E3); then the second-novelty test (inject a different
class after novelty 1 is absorbed) at 10 seeds; primary endpoint
second-novelty evals-to-recover.

**Design (2026-12-09) — specified in the spec's §14, before any E4 code.**
A feasibility probe (`scripts/owl_class2_feasibility.py`) changed the plan
in three ways:

- **Class 2 is a frequency shift, not a new family.** The only family absent
  from the frontier is `geometry`, which exists solely at D1 (7 tasks; 0 at
  D2, 0 at D3) — and D1 is already closed by the deterministic phase-1
  closure. Of the 32 non-frontier D2 tasks, **16** pass the Step-D gate *and*
  use only primitives already in the 68-primitive frontier pool. So a regime
  is at most 16 tasks (K = 10 pre-registered) and the shift is mild by
  construction: class 2 is a **transfer** measurement, not an adaptation
  test, exactly as the spec's §4.3 warns.
- **The detector is the direct rule, not the statistical one.** §5.7's
  "drop in solve rate against expectation" has a false-positive rate that is
  the whole experiment — the solve rate decays naturally in the budget tail,
  so the null control fires too unless calibrated against itself. The
  pre-registered detector is instead "task ids I have never worked on have
  appeared", which cannot fire on the null control, making G4 satisfiable by
  construction. Detection is then near-trivial, so the endpoints are **the
  tax** (verified solves on the original 30, injecting vs null) and
  **transfer** (solves on the added tasks against the closure baseline).
- **The second-novelty test is amended, with a prediction of flat.** With
  class 3 deferred and class 2 having no `evals-to-recover`, novelty 2
  becomes a *second, disjoint* class-1 permutation, fired on recovery. The
  repair operator does not learn from having repaired once, so the stopping
  rule's bar should be **expected to fail**; what could still compound is
  detection latency and exposure, both cheap to log.

**Revised order:** second-novelty harness first (it reuses the validated
class-1 machinery and is the strand's strongest available claim), then the
class-2 regime switch, with class 3 still deferred until A3.

**Class-2 verdict (2026-12-09): the tax is null, transfer is small, and the
detector question is settled.** Built and run at 1M × 5 seeds × 3 arms
(B5 / B5NULL / B5DET) on **both** subsets — the frontier subset §14 was
written against, and the stage-1 subset the frozen class-1 sweep actually
used. On stage-1 the tax is **−0.20 (p = 0.68)** for the incumbent and
**−0.60 (p = 0.13)** for the detecting arm: ten new tasks cost the original
pool nothing measurable. Transfer is **3.0–3.8 of 10 added tasks solved**
against a phase-1 closure baseline of **0 of 10**. Rule B detected in 5 of 5
runs with 0 false positives, and Rule A — §5.7's statistical detector — fired
in **5 of 5 runs of every arm including the null control**, which would have
made the stage void. On the frontier subset the arms solve ~1 task per run,
so that configuration is underpowered and resolves nothing. Class 2 is a
transfer measurement, not an adaptation test, and does not carry the
strand's headline. **The second-novelty test — the strand's strongest claim,
and the one §14.7 predicts will come out flat — is still unrun.** Frozen
data: [`experiments/2026-12-09_owl_class2_1m/`](experiments/2026-12-09_owl_class2_1m/).

### E5. Novelty reports as a channel payload (deferred; cross-strand with C3)

**Question.** Can the clebran channel carry a *diagnosis* — a
characterised novelty plus its repair — as a payload, alongside
fragment / signal / abstraction / curriculum?

**Hypothesis.** A diagnosis payload is *substrate-specific* in the way
code is, and will transfer poorly unless it is expressed as something
substrate-agnostic (a task, a curriculum) or as a *rule* the receiver
can execute in its own representation. The same fork Paper 2 found for
content, applied to novelty.

**Expected payoff if positive.** A fifth channel payload class, and a
genuinely multi-agent open-world result: agents that share *what
surprised them*, not just what they know.

**Expected payoff if null.** Sharing diagnoses does not pay, extending
Paper 2's constraint-regime null to a new payload type.

**Build (rough).** Deferred until Strand E has results — a payload type
with no novelties to report is untestable.

---

## Strand F — Specialist teachers (many specialists, one student)

### F1. Panel of specialists teaches one fresh learner (large, ~2 weeks)

**Question.** At matched total compute, does a fresh learner taught by a
panel of task-specialist learners acquire its target competence **more
cheaply** (evals-to-solve) than one learner that mines its own solutions
into a central library (B5)?

**Why this strand exists.** B1–B9 test peer-to-peer gossip; B5 tests
self-mining. "Many specialists teach one student" is the third shape and
the one the project's preamble has never run — and the shape that
population-based training and teacher–student distillation point at.

**Hypothesis (weak).** Teaching *content* is neutral and *order* is the
active ingredient (paper 2: relevant teaching −986 evals, p = 0.97; order
9 wins vs 1, p = 0.021), and task-subset specialisation was null (#3, whose
recombination half was never run). So the proposal's hope is not
specialisation per se — it is that a panel produces a **better-ordered, more
relevant curriculum** than one generalist can.

**The substrate requirement (the hard part).** The experiment is **not
testable on the current substrate**. It needs (P1) *decomposable* tasks — a
target built from sub-problems the specialists solved; (P2) a measurable
specialisation signal — ~0.4 solves per specialist is noise; and (P3)
shared vocabulary across specialists. The eval split supplies P2 by
abundance but **fails P1 and P3** (0 cross-task reuse vs 15 % on frontier),
so it would be a null by construction. The substrate that supplies all three
is the **compositional split of §B2**. Build that first.

**Arms.** F0 B5 control · F1 specialists → library dump (code crosses) ·
F2 specialists → curriculum in dependency order (problems cross; the
proposal) · **F3 same, order shuffled** (the mandatory order control) ·
**F4 one generalist teacher** (the mandatory specialisation control) ·
C1 B0 · **C2 curriculum with no specialists** (the mandatory cold baseline
paper 2 had to add once).

**Gates (void, not null).** G1 each specialist solves ≥ 2 tasks · G2 solve
sets near-disjoint · G3 mined abstractions overlap enough to compose · G4
the target composition is decomposable · G5 the curriculum is acquirable.
Checked before any learning runs, as in Strand E's G1–G4.

**Endpoint.** Primary **acquisition cost** (evals-to-solve), with teacher and
student compute both charged; n = 20 seeds, paired. Pre-registered: H1 wins
at ≥ 20 % lower cost with p < 0.05; H3 (order) iff F2 < F3; H2
(specialisation) iff F2 < F4.

**Expected payoff if positive.** The first positive multi-agent result in
the project, and it would qualify paper 1's transport/reach split.

**Expected payoff if null.** A third independent axis (mechanism,
specialisation, order) closing null on a gated, pre-registered design — a
strong negative that closes the multi-agent premise for good.

**Spec.** [`specialist-teaching-spec.md`](specialist-teaching-spec.md).
Output intended as **paper 6** (`papers/06-specialist-teachers/`).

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
*inside* the current DSL/interpreter/fitness on the 30-task stage-1
subset will expand B5's reach at 1M, regardless of which axis you vary, and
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
parallel): B1 (eval split, ~1wk — **running**), **B3 (stage-1 replication,
hours — the cheapest open question in the project)**, B2 (compositional OOD,
~1wk — also the substrate for Strand F), B4 (difficulty bands, ~days).
These validate the existing results on held-out or different data rather
than attempt new discoveries.

**Process / plugability strand** (the multi-agent premise's loose
end): C1 (B5D negative transfer, ~3d), C2 (amortization gap,
~1wk), C3 (curriculum payload, ~1wk), D1 (pluggable learners,
~2wk). These test the clebran's multi-agent premise in the regime
where it could actually pay off (amortisation across N students,
cross-architecture transfer, curriculum-as-payload).

**Open-world strand** (new, 2026-12-07): E1 (injection harness + gates,
~3d) → E2 (repair arm, ~1wk) → E3 (context arm, ~1wk) → E4
(generality + antifragility, ~1wk); E5 deferred until E has results.
This strand is *independent of the menu* — it measures a capability the
menu never measured — and it needs no new external data or code. It is
also the mechanism source for A3: E3's context inference is the `c_t`
that #7's evoker is missing, so running E1–E3 is not a detour from A3
but a prerequisite for it.

**Specialist-teacher strand** (new, 2026-12-13): F1 (many specialists teach
one fresh learner, ~2wk), **gated on B2** — the experiment is void without a
compositional split to supply decomposability, a measurable specialisation
signal and shared vocabulary (see
[`specialist-teaching-spec.md`](specialist-teaching-spec.md) §3). It tests
the multi-agent premise's untested shape: not equals sharing with equals,
not self-mining, but division of labour followed by teaching.

**Cheapest first sweep:** B3 (hours) → C1 (3d) → B1 (running) → B2 (1wk) →
C2 (1wk) → C3 (1wk) → B4 (days) → D1 (2wk) → A3 (2wk) → E1 (3d) → E2 (1wk)
→ E3 (1wk) → E4 (1wk) → F1 (2wk, after B2). A1 and A2 have closed null.