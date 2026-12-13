# clebran-arc-agi — Specialist Teachers, One Student

**A design spec and pre-registration for the "many specialists teach one fresh
learner" experiment (Strand F), and for the substrate it requires.**

Status: **design only.** Nothing here has been built or run. It is written so
that the next agent can implement it without re-deriving the reasoning, and
so that the hypothesis is falsifiable *before* the compute is spent.

Companion spec: [`subset-robustness-spec.md`](subset-robustness-spec.md) —
the substrate artifact both this strand and the "do the results hold
elsewhere?" question depend on.

---

## 0. Orientation for the implementing agent

**The idea, in one sentence.** Give a panel of learners each a *different
family* of tasks, let each become a specialist, then merge what they learned
and teach it to a single fresh learner in a dependency-optimal order — and
ask whether that student acquires its competence more cheaply than one
learner that mines its own solutions into a central library (arm **B5**).

**Why this strand exists.** B1–B9 test *peer-to-peer* gossip (equals sharing
with equals). B5 tests *self-mining* (one learner, its own library). The
specialist-teacher configuration is the third shape and the one the project's
own preamble has never run: many specialists → one student. It is also the
configuration that the multi-agent literature's strongest claims point at
(population-based training, teacher–student distillation, multi-task RL), so
a clean negative here is a genuinely useful result rather than a curiosity.

**Read these three things before building anything:**

1. §2 — the project's own prior on this idea. It is **low**, and three
   separate results explain why.
2. §3 — the substrate requirement. The idea is **not testable on the current
   substrate**; this is the whole content of the user's question "do we need
   more task complexity or variety?", and the answer is *yes, but not more
   tasks — more *decomposable* tasks*.
3. §5 — the gates. If a gate fails, the experiment is **void, not null**. This
   distinction is the discipline the open-world strand uses (G1–G4) and it is
   not optional.

---

## 1. The question

**H1 (specialists-teach beats one learner with a library).** At matched total
compute, a fresh learner taught by a panel of task-specialist learners
acquires its target competence at **lower acquisition cost** (evals-to-solve)
than a single learner that mines its own solutions into a growing abstraction
library (B5).

**H2 (the specialisation, not the teaching, is what pays).** If H1 holds, it
holds because the *specialists* each knew something a generalist would not
have found in the same budget — not merely because the student was given
extra tasks to practise. F2 vs F4 (§4) is this contrast; a design where
specialisation is irrelevant is a design where the panel is a way of
generating curriculum, and that is a *different* (and already partly tested)
claim.

**H3 (the order is the active ingredient, as in paper 2).** The optimal-order
student beats the same curriculum taught in a shuffled order. If F2 ≈ F3, then
teaching *content* is the only thing being measured — which paper 2 already
found to be neutral (relevant teaching −986 evals, p = 0.97) — and Strand F
reduces to a re-run of a known null with more compute.

**The endpoint.** Primary: **acquisition cost** of the student (evals-to-solve
on the held-out composition), with teacher and student compute *both* charged.
This follows roadmap §9, which makes acquisition cost the primary metric after
paper 2 showed that teaching effects live in cost and not in solve count. A
solve-count endpoint would be the same mistake the project already made once
and corrected (the missing cold baseline).

---

## 2. What the project already knows — the prior

Three existing results bear directly on H1. All three lower the prior, and
each one is a null **on the current substrate**. Read them as constraints on
the design, not as answers.

### 2.1 Teaching content is neutral; order is what moves (paper 2)

- Relevant teaching, at the oracle upper bound: **−986 evals, p = 0.97**
  (neutral) — `experiments/2026-07-23_amortization/`.
- Irrelevant teaching is **harmful** (the control lost +42,915 evals).
- Order matters: forward (foundations-first) vs reverse (foundations-last),
  **9 wins vs 1, McNemar p = 0.021**; curriculum acquired **47 % vs 23 %**;
  target solve rate **48.1 % vs 33.3 %** — `experiments/2026-07-24_order_process/`.
- Amortisation only spreads a teacher's one-off cost across N students; it
  cannot rescue a teaching effect that is itself null.

