# clebran-arc-agi

*clebran* (Welsh: to chatter, to gossip) — gossip protocols for divergent program evolution. Populations of typed DSL programs evolve under pure outcome reward on ARC-AGI-1 tasks, diverge into different solution strategies, and pass fragments of "what works" to each other through a deliberately narrow communication channel. The experiment asks whether that constrained gossip preserves better abstractions than isolation, ensembling, or unconstrained sharing — **at matched compute, with baselines strong enough that a null result is trustworthy.**

![The clebran design: divergent lineages, a constrained channel, and the central-library control](docs/figures/01-hero.svg)

> **Headline.** On the 30-task frontier subset, 20 seeds × 4M candidate-evaluations, a *single* population that mines its own solutions into a growing abstraction library (**B5**) beats every divergent lineage that communicates: `B5 2.65 > B0 2.25 > B7 1.85 > B6 1.80 > B9 1.65 > B8 = B2 1.60 > B1 1.45` evolution-phase solves out of 30. The only statistically significant comparison in the study is **B5 − B6 = +0.85 (~2.2 se)**. The central hypothesis is not supported — the strongest control wins, which is exactly what the baselines were built to make believable.
>
> **That ranking is substrate-bound.** Re-run on the stage-1 subset (20 seeds) and on the held-out eval split (5 seeds), **B5 − B0 is a null on both** — the library's advantage over a plain single population does not survive a change of task set — while **B5 − B6 stays significant** everywhere it was measured. The B5 lead is a within-distribution result. [§B3](experiments/2026-12-13_b3_stage1_replication/README.md) · [§B1](experiments/2026-12-22_eval_split_sweep/README.md)

Five papers have come out of one measurement rig. The short version is below; the long version is [FINDINGS.md](FINDINGS.md) (what was found), [STATUS.md](STATUS.md) (what was done, by topic), [roadmap.md](roadmap.md) (open work with hypothesis and expected payoff) and [papers/](papers/README.md).

## Why we are doing it

> "The intelligence of a system is a measure of its **skill-acquisition efficiency** over a scope of tasks, with respect to priors, experience, and generalization difficulty." — Chollet, *On the Measure of Intelligence*

Chollet's companion warning is that unlimited priors or unlimited training data let a system *buy* skill, masking its actual generalization power. Internet-scale pretraining plus task RL sidesteps that question rather than answering it. This repo deliberately studies a small, fully-instrumented learner where **acquisition cost is measured rather than purchased**: every arm is metered in candidate-evaluations, and the budget is identical across arms.

Our own results pushed us here. The transfer probe found that a relevant curriculum changes *evals-to-solve* (acquisition cost) while leaving *solve count* (skill) unmoved — and we had been scoring every arm on skill, the endpoint Chollet argues is uninformative. The instrument was already in the repo; it was not the primary metric. Paper 2 made it one, and the project pivoted from "does communication raise skill?" to **"does the *way* a system acquires knowledge change how well it can use it?"**

## The rig — why the nulls are trustworthy

![The matched-compute rig: what is fixed, what is metered, what is frozen](docs/figures/03-rig.svg)

The asset of this work is not a mechanism; it is the measurement. The same DSL, interpreter and pure-outcome fitness run in every arm; compute is candidate-evaluations and never wall-clock; the spread across arms is audited to ≤ 0.27 % (0.10 % on the headline sweep); runs are 5–20 seeds; and every completed experiment is frozen under `experiments/<date>_<name>/` with its verdict, per-arm-seed summaries, gate output and commit hash.

![The three-stage pipeline: discover, share, learn](docs/figures/02-pipeline.svg)

The system is a three-stage pipeline — **discover → share → learn**. Two of the three stages are solved. The first one is the open problem, and most of the work below is about pinning down exactly how open it is.

## The five papers

![Timeline: five papers, one rig, July to December 2026](docs/figures/11-timeline.svg)

### 1 · Communication cost — the falsification

![Headline ranking on the frontier subset](docs/figures/04-arm-ranking.svg)

Lineages *do* diverge (pairwise primitive Jaccard 0.57 ± 0.10), but divergence turns out to be a liability for vocabulary quality: the single agent's mined library is more compositional (topographic similarity 0.33 vs 0.14) and more cross-task reused. The constraint regime is null across all four payload types, because an adaptive learner self-regulates a failing channel regardless of bandwidth.

![The cost axis, re-scored on the matched frontier subset](docs/figures/05-cost-axis.svg)

Re-scored as cost per solve, B5 is 1.2× cheaper than B0 and 1.6× cheaper than the isolated floor. An earlier version of this table mixed stage-1 rows with frontier rows and claimed 7–10×; that claim is withdrawn, and the original analysis is kept as the historical record. Paper: [`papers/01-communication-cost/`](papers/01-communication-cost/).

### 2 · Not what you know, how you learned it — the reorientation

![Process beats content: order of acquisition matters, content does not](docs/figures/07-process.svg)

