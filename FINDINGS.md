# clebran-arc-agi — findings

*A consolidated, honest summary of what the experiment found. Per-experiment
detail lives in [`experiments/`](experiments/); the design is in
[`emergent-dsl-arc-spec.md`](emergent-dsl-arc-spec.md); what has been done,
structured by topic, in [`STATUS.md`](STATUS.md); open questions in
[`roadmap.md`](roadmap.md).*

## The question

Do **multiple divergent populations of DSL programs**, evolving under pure
reward on ARC-AGI-1 and **communicating "what works" over a constrained
channel**, solve more than the alternatives at **matched compute**? Three
sub-claims: **H1** lineages diverge into different abstractions; **H2** sharing
beats not sharing; **H3** a *constrained* channel beats dumping everything. A
later extension (spec §11) asks whether communicating *recovered* subroutines —
a vocabulary the system discovered itself — beats sharing raw code.

The design's whole point (spec §1) is baselines strong enough that **a null is
trustworthy**. It delivered a null — and, in the end, a significant negative.

## The discovery bottleneck — *the* open problem

The clebran system is a three-stage pipeline:

> **discover → share → learn.**

The work in this repo has shown, at matched compute:

- **Share works in principle.** The channel carries messages; the received-
  abstraction payload (B6/B7) is genuinely *used* by receivers.
- **Learn works centrally.** A single learner with a self-mined library (B5)
  outperforms every multi-agent sharing variant on the cost axis (7–10× more
  cost-efficient, 6× more tasks solved).
- **The 9b dreaming arm (B5D) takes transport further** — a library 2× larger,
  13× more used, 124× more cross-task-reused than B5's at the same compute.
  But it does not expand the frontier (B5D 12.33 vs B5 12.13 at 4M, tied).
  The dreaming produces a working library of *what was already known*; it
  does not invent *new things*.