**Consequence for the design.** "In an optimal fashion" is not decoration —
*it is the hypothesis*. The ordering claim must be a first-class arm (F3),
not an implementation detail. And the expected effect of the panel is
*ordering*, not *specialisation*, unless the substrate supplies the
decomposability that paper 2's tasks had.

### 2.2 Task-subset specialisation was null — and never tested recombination

Menu item #3 (`experiments/2026-09-22_task_subset_specialization/`) split
B5's budget across disjoint task subsets:

| arm | test-exact solves on its subset | verdict |
|---|---|---|
| hard15 (B5-4M-unsolved tasks), 1M/15 = 67k per task | **0.00** | beyond reach — the tasks need *new primitives*, not more budget on the same DSL (0 test-exact in B5-4M across 15 seeds at 133k/task) |
| random15, 1M/15 = 67k per task | **5.60** | vs B5-1M 4.60 (p = 0.007) but vs **B5-2M 5.00 at matched per-task compute (p = 0.102)** — the apparent gain was the 2× per-task compute |

Note what #3 did **not** do: its hypothesis was "split the budget *and
recombine the libraries*", and only the first half was run. **The
recombination half — specialists' knowledge merged into a new learner — is
exactly this strand.** #3 is the closest existing evidence and it is a null
on specialisation *alone*.

### 2.3 Transport works; reach does not (paper 1, paper 3)

- B5 beats every gossiping arm at matched compute: `B5 2.65 > B0 2.25 >
  B7 1.85 > B6 1.80 > B9 1.65 > B8 = B2 1.60 > B1 1.45` (frontier, 20 seeds ×
  4M). The only significant contrast: **B5 − B6 = +0.85 (~2.2 se)**.
- The library mechanism is real and reusable: B5D at 4M builds a library
  **2× larger (8.5 → 17.0), 13× more used (6.6 % → 85.7 %), 124× more
  cross-task reused (0.1 → 12.4)** — and solves **the same number of tasks**
  (12.13 ± 1.06 vs 12.33 ± 1.12).
- Reading (the project's own): dreaming builds "a working library of what was
  already known; it does not invent new things". The transport is solved; the
  discovery is open.

**Consequence for the design.** A better *transport* of what a specialist
knows is, by the project's own record, worth ≈ 0 in frontier solves. Strand F
is, in its first instance, a proposal for better transport. For it to be worth
running, it must change what is *known*, not merely how it is carried.

### 2.4 The one design that already exists

FINDINGS §9b-4 ("B5D as a teacher / export-the-library") proposes exporting
the dreaming library to a fresh B5 to test whether dreaming's value is
transportable across lineages. It is **designed but not built**. Strand F is
the generalisation of it: N specialist libraries instead of one, and a
curriculum instead of a library dump. §4 keeps the simpler variant as an arm
so that 9b-4 is answered by the same experiment.

### 2.5 Literature grounding — to be completed at paper stage, not here

This spec deliberately carries **no citations**, because a design spec that
cites literature it has not checked is worse than one that admits the gap.
Three lines have to be engaged before paper 6 is written, and each has to be
answered *on this rig's terms* (evolutionary, pure outcome reward, no
gradients, matched compute):

1. **Population-based training / quality diversity** — where a population of
   specialists is maintained and the best is selected. To check: does the
   literature's claim depend on *selection*, which this rig deliberately does
   not do? (Our fitness is pure outcome; there is no quality-diversity
   archive.)
2. **Teacher–student distillation** — where a trained teacher supervises a
   student, usually via gradients or logits. To check: our analogue transfers
   *tasks* and *programs*, not gradients, so the honest comparison is against
   the curriculum/teaching literature (paper 2), not the distillation
   literature.
3. **Multi-task RL and automatic curriculum learning** — where the task
   distribution is itself the learned object. To check: the closest prior art
   inside this repo is roadmap §7a (teacher policies: prerequisite-ordered vs
   regret-driven vs co-evolved), which is **designed but unrun** — and Strand
   F's F3/F4 arms are a direct test of the "prerequisite-ordered" policy.

