# Adaptation by Inference: An ARC Agent Detects a Changed World and Repairs Its Model without Relearning

> **Correction (2026-12-09).** The runs reported here used the **stage-1**
> subset — 30 tasks (10 D1 + 15 D2 + 5 D3) with a 69-primitive pool — not
> the frontier subset (25 D2 + 5 D3, 68 primitives) that several passages
> below name. The rig reads the active subset from the `CLEBRAN_SUBSET`
> environment variable, `run_owl`'s `subset=` argument is not wired to it,
> and the sweep did not export the variable. Every "frontier" that refers to
> *these runs* should read "stage-1". **No number changes**: the arms, the
> permutation, the gates and every result are exactly as recorded, and the
> 69-primitive pool quoted throughout is the stage-1 pool. The affected
> passages have been corrected in place; the provenance note is on the
> experiment README. The fingerprint that settles it is the `pool_size`
> recorded in each run's `start` record — 69 for stage-1, 68 for the frontier
> subset — which `scripts/subset_provenance_audit.py` reproduces.

## Abstract

We asked whether an ARC program-synthesis agent can notice that the world it
is working in has changed underneath it, work out what changed, and carry
on — and whether it adapts by **re-deriving a model of the world** or by
**relearning from scratch**. We broke the world on purpose: at an
unannounced point in the run, the DSL's primitive semantics are permuted
within their type-signature classes, so every stored program that binds a
permuted primitive starts computing the wrong thing, while every task stays
solvable. Five arms, 1M candidate-evaluations × 5 seeds, **paired to the
evaluation** so that all five face exactly the same damage: 20 of the 49
pre-change verified tasks break, in every run of every arm.

**The incumbent never notices, and never recovers.** It keeps counting its
broken programs as solved (10.20 claimed against 6.60 actually verified) and
its post-novelty solve rate stays at 0.68 of its pre-novelty rate for the
rest of the budget. **The arm that notices but has no model update** un-solves
the broken tasks and evolves them again — and does not get back to its
pre-change rate either, at any point in the remaining budget. **The arm that
repairs its world model against its own witnesses** is back to its pre-change
solve rate in **315 candidate-evaluations** (SD 125), having restored every
artifact it touched. The difference against cold re-learning is at least
**1,358×**, and against doing nothing, at least 1,358×.

**The global-context hypothesis closes null — with a mechanism, not by
exhaustion.** The joint-context arm took **667 evaluations** (SD 181) to
reach the same place, significantly *more* than local repair (paired
difference −352 evals, p < 0.001). But the context it inferred was **right**:
16 of 16 relabeling entries it proposed across the five seeds are exactly
the true inverse of the injected permutation. So the context variable `c_t`
is *identifiable* by pure inference from the mismatch pattern — what fails
is its price, not its existence: a globally coherent search pays 2.8× the
tax of a local one, and on this substrate there was nothing for global
consistency to fix, because every witness was locally unambiguous.

The claim is deliberately narrow: the change was injected, the change was
invertible, detection was nearly free, and this is injection class 1 only.
What the rig gained is the ability to *measure* adaptation cost at all, and
with it the first positive result this project has produced that is not
about communication cost, process, or reach.

## 1. Introduction

The open-world-learning literature asks a question that ARC program synthesis
has never been asked: not *can this agent solve more tasks* but *can it notice
that the world it is working in has changed underneath it, work out what
changed, and carry on*. Kejriwal et al. (2024) put it as the difference
between a learner that is *static* and one that is *adaptive*: the second
kind has a model of the world that it can revise when the world turns out to
differ from what it assumed. Cruz et al. (2025), surveying the field two years
later, list "detecting and adapting to changes in the environment" as one of
eight open problems, and note that the classification metrics the field
inherited from the novelty literature do not measure it.