A curriculum channel that shares synthetic tasks *works mechanically* — peers solve 70–78 % of the tasks they are taught — and buys nothing on real tasks. An apparent 2× teaching speedup reversed once the missing no-teaching baseline was added: relevant teaching is neutral (−986 evals, p = 0.97) and irrelevant teaching is harmful, so the "2×" was the size of the harm done to a mis-targeted control. What *is* significant is order: with content held fixed, foundations-first beats foundations-last (target solve rate 48.1 % vs 33.3 %; paired McNemar 9 wins vs 1, p = 0.021), because a dependency-violating order halves how much of the curriculum is acquired (47 % vs 23 %). Paper: [`papers/02-how-you-learned-it/`](papers/02-how-you-learned-it/).

### 3 · A world-model substrate — the first integration

![The L1/L2/L3 stack and the budget-conditional integration result](docs/figures/08-world-model.svg)

The interpreter is a perfect L1; a 16,149-row trace dataset from the 400 Hodel reference solvers supports an L2 multi-pair planner that improves over identity on 35.9 % of trace pairs. Seeded into B5, the planner ties B5 at starved budgets (500K–1M: 10.00 vs 9.67 mean solves, one unique task) and is a clean null at the headline budget (4M, 20 seeds: 12.45 ± 1.15 vs 12.35 ± 0.99, t = 0.26). Paper: [`papers/03-world-modeling/`](papers/03-world-modeling/).

![The dreaming arm builds a far better library and no more solves](docs/figures/06-library.svg)

The supplementary dreaming arm makes the same point from the transport side: B5D's library is 2× larger, 13× more used and 124× more cross-task-reused than B5's — and solves the same number of tasks. The library is real and reusable; it does not expand the frontier.

### 4 · The discovery bottleneck — a trustworthy negative

![The discovery menu: six attacks, six nulls](docs/figures/09-discovery-menu.svg)

Six pre-registered attacks on the central library's reach — varying the practice pool, the fitness signal, the task pool, the objective, and then adding new dimensions to search (a learned L1, a self-modifying operator pool) — all return null at 1M × 5 seeds. The menu is **0-for-6 of 7**; only the L3 evoker (#7) remains. Four independent nulls from four different axes are a pattern, not four underpowered anecdotes. Paper: [`papers/04-discovery-bottleneck/`](papers/04-discovery-bottleneck/).

### 5 · Adaptation by inference — the capability the menu never measured

![Open-world adaptation: claimed vs verified solves, and evaluations to recover](docs/figures/10-open-world.svg)

At an unannounced point in the run, the DSL's primitive semantics are permuted within their type-signature classes, so stored programs start computing the wrong thing while every task stays solvable (gates G1–G4 verified *before* any learning ran — a failed gate would make the experiment void, not null). The incumbent never notices and never recovers: it claims 10.20 solves and verifies 6.60. The arm that repairs its world model against its own witnesses is back to its pre-change rate in **315 candidate-evaluations** (SD 125), where cold re-learning never recovers inside the budget — at least **1,358×** cheaper, against a pre-registered threshold of 5×.

The global-context arm closes null *with a mechanism*: it costs 2.12× more than local repair, yet the relabeling it inferred is exactly right in 16 of 16 entries. The context variable is identifiable by inference; on this substrate its price is not worth paying. Paper: [`papers/05-open-world/`](papers/05-open-world/); design and pre-registration: [open-world-learning-spec.md](open-world-learning-spec.md).

A second injection class — nothing breaks, ten never-seen tasks arrive mid-run — has since been run on both subsets ([`experiments/2026-12-09_owl_class2_1m/`](experiments/2026-12-09_owl_class2_1m/)). The adaptation tax is null (B5 − NULL = −0.20, p = 0.68) and the arrived tasks are picked up (3.0–3.8 of 10 against a closure baseline of 0 of 10), so class 2 is a *transfer* measurement and does not carry the strand's headline.

## Why this is novel

- **The measurement is the contribution.** A matched-compute rig where the unit is candidate-evaluations, the spread is audited, the seeds are many, and every number in every paper resolves to a frozen directory through its `REPRODUCE.md`.
- **The control the intuition usually omits.** Emergent-communication work compares channel widths; we included a single agent that grows a central library with the same miner. That control is what falsified the hypothesis.
- **Acquisition cost as the endpoint.** Evals-to-solve, not solve count. The effect of teaching lives in cost and is invisible at a fixed budget — which is why an earlier reading of our own data was wrong until the cold baseline was added.
- **Verified solves, not claimed solves.** After the world changes, an agent that never notices looks perfect on any "tasks solved" count. Re-running stored programs on a separate evaluator is what turned "the incumbent is fine" into "the incumbent lost 3.6 solves".
- **Gates that can void an experiment.** G1–G4 were checked before any learning ran, and the five arms were paired to the evaluation so they took identical damage.
- **Negative results published as results**, pre-registered, from four independent axes.
- **Open-world adaptation measured on ARC program synthesis at all** — a capability the open-world-learning literature names explicitly and that this rig had never priced.

## What we have found, in one table

