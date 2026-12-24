# clebran-arc-agi — Subset Robustness

**A design spec and pre-registration for "do the existing results hold on a
different set of tasks, or on harder tasks?"**

Status: **design only.** Nothing here has been built or run, except where
explicitly marked as already-running (R4).

Companion spec: [`specialist-teaching-spec.md`](specialist-teaching-spec.md) —
the specialist-teacher strand, whose substrate this spec builds (R3).

---

## 0. Orientation for the implementing agent

**The question.** Every headline number in this project was measured on a
30-task *training-split* subset. Two distinct worries follow, and they have
different answers:

- **Subset sensitivity** — is the verdict ("a single learner with a library
  beats every gossiping arm") an artifact of *one particular* 30-task
  subset? (§R1)
- **Difficulty** — does it hold on *harder* tasks, where the rig has to earn
  its solves rather than collecting free ones? (§R2, §R4)

**The short answer, in advance.**

- The verdict has **never been measured on stage-1**, the subset that papers
  3, 4 and 5 actually ran on. Those papers' text says "frontier" (STATUS §M),
  and the two subsets differ by **33 percentage points of free closure**, not
  by a label. So the cheapest, highest-value experiment here is a
  **replication**, not a new mechanism: R1.
- "Harder tasks" is **not** answered by the existing hard15 set — nothing
  solves it, so a null there carries no information. Harder-but-learnable
  bands are the right instrument: R2.
- The strongest available test is already **running** (R4, the eval-split
  sweep) and its pilot has already produced the most important signal in this
  project: **0 cross-task reuse on eval tasks vs 15 % on frontier**.

**Read §2 before designing anything.** The rig's noise floor decides which
of these questions can be answered at all, and it is harsher than the
project's headline numbers suggest.

---

## 1. What is already known, and what is not

### 1.1 The two training subsets are materially different regimes

| | stage-1 | frontier |
|---|---|---|
| tasks | 30 | 30 |
| depth buckets | **10 D1 + 15 D2 + 5 D3** | 25 D2 + 5 D3 |
| primitive pool | 69 | 68 |
| phase-1 closure | ~30 % of tasks (the D1 bucket) | 0 (D1 removed) |
| used by | papers 3, 4, 5 (text says "frontier") | paper 1's headline ranking |

Frontier is **stage-1 with the D1 bucket removed**. That single change moves
the free-closure fraction by ~33 percentage points. This is not a relabelling:
it changes the regime in which every arm operates, and it is the reason the
B5-vs-B6 contrast is *cleaner* on frontier (no free closure swamping the
evolution-phase signal) while the training-split subset is where the
"no contested frontier" problem of the 1M Stage-4 verdict lives.

**Consequence.** Paper 1's headline (`B5 2.65 > B0 2.25 > B7 1.85 > B6 1.80 >
B9 1.65 > B8 = B2 1.60 > B1 1.45`, 20 seeds × 4M, B5 − B6 = +0.85, ~2.2 se)
has **never** been measured on stage-1, and papers 3/4/5's numbers have never
been measured on frontier. The two halves of the project live on different
substrates.

### 1.2 The evaluation split is a different regime again (pilot, 2026-10-31)

`experiments/2026-10-31_eval_split_pilot/` — B5, one seed, all 400 eval
tasks, 4M evals:

- **5/400 solved, all test-exact** (2 by the phase-1 closure, 3 by
  evolution);
- the closure solves **0.5 %** of eval tasks vs ~30 % of training tasks;
- **0 cross-task reuse**, vs **15 %** on the frontier;
- seeding all 400 tasks cost 1,032,669 evals — **26 % of the budget**;
- ~7.4k evals per evolution solve.

Two readings, both load-bearing:

1. **The library mechanism's signature is absent on genuinely unseen tasks.**
   0 % cross-task reuse says the abstractions mined on eval tasks are not
   reused across them. The roadmap's own hypothesis for B1 predicted exactly
   this: "B5's library mechanism is a compression operator, not a
   generalisation operator, so it transfers less to OOD than to
   within-distribution tasks."
2. **Eval solves are ~99.5 % evolution solves**, so the B0-vs-B5 contrast
   there is cleaner than on any training subset. The eval split is the best
   *contrast* substrate in the project, even though it is the worst
   *curriculum* substrate (nothing to compose → nothing to teach).

### 1.3 The hard15 result: a null that must not be repeated

`experiments/2026-09-22_task_subset_specialization/`: the 15 tasks B5-4M
never solved across 15 seeds. The specialised arm gets **0 test-exact** at
67k/task; B5-2M at matched per-task compute gets **0**; B5-4M at 133k/task
across 15 seeds gets **0**. The conclusion in the experiment's own words:
*"The hard tasks need new primitives or operators to solve, not more budget
on the same DSL."*

**A subset that nothing solves cannot distinguish "the mechanism does not
help" from "the mechanism cannot operate here".** Any harder substrate used
for this work must clear a solve-rate gate (§R2).

---

## 2. The noise floor — what can be answered at all

This section is the gatekeeper for every experiment below.

- The project's **only** statistically significant contrast in the whole study
  is B5 − B6 = **+0.85 solves (~2.2 se)**, from **20 seeds**. Per-seed SD on
  frontier is ≈ 1.0–1.3 solves; the measured se of the 20-seed multi-arm
  comparisons is **0.32–0.33**.
- The n = 5 menu pilots produced differences of **+0.2 to +0.6** that were
  indistinguishable from noise: A2's "+0.20 (within SE = 0.51)", A1's
  "−0.40", A3's "−0.20", and the random15 specialisation's "+1.0" — which
  **evaporated** at matched per-task compute (p = 0.102).
- **The power lesson, from the project's own record.** When the frontier
  sweep went from 8 to 20 seeds (and 3M → 4M evals), the effects *shrank*:
  B6 − B1 went +0.38 → +0.35 (se 0.40 → 0.32, still ~1.1 se, not
  significant) and B6 − B2 went +0.50 → +0.20. The experiment's own verdict:
  *"More power did not produce significance — it confirmed the effect is
  small."* More seeds do not rescue a small effect; they only tell you the
  effect is small.

**Therefore: every robustness experiment below is pre-registered at n ≥ 20
seeds, paired by seed, or it is explicitly labelled as a pilot with no
inferential claim.** A 5-seed "it didn't move" is not a robustness result —
and a 20-seed null is a *scoping* result, which must be written as one.

---

## 3. R1 — Stage-1 replication of the headline ranking

**Question.** Does paper 1's verdict hold on stage-1 — the subset with the
D1 bucket and ~30 % free closure, and the substrate papers 3/4/5 actually
ran on?

**Why it matters.** It closes the provenance gap in STATUS §M *empirically*
rather than by relabelling. Today the project can say "papers 3–5 ran on
stage-1, their text says frontier, no number changes" — which is true and
unsatisfying. R1 makes it true in the only way that counts: by re-running the
ranking that produced the headline, on the other substrate.

**Arms.** The full paper-1 table, unchanged: **B0, B1, B2, B6, B7, B8, B9,
B5** — the same eight arms, same budgets, same seeds, one env var changed:
`CLEBRAN_SUBSET=stage1_subset`.

**Protocol.** 4M evals/arm, **n = 20 seeds**, paired by seed, the sweep
driver (`clebran.baselines.sweep`) with the chunking and RSS ceiling the
project now uses. Budget choice: 4M is the headline budget; 1M is known to
be in the "no contested frontier" regime for training subsets and would be
uninformative.

**Endpoints.**

1. The full H2/H3 table (evolution-phase solves, test-exact, reuse,
   divergence) — same table as paper 1 §3.3, so the two are directly
   comparable.
2. The **cost axis** (`clebran/metrics/cost.py`): evals/solve per arm. The
   frontier re-score is the reference: B5 1.92M evals/solve, 1.2× cheaper
   than B0, 1.6× cheaper than B1. **Note:** the withdrawn 7–10× claim must
   not reappear.
3. **The headline contrast**: B5 − B6, with its se and p, compared against
   the frontier value (+0.85, ~2.2 se).

**Pre-registered readings.**

| outcome | reading |
|---|---|
| B5 − B6 positive and significant on **both** subsets | the verdict is substrate-robust. The strongest possible statement of paper 1, and it repairs the §M provenance gap empirically |
| significant on frontier, null on stage-1 | the verdict is **closure-dependent**: with ~30 % of tasks given away for free, the library's advantage disappears. This is a *scoping* result and must be reported as such — it would reframe paper 1's headline as "the library wins where the frontier is contested" |
| null on both | the paper-1 headline does not survive replication; treat as a correction, not a footnote |

**Compute.** Measure one arm first and multiply. The measured rates are
**~2,700 evals/s** for B5 on a training-sized pool and **1,076 evals/s** on
the eval split's 160-primitive pool (both from the eval-split pilot's
README). At ~2,700 evals/s, a 4M-eval arm is ≈ 25 minutes, so **4M × 8 arms
× 20 seeds ≈ 160 arm-runs ≈ 66 h sequential, ~2 days with 4 workers** — the
same order as the original 20-seed frontier sweep, which is the better
anchor for the multi-agent arms (three lineages each). It is still the
cheapest experiment in this spec, and the only one that needs no new
construction.

**Prerequisite.** The 20-seed stage-1 *B5* and *B0* arms already exist at
1M and 4M for the frontier; the eight-arm stage-1 ranking at 4M does not.
Freeze a new plan file rather than reusing the frontier one, so the log
prefix and the subset record cannot be confused (the `run_prefix()`
machinery exists precisely for this).

---

## 4. R2 — Harder-but-learnable bands

**Question.** Do the results hold on *harder* tasks — harder in a way that
still leaves signal?

**The instrument.** Difficulty is measured the only way the rig can measure
it: **how many seeds solved the task**. From the 15-seed B5-4M frontier runs
(`logs/b5_4m_seed{1..15}.jsonl`), each task gets a solve count in 0..15, and
the training tasks are binned:

| band | definition | purpose |
|---|---|---|
| **E (easy)** | solved by ≥ 13/15 seeds | the closure-ish regime — control |
| **M (mid)** | solved by 3–12/15 seeds | **the informative harder band**: harder than the average, still solved |
| **H (hard)** | solved by 1–2/15 seeds | near the edge — where a mechanism difference might show before the floor |
| **X (beyond)** | solved by 0/15 seeds | the hard15 regime — **excluded**, see §1.3 |

**Why M and H, not X.** In band X every arm scores 0 and the comparison is
vacuous (§1.3). Band M is where "harder" becomes *measurable*: the arm's
solve count is small but non-zero, so a difference in *acquisition cost* is
still observable even when the difference in *solve count* is not. That is
why §5 makes cost the primary endpoint.

**Task-family subsets (the "different tasks" half).** The tag taxonomy is
already implemented (`clebran/subset.py::tag_task`) and is solver-free, so it
works on eval tasks too. On stage-1 the tags are: size-change 16,
object-count 9, symmetry-repair 6, other 4, geometry 2, recolour 1. On the
eval split (100-task stratified sample): symmetry-repair 31, size-change 27,
other 25, recolour 11, object-count 6.

Two family subsets worth building, both **solver-free and leak-free**:

- **one-family subsets** — e.g. symmetry-repair only (6 training tasks,
  31 in the eval sample): a regime where a *single* transformation type must
  be learned, so the library's compositionality claim is under maximum
  pressure (every abstraction is about the same thing).
- **depth-graded subsets** — the depth proxy gives stage-1 tasks depths
  1,2,3,4,5,7,8,10; a `depth ≥ 4` subset (**15 tasks**) vs `depth ≤ 2`
  (**10 tasks**).

**Gate.** A subset is admissible only if **at least one arm in the pilot
solves ≥ 1 test-exact task** at the target budget, and at least two arms
have non-zero scores (otherwise the comparison has no contrast to measure).

**Protocol.** R2 is a *battery* over admissible subsets, each run with the
paper-1 eight-arm table at 4M × 20 seeds. Report each subset separately;
do **not** pool subsets (their difficulty scales differ, so pooling
invents a number that belongs to no subset).

**Pre-registered reading.** For each subset, the question is whether the
**ordering** of the arms is preserved (B5 at the top) and whether the
**cost axis** ordering is preserved (B5 cheapest per solve). A subset where
the ordering flips is a genuine scoping result and belongs in the paper as
a boundary case, not as a footnote.

---

## 5. The endpoint for every experiment here: acquisition cost

Roadmap §9 makes **acquisition cost** the primary endpoint after paper 2
showed that the effect of teaching lives in cost (evals-to-solve), not in
solve count. R2 and R3 are exactly the settings where solve count saturates
(small numbers) but cost does not.

Therefore, for every arm in R1–R4, report **both**, and treat the cost axis
as primary:

- **evals/solve** (the matched-compute comparison — already implemented in
  `clebran/metrics/cost.py`);
- **evolution-phase solves** (the paper-1 headline metric);
- **test-exact solves** (headline; frontier solves are secondary because of
  the lure artefact — `1f85a75f` and friends, see §1.3 of the #3 README).

---

## 6. R3 — The compositional-OOD split (shared prerequisite)

**Question.** Does the library mechanism *recompose*? Same primitives, new
combinations.

**Why it is the most important item in this spec.** Two reasons:

1. It is the cleanest test of the mechanism's central claim. The library is
   a *compression* operator; recombination is the claim that compression
   preserves structure. The rig currently has only proxies — topographic
   similarity and cross-task reuse — neither of which is a composition test.
2. **It is the substrate the specialist-teacher strand needs** (see
   [`specialist-teaching-spec.md`](specialist-teaching-spec.md) §3.3): a
   compositional split is the only way to get decomposability (P1), a
   measurable specialisation signal (P2) and shared vocabulary (P3) at
   once. The two questions the user asked converge on this one artifact.

**Status.** Roadmap §B2 scopes it; **it has not been built**. It is the
one item in this spec that needs new construction rather than new compute.

**Design constraints (to be settled before building).**

- **Primitive inventory** must be leak-free: primitives must be derivable
  without reference solvers if the split is to include eval tasks, or the
  split is training-split only (say so).
- **Two splits, not one.** Build two with different primitive inventories.
  A compositional split built by one author can encode one author's
  intuition about what composes; two inventories make the result an
  artifact-resistant claim (Strand F Stage 3 depends on this).
- **The held-out composition** must be solvable by *some* arm — the §R2
  admissibility gate applies here too.
- **Families must be pre-declared**, not discovered after seeing results.

**Protocol.** B0 vs B5 vs B5+planner at 4M × 20 seeds on each split, plus
the library's mechanism signature (cross-task reuse *across compositions* —
the direct measure of whether abstractions recombine).

**Pre-registered reading.** The library mechanism is compositional iff
abstractions mined on composition A are reused on composition B *beyond* what
same-composition reuse predicts, and B5 beats B0 on the held-out composition.
A null is a strong, publishable negative: the library compresses but does
not recompose.

---

## 7. R4 — The eval split (completed 2026-12-22) and how to write it up

**Status.** The 10-run B0/B5 × 5-seed sweep at 13M evals/run over all 400
eval tasks (roadmap §B1) **is complete: 10 of 10 runs, 0 failed**. It was
parked at 1/10 runs complete from 2026-11-05, resumed on 2026-12-13 after a
checkpoint compatibility bug was fixed (`Evaluator.world_version` defaults to 0
on unpickle, so the pre-December checkpoints load), and finished on
2026-12-22 after the memory hazards of STATUS §P–§R were guarded.

**The pre-registration below is unchanged.** It was written before the result
was known and is not edited after the fact. The result landed on the
**"B0 ≈ B5"** branch, which the pre-registration names as *"the most useful
scoping result available and must be reported as such — not as a failed
experiment."* Record: [`experiments/2026-12-22_eval_split_sweep/`](experiments/2026-12-22_eval_split_sweep/README.md);
STATUS.md §U.

**Why it matters more than its size suggests.** On the eval split ~99.5 % of
a solve is an evolution solve, so this is the **cleanest B0-vs-B5 contrast
in the project** — no free closure to swamp the signal. The pilot's 5/400
at 4M suggests 13M (33k/task) gives ~12 evolution solves per seed for B5,
against far fewer for B0 (on training, B5 solved 5.5× B0's count at 4M).

**What the write-up must contain** (pre-registered now, before the result is
known — the point of a pre-registration is that it cannot be edited after):

1. B0 vs B5 at 13M on 400 eval tasks: evolution solves, test-exact, evals per
   solve, **and the cross-task reuse rate** (the pilot said 0 %; does it
   stay 0 % at 13M, or does more budget start to produce reuse?). The reuse
   rate is the mechanism's signature and is the number that determines what
   paper 1's claim is scoped to.
2. A **scoping statement**, whichever way it goes:
   - if B5 > B0 significantly → the library mechanism is **not** only an
     in-distribution compression operator; the paper-1 headline generalises
     to unseen tasks. Update the scope statements in papers 1 and 3.
   - if B0 ≈ B5 → the library mechanism is **a compression operator, not a
     generalisation operator** (the roadmap's own B1 hypothesis). This is
     the most useful scoping result available and must be reported as such —
     **not** as a failed experiment.
3. The 400-task task-family breakdown (by the solver-free tags), so that
   "does it hold on a different set of tasks" has a per-family answer, not
   only an aggregate one.

---

## 8. Sequencing

| order | item | cost | blocks |
|---|---|---|---|
| 1 | **R1** stage-1 replication | hours | nothing — run it, it is cheap |
| 2 | **R4** eval-split write-up | already spent | nothing |
| 3 | **R2** harder-but-learnable bands | days | the difficulty bands need R1's per-arm solve histories to be interpreted against |
| 4 | **R3** compositional-OOD split | ~1 week of build, then runs | **Strand F entirely** (specialist-teaching spec §3.3) |

**Compute contention.** The R4 sweep is running now (~15 h of machine time,
one worker). R1 is cheap and can run alongside it at `--parallel 1` if the
machine has headroom, or immediately after. R2 and R3 should be scheduled
after R4 lands, so that the machine is not doing two long jobs at once and
the R4 result is not perturbed.

**Do not** start R3's construction while R4 is running *if* the construction
involves running the rig on the eval split to check admissibility — the
admissibility pilot is cheap (1M evals, a few minutes) and can be done
alongside.

---

## 9. What each outcome means for the project's claims

| result | consequence |
|---|---|
| R1 replicates, R2 replicates, R4 shows B5 > B0 | the project's headline is **substrate-robust** — one of the strongest claims available, and it makes the §M provenance gap moot |
| R1 replicates on cost but not on stage-1's free-closure regime | the verdict is **closure-dependent**; paper 1's scope narrows to "where the frontier is contested" and the scope statements in papers 1–3 need updating |
| R2 flips the ordering on hard-but-learnable bands | a genuine boundary case: the library's advantage is **not** uniform across difficulty, which is a finding, not a failure |
| R2 is uniformly null (M, H and X bands alike) | the project has a hard floor, and no mechanism inside the current DSL/interpreter/fitness will cross it — the paper-4 conclusion strengthens |
| R3 shows recombination | the library is a **compositional** operator; Strand F becomes a live hypothesis instead of a transport-only bet |
| R3 null | the library compresses but does not recombine; Strand F's prior drops further and the honest recommendation is a new substrate (ARCTraj, ARC-AGI-3) rather than more mechanism on this one |
| R4 shows B0 ≈ B5 on eval | **the most important scoping result in the project**; it must be written up as a first-class finding of paper 1, not buried |

---

## 10. Relationship to the rest of the project

- **Paper 1** — the ranking whose substrate-robustness R1 tests.
- **Paper 3** — the L1/L2/L3 numbers, which ran on stage-1 while their text
  says frontier (STATUS §M).
- **Paper 4** — the discovery menu; R2's X band reproduces its floor result
  and R3 tests whether the library *recomposes* (the mechanism's untested
  claim).
- **Paper 5 / Strand E** — independent of all of this.
- **Roadmap** — this spec becomes §B3 (stage-1 replication), §B4
  (difficulty bands) and the promotion of §B2 (compositional-OOD) to
  *prerequisite for Strand F*.
- **Specialist-teacher strand** — shares R3 as its substrate; see
  [`specialist-teaching-spec.md`](specialist-teaching-spec.md).