**The paper's claim to carve out.** Whatever the literature says, the
project's contribution is the *matched-compute, evolutionary* version of the
question, with the cost endpoint and the panel's compute charged. A null here
is a null *about evolutionary, budget-charged, multi-teacher instruction* —
which is a narrower and more defensible statement than a null about teaching
in general, and the paper should say so explicitly.

---

## 3. The substrate requirement — the answer to "do we need more tasks?"
**Short answer: yes, you need more *decomposable* tasks, not more tasks, and
not harder tasks.**

The proposal needs three properties of the task set. The current rig supplies
at most one of them.

| | property | why the proposal needs it | does the rig have it? |
|---|---|---|---|
| **P1** | **Decomposability** — the student's target task is *composed of* sub-problems the specialists solved, so a taught curriculum can move the student toward it | without it the curriculum is irrelevant to the target — paper 2's "irrelevant teaching is harmful" regime, and the student is being handed busywork | **No.** No compositional split exists. Roadmap §B2 (compositional-OOD) is scoped but **unbuilt** |
| **P2** | **A measurable specialisation signal** — each specialist solves a non-trivial, largely disjoint set of tasks | with 30 tasks and ~2.65 evo solves per arm, six specialists get ~5 tasks and ~0.4 solves each — far under the per-seed noise (SD ≈ 1.0–1.3 solves) | **No** at 30 tasks. The eval split has 400 tasks but only **5 solved** in the pilot |
| **P3** | **Shared vocabulary** — specialists mine *overlapping* abstractions, so a merged curriculum is coherent and the student can compose with it | if the specialists' abstractions do not overlap, the merged library is a bag of unrelated things and the student cannot compose | **Unmeasured.** B5D's 124× cross-task reuse is *within* one lineage; cross-specialist overlap has never been measured |

### 3.1 Why "just use the eval split" is the wrong fix

The eval split solves P2 by abundance — 400 tasks, tag-stratified
(`data/eval_split_100.json`: symmetry-repair 31, size-change 27, other 25,
recolour 11, object-count 6) — and it is the natural place to look for task
families. But it **fails P1 and P3**, and the evidence is already in:

> **0 cross-task reuse on the eval split, vs 15 % on the frontier**
> (FINDINGS §eval-split pilot).

If the library mechanism finds nothing to compose across unseen tasks, then
"specialists teach a student" on the eval split is a null **by construction**:
there is no curriculum to teach. Running Strand F there would burn a week of
compute to re-measure paper 2's "content is neutral" null.

### 3.2 Why "harder tasks" is the wrong fix too

The hard15 set is **beyond reach**: 0 test-exact in the specialised arm, in
B5-2M at matched compute, and in B5-4M across 15 seeds at 133k/task. A
harder set that nothing solves has no signal, so a null there is
uninformative — it distinguishes "specialists don't help" from "the rig
cannot do these tasks at all", which is the worst possible design. Any
"harder" substrate used for Strand F must have a **non-zero solve rate for at
least one arm**, and that is a gate (§5), not an assumption.

### 3.3 The substrate that unlocks it

**A compositional split**: a family of tasks built from a shared primitive
inventory in *novel combinations*, with a held-out composition the student
must acquire. It supplies P1 by construction, P2 by having many combinations
over the same primitives, and it makes P3 measurable (do the specialists'
mined abstractions overlap on the shared primitives?).

This is roadmap §B2, which is currently written but **not built**. It is also
the direct answer to the second half of the user's question — see
[`subset-robustness-spec.md`](subset-robustness-spec.md) §R3. **The two
questions converge on the same missing artifact**, which is the main reason to
build it now rather than later.

---

## 4. Arms and controls

Let **S** = number of specialists (start with 6; §7 explains the choice),
**F** = number of task families. Each specialist gets a disjoint family.