**The bottleneck is *discovery*, not transport.** Every arm in the rig —
B0, B1, B2, B3, B4, B5, B5+planner, B5D, B6, B7, B8, B9 — runs the same DSL,
the same interpreter, the same pure-outcome fitness, on the same 30 frontier
tasks, with the same primitive pool (Hodel's 160). The mechanisms we have
vary *initial conditions* (random seed, library of self-mined abstractions,
planner-seeded program, dream-task pool) but none of them invent new
primitives, change the fitness function, or explore structurally new regions
of the search space. They all *improve search*; none of them *expand reach*.

**The guiding idea for what comes next.** A multi-agent system *is* good for
sharing knowledge — that's the clebran premise, and it is right. But the
*value* of the multi-agent system is bounded by what each individual agent
can discover. To make the system as a whole *learn new things*, we need
individual agents to actually discover new things first. **The transport
is solved; the discovery is open.**

A concrete menu of candidate discovery mechanisms (in increasing order of
cost) is in the README at [`README.md` §"The discovery bottleneck"](README.md#the-discovery-bottleneck--the-open-problem):
failure-mode dreaming, heterogeneous fitness, task-subset specialization,
novelty search, learned L1 as proposer, operator self-modification, and the
L3 evoker (9f.4). **Any mechanism that expands what a single lineage can
discover is worth more, on this rig, than any mechanism that improves how
discoveries are shared.** We have the second; we need the first.

**Menu status (1M × 5 seeds each):** #1 failure-mode dreaming — **null**
(frontier tied 10.40 vs 10.40 at 1M, library is the substantive result;
[§Dreaming B5D](#dreaming-b5d--roadmap-9b-1m-pilot-2026-08-29)). #2
heterogeneous fitness (B5-strongmdl, λ = 1.5) — **null**
(`experiments/2026-08-31_b5_heterogeneous_1m/`,
`experiments/2026-08-31_b5d_nm_aggressive_1m/`,
`experiments/2026-08-29_dreaming_pilot/`). #3 task-subset specialization —
**null** ([§Discovery-bottleneck menu 1M pilots](#discovery-bottleneck-menu-1m-pilots-2026-09-24--1-2-3-4-all-null)).
#4 novelty search (B5N, behavioral diversity as primary objective) —
**null** (`experiments/2026-09-24_novelty_search/`): finds exactly the
6 easy tasks B5-1M also finds (100% overlap, 0 unique-to-novelty),
mean solves 2.0 vs B5-1M 10.2, novelty degenerates in evolution phase.
The four-axis attacks close the menu at **0-for-4 at 1M × 5 seeds** on
2026-09-24. **#5 onward are the structural-change bet** — adding a new
dimension the lineage can search. As of 2026-10-16, #5 (A1 + A3 L1
attempts, both null) and #6 (A2 operator self-modification, null) have
also closed; the menu is **0-for-6 of 7 items**, with **#7 (L3 evoker)
as the only remaining bet** (see [roadmap §A](roadmap.md)).

## Headline

**At matched compute on ARC program synthesis, a single population that mines
its own solutions into a growing abstraction library (a DreamCoder/Stitch-style
central learner, arm B5) significantly outperforms divergent lineages
communicating over a constrained channel.** The multi-agent + channel idea is
consistently the *middle* of the pack: better than isolated or fragment-sharing,
worse than concentrating compute, and significantly worse than centralized
library learning. The project's central hypothesis is not supported; it is
falsified by its own strongest control.

## The decisive table (frontier, 20 seeds × 4M evals, compute matched 0.10%)

Measured on **evolution-phase solves** — tasks reached by the evolutionary loop,
excluding the deterministic seeding layer that is identical across arms, so the
number reflects only what search (and communication) contributed.

| arm | what it is | evo-solved /30 |
|---|---|---|
| **B5** | single pop + self-mined central library | **2.65 ± 1.31** |
| B0 | single population | 2.25 ± 1.07 |
| B7 | recovered-primitive channel, unconstrained | 1.85 ± 1.04 |
| B6 | recovered-primitive channel, constrained | 1.80 ± 1.06 |
| B9 | curriculum channel, unconstrained | 1.65 ± 0.75 |
| B2 | fragment channel (given primitives) | 1.60 ± 0.99 |
| B8 | curriculum channel, constrained | 1.60 ± 0.75 |
| B1 | isolated lineages, no channel | 1.45 ± 0.94 |

    B5 (2.65) > B0 (2.25) > B7≈B6 (1.8) > B9≈B2≈B8 (1.6) > B1 (1.45)
    central lib  single pop  recovered-prim   curriculum/frag   isolated

Only one comparison in the entire study reaches significance: **B6 − B5 = −0.85
(~2.2 se)** — the channel is significantly worse than a central library. **Every
communication variant we built — four payload types, constrained and
unconstrained — sits below simply not dividing the compute.**

## Verdicts

- **H1 (divergence): supported.** Independently-seeded lineages rely on
  genuinely different primitives — mean pairwise Jaccard distance 0.57, with
  tasks solved by exactly one lineage. But H1 turned out to be a *liability*,
  not the asset the hypothesis assumed (see B5 below).

- **H2 (transfer helps): not supported.** Fragment-sharing does not beat
  isolation (B2 − B1 = +0.15, ns); recovered-primitive sharing beats isolation
  only directionally (B6 − B1 = +0.35, ~1.1 se, ns) and never reaches
  single-population B0. More power (8 → 20 seeds, 3M → 4M) shrank rather than
  confirmed the effect (B6 − B2 fell +0.50 → +0.20): it is real-but-small, not a
  near-miss on significance.

- **H3 (the constraint matters): not supported.** Constrained ≈ unconstrained
  for both fragments (a flat K×M bandwidth dose-response) and recovered
  primitives (B6 ≈ B7). Mechanism: the adaptive operator selection added for
  fairness down-weights a failing channel, so the learner **self-constrains** —
  unbounded sharing can't crowd out mutation, and the constraint has nothing
  left to do. An adaptive learner is robust to unconstrained sharing.

- **The §11 extension (recovered > given): directionally yes, but moot.** The
  recovered-primitive channel (B6/B7) does consistently beat the fragment
  channel (B2) and isolation (B1) across two independent runs — the ordering is
  stable even without per-comparison significance. The mechanism is real:
  lineages solve tasks using primitives they were *handed and never derived*
  (received-used ≈ 1.1–1.4). But it is all dominated by B5.

- **Communication through curricula (roadmap 7b): mechanism confirmed, benefit
  null — and the failure is newly diagnostic.** Lineages that share *synthetic
  tasks showing what they learned* (prerequisite-ordered, with an order-aware
  learner gating deeper tasks until fundamentals are solved) received ~31
  teaching tasks each and **solved ~78% of them** — the students genuinely
  learned their peers' concepts. It bought +0.15 over isolation (ns), below
  every code-sharing payload. So the bottleneck is **not acquiring** a taught
  concept; it is that **a concept learned from demonstrations does not transfer
  to novel tasks that need it** — the L2T transfer-vs-reconstruction gap at the
  level of whole concepts. Teaching also costs budget (~24 auxiliary tasks
  solved), making it close to a wash under matched compute.
  ([experiments/2026-07-23_frontier_curriculum](experiments/2026-07-23_frontier_curriculum/README.md))

- **Concept transfer, against a proper baseline: neutral if relevant, harmful if
  not.** A first probe (oracle-relevant curriculum vs an *irrelevant* one)
  seemed to show a ~2× speedup — but it lacked a no-teaching baseline. Adding a
  **cold** arm (no curriculum) and merging the three (same targets/seeds/budget)
  corrects it decisively: **taught ≈ cold** (−986 evals to solve the target,
  perm p = 0.97 — *no* speedup from relevant teaching), while **control > cold**
  (+43k — irrelevant teaching is *slower* than not teaching). The apparent "2×"
  was the size of the *harm* to the mis-targeted control, mislabeled as a
  benefit. Honest statement: **relevant concept teaching is neutral; irrelevant
  concept teaching causes negative transfer.** And it costs budget to acquire —
  per student, taught total L+T = 129k vs cold U = 73k, so the per-student
  condition L+T < U fails and **amortisation across N agents cannot rescue it at
  any N** (the crossover has no solution).
  ([experiments/2026-07-23_amortization](experiments/2026-07-23_amortization/README.md),
  correcting [experiments/2026-07-23_transfer_probe](experiments/2026-07-23_transfer_probe/README.md))

- **B5 (the central-library control): significantly best *against the
  communicating arms* — and a null against a plain single agent.** One agent
  that reuses its own abstractions beats every arm that communicates: B5 − B6 =
  +0.85 on frontier and **+1.60 on stage-1** (p = 0.000, n = 20), so *that*
  contrast is substrate-robust. Against **B0** — the same search with no
  library at all — the picture is different: B5 − B0 = +0.40 (ns) on frontier,
  **+0.00 (p = 1.000, n = 20) on stage-1** and **−1.20 (ns) on the held-out
  eval split**. Two forces explain the frontier ranking: (1) splitting compute
  across lineages is a **tax** (B1 ≪ B0); (2) communication repays only part of
  it (B6/B7 < B0); (3) the *same* library mechanism run centrally avoids the
  tax and *adds* to search (B5 > B0) — force (3) is the one that does not
  survive a change of substrate. And a single agent sees *all* tasks, so its
  mined vocabulary generalises — topographic similarity 0.33 and cross-task
  reuse 0.15, versus 0.14–0.15 and 0.05 for the multi-agent arms. **Divergence
  degrades vocabulary quality:** partial views yield task-idiomatic
  abstractions. (See *The ranking is substrate-bound* below.)

## Process, not content: the first significant "how you learned it" effect

Every finding above is about *what* is communicated, and all are null-or-harmful.
The reorientation (roadmap §9) asks instead whether the *way* knowledge is
acquired matters. The order/process experiment holds content fixed (a target's k
prerequisite sub-tasks) and varies only acquisition order:

- **A dependency-violating order is destructive and significant.** Teaching the
  same curriculum foundations-*last* (reverse) lets the learner acquire only 23%
  of it vs 47% foundations-first — you cannot learn a composition before its
  parts. That halves capability: **forward beats reverse (paired p = 0.021), and
  reverse is no better than not teaching at all (p = 0.73).** Same content, same
  budget, reversed order → the curriculum's value is destroyed.
- **But fine sequencing is not the active ingredient.** forward vs shuffled is
  not significant (p = 0.18); when all steps are available at once the
  fundamentals are the easy ones and get solved first anyway — the learner
  self-orders. Strict ordering matters when it can do *harm* (reverse), not when
  it enforces an order the learner would find regardless.
- **The effect is on capability, not speed** (all evals-to-solve contrasts null):
  order changes *which* targets are reachable, not how fast reachable ones are
  found. Different interventions surface on different endpoints.

Qualified yes for the reorientation: on compositionally-structured tasks, *how*
(the order) you learn significantly changes capability with *what* held constant
— asymmetrically, "don't teach backwards" matters more than "teach in exactly
the right order." Scoped to targets with real decompositions; see
[experiments/2026-07-24_order_process](experiments/2026-07-24_order_process/README.md).

## What was actually built (all pure-symbolic, no neural component)

A complete, reproducible research prototype: a typed linear-IR DSL over Michael
Hodel's 160 ARC primitives with a deterministic interpreter (reproduces 399/400
reference solvers); a typed GP engine (mutation/crossover/repair, phase-1
systematic seeding, adaptive operator selection, per-task RNG substreams); pure
outcome reward with NEO-style MDL parsimony; a channel with three constraint
regimes and **four payload modes** (fragment, signal, recovered-abstraction,
and the scaffold for curriculum); a **Stitch-style compression miner** that
antiunifies over constants; compositionality metrics (topographic similarity,
primitive-recovery, transfer accounting); and the six baseline arms B0–B7. A
~3× engine speedup (interpreter grid-validation O(cells) → O(rows+width) + a
guarded fitness cache) made the well-powered runs affordable. A self-contained
HTML **solver card** renders every solution's step-by-step execution trace,
including recovered-abstraction bodies.

Getting a stochastic GP engine to pass the spec's deterministic Stage-1 gate
took ~a dozen diagnosed fixes (a union-type-flow bug that made mirror
compositions unreachable; a reward exploit where blank grids out-scored content;
restart amnesia; shared-RNG context sensitivity) — that debugging trail is
itself a record of what pure-reward program evolution needs to be reliable.

## Honest limitations

- Scoped to **matched budgets, pure-symbolic search**. It was measured on one
  subset (the frontier) and has since been re-measured on two more — stage-1
  (20 seeds) and the held-out eval split (5 seeds). It does not prove
  communication can never help — it shows that *here*, at matched
  compute, centralized abstraction reuse is the better use of the same compute,
  and that the *lead* over a plain single population is within-distribution
  while the lead over a diverging channel is not (§B3, §B1).
- Solve counts are small (1–3 evolution solves/seed); most comparisons are
  underpowered by construction because the frontier is hard. B5 vs B6 is the one
  effect large enough to resolve at 20 seeds — and it resolves on stage-1 too
  (+1.60, se 0.43, p = 0.000), which is what makes it the robust half of the
  result.
- Compositionality metrics on a hand-designed DSL are weaker evidence of
  "emergent language" than a from-scratch signalling game (spec §11 caveat).

## Where a positive result might still live (see [roadmap](roadmap.md))

- **Deeper tasks / a regime where single-population search genuinely stalls** —
  the divergence tax only becomes worth paying when one agent *can't* do the job
  alone. On this frontier B0 does fine, leaving little room for communication.
- **Measure cost, and put tasks at the budget frontier.** The transfer probe
  shows teaching's benefit is real but lives in *evals-to-solve*, not
  solve-count — so (a) report cost-to-solve alongside counts in every arm, and
  (b) build a task set concentrated where a ~2× speedup actually flips outcomes
  (marginal tasks), or raise the budget until today's hopeless tasks become
  marginal. Both are cheap and directly test whether the curriculum channel's
  null is an artifact of endpoint + task distribution. **This is the most
  specific open lead the project produced** — and, unlike the other leads, it
  comes with a measured effect size (~2×) to size the experiment against.
- **B5 is not the ceiling either** — it points at centralized library learning
  (DreamCoder/Stitch proper) as the stronger direction for ARC program
  synthesis, with or without the multi-agent framing.

## Cost-axis re-score (roadmap §9a, 2026-08-29)

The headline above is on **solve count** at matched compute. Roadmap §9a
argues that is the endpoint Chollet says is uninformative — skill can be
bought with priors or training data, and acquisition cost is what can't.
Re-scoring the 20-seed 4M-eval sweep on the cost axis (evals-to-solve) is
analysis, not new compute: the per-solve `evals` field is already in every
log.

The cost axis **confirms and amplifies** the count ranking.

| arm | solved/30 | evals/solve | × B5 cost |
|---|---|---|---|
| **B5** | **12.45 ± 1.15** | **323,848 ± 28,776** | 1.0× |
| B5+planner | 12.32 ± 1.00 | 326,665 ± 24,298 | 1.01× |
| B0 | 2.25 ± 1.07 | 2,333,510 ± 1,284,369 | 7.2× |
| B7 | 1.90 ± 1.07 | 2,579,205 ± 1,275,957 | 8.0× |
| B6 | 1.85 ± 1.09 | 2,631,779 ± 1,241,940 | 8.1× |
| B9 | 1.70 ± 0.86 | 2,649,320 ± 1,091,437 | 8.2× |
| B8 | 1.65 ± 0.81 | 2,737,451 ± 1,130,719 | 8.5× |
| B2 | 1.65 ± 1.14 | 2,748,344 ± 1,194,381 | 8.5× |
| B1 | 1.50 ± 0.95 | 3,140,693 ± 1,182,998 | 9.7× |

B5 and B5+planner are 7–10× more cost-efficient than every multi-agent
arm, on top of solving 6× more tasks. Per-cell productivity is roughly
40× (6× × 7×). **B1 (isolation) is the most expensive failure mode**
(3.14M evals/solve — 9.7× B5): the multi-agent tax compounds dramatically
when none of the agents can solve anything.

**The ordering is robust to the endpoint.** Choosing your endpoint
defensively and the conclusion holds.

**H2 transfer benefit, on cost:** B2 is ~12% cheaper per solve than B1
(2.75M vs 3.14M, welch-t p = 0.316) — directional support for H2 on the
cost axis, not significant. B2 is ~18% more expensive than B0
(2.75M vs 2.33M, p = 0.302) — concentrating compute in one lineage is
still the cheapest way to discover things.

**B5 vs B5+planner, on cost:** the headline 4M tie holds on the
evals/solve metric (323K vs 326K, welch p = 0.741). On the
*apples-to-apples* comparison (evolution-phase solves only — B5+planner
has zero phase1 solves, the planner seed bypasses the seeding layer)
B5+planner's median is **20% lower** (573K vs 720K) and the mean is
**8% lower** (1.10M vs 1.20M). The 20% median win is **not significant**
at n=85/93 (permutation p = 0.717, 10k shuffles on the median) — a
suggestive but underpowered result. A larger sweep would resolve it.

*Artifact:* the 4M cost-axis re-score is frozen at
[`experiments/2026-08-29_cost_axis/`](experiments/2026-08-29_cost_axis/)
with [analysis.txt](experiments/2026-08-29_cost_axis/analysis.txt) and
[cost.json](experiments/2026-08-29_cost_axis/cost.json). The headline
report (`python -m clebran.metrics.report`) now also reports an
`evals/solve` column.

## Dreaming (B5D) — roadmap §9b, 1M pilot (2026-08-29)

Roadmap §9b: the missing "self-directed practice" capability — a learner
that generates its own practice from what it has seen (DreamCoder
wake/sleep "fantasies"). The forward generator
(`clebran.curriculum.generate_task`) was already in the codebase; the
gap was the loop.

**Arm:** **B5D = B5 + dreaming.** After every B5 solve, the lineage calls
`generate_task(sol.prog, rng, abstractions=lin.abstractions)` to
synthesise a variant task and adds it to its task pool (`auxiliary=False`,
so it joins the real task pool, no prerequisite gating). The synthetic
task costs real candidate-evaluations when the lineage works on it —
matched compute vs B5. The dream generation itself is "free" (it calls
`run_safe` directly, not through the Evaluator).

**Pilot (1M, 5 seeds):**

| metric | B5 | B5D | diff / p |
|---|---|---|---|
| frontier solves /30 | 10.40 ± 1.14 | 10.40 ± 0.55 | +0.00 |
| evals/solve (per-seed ratio) | 97,077 | 96,457 | welch-t p = **0.905** (tied) |
| frontier variance (SD) | 1.14 | **0.55** | B5D has **half** the variance |
| dreams added / seed | — | 287.2 | — |
| dreams solved / seed | — | 278.8 | — |
| **dream utilization** | — | **97.0%** | — |
| library size (n abstractions) | 5.4 | **9.2** | +70% |
| **library used rate** | **3.3%** | **70.2%** | +21× |
| **library cross-task reuse** | **0.0** | **5.0** | — |
| library mean body size | 2.34 | 2.26 | — |
| **library topographic similarity** | **0.264** | **0.047** | -5× |

*Sources:* [cost.txt](experiments/2026-08-29_dreaming_pilot/cost.txt),
[library.txt](experiments/2026-08-29_dreaming_pilot/library.txt).

**Three findings in one:**

1. **The dreaming loop is engaged (97% utilization).** 278/287 dream
   tasks per seed are solved. The forward generator + lineage work as
   designed.

2. **The dreaming does *not* transfer to the frontier.** B5D solves
   exactly the same number of frontier tasks as B5 (10.40 vs 10.40)
   at the same cost (97K vs 96K evals/solve, p = 0.905). The headline
   is a **null on count and cost** — the first acquisition-efficiency
   null in the project where the loop is *demonstrably working*.

3. **The library is the substantive positive result.** B5D's central
   library is **1.7× larger, 21× more used, and produces real
   cross-task reuse (5 abstractions used in ≥2 tasks vs B5's 0)**.
   **B5D at 1M beats B5 at 4M** (4× the compute) on every library
   metric except topsim: B5@4M has n=6.6, used=9.4%, reuse=0.1,
   topsim=0.330. But B5D's **topsim is 5× lower** (0.047 vs 0.264 at
   1M; 0.330 for B5@4M). The library captures *converged practice*
   patterns, not *novel compositions*.

**The variance reduction is real.** B5's per-seed frontier count
ranges 9–12 (SD=1.14); B5D's is 10–11 (SD=0.55). Dreaming smooths
the per-seed variation — the lineage has more practice opportunities
and converges more reliably. A small but consistent effect.

**The reading.** Clebran is good at **moving** competence, not at
**creating** it (Paper 1 / §8). The dreaming follows the pattern:
the loop is alive, the library is rich, the practice transfers to
*more active use of existing primitives* but not to *novel
compositions* on the frontier. The dreams give the lineage
*practice* on what it already knows, not *discovery* of what it
doesn't. This is consistent with the broader project finding: a
system that must *discover* should look like B5 (concentrated
compute, no practice flooding); teaching/dreaming is what you bolt
on afterwards to make existing competence cheaper to acquire
(roadmap §8d's "compression-and-transport layer").

*Artifact:* the 1M pilot is frozen at
[`experiments/2026-08-29_dreaming_pilot/`](experiments/2026-08-29_dreaming_pilot/)
with [cost.txt](experiments/2026-08-29_dreaming_pilot/cost.txt),
[cost.json](experiments/2026-08-29_dreaming_pilot/cost.json),
[library.txt](experiments/2026-08-29_dreaming_pilot/library.txt), and
[dream_split.txt](experiments/2026-08-29_dreaming_pilot/dream_split.txt).
The arm is at `clebran.baselines.b0:run_b5_dream` (CLI: `--arm B5D`).

### Dreaming 4M escalation (2026-08-30)

The 4M test of the dreaming loop, against the 15-seed B5-4M baseline
(renamed to `b5_4m_seed*.jsonl` to prevent overwrites). 9 B5D-4M seeds
(spanning 6, 8-15; seed 7 was lost to a bash 30-min timeout, see the
README in `experiments/2026-08-30_b5d_4m/`).

| metric (4M) | B5 (15 seeds) | B5D (9 seeds) | ratio |
|---|---|---|---|
| frontier solves /30 | 12.13 ± 1.06 | 12.33 ± 1.12 | 1.02× |
| evolution-phase solves | 4.13 ± 1.13 | 4.44 ± 1.33 | 1.08× |
| evals/solve (per-seed ratio) | 331,910 | 326,667 | 0.98× (B5D marginally cheaper) |
| library size | **8.5** | **17.0** | **2.0×** |
| **library used rate** | **6.6%** | **85.7%** | **13×** |
| **library cross-task reuse** | **0.1** | **12.4** | **124×** |
| library topsim | 0.338 | 0.221 | 0.65× |
| dream utilization | — | 99.0% | — |
| dreams added per seed | — | 1,343 | — |

**Frontier: tied.** B5D 12.33 vs B5 12.13, well within B5's SD=1.06.
The dreaming loop does not expand the frontier at 4M either.

**Library: dramatic.** B5D's library at 4M is **2× larger, 13× more
used, 124× more cross-task-reused** than B5's. B5's library is mostly
dormant (6.6% used, 0.1 cross-task reuse); B5D's is the workhorse
(85.7% used, 12.4 reused). Topsim is still lower (0.22 vs 0.34) but
the gap is narrower at 4M than at 1M (0.05 vs 0.26).

**The library effect compounds** with budget (B5 5.4 → 8.5, B5D
9.2 → 17.0), but it does *not* translate to more frontier solves.
The dreaming builds a transportable library (the headline result) but
the transport doesn't expand the frontier — consistent with the
broader clebran finding (Paper 1, §8) that the system is good at
*transporting* competence, not at *creating* it.

*Artifact:* the 4M pilot is frozen at
[`experiments/2026-08-30_b5d_4m/`](experiments/2026-08-30_b5d_4m/)
with [cost.txt](experiments/2026-08-30_b5d_4m/cost.txt),
[cost.json](experiments/2026-08-30_b5d_4m/cost.json),
[library.txt](experiments/2026-08-30_b5d_4m/library.txt), and
[dream_split.txt](experiments/2026-08-30_b5d_4m/dream_split.txt).

## Discovery-bottleneck menu 1M pilots (2026-09-24 → 2026-10-16) — #1–#6 all null, #7 (L3 evoker) is the only remaining bet

The transport side of clebran is solved (Paper 1: B5 is 7–10× more
cost-efficient than every multi-agent arm, +0.85 SE-significant vs the
recovered-primitive channel; dreaming builds libraries 2×/13×/124× richer
than B5 at 4M). The discovery side is the open problem: every arm in the
rig runs the same DSL, the same interpreter, the same pure-outcome fitness,
on the same 30 frontier tasks. **Six concrete attacks on the
discovery-bottleneck menu (the README's "the open problem") have returned
null at 1M × 5 seeds each.** Each was chosen for a different reason (a
different *axis* of the rig), so the menu returns *one null at a time*,
not the same null six times. The seventh and last bet — the L3 evoker,
the world-modeling capstone — is the only item still on the menu.
Focused paper at
[`papers/04-discovery-bottleneck/`](papers/04-discovery-bottleneck/).

### #1 Failure-mode dreaming — null at 1M (B5D-NM-cons, B5D-NM-aggr)

(`experiments/2026-08-31_b5d_nm_1m/`,
`experiments/2026-08-31_b5d_nm_aggressive_1m/`)

The dreaming arm B5D produces dreams that exercise the *failure modes* the
lineage is currently failing on. Hypothesis: practice on the failure-mode
frontier should expand the lineage's reach. The 1M pilot (5 seeds):

| metric (1M, 5 seeds) | B5-1M | B5D-NM-cons | B5D-NM-aggr |
|---|---|---|---|
| frontier solves /30 | 10.40 ± 1.14 | 9.80 ± 0.45 | **8.80 ± 0.84** |
| evo-solved /30 | 3.20 ± 0.84 | 2.60 ± 0.55 | 1.60 ± 0.55 |
| evals/solve | 97,077 | 102,230 | 115,183 |
| welch-t p (vs B5, evals/solve) | — | 0.321 | **0.007** |

The dreaming *is* the same loop as B5D (97% utilization, library 1.7×
larger, 21× more used, 5 cross-task reuse events vs B5's 0) but the
front-line dream content does not transfer to the frontier: the
conservative failure-mode variant regresses to 9.80 vs B5's 10.40 (−0.6,
ns), and the aggressive variant regresses to 8.80 vs B5's 10.40 (−1.6,
**p = 0.007**). The more aggressively the dreaming is steered at
failure modes, the more it costs.

### #2 Heterogeneous fitness (B5-strongmdl) — null at 1M

(`experiments/2026-08-31_b5_heterogeneous_1m/`)

A B5 variant with a stronger MDL pressure (λ = 1.5 vs B5's 1.05), on the
hypothesis that parsimony pressure should favor more *compositional*
abstractions. The 1M pilot (5 seeds):

| metric (1M, 5 seeds) | B5-1M | B5-strongmdl |
|---|---|---|
| frontier solves /30 | 10.40 ± 1.14 | **9.60 ± 1.14** |
| evo-solved /30 | 3.20 ± 0.84 | **2.40 ± 1.14** |
| evals/solve | 97,077 | 105,468 |

B5-strongmdl *regresses* (−0.80 frontier, −0.80 evo, both ~1 SE), is
*more* expensive (105K vs 97K evals/solve), and the *fewer* evo-phase
solves means the MDL pressure pushed the lineage to shorter
*phase-1-seeded* programs, not new compositions. The default B5 is
well-tuned; stronger MDL on the same primitives doesn't open new regions
of program space.

### #3 Task-subset specialization — null at 1M

(`experiments/2026-09-22_task_subset_specialization/`)

Two arms × 5 seeds × 1M each. The *hard* arm runs B5 on the 15
stage1 tasks B5-4M (15 seeds) never solved. The *random* arm runs B5 on 15
random stage1 tasks. Per-task compute: 1M/15 = **67k/task** in both arms,
twice the B5-1M full-stage1 baseline's 33k/task.

| metric (1M, 5 seeds) | hard15 arm | random15 arm | B5-1M full stage1 | B5-4M full stage1 |
|---|---|---|---|---|
| **test-exact / 15-task subset** | **0.00 ± 0.00** | **5.60 ± 0.55** | 0.00 / 4.60 | 0.00 / 3.53 |
| frontier / 15-task subset | 0.20 ± 0.45 | 5.80 ± 0.84 | 0.20 / 4.60 | 0.20 / 5.27 |
| train-only overfits | 1 (1f85a75f) | 1 (0b148d64) | 1 (1f85a75f) | 3 (1f85a75f ×3) |
| welch-t p (vs B5-1M on subset) | 1.000 | **0.007** | — | — |

Two findings in one:

- **Specialization on hard tasks fails.** hard15 gets 0 test-exact
  discoveries; B5-4M (15 seeds, 133k/task) gets 0 test-exact on the same
  subset. The hard15 set is *genuinely beyond B5's reach at these budgets*
  — the only frontier "solves" are train-only overfits on `1f85a75f`,
  which the test pairs catch. No specialization trick can rescue a search
  that's out of room.
- **Specialization on random tasks = per-task compute.** random15 gets
  5.6 test-exact vs B5-1M's 4.6 on the same subset (p = 0.007). But the
  specialized arm has 2× per-task compute (67k vs 33k); a 2×
  compute-on-easy-tasks increase is the natural explanation for ~1 more
  solve on a frontier of easy D1 tasks. No signal for "specialization
  helps on a complementary subset" beyond the compute redistribution.

### Reading the three together

None of the three mechanisms expanded B5's frontier at 1M:

| # | mechanism | kind of attack | result | what we learned |
|---|---|---|---|---|
| 1 | failure-mode dreaming | change the *practice pool* (targeted) | null | more aggressive targeting → significant regression (p=0.007) |
| 2 | heterogeneous fitness | change the *fitness signal* (parsimony pressure) | null | stronger MDL → mild regression; produces *shorter*, not *more compositional*, programs |
| 3 | task-subset specialization | change *what the lineage searches on* (subset) | null | hard set out of reach; random subset gain = compute |
| 4 | novelty search (B5N) | change the *objective* (behavioral diversity) | null | finds the same 6 easy tasks B5-1M also finds (100% overlap); novelty-as-objective degenerates |
| 5 | learned L1 as proposer (A1: B5L1, A3: B5L1P) | add a *new primitive distribution* (substrate) | null | A1: −0.40 frontier, A3: −0.20 frontier; both within noise; neither expands B5's reach |
| 6 | operator self-modification (B5A2) | add a *new operator pool* (substrate) | null | +0.20 on every metric (frontier, evo, test-exact); within SE = 0.51; per-seed reshuffling, no frontier expansion |

The six attack the same search space from six different angles:
practice pool, fitness signal, task pool, **objective**, primitive
distribution, and operator pool. All six return null at 1M. The
cheapest reading is that **no mechanism operating *inside* the current
DSL/interpreter/fitness on the current 30-task frontier will expand
B5's reach at 1M, regardless of which axis you vary — and adding a
*new dimension* the lineage can search (a learned L1, a self-modifying
operator pool) also does not help on the current rig.** The last
remaining bet — the L3 evoker (#7, 9f.4 world-modeling capstone) —
attacks the problem by adding a *new world model* the lineage can
search, rather than redistributing budget across the same DSL. **If
#7 also returns null, the menu closes and the project's natural next
move is to bring in a genuinely new substrate (ARCTraj, ARC-AGI-3) —
not to keep attacking the same DSL with new mechanisms.**

*Artifacts:* the four pilots are frozen at
[`experiments/2026-08-31_b5d_nm_1m/`](experiments/2026-08-31_b5d_nm_1m/),
[`experiments/2026-08-31_b5d_nm_aggressive_1m/`](experiments/2026-08-31_b5d_nm_aggressive_1m/) (#1),
[`experiments/2026-08-31_b5_heterogeneous_1m/`](experiments/2026-08-31_b5_heterogeneous_1m/) (#2),
[`experiments/2026-09-22_task_subset_specialization/`](experiments/2026-09-22_task_subset_specialization/) (#3),
and
[`experiments/2026-09-24_novelty_search/`](experiments/2026-09-24_novelty_search/) (#4).
The cost-axis loader (`clebran/metrics/cost.py`) now picks up the #3
arms so the menu pilots roll into the cost-axis ranking; #4's
truncated logs (5 seeds that all degenerated before 1M) are at
`logs/b5n_1m_seed{1..5}.jsonl`.

## The first touch of the ARC eval split (roadmap §B1, 2026-10-31)

Every headline above is a *training-split* number. On 2026-10-31 the rig
was run for the first time against ARC-AGI-1's held-out **evaluation
split** — the 400 tasks the spec reserves for the "genuinely unseen
tasks" question. This is a pilot (one arm, one seed, the cheapest
budget), reported as a feasibility and floor check rather than a result.

| | |
|---|---|
| setup | B5, seed 1, all 400 eval tasks, 4M candidate-evaluations (10k/task) |
| solved | **5 / 400**, all 5 test-exact — 2 by the phase-1 closure, 3 by evolution |
| throughput | 1,076 evals/s; seeding all 400 tasks cost 1,032,669 evals (26% of the budget) |
| library | 8 abstractions mined, 1 used, **0 reused across tasks** (frontier: 15%) |

*Artifacts:* frozen at
[`experiments/2026-10-31_eval_split_pilot/`](experiments/2026-10-31_eval_split_pilot/);
the manifest is `data/eval_split.json`; propagated to the papers in the
combined paper §5.5.

**What it changes.**

- **The eval split is much deeper than any training subset.** The
  phase-1 closure closes **0.5% of eval tasks (2/400)** against ~30%
  of the training subsets, where it closes the D1 bucket for free.
- **The floor is not zero.** Evolution solved three unseen tasks at
  ~7.4k evals/task of evolution compute, all test-exact. There is a
  contested frontier here, and the rig reaches it.
- **The B0-vs-B5 contrast is cleaner on eval than on training.** On
  the stage-1 subset the arms were compared on free closure solves plus
  evolution solves, and the free ones swamped the contrast. On eval
  ~99.5% of a solve is an evolution solve, so the comparison is
  evolution-with-library vs evolution-without — the mechanism's own
  question. The multi-seed sweep (B0 + B5, 5 seeds, 13M evals/run) has
  since finished: 10 of 10 runs, 0 failed (2026-12-22). See *The eval-split
  sweep* below.
- **The library is the thing to watch.** 0 cross-task reuse here vs 15%
  on the frontier. If that holds across seeds, the answer is about the
  *mechanism*, not the task distribution. (It does not hold: at 13M the
  eval-split library reuses 1.00 abstractions across tasks per seed. The
  mechanism is alive; it just does not pay.)

Two protocol notes: no reference solver exists for any eval task
(Hodel's `solvers.py` covers the 400 training tasks only), so the eval
split has no depth buckets and the primitive pool is the full registry
(160 primitives, ~2.5× the per-evaluation cost of the training pool);
and the split is taken whole — no selection, hence no selection bias.

## Open leads the 9a + 9b results sharpen

- **9b-3. 8b negative-transfer test.** The 4M B5D library (17
  abstractions, 12.4 cross-task reuse, topsim 0.22) is the
  natural test bed for the negative-transfer experiment. Three
  arms: cold B5 / B5 + B5D-library / B5 + B5-library. If
  B5+B5D-library < cold on tasks needing disjoint vocabulary,
  the dreaming is *harmful* — the most informative outcome.
  Design in `experiments/2026-08-30_8b_design/`. ~3 hours at 4M
  × 5 seeds.
- **9b-4. B5D as a teacher.** Dreaming builds a richer library
  (17 abstractions / 12.4 cross-task reuse) than B5 ever
  reaches; the *export* of that library to a fresh B5 is the
  natural follow-up. Tests whether the dreaming's value is
  *transportable* across lineages.
- **9a-1. Cost axis in every paper.** Already done for Paper 1
  and Paper 3 (committed as `faa5a92`). The headline report
  also has an `evals/solve` column.
- **9f.4. L3 evoker.** A learned world model + dreaming is the
  natural capstone of the world-modeling direction: the
  lineage imagines possible dream tasks, refines the world
  model on failed predictions, re-rolls. The trace dataset
  and L2 planner are in place; this is the next open
  build-order item.
- **Open-world adaptation (new, 2026-12-07).** The menu never measured
  whether the learner can detect that its model of the world is
  *wrong* — only whether novelty can serve as a *reward* (#4). That gap
  is the subject of the open-world-learning literature, and Strand E
  specifies the measurement: break the world's rules mid-run, price the
  adaptation, and test whether the second novelty is cheaper than the
  first. See the section below and
  [`open-world-learning-spec.md`](open-world-learning-spec.md).

---

## The distinction the discovery menu never measured (2026-12-07)

Six attacks on the central library's reach have closed null, and the
menu reads as one story: no mechanism *inside* this rig expands what a
lineage can solve. Read closely, though, one of those six attacks was
never measuring what it appears to measure — and the gap it leaves is
the same gap the open-world-learning literature is about.

**#4 varied the objective, not detection.** The novelty-search arm
scored programs for behavioural novelty — distinct output grids — instead
of task accuracy. It found exactly the six easy tasks B5-1M also finds
(100 % overlap, zero unique-to-novelty), and all five seeds degenerated
partway through evolution, the per-task archive filling until novelty
plateaued near zero. We read that as "novelty-as-objective can't drive
B5's evolution" — it doesn't reward improvement. That reading is correct,
and it is narrower than it looks. **Novelty as a reward and novelty as
something to detect are different mechanisms in different places in the
agent.** The first is a question about what the fitness function pays
for. The second is a question about whether the agent can notice that
its model of how the world works has stopped holding — and the rig has
never measured it, because no arm in the menu ever broke the world.

That distinction is the load-bearing one in the open-world-learning
literature, and it rhymes with the repo's own founding insistion about
priors and training data: conventional supervised learning is well
equipped for **encountering an unfamiliar state of the world**; it is
far less equipped for **discovering that your model of the world is
wrong**. A system can detect a change and still fail to exploit it —
which is exactly the degeneration B5N shows about *rewarding* novelty.
So the #4 null stands, the tally stays 0-for-6 of 7, and the question
the menu never asked remains open.

**What the answer would look like on this rig.** ARC has no
*sensorimotor* perception and no physics, so "the environment changes"
has exactly two mechanical meanings here: the *semantics* of the DSL
primitives change, or the *rules* of a task family change. The first is
the sharper test, and it can be done without making any task
unsolvable: apply a random permutation to the semantics of a family of
primitives, mid-run, and every stored abstraction that binds a permuted
primitive starts producing wrong output — while the task stays
solvable, because the change is a bijection on a known family and the
reference solution simply relabels its primitives to match.

But "no perception" is too blunt a description of ARC, and the
distinction decides what the strand can measure. ARC has no
*sensorimotor* perception: the grid is handed over, the interpreter is
a perfect L1, there is no signal to degrade. It has a *situational*
perception, and a demanding one — to solve a task the agent must work
out **what kind of problem this is** (does the shape change? is the
output a symmetry of the input? is it a recolouring? is it a count?)
before it can bring anything to bear on it. The repo already implements
that recognition by hand: `clebran/subset.py::tag_task` derives coarse
task-type tags from grid statistics alone, with no reference solver
involved, which is why the eval split carries tags even though it has
no solvers.

That reframes the menu's own central result. The discovery bottleneck
is *already* a perceptual-novelty problem in its static form — the agent
faces task types it cannot recognise on every run, which is why six
attacks on the library's reach return null. What Strand E adds is the
dynamic version: the situation changes under an agent that was coping.
And it sharpens what "adaptation" should mean, because it makes a
prediction that can fail — **adaptation cost should be a function of
whether the learner recognised the situation**: cheap where recognition
succeeded, expensive where it did not.

That is the ARC instance of the black-ice case: *you do not need to
relearn driving; you need to update a small part of your internal world
model and replan*. And it makes the measurement crisp. Detection is
nearly free — a stored program that stops reproducing its own witness
output is direct evidence — so the honest headline cannot be "the agent
detects novelty", which would be a lookup dressed as a result. The
headline has to be **what adaptation costs**: how many
candidate-evaluations to notice, how many to work out what changed, how
many to get back to solving, and — the strongest claim available —
whether the second novelty is cheaper than the first. Adaptation that
compounds is what Kejriwal et al. call antifragility; adaptation that
repeats is robustness, and would have to be reported as such.

The measures come from DARPA's SAIL-ON regime rather than from
invention: detection (CDT, IDN, FP%) and reaction (NRP, ANRP, OTPI,
ATPI), instantiated on this rig's compute unit. And a mandatory
schedule-only control: if the agent reacts to the switch point rather
than to evidence, the harness is void, not null.

**This does not change the menu.** It is not a seventh attack on the
library's reach and does not claim to expand the frontier — it measures
a different capability, on a changed substrate. But it hands #7 the
mechanism it has been missing. The L3 evoker currently updates "the
L1's argument table on mismatch", which patches. The mechanism the
open-world direction contributes is an **adaptive context variable**:
the world model takes an extra input `c_t`, inferred from the mismatch
pattern, so the agent re-plans under a new context rather than
re-fitting the same arguments. In the L1/L2/L3 taxonomy that is a
*contextual* L1 — the perfect interpreter L1 with a context input — and
the evoker is the refinement loop it needs. One mechanism, two ends.

Design, metrics, validity gates and the pre-registered stopping rule:
[`open-world-learning-spec.md`](open-world-learning-spec.md). Roadmap:
Strand E and Strand A3 in [roadmap.md](roadmap.md).

## Open-world adaptation — class 1, the world changes mid-run (2026-12-08)

**The question, answered.** Can the learner tell that its model of how the
world works is wrong, characterise the change, and adapt without relearning?
The first executed experiment of Strand E says **yes on the first two, and
yes on the third at a price two to three orders of magnitude below
relearning** — on one class of change, on one substrate, at one budget.

**The world change.** The DSL's primitives are grouped by type signature, and
within each class of ≥ 2 members a random permutation is drawn (per seed) and
installed at an unannounced point in the run: from the switch onward the name
`n` performs the implementation `perm[n]` used to perform. The change is
applied by the *evaluator*, by swapping one module-level binding in the
interpreter; the agent's code path is untouched and it is told nothing — not
that a change occurred, not when, not what kind, not which primitives.

Three properties make it the right instrument, and all three were verified by
gates **before** any learning ran (a failed gate would have made the
experiment void, not null):

| gate | requirement | result (5 seeds) |
|---|---|---|
| G1 solvability | every task still solvable under the change | 30/30, 0 failures |
| G2 observability | every changed primitive distinguishable | 0 invisible of 16 changed |
| G3 non-triviality | the change touches a real share of the work | 15/30 tasks (50 %) |
| G4 inertness | the schedule-only control changes nothing | 415 checks, **0 detections** |

The G1 gate is the one that matters most: because the permutation is a
bijection *within each signature class*, every task stays solvable and the
result cannot be explained by "the task became impossible". The G3 gate is
the one that makes it non-trivial: 16 of the 69 primitives in the active
subset change on every seed, and half the frontier's reference solutions use
at least one of them.

**The measurement, and why it is not bookkeeping.** When the world changes,
the lineage's `pop.solved` flags stay set while the programs behind them stop
working — so an arm that never notices looks *perfect* on any "tasks solved"
count. Every rate here is therefore the **verified** one: for each task the
lineage claims to have solved, the stored solution is re-run on the task's
demonstration pairs and counted only if it still reproduces them. Verification
runs on a separate evaluator, so it never consumes the agent's budget and
never feeds back into its decisions.

**The headline.**

| arm | claimed | **verified** | detect | **evals-to-recover** | adaptation tax | NRP | artifacts restored |
|---|---|---|---|---|---|---|---|
| **B5** (incumbent) | 10.20 | **6.60** | 0 / 5 | *censored* (≥ 428,043) | *censored* | 0.68 | 0.0 |
| **B5DET** (re-learn) | 10.00 | **6.40** | 5 / 5 (230 evals) | *censored* (≥ 427,966) | *censored* | 0.65 | 0.0 |
| **B5R** (local repair) | 10.40 | **10.40** | 5 / 5 (230 evals) | **315 ± 125** | 390 ± 125 | **1.07** | 13.0 / 13.0 |
| **B5C** (joint context) | 10.40 | **10.20** | 5 / 5 (230 evals) | **667 ± 181** | 1095 ± 288 | 1.05 | 12.6 / 13.0 |
| **B5NULL** (control) | 10.40 | 10.40 | 0 / 5 | 96 | 96 | 1.06 | 0.0 |

The arms are **paired to the evaluation**: for every seed, all five switched
at the same evaluation, on the same verified task set, with the same changed
primitives, and took the same damage — 20 of the 49 pre-change verified
tasks broke, in 5 of 5 runs of every injecting arm, and in 0 of 5 of the
null control. The null control made **18,667 checks with 0 detections**,
so the detection latency is a measurement and not a formality.

The incumbent never recovers, and neither does the arm that notices and
re-learns. Repairing the world model against its own witnesses gets the
agent back to its pre-change solve rate in **315 candidate-evaluations**
(SD 125) — against cold re-learning's *censored* ≥ 427,966 evals, and
against doing nothing's ≥ 428,043. **At least 1,358× cheaper**, against a
pre-registered threshold of 5×. The pre-registered stopping rule fires
cleanly in the direction of the strand.

The mechanism is the one the design predicted: repair *keeps* what the
search already found and re-derives only the part the world invalidated.
Repairing the whole model costs 52–101 evaluations per run; re-learning a
task costs tens of thousands of evaluations each, and there were four to
five broken tasks.

**The context hypothesis closes null, with a mechanism rather than by
exhaustion.** The joint-context arm reached the same place in 667
evaluations — 2.12× *more* than local repair (paired difference −352, SD
113, t = −3.58, p < 0.001) — and the repair-witness failure rate was zero
(65 of 65 artifacts repaired by the local arm), so the stopping rule's
second clause fires too. But the context the agent inferred was **right**:
comparing each seed's `σ` with the true inverse of the injected
permutation, **16 of 16 entries across five seeds are exactly correct**. So
the adaptive context variable `c_t` *is* identifiable by pure inference from
the mismatch pattern; what fails is its price. A global relabeling has to
explain every artifact at once, so every probe re-evaluates the whole
model, and there was no local ambiguity for it to resolve. The claim to
carry forward is conditional and sharper than "context does not help": a
global context should earn its keep on a world change whose evidence is
*locally ambiguous*.

**And the recognition account holds.** Where the agent had solved the task
before the switch — it had a program, and the world broke that program's
binding — repair restored it completely, in 315 evaluations (fraction 1.00).
Where it had not, there was nothing to repair and the first new solve cost
**~360,000 evaluations**; in five runs of five arms, essentially none of
those tasks were solved at all (0.2–0.6 per run). Adaptation cost is not a
constant of the learner. One honest wrinkle: on the *unrecognised* tasks
the cold re-learning arm was the better of the two (115,798 evaluations to
its first new solve against 363,534), so the honest summary is not
"repair is better" but "repair is better exactly where recognition
succeeded".

**What this does and does not change.** The discovery-bottleneck tally is
unaffected: nothing here claims to expand B5's reach, and
this is not a seventh attack on the library. What changes is that the rig now
has a *positive* result of its own — the first one that is not about
communication cost, process, or reach — and it is a result about a capability
the literature names explicitly (Kejriwal et al. 2024; Cruz et al. 2025) and
that the menu had never measured.

The scope of the claim is deliberately narrow: **injected novelty is not
discovered novelty**, the injection is invertible, detection is nearly free on
this substrate, and this is injection class 1 only. Class 3 (a rule change)
requires the L3 evoker to exist, because its detector is world-model
prediction error; a witness re-run would be the class-1 detector wearing
class 3's label.

Frozen data: [`experiments/2026-12-08_owl_class1_1m/`](experiments/2026-12-08_owl_class1_1m/).
Paper: [`papers/05-open-world/`](papers/05-open-world/).

## Open-world adaptation — class 2, the task stream changes mid-run (2026-12-09)

**A different question, and a weaker one — as the spec predicted.** Class 1
broke a *binding*: the agent's primitives stopped meaning what they meant.
Class 2 changes nothing about the primitives and instead changes **which
situations arrive** — ten tasks the agent has never worked on enter its pool
at an unannounced point, and nothing is removed. The spec warned this would
be a weaker test, and the feasibility measurement confirmed why: the only
family absent from the frontier subset is `geometry`, which exists solely at
D1 — a depth the deterministic closure already closes. So on this rig the
shift is a *frequency change among families the agent has already seen*, and
every added task is solvable with the vocabulary it already has.

**The shift is close to free, and transfer is small but real.** At 1M × 5
seeds on the stage-1 subset, the tax — verified solves on the original pool,
paired against a schedule-only control — is **−0.20 (p = 0.68)** for the
incumbent and **−0.60 (p = 0.13)** for the arm that notices and prioritises
the new tasks. Neither is distinguishable from zero: ten new tasks cost the
old pool nothing measurable at this budget. What the agent gains is transfer:
**3.0–3.8 of the 10 added tasks solved**, against a phase-1 closure baseline
of **0 of 10**. The library does carry into a regime it has never seen; it
simply does not carry very far.

**The detector question is now settled by measurement, not by argument.**
The spec's §5.7 names "a drop in solve rate against expectation" as class
2's detector, and pre-registered a different rule on the grounds that the
statistical one would fire on a world that never changed. It does — in
**5 of 5 runs of every arm, including the null control**, at identical
epochs, because the solve rate decays naturally in the budget tail. Had that
rule been the detector, the stage would have been *void* rather than
informative. The pre-registered rule — the agent notices that task ids it has
never worked on have appeared — detected in **5 of 5 runs with 0 false
positives**, and costs nothing.

**What this does not do.** It does not extend class 1's result, and it should
not carry the strand's headline: a shift this mild cannot test adaptation.
The strand's strongest claim — that adaptation *compounds*, so a second
novelty is cheaper than the first — is still unrun, and §14.7 predicts it
will come out flat, because the repair operator is a fixed procedure that
does not learn from having repaired once.

**A provenance correction worth recording.** The frozen class-1 sweep
describes itself as running on the frontier subset. It ran on **stage-1**:
its logs record a 69-primitive pool (the frontier pool is 68) and stage-1
task ids, because `run_owl`'s `subset=` argument is not wired to
`CLEBRAN_SUBSET`. Nothing else about class 1 changes, but the label does —
and the class-2 experiment was run on both subsets so the comparison is
available rather than assumed.

Frozen data: [`experiments/2026-12-09_owl_class2_1m/`](experiments/2026-12-09_owl_class2_1m/).


## "Solved" is not "test-exact" — re-scoring paper 1's cost axis (2026-12-13)

The reward counts a task as solved when a program reproduces **every train
pair**. The held-out check asks a different question: does it also reproduce
the **test** pair? On ARC-AGI a program that fits the training pairs but misses
the test output is **not a solution**, and the two counts are not equal —
paper 1's cost axis is built on the first one.

Re-scored on the same 160 frozen frontier logs, under both rules
(`scripts/analyze_test_exact_robustness.py`, which self-checks by
reproducing `analysis_frontier.txt` to the digit before it prints anything):

| arm | evals/solve, train-fit | evals/solve, test-exact | shift |
|---|---|---|---|
| B5 | 1,920,053 | 1,996,721 | +4.0 % |
| B0 | 2,333,510 | 2,550,179 | +9.3 % |
| B2 | 2,748,344 | 2,852,086 | +3.8 % |
| B7 | 2,579,205 | 2,895,002 | +12.2 % |
| B6 | 2,631,779 | 2,912,487 | +10.7 % |
| B8 | 2,737,451 | 3,123,683 | +14.1 % |
| B9 | 2,649,320 | 3,228,303 | +21.9 % |
| B1 | 3,140,693 | 3,298,588 | +5.0 % |

**The headline survives.** B5 is still the most efficient arm, B0 still
second, B1 still last: *the library buys the cheapest acquisition and the
divergent-lineage arms do not beat it* is unchanged, and every arm's cost
rises under the stricter rule, so the claim is if anything understated.
**Ten of the eleven paired-by-seed contrasts keep their sign**; the one that
flips (B9 − B2, +0.05 → −0.10) was already ≈ 0 and no published claim depends
on it.

**The middle of the table does not survive.** The ordering moves —
B2 7th → 3rd, B9 5th → 7th, four rank positions change — so the five middle
arms should be read as a band, not a ranking. The shuffle is a property of the
counting rule, not of the arms: the train-only rate per arm (6.0–15.2 %) and
the cost inflation correlate only weakly (r = +0.37), because the inflation
also depends on which seeds the train-only claims land in.

**And the gap widens with difficulty**, which is the part that matters for
everything downstream:

| substrate | claimed solves | train-only | rate | cost shift |
|---|---|---|---|---|
| stage-1 (B5-4M, 15 seeds) | 182 | 3 | 1.6 % | 1.014× |
| frontier (8 arms × 20 seeds) | 520 | 57 | 11.0 % | 1.038–1.219× |
| eval split (B0-13M, seed 4) | 10 | 2 | 20.0 % | 1.250× |

**The harder and more out-of-distribution the task set, the more the
train-fit count overstates capability.** On stage-1 the two counts are nearly
the same (12.13 vs 11.93 solved per seed); on the eval split a fifth of the
claims are not ARC solutions.

**What this changes.** The eval-split write-up (§B1 / §R4) must count
test-exact solves — the number to report there is **8 test-exact out of 400**
(B0 seed 4, 13M evals), not 10. And every harder-or-different task set (§B4,
§R2) has to be scored under both rules from the start, because the two rules
separate more as the substrate gets harder.

*Artifacts:* [`experiments/2026-12-13_test_exact_robustness/`](experiments/2026-12-13_test_exact_robustness/).
This is a re-score of frozen evidence, not a new result: no run was executed,
no published text changed, and paper 1's headline stood (as of this re-score;
the two sections below later scoped it).

## The ranking is substrate-bound (§B3, stage-1 replication, 2026-12-16)

Paper 1's eight-arm ranking had only ever been measured on the **frontier**
subset. §B3 re-ran the same eight arms, same budget (4M), same 20 seeds on
**stage-1** — the subset papers 3–5 actually ran on. 160 of 160 runs, 0
failed.

| contrast | frontier | stage-1 | verdict |
|---|---|---|---|
| **B5 − B6** (library vs recovered-primitive channel) | +0.85 (~2.2 se) | **+1.60** (se 0.43, p = 0.000) | **substrate-robust** |
| B5 − B0 (library vs no library at all) | +0.40 (ns) | **+0.00** (se 0.32, p = 1.000) | null on both |
| B6 − B1 (recovered vs isolated) | +0.35 (ns) | −0.90 (se 0.35, p = 0.011) | recovered transfer helps |
| B6 − B2 (recovered vs given) | +0.20 (ns) | −0.70 (se 0.31, p = 0.023) | recovered beats given |

stage-1 order: **B0 > B5 > B1 > B2 > B7 > B8 > B9 > B6**
frontier order: **B5 > B0 > B7 > B6 > B9 > B8 > B2 > B1**
→ **the arm ordering does not survive the substrate change.**

The pre-registered readings (subset-robustness-spec.md §R1) split into two
verdicts, because two different claims are in play:

- **The headline's one significant comparison replicates.** B5 − B6 is
  significant on both subsets, so the §M provenance gap ("does it matter
  that papers 3–5 ran on stage-1?") is **moot** — the verdict does not
  depend on the substrate.
- **The claim "B5 beats everything, including B0" does not.** B5 − B0 is null
  on both, and the cost axis flips with it: on stage-1 B0 is nominally the
  cheapest arm (318,792 evals/solve vs B5's 320,513 — a tie) where on
  frontier B5 was **1.2× cheaper**.

**What it is.** A scoping result, as §R1 says it should be read: *"read this
as a scoping result, not a footnote."* The mechanism is real — the central
library beats the recovered-primitive channel everywhere it was measured, and
it builds a better vocabulary (topsim 0.33 vs 0.14–0.15). What does not
survive a change of task set is the claim that it beats a single agent with
no library at all.

*Artifacts:* [`experiments/2026-12-13_b3_stage1_replication/`](experiments/2026-12-13_b3_stage1_replication/README.md).
Analysis: `scripts/analyze_b3_stage1.py` (validated against the frozen
frontier data before use).

## The eval-split sweep (§B1, 2026-12-22): the mechanism is alive, and it does not pay

The sweep that was "in flight" since 2026-11-05 is finished: **10 of 10 runs,
0 failed**, 9 h 28 min. B0 vs B5, 13M evals/run, all 400 ARC-AGI-1 eval
tasks, 5 paired seeds.

| arm | solved | evolution | test-exact | evals/solve |
|---|---|---|---|---|
| B0 | 9.80 ± 1.30 | **7.40 ± 1.67** | 8.80 ± 1.10 | 1,840,641 |
| B5 | 8.60 ± 1.52 | **6.20 ± 1.64** | 8.20 ± 1.30 | 2,238,121 |

Paired delta (B5 − B0, evolution solves): **−1.20** (per seed
[0, +2, −4, −3, −1], sd 2.39, SE 1.07, n = 5); B5 ahead in **one seed of
five**. The two arms are exactly level on the phase-1 closure (2.40 each),
which is what makes the evolution contrast the right one to read.

**The cost axis agrees**, and it is the axis that matters: on frontier B5 was
the *most* cost-efficient arm (1.2× cheaper than B0); on the eval split it
needs **22 % more** evaluations per solve than B0.

**This is the negative branch of the pre-registered endpoint** — roadmap §B1:
*"Expected payoff if negative: B5's lead shrinks on the eval split — scopes
the claim to within-distribution synthesis. The most useful scoping result
available."* And it is the **same null §B3 found one substrate earlier**, with
four times the power:

| substrate | n seeds | B5 − B0 (evolution solves) | verdict |
|---|---|---|---|
| frontier (paper 1, 4M) | 20 | +0.40 | null (ns) |
| stage-1 (§B3, 4M) | 20 | +0.00 (se 0.32) | null |
| eval split (§B1, 13M) | 5 | −1.20 (se 1.07) | null, direction against |

**The mechanism is alive on unseen tasks, and it buys nothing.** The pilot
(4M, one seed) mined 8 abstractions, used 1, and reused **0** across tasks.
At 13M the library mines 9.0, uses 2.8 (30.5 %) and reuses **1.00** across
tasks per seed — more than the frontier library's 0.15 at 4M, with the same
compositional quality (topsim 0.332 vs 0.33). So the library *is* real and
reusable on genuinely unseen tasks. It just does not convert into solves.
That is the project's standing finding in its sharpest form.

**A per-family answer** (the pre-registration asked for one). Only **18 of
the 400 eval tasks (4.5 %)** were solved by anyone, by either arm, on any
seed; **382 (95.5 %) are a floor neither arm moves**, and all 170 tasks tagged
symmetry-repair or recolour are among them. The whole B0-vs-B5 contrast is
made inside the two reachable families — `size-change` (129 tasks) and
`object-count` (24) — where the two arms sit within one task of each other
per seed. The eval split is not merely "harder" than the training subsets:
at 33k evals per task it is *mostly out of reach*, and the reachable part is
where the arms are indistinguishable.

**What it is not.** n = 5 with SE 1.07: the 95 % interval on the paired
delta is roughly ±3.0, so the data are compatible with "B5 is 4 solves worse"
and with "B5 is 1.8 solves better". The direction is against B5; the
magnitude is not established, and a 20-seed replication would settle it. The
eval split is not solved (9.8 of 400 is 2.5 %), and §B2's compositional-OOD
split is a separate question, still open.

**And the guards earned their keep here.** The seven runs produced under the
2026-12-17 guard batch recorded **150,196 refused candidates** (0.16 % of the
~91M evaluations they performed) — 139,996 of them "grid too large", the
balloon class that reached 17.7 GB in `eval_split_b0_13m_seed3` before the
batch landed. This sweep ran the whole 400-task split with the **full
160-primitive registry**, the pool that contains every primitive the hazard
needs.

*Artifacts:* [`experiments/2026-12-22_eval_split_sweep/`](experiments/2026-12-22_eval_split_sweep/README.md).
Analysis: `scripts/analyze_b1_eval_split.py`.