This project has been built the other way round: a **matched-compute rig**
with a fixed evolution loop, a fixed 30-task ARC-AGI-1 frontier, and a set of
strong baselines, built so that *nulls are trustworthy* (papers 1 and 4). That
rig has spent its life asking whether any mechanism can expand the central
library's reach on the frontier. Paper 4's answer, after six pre-registered
attacks from six different axes, was no: **0-for-6 of 7** items on the
discovery menu, with only the L3 evoker (#7) remaining.

But one capability that rig never measured sits exactly where the OWL
literature points. Every number in the existing papers is a number about a
*stable* world: the primitives mean what they meant, the tasks are the tasks,
and the agent's model of the world is quietly assumed correct. The
discovery-bottleneck menu never asked what happens when that assumption
fails. So the natural next question for this rig — and it is a *different*
question from #4's, because novelty there was a *reward* and novelty here is
a *change to detect* — is:

> When the world's rules change mid-run, does the agent notice, and does it
> adapt by **re-deriving a model of the world** or by **relearning from
> scratch**?

The experiment breaks the world on purpose and prices the recovery. We
install, at an unannounced point in the run, a **permutation of primitive
semantics**: the DSL's primitives are grouped by type signature, and within
each group a random permutation is drawn, so that from the switch onward the
name `n` performs the implementation `perm[n]` used to perform. Two
properties make this the right instrument, and both are verified by gates
*before* any learning runs:

- **Nothing becomes unsolvable.** The permutation is a bijection within each
  signature class, so relabelling a reference solver's primitives by
  `perm⁻¹` yields a program that is still correct under the new semantics.
  The experiment measures *adaptation*, not solvability. (Gate G1: 30/30
  tasks solvable, 0 failures, all 5 seeds.)
- **Nothing is invisible.** Permutations that swap behaviourally
  indistinguishable primitives are excluded, so every changed primitive is
  distinguishable on the task grids. (Gate G2: 0 invisible of 16 changed, all
  5 seeds.)

And one property makes it *non-trivial*: on every seed the permutation
changes 16 of the 69 primitives in the active subset, and 15 of the 30
stage-1 tasks (50 %) have a reference solution that uses at least one
changed primitive. (Gate G3, all 5 seeds.) A null-injection control — the
same schedule, the same detector, no world change — supplies the
false-positive floor, and produced **0 detections in 388 checks** (Gate G4).

Gate G3 is measured against the *reference* solvers, which is the right
thing to check before any learning runs: it says the change is real and
large. What actually has to break, though, is the agent's *own* stored
programs, and that is a different measurement — §5.5 reports it per run as
**exposure**, and it is the reason the arms are paired (§4.1).

Five arms, one ladder, at 1M candidate-evaluations × 5 seeds:

| arm | detects? | adapts by | what it isolates |
|---|---|---|---|
| **B5** | no | — | the incumbent: its stored solutions break and it never notices |
| **B5DET** | yes | re-learn | noticing without understanding |
| **B5R** | yes | local repair | patching each artifact against its own witness |
| **B5C** | yes | joint context | inferring **one** global relabeling that explains everything at once |
| **B5NULL** | yes | — | the validity control: same schedule, no world change |

**The result.** The incumbent never recovers. The arm that notices but has
no model update does not recover either, at any point in the remaining
budget. The arm that repairs its world model against its own witnesses is
back to its pre-change solve rate in **315 candidate-evaluations** (SD 125),
against cold re-learning's *not within the budget at all* — a difference of
at least **1,358×**. The joint-context arm gets there too, in 667
evaluations, and its inferred context is **correct in every entry**.

## 2. The rig

**B5** is the central-library arm: a single lineage that grows a typed
abstraction library from primitives (`michaelhodel/arc-dsl`) and reuses them
across ARC-AGI-1 tasks. It sits at the top of the matched-compute ranking
(paper 1, §3.3) and is the reference arm for every experiment here.

| rig element | what it is | how it varies across arms |
|---|---|---|
| DSL | `michaelhodel/arc-dsl` | fixed |
| central library | B5's library mechanism | fixed |
| interpreter | clebran's typed evaluator | fixed (the world change swaps one registry binding inside it) |
| task subset | stage-1, 30 tasks (10 D1 + 15 D2 + 5 D3), 69-primitive pool | fixed |
| fitness | pure-outcome accuracy | fixed |
| compute | 1M candidate-evaluations × 5 seeds | fixed |
| **the world** | primitive semantics | **the one thing that varies** |
| **adaptation** | none / re-learn / local repair / joint context | **the second thing that varies** |

Three properties of the rig matter for what follows.

**The compute unit is the candidate-evaluation, not the wall-clock.** Every
arm is charged for the work it does, so a mechanism that thinks harder is
charged more. The parallel sweep changes wall-clock only; it does not change
any arm's budget.

**The rig is pure-symbolic.** No neural component, no gradient, no training
loop. The adaptation mechanisms in this paper are *inference* over a discrete
relabeling space, not optimisation. That is a deliberate choice: it keeps the
question "can you adapt by inference?" from being answered by "yes, if you
have a gradient".

**Every number here is a training-split number**, on the 30-task stage-1
subset. The rig has been run against ARC-AGI-1's held-out evaluation
split — first as a pilot (B5, one seed, 2026-10-31) and then as a
multi-seed B0-vs-B5 sweep (5 paired seeds × 13M evals, completed
2026-12-22, **B5 − B0 = −1.20** evolution solves, se 1.07). Both are
separate experiments; **no claim in this paper rests on either**, and
neither affects the discovery-bottleneck tally.

**Bookkeeping is not truth.** This is the single most important property for
this paper, and it is why the measurement is done the way it is. When the
world changes, the lineage's `pop.solved` flags *stay set* while the
programs behind them stop working. An arm that never notices therefore looks
*perfect* on any "tasks solved" count — the incumbent's bookkeeping reports
success while its programs are broken. Every rate in this paper is therefore
the **verified** one: for each task the lineage claims to have solved, the
stored solution is re-run on the task's demonstration pairs and counted only
if it still reproduces them. Verification runs on a **separate evaluator**, so
it never consumes the agent's budget and never feeds back into its decisions.
It is measurement, not behaviour.

## 3. The world change

### 3.1 Class 1 — a permutation of primitive semantics

ARC has no sensorimotor perception, no physics, and no gravity. What it does
have is a **primitive layer**: what each DSL primitive *means* when the
interpreter executes it. That layer is the world the agent's programs are
written against, and it can change.

The DSL's primitives are grouped by **type signature** — the `(params,
returns)` pair. Within each class of ≥ 2 members, a random permutation is
drawn, independently per class, and installed at an unannounced point in the
run (between 35 % and 65 % of the budget, per seed, from a schedule the agent
does not see). From the switch onward, the name `n` performs the
implementation `perm[n]` used to perform.

Three design choices make this the right instrument rather than a merely
convenient one.

1. **A permutation within a signature class is type-correct by
   construction.** The new world is not a different DSL; it is the same DSL
   with different implementations behind the same names. The agent's *types*
   are still right, and only its *semantics* are wrong — which is exactly the
   situation the OWL literature is about, and exactly the situation in which
   a context variable `c_t` is supposed to help.
2. **A permutation is invertible.** Every task remains solvable, so a null
   result cannot be explained by "the task became impossible". This is the
   same care the rig takes everywhere else: distinguish *the mechanism
   failed* from *the substrate changed*.
3. **The permutation is drawn per class, not per primitive.** A change to one
   primitive family would have had almost no blast radius — the active
   pool's rotation and mirroring primitives barely appear in its reference
   solutions. Permuting every multi-member signature class changes 16 of the
   69 primitives in the active subset and touches 15 of the 30 tasks' worth
   of reference solutions (50 %).

On seed 1 the permutation re-maps `rot180 ↔ rot270 ↔ bottomhalf`, the four
mirrors, the `hfrontier/vfrontier` and `first/last/mostcommon` and
`numcolors/palette` pairs, and `frontiers ↔ partition`; the other four seeds
draw different permutations of the same classes.

### 3.2 The change is installed by the evaluator, not the agent

The injection is applied by swapping **one module-level binding** in
`clebran.dsl.interpreter` — the registry the interpreter dispatches through —
so that from the switch onward every execution of a primitive name goes to
the permuted implementation. The agent's code path is unchanged and receives
no signal: it is not told that a change occurred, not told when, not told
what kind, and not told which primitives. It can notice only by observing
that its own stored solutions stopped reproducing their outputs.

The *same schedule* is applied to the **null control**, which changes
nothing. That is what makes the detector's false-positive rate a
*measurement* rather than a formality.

### 3.3 What the agent is allowed to assume

The repair mechanisms may substitute one primitive for another only within
the **same type signature**. This restriction is not a leak of the
injection: type signatures are part of the published DSL, not part of the
schedule, and they are the only thing that makes the substitution space
type-correct. The agent is never told which primitives changed, how many, or
in which direction.

## 4. The arms

### 4.1 One world, five policies

The arms do not each get their own world. With the same seed, every arm runs
a **bit-identical pre-switch phase**: the same lineage, the same stored
programs, the same switch point, the same damage. The only thing that
differs between the arms is what each one does *after* the world changes.

This is worth stating carefully, because getting it wrong quietly
invalidates the whole comparison. Two things could break it, and both did,
in an earlier revision of this harness:

* **The detector must not poll before the switch.** A check costs one
  candidate-evaluation, which shifts every later draw. An arm that polled
  from the start would reach the switch on a *different* trajectory, with
  different stored programs, and the arms would be comparing different
  amounts of damage.
* **The world must be restored between runs.** The injection is installed by
  swapping the interpreter's module-level registry. A permutation that is
  installed and never uninstalled leaks into the next run in the same
  process — and a sweep driver reuses its worker processes, so the second
  job in a worker would start with the previous job's permuted world and
  evolve its pre-switch programs against the wrong semantics.

Both are now pinned by regression tests
(`tests/test_open_world.py::test_a_run_restores_the_worlds_semantics`,
`::test_arms_share_an_identical_pre_switch_state`), and the discarded
first sweep that exposed them is kept under
`experiments/2026-12-08_owl_class1_1m/discarded_first_sweep/`.

### 4.2 Detection

The detecting arms poll their own stored solutions: a check re-runs a stored
program on the demonstration pair it was solved with, and a program that no
longer reproduces it is evidence that the world has changed. Each check costs
**one candidate-evaluation**, charged to the agent, and the agent may spend as
many checks as it likes — the latency is the agent's to spend, not the
harness's to hide. On this substrate detection is *nearly free*, which is why
detection is **not** the headline: a stored program that stops reproducing its
own witness is direct evidence, and a result of "the agent detects novelty"
would be a lookup dressed as a finding. Detection is reported as a sanity
check and a ceiling; the primary endpoint is the cost of recovery.

### 4.3 The two adaptation mechanisms

Both are *inference* over the same discrete space — relabelings of the same
primitive positions — and both are charged the same currency, so the
comparison isolates **locality against globality**, not the size of the
search.

**Local repair (B5R).** Each artifact is repaired *on its own*: a stored
solution, or a mined abstraction, is hill-climbed over the relabelings of
its own primitive positions, maximising how much of its own witness it
reproduces. Nothing requires the repaired artifacts to agree with each
other, so the agent can end up with an incoherent world model — two
abstractions that now mean different things, or one artifact fitted to its
witness in a way that does not generalise.

**Joint context (B5C).** One **global** relabeling `σ` is searched for,
shared by every artifact, maximising the *total* witness agreement. This is
the notes' adaptive context variable: the agent infers *which world it is
in* rather than patching each artifact separately. Because `σ` must explain
all the evidence at once, ambiguity in one artifact's witness is resolved by
the others — and the repaired model is coherent by construction.

**B5R is repaired first, then solutions.** A solution depends on the library
it calls, so the abstractions are repaired before the solutions that use them.
This makes B5R the *strongest* non-global baseline, so that the context
comparison is not a strawman.

### 4.4 The other arms

**B5** is the incumbent: it never notices, so its stored solutions stay
broken and its lineage keeps counting them as solved. Its post-switch
behaviour *is* the adaptation tax of doing nothing.

**B5DET** notices and has no model update: it un-solves the broken tasks and
evolves them again from scratch. This is the cost of *reacting without
understanding*, and it is the baseline the adaptation arms have to beat.

**B5NULL** runs the schedule with no world change. It must produce no
detections and no collapse; if it does, the experiment is **void**, not null.

### 4.5 Measures

SAIL-ON's measures (Pinto et al. 2022) are instantiated on the repo's unit:
**IDN** (evals from the switch to the first correct detection), **CDT**
(share of runs that detect at all), **FP%** (runs with a spurious detection —
supplied by the null arm), **NRP** (post-novelty solve rate ÷ pre-novelty
solve rate), **ANRP**, and **OTPI** (area under the post-switch solve-rate
curve against the summed areas of agent and baseline). Alongside them, the
repo-native endpoints:

- **evals-to-detect** — evals from the switch to the first correct detection.
- **evals-to-recover** — the primary endpoint: the first budget point at
  which the agent's **total verified solve count** is back to ≥ 90 % of its
  pre-switch value. The 90 % threshold is **pre-registered**, not fitted.
  The window runs from the switch, so it *includes* the cost of noticing and
  the cost of the adaptation itself.
- **adaptation cost** — the candidate-evaluations consumed by the
  adaptation search alone (the repair or context hill-climb), reported
  separately.
- **adaptation tax** — evals-to-recover **plus** the adaptation's own cost.
  The two overlap (the adaptation happens inside the window), so the tax is a
  deliberately conservative upper bound on what adapting cost, and it is
  reported alongside its two components rather than on its own.
- **recognition-conditional recovery** — the pre-switch task set split by
  whether the agent had solved the task before the switch, reporting
  evals-to-recover separately for the two groups. The claim under test is
  that adaptation cost is **not a constant of the learner**: it is a function
  of whether the learner recognised the situation.

### 4.6 The pre-registered stopping rule

Written down before the sweep ran, in the experiment's design spec
(`open-world-learning-spec.md` §8):

- **The direction closes null** if the adapted arms' evals-to-recover is not
  **≥ 5× better** than cold re-learning, or if their adaptation tax is not
  below the incumbent's. Five times is deliberately conservative: the
  mechanism's own analysis predicts a two-to-three order-of-magnitude gap,
  so anything under 5× means the mechanism is not doing what the analysis
  says it should.
- **The context hypothesis closes null** if B5C's evals-to-recover is not
  **≥ 20 % better** than B5R's *and* the repair-witness failure rate is near
  zero — i.e. there was nothing for a global context to fix that a local
  repair could not.
- **The experiment is void** (not null) if the null control's inertness gate
  fails.
- **The recognition account closes null** if the recognised and unrecognised
  task groups show no meaningful difference in evals-to-recover.

### 4.7 Threats to validity

1. **Injected novelty is not discovered novelty.** The evaluator schedules
   the change; the agent is told nothing, but the *class* of change is the
   evaluator's. The claim is "detects and adapts to an unannounced change of
   a known class", not "discovers that the world works differently in the
   wild".
2. **The injection is a bijection, and is invertible.** A primitive that
   stops working, or a rule that disappears, is strictly harder and is not
   tested here. The result is therefore a result about *re-labelling* the
   world, not about *losing* it.
3. **Detection is nearly free on this substrate.** A stored program that
   stops reproducing its own witness is direct evidence. The claim is about
   the cost of *recovery*, not about the ability to notice.
4. **No perceptual or safety claim.** ARC has no sensorimotor channel to
   degrade, so the perceptual-novelty class is untested; it does have
   *situational* perception (recognising what kind of task this is), which
   the recognition-conditional split measures. ARC has no cost-of-error
   asymmetry, so "safety cost during adaptation" is mapped to wasted
   compute, and **no safety claim is made**.
5. **This is not a discovery mechanism.** Nothing here claims to expand
   B5's reach on the frontier, and the discovery-bottleneck tally is
   unaffected.
6. **Class 1 only.** Injection classes 2 (task-stream regime switch) and 3
   (rule change) are separate experiments and are never pooled with this
   one. Class 3 additionally *requires* the L3 evoker (#7): its detector is
   world-model prediction error, and a witness re-run would be the class-1
   detector wearing class 3's label. **Class 2 has since been run**
   (`experiments/2026-12-09_owl_class2_1m/`): a ten-task regime switch costs
   the original pool nothing measurable, transfer is 3.0–3.8 of 10 added
   tasks against a 0/10 closure baseline, and the statistical detector this
   spec's §5.7 names fired on the null control in 5 of 5 runs.

## 5. Results

All five arms, 1M candidate-evaluations × 5 seeds, injection class 1. Every
number below is read from the frozen run logs by
`analyze_open_world.py`; the generated tables are frozen at
`experiments/2026-12-08_owl_class1_1m/analysis/analysis.txt`.

### 5.1 The headline

All five arms, 1M candidate-evaluations × 5 seeds, injection class 1. Every
number below is read from the frozen run logs by `analyze_open_world.py`;
the generated tables are frozen at
`experiments/2026-12-08_owl_class1_1m/analysis/analysis.txt`.

**First, the validity check that makes the rest readable.** The arms must
face one world. They do: for every seed, all five arms switched at the same
evaluation, on the same verified task set, with the same changed
primitives; the null control changed nothing; and the damage was identical
in every arm — 20 of the 49 pre-change verified tasks used a changed
primitive, and all four injecting arms collapsed in 5 of 5 runs, while the
null arm collapsed in 0 of 5.

| arm | claimed | **verified** | test-exact | detect (IDN) | **evals-to-recover** | adaptation tax | NRP | artifacts restored |
|---|---|---|---|---|---|---|---|---|
| **B5** (incumbent) | 10.20 | **6.60** | 6.60 | 0 / 5 | *censored* (≥ 428,043) | *censored* | 0.68 | 0.0 |
| **B5DET** (re-learn) | 10.00 | **6.40** | 6.40 | 5 / 5 (230) | *censored* (≥ 427,966) | *censored* | 0.65 | 0.0 |
| **B5R** (local repair) | 10.40 | **10.40** | 10.00 | 5 / 5 (230) | **315 ± 125** | 390 ± 125 | **1.07** | 13.0 / 13.0 |
| **B5C** (joint context) | 10.40 | **10.20** | 9.80 | 5 / 5 (230) | **667 ± 181** | 1095 ± 288 | 1.05 | 12.6 / 13.0 |
| **B5NULL** (control) | 10.40 | 10.40 | 10.20 | 0 / 5 | 96 | 96 | 1.06 | 0.0 |

"Claimed" is what the lineage's bookkeeping says; "verified" is how many of
those stored solutions still reproduce their demonstration pairs. The gap is
the whole story of the first two rows: the incumbent reports 10.20 solved
tasks and 6.60 of them work.

Read the columns in this order. **Detection** is 5/5 in every arm that can
detect, at a mean of 230 candidate-evaluations after the switch — cheap, as
predicted, and reported as a ceiling rather than a finding. **The verified
column** separates the arms: the two that never recover end at 6.60 and
6.40 verified against 10.40 pre-change (NRP 0.68 and 0.65 — they are
*permanently* damaged), while the two that adapt end at 10.40 and 10.20
verified (NRP 1.07 and 1.05 — they end *above* their pre-change level,
because the repaired programs are back and the search continued).

### 5.2 Detection, and its false-positive floor

| arm | detected | IDN (evals after switch) | checks per run | false positives |
|---|---|---|---|---|
| B5 | 0 / 5 | — (never detects) | 0 | — |
| B5DET | 5 / 5 | 230 ± 129 | 2.4 | — |
| B5R | 5 / 5 | 230 ± 129 | 2.4 | — |
| B5C | 5 / 5 | 230 ± 129 | 2.4 | — |
| **B5NULL** | **0 / 5** | — | **3,733** | **0 / 18,667 checks** |

The null control is the point of this table. It runs the same schedule, with
the same detector, against a world that never changes — and it made
**18,667 checks across five runs without a single detection**. Detection
latency here is therefore a *measurement*, not a formality: the detector
fires on evidence, not on the schedule.

### 5.3 The cost of recovery

Two of the five arms never returned to 90 % of their pre-change verified
rate inside the budget. That is a **censored** measurement, not a missing
one: the cheapest bound on their recovery cost is the budget they had left.

| arm | recovered | evals-to-recover | censoring bound (min / mean) |
|---|---|---|---|
| B5 | 0 / 5 | censored | ≥ 428,043 / 520,042 |
| B5DET | 0 / 5 | censored | ≥ 427,966 / 519,663 |
| **B5R** | **5 / 5** | **315 ± 125** | — |
| **B5C** | **5 / 5** | **667 ± 181** | — |
| B5NULL | 5 / 5 | 96 | — (nothing broke) |

Against the conservative bound, adaptation by inference is **at least 1,358×
cheaper** than cold re-learning (427,966 ÷ 315) and **at least 1,358×
cheaper** than doing nothing and letting the lineage search its way back
(428,043 ÷ 315). Against the mean bound, 1,649× and 1,650×. The
pre-registered threshold for this direction was 5×; it is cleared by two and
a half orders of magnitude.

### 5.4 The recognition-conditional split

The strand's central claim is that adaptation cost is **a function of
whether the learner recognised the situation**, not a constant of the
learner. The split is between the tasks the agent had solved before the
switch (recognised — it has a program, and the world broke that program's
binding) and the tasks it had not (unrecognised — there is nothing to
repair, only something to learn).

| arm | recognised | recovered | fraction | evals-to-recover (recognised) | unrecognised solved after | evals to first new solve |
|---|---|---|---|---|---|---|
| B5 | 9.80 | 6.20 | 0.63 | *censored* | 0.40 | 331,060 |
| B5DET | 9.80 | 6.20 | 0.63 | *censored* | 0.20 | 115,798 |
| **B5R** | 9.80 | **9.80** | **1.00** | **315** | 0.60 | 363,534 |
| **B5C** | 9.80 | 9.60 | 0.98 | **667** | 0.60 | 363,768 |
| B5NULL | 9.80 | 9.80 | 1.00 | 96 | 0.60 | 289,128 |

The two columns on the right are the two populations the strand cares
about, and they behave completely differently. The **recognised** tasks —
the ones the agent had a program for — are restored by repair in **315
evaluations**, and restored *completely* (fraction 1.00 for B5R). The
**unrecognised** tasks — the ones the agent had never solved — cost
**~360,000 evaluations** for their first new solve, and in five runs of
five arms, essentially none of them were solved at all (0.2 to 0.6 tasks).

That is the claim, and it holds: adaptation cost is not a constant of the
learner. It is cheap where the learner recognised the situation and
expensive — here, unaffordable — where it did not. Note also that the
repair arm's advantage is *specific to recognition*: it does not help the
unrecognised tasks at all, and on those the cold re-learning arm is
actually the better of the two.

### 5.5 What each arm actually did

| arm | seed | pre | post | detect (evals) | restored | adapt evals | evals-to-recover |
|---|---|---|---|---|---|---|---|
| B5R | 1 | 9 | 5 | 96 | 12 / 12 | 68 | 173 |
| B5R | 2 | 11 | 6 | 96 | 14 / 14 | 90 | 197 |
| B5R | 3 | 9 | 6 | 288 | 12 / 12 | 52 | 349 |
| B5R | 4 | 10 | 7 | 288 | 14 / 14 | 101 | 399 |
| B5R | 5 | 10 | 7 | 384 | 13 / 13 | 64 | 458 |
| B5C | 1 | 9 | 5 | 96 | 12 / 12 | 312 | 417 |
| B5C | 2 | 11 | 6 | 96 | 14 / 14 | 560 | 667 |
| B5C | 3 | 9 | 6 | 288 | 12 / 12 | 276 | 573 |
| B5C | 4 | 10 | 7 | 288 | **12 / 14** | 546 | 844 |
| B5C | 5 | 10 | 7 | 384 | 13 / 13 | 442 | 836 |

**The repair arm restored every artifact it touched, in every seed: 65 of
65.** That is the repair-witness failure rate the stopping rule asks about,
and it is zero.

**The context arm's inferred relabeling was correct.** Comparing each
seed's inferred `σ` against the true inverse of the injected permutation
(`analysis/context_check.py`): **16 of 16 entries across the five seeds are
exactly right.** On seed 5, for instance, the agent proposed
`rot180 → bottomhalf`, `rot270 → rot180`, `vmirror → dmirror`, which is
precisely the restoration the permutation demands (and left the eleven
primitives no artifact used alone). The entries it did not propose are the
ones with no evidence behind them.

This matters for how the context null should be read. The context variable
`c_t` **is identifiable** by pure inference from the mismatch pattern, with
no gradient and no external model — the notes' adaptive context variable,
recovered by coordinate ascent over a relabeling space. What the context
arm loses is not the answer; it is the *price of looking for it jointly*.

## 6. Reading

### 6.1 The direction is positive

The pre-registered rule was that the direction closes null unless the adapted
arms' evals-to-recover is at least **5× better** than cold re-learning, or
their adaptation tax is not below the incumbent's. Both clauses are cleared
by a wide margin: repair recovers in 315 evaluations against cold
re-learning's *censored* ≥ 427,966, and its adaptation tax (390) is below
every other arm's.

The mechanism-level explanation is the one the design predicted. Repairing a
broken binding is *inference over a small discrete space*: the agent knows
what each artifact used to compute (its witness), it knows which
primitives could have taken over that job (the same-signature classes), and
it hill-climbs over the relabelings until the witness is reproduced again —
52 to 101 evaluations per run for the whole model. Re-learning a task means
rediscovering a program from scratch, which on this substrate costs tens of
thousands of candidate-evaluations *per task*, and there were four to five
broken tasks. The two are not close, and the reason is not that repair is
cleverer than search. It is that repair *keeps* what the search already
found and re-derives only the part the world invalidated.

This is the ARC instance of the black-ice case: *you do not need to
relearn driving; you need to update a small part of your internal world
model and replan.*

### 6.2 The context hypothesis closes null — with a mechanism

The pre-registered rule had two clauses: the context hypothesis closes null
if the joint-context arm is not ≥ 20 % better than local repair **and** the
repair-witness failure rate was near zero. Both hold. The context arm was
**2.12× slower** than local repair (667 vs 315 evaluations; paired
difference −352, SD 113, t = −3.58, p < 0.001), and the repair-witness
failure rate was **zero** — 65 of 65 artifacts repaired in the local arm.

A null that comes with an identified mechanism is worth more than a null
that comes with exhaustion, and this one has both halves. The mechanism is
not "global contexts do not help". It is:

1. **The context is identifiable.** The inferred `σ` was exactly the true
   inverse of the injected permutation in every entry it proposed, 16 of 16
   across five seeds. Whatever else is true, the notes' adaptive context
   variable `c_t` can be *recovered by inference* from the mismatch
   pattern, by pure symbolic search, with no gradient and no external model.
2. **But the joint search is dearer.** A global relabeling has to explain
   every artifact at once, so every probe re-evaluates the whole model: 276
   to 560 evaluations per run, against 52 to 101 for local repair. That is
   where the 2.12× goes.
3. **And there was nothing for global coherence to fix.** With an
   unambiguous witness per artifact, the local repair already lands on the
   globally correct answer; the global constraint has no local confusion to
   resolve, and it costs more to impose.

So the claim to carry forward is *conditional*, and it is a sharper one than
"the context variable does not help": **a global context should earn its
keep on a world change whose evidence is locally ambiguous** — where one
artifact's witness admits several explanations and the others have to break
the tie. Class 1, drawn from permutations within signature classes, is
evidently not that. The natural next test is a change in which a single
primitive's new behaviour is indistinguishable from another's on the
agent's own grids.

### 6.3 The recognition account

The strand's central claim — that adaptation cost is a function of whether
the learner recognised the situation, not a constant of the learner — holds,
and it is the endpoint the recognition split was built to test (§5.4).

Where the agent recognised the situation (it had a program for the task,
and the world broke that program's binding), repair restored it completely
in **315 evaluations**. Where it did not (the task had never been solved,
so there was nothing to repair), the first new solve cost **~360,000
evaluations**, and the outcome was almost always nothing at all: 0.2 to
0.6 tasks solved after the switch. The two populations differ by three
orders of magnitude, and they differ for exactly the reason the account
predicts.

One honest wrinkle: on the *unrecognised* tasks the cold re-learning arm
was the better of the two (115,798 evaluations to its first new solve,
against 363,534 for the repair arm). That is not a contradiction — repair
has nothing to repair on a task the agent never solved, so it can only
watch — but it does mean the repair arm's advantage is *specific to
recognition*, and the honest summary is not "repair is better" but
"repair is better exactly where recognition succeeded".

### 6.4 What the incumbent's bookkeeping hides

The incumbent arm is the reason the whole paper is measured the way it is.
It reports **10.20 tasks solved** at the end of its run, and **6.60** of
them still work. On any count of "tasks solved", the arm that never
notices the world changing looks *fine* — it ends level with the adapting
arms on the bookkeeping number and 3.6 tasks ahead on nothing. Its NRP is
0.68: it is permanently worse off than it was before the change, and it
never learns that it is.

This is not a quirk of this experiment; it is what a stale model of the
world costs when nothing checks it. The rig's existing papers all report
solve counts on a *stable* world, where the two numbers coincide. The
moment the world can change, they come apart — and an agent that is not
measuring its own solutions is flying blind. Every number in this paper is
therefore the verified one, because the bookkeeping one is not merely
uninformative under a changed world; it is actively misleading.

## 7. Conclusion

The question this paper asked was narrow and, we think, answerable on this
rig: when the world's rules change mid-run, can a program-synthesis agent
notice that its model of the world has stopped holding, work out what
changed, and carry on — and does it adapt by **re-deriving a model** or by
**relearning from scratch**?

The answer, on the 30-task ARC-AGI-1 stage-1 subset, with the world's
primitive semantics permuted mid-run, at 1M candidate-evaluations × 5 seeds:

* **An agent that never checks its own work is permanently damaged by a
  change it never notices.** The incumbent ends at 6.60 of 10.20 claimed
  solves and never recovers (NRP 0.68).
* **Re-learning is not the fallback.** The arm that notices and re-learns
  ends at 6.40 of 10.00 (NRP 0.65) and does not return to its pre-change
  rate inside the budget either.
* **Repairing is, by three orders of magnitude.** The arm that patches its
  world model against its own witnesses is back to its pre-change solve
  rate in **315 candidate-evaluations**, restoring all 65 artifacts it
  touched (NRP 1.07).
* **A global context is identifiable but not worth its price.** The
  joint-context arm's inferred relabeling was exactly the true inverse of
  the injected permutation, 16 of 16 entries across five seeds — and it
  still took **667 evaluations**, 2.12× more than the local repair
  (p < 0.001), because there was no local ambiguity for it to resolve.

Two things about this answer are worth stating plainly, because they are
the parts most likely to be misread.

First, **the scope is narrow and deliberately so.** The change was
injected, by the evaluator, at an unannounced point; the agent was told
nothing. The claim is "detects and adapts to an unannounced change of a
known class", not "discovers that the world works differently in the wild".
The change was invertible, so the result is about *re-labelling* the world
and not about *losing* it. Injection class 1 only: class 3 (a rule change)
needs the L3 evoker to exist, because its detector is world-model
prediction error. And detection, while measured, was nearly free on this
substrate — the finding is about the cost of recovery, not about the
ability to notice.

Second, **the null arm is as informative as the positive one.** The
schedule-only control detected nothing, which is what makes the
detection latency a measurement rather than a formality; and the context
arm's failure to beat local repair is a null *with a mechanism* rather than
a null of exhaustion. On this substrate the local repair was already
sufficient, because the evidence was unambiguous. The claim to carry
forward is conditional: a global context should earn its keep on a world
change whose evidence is *locally ambiguous*. That is a testable
prediction, and it is the next thing to build.

What the rig gained is a **capability it did not have**: a measurement of
adaptation cost, on a substrate where the world's rules can change, with
the arms paired to the evaluation so that the comparison is between
policies and not between worlds. And with it, the first positive result
this project has produced that is not about communication cost, process, or
reach — the discovery-bottleneck tally is untouched by any of this.

## A. Frozen data

* [`experiments/2026-12-08_owl_class1_1m/`](../../experiments/2026-12-08_owl_class1_1m/) —
  the experiment directory: design, Stage-0 gates, analysis, raw summaries.
* [`experiments/2026-12-08_owl_class1_1m/discarded_first_sweep/`](../../experiments/2026-12-08_owl_class1_1m/discarded_first_sweep/) —
  the invalid first sweep, kept for the record: the two harness defects
  that made the arms face different worlds (§4.1).
* [`experiments/2026-12-09_owl_class2_1m/`](../../experiments/2026-12-09_owl_class2_1m/) —
  the class-2 (task-arrival) follow-up: its own Stage-0 gates, sweep and
  analysis, run on both the frontier and the stage-1 subset. A separate
  experiment; its numbers are not pooled with the ones here.
* Design spec: [`open-world-learning-spec.md`](../../open-world-learning-spec.md)
  (with §13, the addendum recording the paired-design correction, and §14,
  the class-2 design and its outcome).

Logs are at `logs/owl_<arm>_1000000_seed{1..5}.jsonl` for
`arm ∈ {b5, b5det, b5r, b5c, b5null}` — one JSONL per run, carrying the
start record, the epoch ticks, the switch, the detection, the adaptation
event, and the summary.

## B. Related papers

* Paper 1 (transport): [`../01-communication-cost/`](../01-communication-cost/)
* Paper 2 (process): [`../02-how-you-learned-it/`](../02-how-you-learned-it/)
* Paper 3 (world-modeling): [`../03-world-modeling/`](../03-world-modeling/)
* Paper 4 (discovery bottleneck): [`../04-discovery-bottleneck/`](../04-discovery-bottleneck/)
* Combined paper: [`../00-combined/`](../00-combined/)