| arm | what it is | what it isolates |
|---|---|---|
| **F0** | **B5 control** — one learner, self-mined central library, no teaching | the thing to beat |
| **F1** | **Specialists → library dump** — S specialists mine libraries; the student is handed the merged library directly (code crosses, no curriculum) | transport vs teaching; and 9b-4 (is dreaming's library transportable?) |
| **F2** | **Specialists → curriculum, optimal order** — specialists export *synthetic tasks* (the existing `curriculum` channel payload: knowledge crosses as problems, not code); the student learns them in dependency order | **H1** — the proposal proper |
| **F3** | **F2 with the curriculum order shuffled** (same tasks, same budget) | **H3** — is the *order* doing the work? (paper 2's finding, replicated) |
| **F4** | **One generalist teacher** — a single learner (no specialisation) exports the same amount of curriculum to the student | **H2** — specialisation vs teaching-at-all |
| **C1** | **B0** — no library, no teaching | scale anchor |
| **C2** | **C1 + the same synthetic tasks, no specialists** (curriculum from a random/naive generator) | does *any* task-based teaching help? (the paper-2 null, at the same budget) |

**Notes.**

- **F1 vs F2** is the cleanest internal contrast in the design: same
  specialists, same compute, difference is *what crosses* (code vs problems).
- **F3 is mandatory.** Without it, a positive F2 is uninterpretable: it could
  be ordering (paper 2's active ingredient) or content (paper 2's null).
- **C2 is mandatory.** It is the cold baseline the project already had to add
  once to paper 2 (the missing no-teaching baseline reversed a 2× "speedup").
  Do not repeat that omission.
- F0/F1 use B5's machinery; F2/F3/F4 use the existing `curriculum` channel
  payload (`clebran/channel.py`), which is already implemented and frozen.

---

## 5. Gates — void, not null

Checked **before any learning runs**, exactly as the open-world strand does
(G1–G4, `open-world-learning-spec.md` §4.6). If a gate fails, the experiment
reports **VOID**, never NULL.

| gate | requirement | why |
|---|---|---|
| **G1** | each specialist solves **≥ 2 tasks** in its own family, at the specialist budget | a specialist that solves nothing teaches nothing |
| **G2** | specialists' solve sets are **disjoint or near-disjoint** (e.g. pairwise Jaccard ≤ 0.2) | if they all solve the same easy tasks, this is not specialisation, it is noise with extra steps |
| **G3** | specialists' mined abstractions **overlap enough** to be composable (pre-register: ≥ 50 % of the shared-primitive inventory appears in ≥ 2 specialists' libraries) | P3; without shared vocabulary the merged curriculum is incoherent |
| **G4** | the student's target composition is **decomposable**: every constituent sub-problem is solved by some specialist | P1; without this, teaching is irrelevant to the target |
| **G5** | the curriculum is **acquirable**: the student, given the curriculum in order, solves the taught synthetic tasks | the curriculum must be learnable before its transfer can be measured |

**Gate G4 is the substrate gate.** If the compositional split does not exist,
G4 cannot be evaluated and the experiment is void. This is the hard
prerequisite; §3.3 explains what to build.

---

## 6. Endpoints and cost accounting

**Primary endpoint: acquisition cost.** Evals-to-solve of the student on the
held-out composition, from a cold start, including every evals the student
spends on the curriculum.

**Cost accounting — all arms are charged the same way:**

```
total_cost(arm) = Σ specialists' evals        (F1–F4 only)
                + teacher's curriculum-generation evals
                + student's evals (curriculum + target)
```

F0 is charged its own total evals and nothing else. Comparisons are made at
**equal total cost**, with the allocation between teachers and students
pre-registered (start: 40 % teachers, 60 % student; §7 justifies it).

**Secondary endpoints** (mechanism signature, not the claim):

- frontier solves on the held-out composition set;
- library size, used-rate, cross-task reuse for the student;
- **curriculum acquisition rate** (the paper-2 mechanism: what fraction of
  the taught curriculum the student actually acquires) — this is the
  intermediate variable that explains *why* an arm wins or loses, and it is
  what makes the result publishable rather than a single number.

**Report the amortisation view too** (roadmap §8a): total cost to bring N
students to a competence bar, with vs without a shared specialist panel,
sweeping N — because the panel's economics only make sense amortised.

---

## 7. Compute budget, seeds, and power

**Rate.** Measured: B5 runs at **~2,700 evals/s** on a training-sized pool
and **1,076 evals/s** on the eval split's 160-primitive pool (eval-split
pilot README). A 4M-eval arm on a 30–60 task compositional split with a
training-sized pool is therefore **≈ 25 minutes**. The expensive part is not
compute — it is the number of arms (7) × seeds: 7 × 20 × 25 min ≈ 58 h
sequential, **~15 h with 4 workers**.