| claim | evidence |
|---|---|
| Divergent lineages + a constrained channel do **not** beat one learner with a library | B5 2.65 vs B6 1.80 solves/30; B5 − B6 = +0.85 (~2.2 se) |
| Sharing works mechanically and buys nothing | peers solve 70–78 % of taught tasks; gain on real tasks ≈ 0 |
| *Order* of acquisition matters where *content* does not | 48.1 % vs 33.3 % target solve rate, McNemar p = 0.021 |
| A world-model seed helps a starved GP and nothing at scale | 10.00 vs 9.67 at 500K–1M; 12.45 vs 12.35 at 4M (t = 0.26) |
| No mechanism inside the current DSL/interpreter/fitness expands reach | 0-for-6 of 7 at 1M × 5 seeds |
| An agent can notice a changed world and repair its model instead of relearning | 315 evals vs ≥ 427,966 censored — ≥ 1,358× cheaper |
| The held-out eval split is a different regime, and the library does not transfer there | B0 9.80 ± 1.30 vs B5 8.60 ± 1.52 solved over all 400 eval tasks (13M evals/run, 5 paired seeds): B5 − B0 = **−1.20** evolution solves, and B5 needs **22 % more** evals/solve |

**One provenance caveat, and it matters.** The rig reads the active subset from `CLEBRAN_SUBSET`, and several sweeps did not export it. Paper 1's headline ranking is genuinely on the **frontier** subset (68-primitive pool); the runs behind papers 3, 4 and 5 were on the **stage-1** subset (69-primitive pool), which is the easier of the two. No number changes — the substrate label does. Full audit: [STATUS.md §M](STATUS.md); `uv run python scripts/subset_provenance_audit.py`.

## What is next

- **The L3 evoker (#7)** — the only remaining bet on the discovery menu, and also the detector that injection class 3 (a rule change, not a broken binding) would need. Roughly two weeks. Either way it closes the menu.
- **The eval-split sweep is done** (2026-12-22): **10 of 10 runs complete, 0 failed**, 9 h 28 min end to end. B0 9.80 ± 1.30 solved vs B5 8.60 ± 1.52; the paired delta is **−1.20 evolution solves** (se 1.07, n=5) and the cost axis reverses with it — B5 needs 22 % more evals/solve than B0, where on frontier it needed 20 % fewer. The library does not transfer to genuinely unseen tasks, which is the same null §B3 found on stage-1 with 20 seeds, and it scopes paper 1's B5 > B0 ranking to within-distribution synthesis. Five seeds is a direction, not a verdict; a 20-seed replication would fix the magnitude. Record: [`experiments/2026-12-22_eval_split_sweep/`](experiments/2026-12-22_eval_split_sweep/README.md); [STATUS.md §U](STATUS.md).
- **Strand C** — negative-transfer test on the B5D library, the amortization gap, and curriculum as a fourth channel payload.
- **Strand D** — pluggable learners and cross-architecture curriculum transfer.
- **Two new directions** (2026-12-13): **Strand F**, where a panel of task-specialist learners teaches one fresh learner — which needs a *decomposable* substrate that does not exist yet — and a **subset-robustness battery**, which asks whether the headline verdict holds on the stage-1 subset that papers 3–5 actually ran on and on harder-but-learnable task bands. The battery's first two questions have now landed and both say the ranking is substrate-bound: §B3 (stage-1 replication, 8 arms × 20 seeds) and §B1 (the held-out eval split, 5 seeds) each find B5 − B0 a null, while B5 − B6 — the library against the recovered-primitive channel — stays significant. The harder-but-learnable bands (§B4) are still to come. Design: [`specialist-teaching-spec.md`](specialist-teaching-spec.md) and [`subset-robustness-spec.md`](subset-robustness-spec.md).
- **An open research decision, not a doc fix:** papers 3, 4 and 5 ran on stage-1 while their text said frontier. The numbers stand; whether to re-run them on the frontier subset is yours to call.

## Where things live

| | |
|---|---|
| [FINDINGS.md](FINDINGS.md) | what the experiments found, with every verdict |
| [STATUS.md](STATUS.md) | what has been done, organised by topic |
| [roadmap.md](roadmap.md) | open work by research strand, with hypothesis and expected payoff |
| [papers/](papers/README.md) | five focused papers plus the combined summary, each with `REPRODUCE.md` and a PDF |
| [experiments/](experiments/) | one frozen directory per completed experiment |
| [open-world-learning-spec.md](open-world-learning-spec.md) | the Strand E design, gates and pre-registration |
| [specialist-teaching-spec.md](specialist-teaching-spec.md) | the Strand F design: many specialists teach one fresh learner |
| [subset-robustness-spec.md](subset-robustness-spec.md) | do the results hold on a different or harder task set? |
| [emergent-dsl-arc-spec.md](emergent-dsl-arc-spec.md) | the original design spec |
| [DEVELOPMENT.md](DEVELOPMENT.md) | setup, running arms, crash recovery, chunked sweeps, the codebase map, the arm table |

The figures in this README are generated from frozen data by `uv run python scripts/make_readme_figures.py` (pure-stdlib SVG, no new dependencies); each one carries its source in its footer.