**Seeds.** n = 20 seeds per arm, paired across arms by seed. Rationale: the
project's only significant contrast in the whole study (B5 − B6 = +0.85)
came from **n = 20 seeds**; the n = 5 pilots in the menu produced differences
of +0.2 to +0.6 that were indistinguishable from noise (e.g. the random15
"gain" that vanished at matched compute). A design whose expected effect is
*smaller* than paper 1's needs more seeds, not fewer.

**Power.** State the minimum detectable effect before running. At n = 20 the
measured se of the project's multi-arm comparisons is **0.32–0.33** (the
20-seed frontier sweep), so the rig resolves ≈ **0.65 solves** at 2 se; on a
cost endpoint, paired by seed, it resolves roughly **15–20 % acquisition-cost
difference**. **If the expected effect of the panel is smaller than that, the
experiment cannot answer H1 and should not be run** — that is a design
decision, made now, in writing.

**And do not expect more seeds to rescue a small effect.** The project's own
record says the opposite: when the frontier sweep went 8 → 20 seeds, B6 − B1
went +0.38 → +0.35 and B6 − B2 went +0.50 → +0.20 — *"more power did not
produce significance, it confirmed the effect is small."* n = 20 is the
project's floor for an inferential claim, not a guarantee of one.

**Specialist allocation.** 40 % teachers / 60 % student: paper 2's order
result implies the *student* is where acquisition happens (47 % of the
curriculum acquired by the student), and the amortisation probe showed the
teacher's cost is the part that must be amortised. Pre-register this and do
not tune it post hoc.

**S = 6 specialists.** Above ~6 the per-specialist budget (and therefore G1)
fails on a 30–60 task compositional split; below 6 the family structure gets
too coarse to be distinguishable from a generalist (F4). Six families is also
enough for a meaningful disagreement structure (which specialists overlap).

---

## 8. Staged build plan and pre-registration

**Stage 0 — the harness and its gates (no learning).**
Build the compositional split (see
[`subset-robustness-spec.md`](subset-robustness-spec.md) §R3), the specialist
role (a learner restricted to one family), the curriculum export path
(re-use the frozen `curriculum` payload), and the merge. Run G1–G5 as a
**dry run**: pick the families, run specialists at a small budget, check the
gates, and *report the gate outcomes as a table in the experiment README*.
If the gates fail, the honest outcome is "the substrate cannot support this
experiment", and the README says so.

**Stage 1 — one-seed pilot.** One seed, all seven arms, small budget
(1M evals/arm). Purpose: verify the harness end-to-end and sanity-check the
gate thresholds. Not a result. Pre-declare that Stage 1 may not be reported
as evidence.

**Stage 2 — the primary comparison.** n = 20 seeds, 4M evals/arm, all seven
arms, matched total compute, paired by seed. This is the experiment.

**Stage 3 — generality.** If F2 wins: repeat on a second compositional split
built with a different primitive inventory (so the result is not an artifact
of one family structure). If F2 loses: check whether the loss is explained by
the curriculum acquisition rate (secondary endpoint) — that is the *useful*
null, and it should be reported as such.

### Pre-registered stopping rule and thresholds

- **H1 wins** if F2's acquisition cost is **≥ 20 % lower** than F0 at equal
  total cost **and** the paired test over seeds gives **p < 0.05**.
- **H1 is null** if the paired difference is smaller than the minimum
  detectable effect and the interval contains zero.
- **H1 loses** if F2 is *more* expensive than F0 at equal total cost.
- **H3 (order) is supported** iff F2 < F3 significantly (paired, p < 0.05);
  otherwise report "content, not order" and cite paper 2.
- **H2 (specialisation) is supported** iff F2 < F4 significantly; otherwise
  report that the panel's benefit (if any) is curriculum, not specialisation.
- **Any gate failure ⇒ VOID**, not null. Report the gate table.
- **No arm is dropped after seeing results.** Arms that fail are reported as
  failures with their logs.

---

## 9. Threats to validity

1. **Substrate null.** The strongest threat: if the compositional split does
   not produce real specialisation, the experiment is void. Mitigation: the
   gates, checked before learning.
2. **Order confound.** A good curriculum order is a strong prior. Mitigation:
   F3 (shuffled) and F4 (generalist teacher) are mandatory arms, and H3/H2
   are separate, separately-reported claims.
3. **Compute-accounting error.** The panel can look free if the specialists'
   compute is not charged. Mitigation: §6 charges every evals to every arm;
   the sweep driver must report total evals per arm in its summary, and
   `clebran/metrics/cost.py` must pick the arms up so the cost-axis table
   includes them (the same plumbing the #1–#6 pilots used).
4. **Regression to the paper-2 null.** The most likely outcome. That is a
   publishable result *if* the secondary endpoints explain it.
5. **Order-of-construction confounds in the split.** A compositional split
   built by one author may encode one author's intuition about what
   "composes". Mitigation: build two splits with different primitive
   inventories (Stage 3) and freeze both recipes.
6. **The lure artefact.** Some tasks admit train-only solvers rejected by the
   test pairs (`1f85a75f` is the persistent one). Mitigation: report
   **test-exact** solves as the headline, with frontier solves as a
   secondary column, exactly as #3 did.

---

## 10. What each outcome would mean

| outcome | meaning |
|---|---|
| **H1 holds, H3 holds** | specialists + optimal order beat a single library learner: the clebran premise's "divide then teach" shape works, and **order** is the active ingredient, consistent with paper 2. This is the first positive multi-agent result in the project. |
| **H1 holds, H3 null** | a panel helps because it *generates curriculum*, not because it specialises or orders it — i.e. the panel is a curriculum generator and paper 2's content-null was an artifact of a single teacher's content. Narrower claim, still new. |
| **H1 holds, H2 null** | any generalist teacher does as well: **specialisation is irrelevant**; the finding is about teaching budget, not about division of labour. Directly contradicts the popular premise, and very publishable. |
| **H1 null, H2 holds** | specialists know more, but it does not transfer to a student: transport of *specialised* competence fails even where transport of general competence works (B5 > B6). Sharpens paper 1. |
| **All null** | the third confirmation that transport is solved and reach is not. **Publish it anyway** — three independent axes (mechanism, specialisation, order) closing null on a pre-registered, gated design is a strong negative result, and it closes the multi-agent premise for good. |

---

## 11. Relationship to the rest of the project

- **Paper 1** — the transport/reach split this strand extends (B5 > B6).
- **Paper 2** — teaching content is neutral, order matters; F2/F3 replicate it
  in the panel setting.
- **Paper 3** — the dreaming library (B5D) is the natural specialist teacher
  (F1's mechanism); 9b-4 is answered as a by-product.
- **Paper 4** — the discovery-bottleneck menu. Strand F is *not* a seventh
  menu item: menu items vary *how one lineage searches*; this varies *who
  teaches whom*. It is a different kind of bet.
- **Paper 5 / Strand E** — independent.
- **Roadmap** — becomes **Strand F**; the compositional split is **§B2**,
  promoted from "designed" to "prerequisite".
- **This strand's output** is intended to be **paper 6**, with
  `papers/06-specialist-teachers/` and a `REPRODUCE.md` like every other
  paper directory.

**Compute contention.** The eval-split sweep (roadmap §B1) is running now and
occupies the machine for ~15 h. Strand F's *build* (Stage 0 harness) is
independent of it and can proceed in parallel; the *runs* should be scheduled
after the sweep lands, or with `--parallel 1` alongside it.
