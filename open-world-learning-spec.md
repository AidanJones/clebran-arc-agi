# clebran-arc-agi — Open-World Adaptation: *detecting that the world model is wrong*

The design for the direction that follows the discovery-bottleneck menu.
**Nothing here has been built or run yet.** This document is the
pre-registration and the build plan; the roadmap entries that point at it
are [roadmap.md](roadmap.md) Strand A3 (the L3 evoker's context
mechanism) and Strand E (the open-world adaptation strand), with the
positioning recorded in [STATUS.md](STATUS.md) §L and
[FINDINGS.md](FINDINGS.md).

---

## 0. Orientation for the implementing agent

- **What this is.** A design for measuring a capability the rig has never
  measured: *can the learner notice that its model of how the world works
  is wrong, characterise the change, and adapt without relearning?* The
  experimental move is to **inject the change** — deliberately break the
  world's rules partway through a run and watch what the learner does.
- **What this is not.** It is not a discovery mechanism, and it is not
  expected to expand B5's reach on the frontier subset. It measures a
  different capability (adaptation), on a changed substrate (a world whose
  rules change mid-run). Section 10 states the relationship to the
  discovery-bottleneck menu precisely, because conflating the two would
  corrupt the menu's tally.
- **Where the code would live.** `clebran/open_world/` — a new subpackage
  alongside `clebran/world_model/`, holding the injection machinery, the
  contextual L1, the arms, and the metrics. It should import the existing
  interpreter, genome and lineage APIs rather than reimplement them.
- **The one-paragraph thesis.** ARC has no *sensorimotor* perception to
  improve — the grid is given, the interpreter is a perfect L1 — and no
  physics to learn, so a change to "the world" is a change to *the
  semantics of the DSL primitives* or to *the rules of the task
  families*. But ARC does have a higher-level perception: the agent has
  to work out *what kind of problem it is looking at* (size-change?
  geometry? recolour? symmetry-repair? counting?) before it can apply
  anything to it. That recognition is the real difficulty and the real
  discovery problem. It also makes the open-world question unusually
  clean to stage: inject a permutation of the primitive semantics at a
  random, unannounced point, the learner's stored abstractions break, and
  then measure how many candidate-evaluations it costs to notice, to
  work out what changed, and to get back to solving — and whether it
  does any of that *better the second time*.

---

## 1. The question (and why #4 is not an answer to it)

Two questions, in order of increasing difficulty:

- **Q1 — Detection.** Can the learner tell that something it relied on has
  stopped holding?
- **Q2 — Characterisation and adaptation.** Can it work out *what*
  changed, and recover its competence without discarding what it already
  knows?

**Q1 is nearly trivial on this substrate and must not be the headline.**
Once the semantics of a primitive change, every stored program that used
it stops reproducing its own witness output. Re-running a handful of
stored programs and noticing a mismatch is a few dozen evaluations. A
paper whose headline result is "the agent can detect novelty" would be
reporting a lookup. Section 6.4 makes this explicit and moves the
pre-registered primary endpoint to **adaptation cost**.

**Q2 is the real content**, and it is where the interesting contrast
lives:

| mechanism | what it can repair | what it cannot |
|---|---|---|
| **Repair** — re-bind a broken abstraction's primitive using its own witness pairs | abstractions whose witnesses *distinguish* the correct rebinding | abstractions whose witnesses are ambiguous; anything the learner mines *after* the switch, under the wrong semantics |
| **Context** — infer a global context `c_t` that explains all errors jointly | every broken abstraction, including ones whose witnesses are ambiguous; abstractions mined after the switch; permutations never seen before | changes no value of `c_t` can explain (Section 5.6) |

**Why this is not #4.** The discovery-bottleneck menu's #4 (novelty
search, arm B5N) changed the *objective* — programs were scored for
behavioural novelty instead of task accuracy. That is a statement about
**novelty as a reward**, and it returned null: novelty-as-objective does
not reward improvement, so the arm degenerated. It is not a statement
about **novelty as something to detect**, which is a different mechanism
in a different place in the agent, and which the rig has never measured.
This direction is that measurement. The distinction is the one that
matters most in the whole literature and it is easy to lose: *encountering
an unfamiliar state of the world* is not *discovering that your model of
how the world works is wrong*. Conventional supervised learning is far
better equipped for the first than the second.

---

## 2. Intellectual context

### 2.1 Open-world learning, and antifragility

Open-World Learning (OWL) is the established research strand that
addresses exactly this question: detecting, characterising and adapting
to structurally unexpected environmental changes. The best entry point is
the 2024 *Nature Machine Intelligence* perspective, which distinguishes
**weak, semi-strong and strong** OWL and argues that a fully developed OWL
system should be **antifragile** rather than merely robust — not only
surviving adverse events but becoming *better at handling them in
subsequent encounters*. Antifragility is the reason Section 8 includes a
second novelty: a system that repairs itself identically every time has
demonstrated robustness, not antifragility, and the two have different
payoffs.

### 2.2 The theory of novelty, and the metrics that are adequate for it

DARPA's **SAIL-ON** programme (Science of Artificial Intelligence and
Learning for Open-World Novelty) is the most directly relevant body of
work: it developed a domain-independent evaluation regime for OWL,
including the measures this spec instantiates (Section 6). The
follow-up survey draws out its open issues across three categories —
**Theory of Novelty, Agent Design, Agent Evaluation** — and makes one
measurement point that is worth repeating here: *accuracy, precision,
recall, F1, AUC and MCC are limited to classification and have proven
inadequate for open-world learning.* Open-world evaluation needs
measures of **timeliness**, **nuisance rate** and **recovery**, not of
classification. The repo's existing instruments (cost axes, evals-to-solve)
are already of the right kind; this direction needs two more
(adaptation cost, second-novelty cost).

The SAIL-ON theory of novelty also supplies a **taxonomy**, and with it a
useful ordering of novelty classes: perceptual, environmental, physical,
behavioural, structural, causal and rule-based. The last few are the
interesting ones, because they invalidate the assumptions the decision
process rests on. Section 4 maps this taxonomy onto the ARC substrate and
is explicit about which classes the rig can host and which it cannot.

### 2.3 Adaptation by inference, not by gradient descent

Humans do not need thousands of examples to adapt to every new situation:
a small amount of unexpected behaviour is enough to revise a hypothesis
and change strategy. The research line that formalises this is **rapid
adaptation** —

- **RMA** (Kumar et al., 2021) adapts a legged robot to unfamiliar
  physical environments in real time from recent interaction history,
  with no deployment-time fine-tuning.
- **PEARL** (Rakelly et al., 2019) infers a latent task context from a
  short context of recent transitions, enabling fast adaptation to
  unseen tasks. The context is *inferred*, not *fitted*.

The shared idea, and the reason it suits this rig: **adaptation can
occur through inference rather than gradient descent.** A pure-symbolic
evolutionary learner with no gradients can still infer a context, and
measuring whether it does is exactly the open question. The repo's
standard — no neural component, everything logged and replayable — is not
in tension with this.

### 2.4 The self-adapting world model

The architecture this direction builds toward is a conventional
action-conditioned world model with one extra input:

```
conventional:      ẑ_{t+1} = f_θ(z_t, a_t)
context-adaptive:  ẑ_{t+1} = f_θ(z_t, a_t, c_t)
```

where `c_t` is an **adaptive context variable**: the agent continuously
infers it from observations, actions and prediction errors, and revises
the world model accordingly. V-JEPA 2 shows what a learned physical
representation with action-conditioned prediction buys (zero-shot robotic
planning in new environments); the open question this spec takes up is
the one that follows it — *what happens when the world model itself is
wrong?*

In this repo's L1/L2/L3 taxonomy (Agentic World Modeling), the clebran
interpreter is a **perfect L1** by construction. A context-conditioned
transition model is therefore a **contextual L1** — the same L1 with a
context input — and it is precisely the mechanism the roadmap's #7 (L3
evoker) is missing: #7 currently says "update the L1's argument table on
mismatch", which patches; `c_t` *conditions*, which generalises. Section
10 fixes the relationship.

### 2.5 What the literature does *not* give us

Two gaps the spec has to close itself:

1. **No measure of "the model is wrong".** Every metric in the OWL
   literature assumes a *distribution shift* that is externally defined.
   The hard case — no possible value of `c_t` explains the observations,
   so the agent must discover a new variable or mechanism entirely — has
   no established metric and no established substrate.
2. **No shared substrate.** The OWL benchmarks are grid worlds and physics
   games with continuous control; the clebran rig is symbolic program
   synthesis on grids. Translating one to the other is not free, and the
   translation risks changing what is being measured.

The spec's answer to both: host the experiment on the existing rig,
where the *sensorimotor* channel is trivially perfect and the "world"
is exactly inspectable, and be explicit (Section 9) that the claims are
narrower than the literature's. Note that "trivial perception" is a
statement about the sensorimotor channel only — ARC's *situational*
perception (recognising what kind of task this is) is anything but
trivial, and Section 4.7 treats it as the phenomenon under study.

---

## 3. Compute budget & ground rules

Inherit the rig's ground rules unchanged — they are what make a null
trustworthy:

- **The compute unit is candidate-evaluations.** Wall-clock never enters a
  comparison. Every endpoint in Section 6 is expressed in evaluations.
- **Matched compute.** Arms are compared at equal budgets and, where an
  arm adapts mid-run, at equal *evals-to-recover*.
- **≥ 5 seeds** for any headline; 10 for the antifragility endpoint.
- **Pure-symbolic.** No neural component, no gradient, no external
  model. The rig's standard is that everything is logged, replayable and
  auditable.
- **Determinism.** Fixed seeds per lineage, deterministic interpreter.
- **Everything logged per epoch, per lineage, to JSONL**, including the
  detection events, the adaptation events and the adaptation cost.

Practical note: a detection that requires re-running a stored program is
*charged* to the agent as candidate-evaluations. The adaptation tax must
therefore include the cost of noticing.

---

## 4. The substrate change: novelty injection

### 4.1 What "the environment changes" means here

ARC program synthesis has no *sensorimotor* perception — a task is a
set of (input grid, output grid) pairs, the grid is handed over, and
the interpreter is a perfect L1 — and no physics. But it has a
*situational* perception: to solve a task the agent must work out
**what kind of problem this is** (does the shape change? is the output a
symmetry of the input? is it a recolouring? is it a count?) before it
can apply anything to it. That is a harder and more interesting
perception than pixel-level perception, it is exactly what the repo's
discovery bottleneck is about (Section 4.7), and it is what the notes'
taxonomy calls the *perceptual* class in situational rather than
sensorimotor form.

So the "world" an open-world agent lives in has three layers:

- **the primitive layer** — what each DSL primitive *means* when the
  interpreter executes it;
- **the task layer** — the rules that define a task family, and the
  composition of families in the task stream;
- **the recognition layer** — the agent's ability to tell which family
  it is in, and to bring the right abstraction to bear on it.

A change to any of the three is a genuine change to the world the
agent's programs live in, and it invalidates exactly the kind of
assumption the agent's decision process rests on. Section 4.5 says
which classes of the taxonomy the rig can host and which it cannot,
rather than faking the missing ones.

### 4.2 Injection point 1 — the primitive-semantics permutation (primary)

**The injection.** Choose a family of primitives whose semantics are
closely related (a geometric-transform family is the natural candidate:
horizontal mirror, vertical flip, transpose, rotations). Draw a random
permutation `π` over that family, per seed. From the switch point onward,
the interpreter dispatches the *name* `q` to the implementation of `π(q)`:
the name `hmirror` now performs what `vflip` performed.

**Why the task stays solvable.** This is the property that keeps the
experiment about adaptation rather than about solvability. Under the new
mapping, name `q` performs `impl(π(q))`. A reference solution that used
name `p` is still correct under the new semantics if it uses the name
`π⁻¹(p)` instead. So every frontier task remains solvable, by a program
that differs from the old one only in which names it uses. **No task
becomes unsolvable; the old program simply becomes wrong.**

**Why it is the right primary injection.** It is the ARC instance of the
notes' black-ice example: *previously reliable actions now produce
different outcomes*. It breaks every stored abstraction that binds a
permuted primitive — including abstractions the agent mined long ago and
no longer thinks about — and it does so in a way whose correct repair is
**exactly representable**: the change is a bijection on a known family.

**Validity gate (must pass before any learning runs).** For the chosen
family and permutation:

1. **Solvability** — every frontier task has a reference solution that
   still works after relabelling (check by construction, assert per task).
2. **Distinguishability** — the permuted semantics must actually differ
   on the frontier tasks' grids, else the change is unobservable. Require
   the permutation to change the output of at least one witness pair for
   every permuted primitive on a majority of the affected tasks. Primitives
   that coincide on symmetric grids (a horizontal and a vertical mirror of
   a symmetric grid) are excluded by this gate.
3. **Non-triviality** — the permutation must break a non-trivial fraction
   of the pre-switch library's abstractions; if it breaks none, the
   experiment has nothing to adapt to.

### 4.3 Injection point 2 — the task-stream regime switch

The composition of the task pool changes at the switch point: a task
family that was absent appears, or a family's frequency changes sharply.
Nothing about the primitives changes; the *distribution* over situations
does.

This is the *environmental* class of the taxonomy, and it is the one that
maps most directly onto the rig's existing machinery (the task pool is
already a first-class object; `clebran/subset.py` builds the manifests).
It also has a well-understood literature counterpart — distribution shift
— so the metrics transfer most cleanly here. It is a *weaker* test of
adaptation than the permutation, because the agent's abstractions may
simply not be needed for the new family.

### 4.4 Injection point 3 — the task-family rule change

A task family's transformation changes: a family that was "translate the
object" becomes "translate and mirror". The primitives are untouched; the
*rule* the task encodes is different. The agent's task-level hypothesis
("this family is a translation") is invalidated.

This is the *rule-based* class — the taxonomy's most interesting entry,
because it invalidates an assumption rather than a binding. It is also
the hardest to repair mechanically, since there is no permutation to
invert: the agent must revise a rule, not a name.

### 4.5 What is deliberately *not* injected

- **Sensorimotor perceptual novelty.** There is no signal to degrade: the
  grid is handed over, the interpreter is a perfect L1. The notes'
  requirement that *ground-truth perception* be perfect is trivially
  satisfied, which is what makes the rig a good host for the adaptation
  question. The notes' *perceptual* class is not thereby untestable,
  though — it reappears in situational form, and in that form it is the
  repo's central open problem (Section 4.7).
- **Physical novelty.** ARC has no physics. There is no "object acquires
  new physical properties" to inject, and inventing one would be a
  different benchmark wearing this one's name.
- **Other agents changing their objectives.** The rig's multi-agent
  premise is real but the arms here are single-agent; novelty *shared
  between agents* is deferred (roadmap E5).

### 4.6 Leakage control, and the null-injection control

**The rule:** the switch point must be *unpredictable to the agent* and
*knowable to the evaluator*. Concretely:

- The switch point is drawn per seed from a distribution the agent cannot
  compute (it is a function of an evaluator-side random draw, not of any
  agent-visible quantity), and is not tied to a round number of the
  budget.
- The agent is **never told** that a change occurred, when it occurred, or
  what class of change it was.
- The interpreter **must not** report *which* primitive misbehaved — only
  that a program did not reproduce its witness output. Otherwise the
  repair search collapses to a lookup and measures nothing.
- The agent has no access to the family list or to the permutation.

**The null-injection control (mandatory).** A schedule-only arm: the
switch point occurs exactly as in a real run, but nothing about the world
changes. If that arm produces detections, the harness is invalid — the
agent is reacting to the schedule rather than to evidence, and the
experiment is **void, not null**. This control is the direct analogue of
SAIL-ON's false-positive concern and it is what makes the false-positive
rate meaningful rather than decorative.

### 4.7 Recognition — the higher-level perception this rig actually has

**The claim.** ARC tasks are not solved by looking; they are solved by
*recognising what kind of thing you are looking at*. The agent must
decide, from the demonstration pairs, whether the task is a size change,
a geometric transform, a recolouring, a symmetry repair or a count, and
then bring the matching abstraction to bear. Without that recognition
nothing else happens. This is a form of perception at a higher level
than pixel decoding, and it is the hardest part of the task.

**The repo already implements it, by hand.**
`clebran/subset.py::tag_task` computes coarse task-type tags —
`size-change`, `geometry`, `recolour`, `symmetry-repair`,
`object-count`, `other` — from grid statistics alone, with no reference
solver involved. On the frontier subset the per-tag counts are 12
`size-change`, 8 `other`, 5 `symmetry-repair`, 5 `object-count`, 4
`recolour` and 0 `geometry` (tags overlap, so the counts do not sum to
30; `other` means no tag fired). The tags matter twice over: they exist
for the eval split as well as the training split (the eval tasks have no
solvers, so the tags are the only characterisation available), and they
give the experiment a *situational* novelty label that is independent of
the agent's own behaviour.

**Three consequences for this design.**

1. **The discovery bottleneck is already a perceptual-novelty problem, in
   its static form.** The agent faces task types it cannot recognise on
   every run — that is why six discovery attacks return null (STATUS
   §F). The open-world strand adds the *dynamic* version: the situation
   changes under an agent that was coping. Static and dynamic forms are
   the same phenomenon at two timescales, which is why the repo's nulls
   and this strand's hypotheses belong together.

2. **The notes' taxonomy maps onto the rig better than a sensorimotor
   reading suggests.**

   | notes' class | ARC instance | available here? |
   |---|---|---|
   | Perceptual — unfamiliar sign → open-set recognition | a task type the agent has no abstraction for | **yes**, in situational form |
   | Environmental — fog → domain adaptation | the task stream's composition changes | yes — injection class 2 |
   | Physical — low friction → system identification | — | no: ARC has no physics |
   | Behavioural — unpredictable pedestrian → intent inference | — | no: single-agent rig |
   | Structural — new junction → compositional reasoning | a task type it half-knows | yes — injection class 2 |
   | Causal — unexpected interaction → causal reasoning | — | no |
   | Rule-based — contradicting rules → contextual reasoning | the rule in force contradicts the demonstrations | yes — injection class 3 |

3. **The tags separate two adaptation problems that otherwise look
   alike.** If a rule changes *within* a tag family, the agent's
   recognition still fires but its hypothesis is wrong — a familiar
   category with an unfamiliar member. If the tag itself changes, the
   situation is genuinely new. The first is a patch problem; the second
   is the open one. The tag machinery makes that distinction measurable
   rather than rhetorical, and it is what the notes' "nuisance novelty"
   concern asks for.

---

## 5. The agent: a context-conditioned world model

### 5.1 The adaptive context variable

`c_t` is the agent's belief about *which world it is currently in*. For
the permutation injection, the ideal `c_t` is the permutation itself:
adopting `c_t = π⁻¹` means "from now on, when I write `hmirror`, I mean
what `vflip` used to mean", and every stored program becomes correct
again under a relabelling of its primitives.

This is the key structural fact about the ARC instantiation, and it is
what makes the experiment tractable: **the context is exactly
representable and exactly invertible.** The notes' hard case — no value
of `c_t` explains the observations — has no counterpart here, and
Section 5.6 says so.

### 5.2 The contextual L1

Two ways to carry `c_t`, matching the repo's L1/L2/L3 taxonomy:

- **Discrete context** — `c_t` is an index into a small set of candidate
  regimes (one per permutation hypothesis). Inference is a search over
  hypotheses, scored by how well each explains the observed mismatches.
- **Continuous context** — `c_t` is a vector over the permuted family
  (a soft permutation), inferred by online filtering à la PEARL: the
  agent maintains a posterior over contexts given recent mismatches and
  samples from it. This generalises to permutations never seen in
  training, which the discrete version cannot do.

The continuous version is the stronger hypothesis and the more interesting
one: **context inference should beat witness-bound repair precisely
because it generalises beyond the witnesses it was fitted on.**

### 5.3 The three timescales, on the repo's compute axis

The natural decomposition of adaptation into three timescales maps onto
candidate-evaluations cleanly:

| timescale | mechanism | repo-native endpoint |
|---|---|---|
| **immediate** | reactive control and safety — notice and stop trusting the broken bindings | evals-to-detect |
| **intermediate** | hypothesis formation, context inference, re-planning | evals-to-recover |
| **long** | structural model revision — integrate a genuinely new primitive, rule or mechanism | evals-to-new-capability |

Note what the middle row is *not*: it is not "retrain". It is the notes'
black-ice move — *you do not need to relearn driving; you need to update a
small part of your internal world model and replan.* The experiment is
whether that is actually true of this learner, and the "adaptation tax"
is the price of finding out.

### 5.4 The repair operator

The cheapest adaptation mechanism, and the one the notes' analogy most
directly suggests. When a stored abstraction stops reproducing its own
witness output:

1. Identify the primitive binding(s) in that abstraction.
2. For each candidate primitive in the pool, re-execute the abstraction
   under the *current* semantics and test whether it still reproduces
   its witness outputs.
3. Re-bind to the candidate that does.

Cost: one evaluation per candidate per broken abstraction, i.e. ≤ |pool|
evaluations per abstraction — where the pool is the *active subset's*
primitive pool, the union of the primitives its reference solvers use
(at most the 69 derived from the training split's solvers; the full
160-strong registry on the eval split, which has no solvers). Compare
to cold re-learning at 1M+ evaluations: the gap is two to three orders of
magnitude. **That gap is why repair is expected to win and why repair is
not the interesting result.**

**The subtlety that separates repair from context.** A repair is
*witness-bound*: it succeeds only if some witness pair distinguishes the
correct rebinding from the alternatives. If two primitives are
behaviourally identical on that witness, the repair cannot tell them
apart and the abstraction stays broken *for other inputs*. A context
inferred globally explains all errors jointly and therefore fixes
ambiguous cases too. So the mechanism-level number to report is the
**repair-witness failure rate**: the fraction of broken abstractions that
witness-bound repair cannot fix.

### 5.5 What the agent may and may not observe

May: program outputs, its own candidate-evaluations, its own stored
library and its witness pairs, the task stream's demonstrations.

May not: the switch point, the permutation, the family list, any signal
that a change occurred, any diagnostic identifying which primitive
misbehaved.

### 5.6 The hard case, and why it is out of scope here

The notes are explicit that the difficult problem is when *no possible
value of `c_t` adequately explains the observations* — the agent must
discover a new variable, relationship or mechanism entirely. On the ARC
permutation substrate that case **cannot arise**, because the correct
context always exists and is invertible. The injection points in
Section 4.4 (a family rule that changes) come closest to it, and the
honest reading is that they approach it without reaching it.

Therefore: **this strand measures adaptation to a change of a known
class, not the discovery of a new mechanism.** Section 9, caveat 1, and
Section 10 both say so. The hard case is approached by injection
class 3 (the rule change, Stage 3) and reached by none of them; it is
a later ambition, not a claim of this design.

### 5.7 What `c_t` must represent, per injection class

| injection class | what changes | what `c_t` is | how the change is detected |
|---|---|---|---|
| 1 — primitive-semantics permutation | the meaning of a primitive | a bijection on the primitive family | a stored program stops reproducing its witness |
| 2 — task-stream regime switch | the distribution over situations | the regime's identity — which family is in force | a drop in solve rate against expectation |
| 3 — task-family rule change | the rule a family encodes | a *rule hypothesis* — "which rule is in force" | **the world model's prediction error** |
| recognition (static) | nothing changes — the task type is simply unfamiliar | not representable in the agent's current library | the task is not solved at all |

Two things follow, and the rest of this spec depends on them.

**Class 3 needs a predictive model, not just a re-run.** For class 1
there is a broken binding to notice, so re-running a stored witness
finds it. For class 3 there is nothing broken to notice: the agent's
rule hypothesis simply fails to predict. The authentic detector is
therefore the **world model's own prediction error** — precisely the
notes' §5 mechanism ("continuously monitors the validity of its own
predictions"), and precisely what #7's L3 evoker is specified to do
("refines itself on failed predictions"). **Class 3 is not reachable
without A3's machinery.** E3's context inference for class 1 does not
need it; E3's context inference for class 3 does.

**Class 3's context is not invertible.** A rule hypothesis cannot be
relabelled into a different rule; it has to be *revised*, and possibly
replaced by a hypothesis that was not in the agent's repertoire at all.
This is where the notes' hard case starts to become reachable: if the
rule in force is one the agent has no hypothesis for, no value of `c_t`
explains the observations.

---

## 6. Metrics — SAIL-ON instantiated on the repo's unit

### 6.1 Detection measures

| SAIL-ON measure | meaning | clebran instantiation |
|---|---|---|
| **IDN** | instances to detect novelty — timeliness | candidate-evaluations from the switch to the first *correct* detection |
| **CDT** | % correctly detected trials — correctness | % of runs in which the switch is detected at all |
| **FP%** | % trials with ≥ 1 false positive — nuisance rate | % of runs with ≥ 1 spurious detection, and the evals burned on nuisance adaptation |

The null-injection control (Section 4.6) is what makes FP% a measurement
rather than a formality: the schedule-only arm supplies the false-positive
floor.

### 6.2 Reaction measures

| SAIL-ON measure | meaning | clebran instantiation |
|---|---|---|
| **NRP** | novelty reaction performance | asymptotic post-novelty solve rate ÷ mean pre-novelty solve rate |
| **ANRP** | asymptotic novelty reaction performance | post-novelty asymptotic solve rate, normalised against the baseline's post-novelty |
| **OTPI / ATPI** | task performance improvement | ratios of the area under the post-switch solve-rate curve against the summed areas of agent and baseline |

The "baseline agent" in SAIL-ON's sense is the incumbent arm's own
pre-novelty performance on the same tasks — here, **B5 before the
switch**, which the rig already measures. This is a good fit: the
pre-novelty baseline is not a separate experiment, it is the first half
of every run.

### 6.3 The repo-native endpoints

Beyond the imported measures, five endpoints the rig can express better
than a generic OWL metric can:

1. **Evals-to-detect** — candidate-evaluations from the switch to the
   first correct detection. (The repo-native form of IDN.)
2. **Evals-to-recover** — the first budget point at which the agent's
   rolling solve rate on the pre-novelty tasks returns to ≥ 90 % of its
   pre-novelty rate. The 90 % threshold is **pre-registered**, not fitted.
3. **Adaptation tax** — total candidate-evaluations spent between the
   switch and recovery, including the cost of noticing, the cost of
   failed repairs, and the cost of any wasted search. This is the
   analogue of the notes' "safety cost during adaptation": in ARC there
   is no safety asymmetry, so the honest analogue is *wasted compute plus
   wrong-answer rate during the post-switch window*. **No safety claim is
   made.**
4. **Second-novelty cost** — evals-to-recover for a *second* novelty of a
   different class, injected after the first is absorbed. The
   antifragility endpoint: if adaptation cost *falls* the second time,
   the system is antifragile (Kejriwal et al.); if it is flat, the
   mechanism is a patch; if it rises, the first adaptation damaged the
   learner (plasticity loss — the risk roadmap C1 already probes on the
   dreaming library).
5. **Recognition-conditional recovery** — split the pre-switch task set
   by whether the agent solved the task before the switch (a proxy for
   *did the agent recognise this situation*, Section 4.7) and report
   evals-to-recover separately for the two groups. The proxy must be
   the *generalising* solve, not merely a solved one: the repo already
   logs `test_exact` per solve and already tracks the
   transfer-versus-reconstruction gap, so "recognised" means the
   pre-switch solution captured the rule rather than reconstructing one
   demonstration pair. The prediction from the recognition account is
   that adaptation is cheap exactly where recognition succeeded, and
   that the gap between the groups widens on rule-level novelty (class
   3), where recognition fires but the hypothesis is wrong. **The claim
   under test is that adaptation cost is not a constant of the learner:
   it is a function of whether the learner recognised the situation.**
   This is the endpoint that makes the strand's central question
   falsifiable, and it is the one most likely to be worth a paper. Note
   that it is also the endpoint the repo is *already* half-instrumented
   for: the tag histogram per arm, the library's used-rate and
   cross-task reuse, and the `topsim` compositionality score all
   describe how well the agent's repertoire covers the situation types
   it met.

### 6.4 Why detection is not the primary endpoint

**Pre-registered primary endpoint: evals-to-recover (and second-novelty
cost).** Detection is reported as a sanity check and a ceiling, not as the
finding. Three reasons:

1. On this substrate detection is nearly free *for class 1* — a stored
   program that stops reproducing its witness output is direct evidence.
   A headline of "the agent detects novelty" would be a lookup dressed as
   a result. (Class 3 is the exception, and deliberately so: there is no
   broken binding to notice, so detection there has to come from a
   predictive model — Section 5.7.)
2. The interesting failure is the one the repo's own #4 already
   documented elsewhere: an agent can detect novelty and still fail to
   exploit it. Novelty detection without adaptation is not capability.
3. The repo's standard is a *trustworthy* null. A headline that any
   baseline can beat would be an untrustworthy positive. The
   null-injection control arm must be beaten by the adapted arms on the
   primary endpoint, not on detection.

---

## 7. Arms and controls

| arm | library | world model | adaptation mechanism | isolates |
|---|---|---|---|---|
| **B0** | none | perfect L1 | none | the floor: cold search from the switch |
| **B5** | central | perfect L1 | none | **the incumbent.** Its post-switch behaviour *is* the adaptation tax of doing nothing — re-learning what it already knew |
| **B5+R** | central | perfect L1 | witness-bound re-binding (Section 5.4) | repair without context |
| **B5+C** | central | contextual L1 (`c_t`) | context inference + re-plan | context without repair |
| **B5+RC** | central | contextual L1 | both | the combined system |
| **B5-null** | central | perfect L1 | none | **the schedule-only control** (Section 4.6) — the false-positive floor |

**Which arms apply to which injection class.** The arms are not
interchangeable across classes, and saying so is part of the
pre-registration. **B5+R (repair) is only meaningful for class 1** —
re-binding a primitive cannot fix a changed rule, and there is nothing
to re-bind when the change is in the task stream itself. **Class 3
requires a predictive world model** (Section 5.7), so its arms are B5
(cold) against a context arm built on A3's evoker; B5+R is not an
option there. Class 2 needs neither mechanism, only the schedule. The
class-3 comparison is therefore also a test of **A3's machinery**: if
the world-model prediction-error detector cannot notice a changed rule,
that is a finding about #7 and it is reported as one.

Reporting rules:

- Every endpoint is reported **per injection class** (Section 4.2–4.4),
  never pooled across classes: a permutation and a rule change are
  different experiments.
- The primitive-pool size is reported with every repair-cost number
  (the active subset's solver-derived union — at most 69 on the training
  split, the full 160-strong registry on the eval split).
- Arms that adapt mid-run are compared on **evals-to-recover**, not on
  final solves at equal total budget — and the head start they get from
  the pre-switch library is stated explicitly, because it is the entire
  point of the comparison and it would otherwise look like an unfair
  advantage rather than the quantity of interest.

---

## 8. Staged build plan and pre-registration

### Stage 0 — the harness and its gates (no learning)

Build the injection machinery, the contextual L1, the repair operator, the
arms, the metrics. **Gates, all of which must pass before any learning
runs:**

- **G1 — solvability.** Every frontier task still has a correct solution
  under the injection (assert per task, per permutation).
- **G2 — distinguishability.** The injected change is observable on the
  frontier tasks (Section 4.2, check 2).
- **G3 — non-triviality.** The injection breaks a non-trivial fraction of
  the pre-switch library.
- **G4 — the null control.** On a 5-seed pilot of the schedule-only arm,
  detections are ~0. **If detections occur, the harness is invalid and
  the experiment is void** — this is a validity failure, not a null
  result, and it must be reported as such.

### Stage 1 — one-seed pilot, one injection class

1 seed × 1M, injection class 1 (permutation), arms B5 / B5+R. Purpose:
measure evals-to-detect and evals-to-recover, and check the arm plumbing
end to end.

### Stage 2 — the primary comparison

5 seeds × 1M, all arms, injection class 1. Primary endpoint:
**evals-to-recover**, B5+R and B5+RC vs B5. Every arm also reports the
recognition-conditional split (Section 6.3, item 5), so the
recognition account is tested from the first multi-seed stage rather
than at the end.

### Stage 3 — generality and antifragility

- 5 seeds, injection class 2, same arms (the schedule-only mechanism).
- 5 seeds, injection class 3, with the class-appropriate arms
  (Section 7): B5 (cold) against a context arm built on A3's evoker.
  **This stage requires A3 to exist** — class 3's detector is the world
  model's prediction error (Section 5.7). If A3 has not been built,
  class 3 is deferred rather than approximated: a witness-re-run proxy
  would measure the class-1 detector wearing class 3's label, which is
  exactly the confusion this spec exists to avoid.
- **The second-novelty test** (Section 6.3, item 4): after novelty 1 is
  absorbed, inject novelty 2 of a *different* class; measure
  evals-to-recover again. This is the antifragility endpoint and it is
  the strongest claim this strand can make.
- 10 seeds on the primary endpoint, per the rig's rule for a headline.

### Pre-registered stopping rule

- **The direction closes null** if, at Stage 2, the adapted arms'
  evals-to-recover is not **≥ 5× better** than B5's cold re-learning
  (evals-to-recover ratio ≥ 5), **or** if the adaptation tax of the
  adapted arms is not below B5's. Five times is deliberately conservative:
  Section 5.4 predicts a two-to-three order-of-magnitude gap for the
  repair arm, so a result below 5× means the mechanism is not doing what
  the analysis says it should.
- **The context hypothesis closes null** if, at Stage 3, B5+C's
  evals-to-recover is not ≥ 20 % better than B5+R's, *and* the
  repair-witness failure rate is near zero (i.e. there was nothing for a
  global context to fix that a local repair could not).
- **The experiment is void** (not null) if G4 fails.
- **Antifragility is claimed** only if the second-novelty
  evals-to-recover is *strictly lower* than the first's, across ≥ 10
  seeds. Flat is robustness, not antifragility, and will be reported as
  such.
- **The recognition account closes null** if the recognised and
  unrecognised task groups show no meaningful difference in
  evals-to-recover at Stage 2. That would mean adaptation cost is a
  constant of the learner rather than a function of whether the learner
  recognised the situation — and the strand's central claim would be
  false, which is a result worth having.

---

## 9. Threats to validity

1. **Injected novelty is not discovered novelty.** The experimenter
   schedules the change. Even with the leakage controls in Section 4.6,
   the claim is *detect and adapt to an unannounced change of a known
   class*, not *discover that the world works differently in the wild*.
   The class of change is the evaluator's, and the agent is told nothing
   about it — but the claim must stay inside that boundary.
2. **Detection is nearly free here — for class 1.** Section 6.4 exists
   because of this. Any headline that rests on detection is a trivial
   result. The qualification matters: class 3 has no broken binding to
   notice, so its detector must be the world model's prediction error
   (Section 5.7), and detection there is *not* free. Detection is a
   sanity check for classes 1–2 and a real measurement for class 3.
3. **No sensorimotor perception, therefore no sensorimotor perceptual
   novelty.** The isolation of cognition from perception (the notes' §7
   goal) is achieved by *eliminating* the sensorimotor channel, not by
   solving it. Perceptual novelty survives in situational form
   (Section 4.7), and it is the class the rig is worst at — but the
   measurement is of *recognition*, not of *signal degradation*.
4. **No safety notion.** ARC tasks have no cost-of-error asymmetry. The
   notes' "safety cost during adaptation" is mapped to wasted compute
   and wrong-answer rate. **No safety result may be claimed from this
   rig.**
5. **The adapted arms start with a head start.** They inherit the
   pre-switch library. That is the phenomenon under study, not a
   confound — but it means these arms are not cold-start agents, and
   every comparison is evals-to-recover with the head start stated.
6. **Repair cost depends on the primitive pool.** The pool is the
   active subset's solver-derived union — at most the 69 primitives
   derived from the training split's solvers, and the full 160-strong
   registry on the eval split. Repair-cost numbers are meaningless
   without the pool size attached.
7. **The injection is a bijection and is invertible.** A primitive that
   stops working, a rule that disappears, a non-invertible change — all
   strictly harder, all untested. The permutation is the *easiest*
   instance of the class.
8. **The compute unit is candidate-evaluations, and detection is charged
   to the agent.** Re-running a stored witness is an evaluation. If a
   future implementation detects novelty outside the evaluation budget
   (e.g. by inspecting the interpreter), the accounting breaks — the
   interpreter is the world, and touching it is the agent touching the
   world.
9. **Risk of a hard-coded adaptation.** If the agent's repair or context
   machinery contains a fixed rule for the injected family, it is not
   adapting, it is pattern-matching a leaked answer. The permutation is
   drawn per seed at random and the family list is withheld from the
   agent (Section 4.6); the implementation must be checked against a
   family it was never told about.
10. **Statistical power.** Five seeds is the repo's floor, not a
    comfortable sample. The endpoints (evals-to-recover) are ratios of
    medians over seeds, which are noisy; the Stage 3 escalation to 10
    seeds exists for that reason and the stopping rule is evaluated
    there.

---

## 10. Relationship to the discovery-bottleneck menu

**This is not a seventh attack on the menu.** It does not vary the
practice pool, the fitness signal, the task pool, the objective, the
primitive distribution or the operator pool, and it does not claim to
expand B5's reach on the frontier subset. The menu stays **0-for-6 of 7**;
the novelty-search null (#4) is untouched by this strand, because #4
varied the *objective* and this strand varies the *world*.

Where the two directions touch is exactly one thing, and it is worth
stating precisely:

- **#7 (L3 evoker) currently specifies** "roll out a candidate program,
  compare predicted to actual, and update the L1's argument table on
  mismatch". That is a *patch*.
- **The context variable `c_t` specifies** "infer a global context from
  the mismatch pattern and re-plan under it". That is a
  *conditioning*.
- They are the same mechanism seen from two ends: **Strand E's arms
  supply the context machinery that #7 needs**, and **#7's evoker
  supplies the refinement loop that Strand E's context needs**. The
  roadmap's A3 entry is updated to point at this spec for the mechanism
  detail; the two are one mechanism, not two bets.
- **The dependency runs one way, and it matters for build order.** E3's
  class-1 arm does not need A3 (a broken binding is detectable by
  re-running a witness). E3's **class-3** arm does need it, because
  class 3's detector is the world model's prediction error (Section
  5.7). So the class-3 experiment is not merely related to #7 — it is
  **the experiment that tests #7**, and it is deferred rather than
  approximated if A3 has not been built.

**On the decision rule.** The discovery-bottleneck decision rule says
that after #7, whatever the outcome, the natural next move is a genuinely
new substrate (ARCTraj, ARC-AGI-3). This spec names a *third* option
that is cheaper and rig-native: **keep ARC and change the world's rules
mid-run.** It is not a substitute for ARCTraj or ARC-AGI-3 — those add
*sensorimotor* perception and continuous control, which ARC lacks, and
the sensorimotor class of the taxonomy needs one of them — but it is a
substrate change that can be built with **no new external data and no
new external code**, which is the standard the repo's world-modeling
direction held itself to (STATUS §J). Note also that this option does
not abandon the perceptual class of the taxonomy: it relocates it from
the sensorimotor channel to the situational one, where ARC has a
version of it that is harder and better instrumented (Section 4.7).

---

## 11. Key references

**Open-world learning — theory, evaluation, agenda**

- Kejriwal, M., Kildebeck, E., Steininger, R., Shrivastava, A. (2024).
  *Challenges, evaluation and opportunities for open-world learning.*
  **Nature Machine Intelligence** 6, 580–588. DOI
  [10.1038/s42256-024-00852-4](https://www.nature.com/articles/s42256-024-00852-4).
  — the entry point: three forms of OWL (weak, semi-strong, strong) and
  the antifragility argument.
- Cruz, S., Doctor, K., Funk, C., Scheirer, W. (2025). *Open issues in
  open world learning.* **AI Magazine** 46(2), e70001. DOI
  [10.1002/aaai.70001](https://onlinelibrary.wiley.com/doi/10.1002/aaai.70001).
  — the eight open issues across Theory of Novelty / Agent Design /
  Agent Evaluation, drawn from DARPA's SAIL-ON programme.
- Pinto, V., Renz, J., Xue, C., Doctor, K., Aha, D. (2022). *Measuring the
  Performance of Open-World AI Systems.* AAAI Spring Symposium on
  Designing AI for Open Worlds.
  [PDF](https://usc-isi-i2.github.io/AAAI2022SS/papers/SSS-22_paper_73.pdf).
  — the detection and reaction measures instantiated in Section 6:
  CDT, IDN, FP%, NRP, ANRP, OTPI, ATPI.
- Boult, T., Grabowicz, P., Prijatelj, D., Stern, R., et al. (2021).
  *Towards a Unifying Framework for Formal Theories of Novelty.* AAAI 35,
  15047–15052. — the theory of novelty behind the taxonomy.
- Liu, B., Mazumder, S., Robertson, E., Grigsby, S. (2023). *AI Autonomy:
  Self-initiated Open-world Continual Learning and Adaptation.* **AI
  Magazine** 44(2), 185–199. DOI
  [10.1002/aaai.12087](https://onlinelibrary.wiley.com/doi/10.1002/aaai.12087).
  — the SOLA framework: novelty detection, characterisation and
  incremental learning as one pipeline.
- Goel, S., Tatiya, G., Scheutz, M., Sinapov, J. (2021). *NovelGridworlds:
  A Benchmark Environment for Detecting and Adapting to Novelties in Open
  Worlds.* ALA Workshop @ AAMAS 2021. — the precedent for a benchmark
  built around an explicit taxonomy of novelties.

**Rapid adaptation and latent context**

- Kumar, A., Fu, J., Pathak, D., Malik, J. (2021). *RMA: Rapid Motor
  Adaptation for Legged Robots.* [arXiv:2107.04034](https://arxiv.org/abs/2107.04034).
  — adaptation by inference from recent interaction, no deployment-time
  fine-tuning.
- Rakelly, K., Zhou, A., Finn, C., Levine, S., Quillen, D. (2019). *Efficient
  Off-Policy Meta-Reinforcement Learning via Probabilistic Context
  Variables.* PMLR 97, 5331–5340.
  [arXiv:1903.08254](https://arxiv.org/abs/1903.08254). — the latent
  context variable this spec generalises to a transition model.

**World models**

- Assran, M., et al. (2025). *V-JEPA 2: Self-Supervised Video Models
  Enable Understanding, Prediction and Planning.*
  [arXiv:2506.09985](https://arxiv.org/abs/2506.09985). — learned physical
  representations, action-conditioned prediction, zero-shot planning.
- The repo's own taxonomy: Agentic World Modeling, arXiv:2604.22748
  (the L1/L2/L3 framing this spec extends with a context input).

**The rig itself**

- [emergent-dsl-arc-spec.md](emergent-dsl-arc-spec.md) — the substrate
  design.
- [FINDINGS.md](FINDINGS.md) — the discovery-bottleneck narrative this
  direction sits against.
- [roadmap.md](roadmap.md) — Strand A3 and Strand E.

---

## 12. Explicit non-goals

- **Not a discovery mechanism.** Nothing here is expected to expand B5's
  reach on the frontier subset. It measures adaptation, on a changed
  substrate. Claiming otherwise would corrupt the menu's tally.
- **Not a paper.** A focused paper follows results, at
  `papers/05-open-world/`, with its own `REPRODUCE.md` and frozen data —
  built when there is something to report, not before.
- **Not multi-agent.** No novelty reports over the clebran channel here;
  that idea is deferred to roadmap E5 and Strand C.
- **Not a sensorimotor perception study.** See Section 4.5 and Section
  9, caveat 3. Situational perception *is* in scope, and is the
  phenomenon of interest.
- **Not a safety study.** See Section 6.3 and Section 9, caveat 4.
- **No neural component, no gradients, no external models.** The rig's
  standard, unchanged.
- **Not the hard case.** No value of `c_t` failing to explain the world
  is out of scope here (Section 5.6); it is a later ambition.

---

## 13. Addendum (2026-12-08) — the paired design, and two defects it fixed

This section is appended after the fact, and it does not change anything
above: the pre-registration stands as written. It records a **design
correction** that the first execution of Stage 2 forced, and it states the
correction as a rule rather than as a patch.

**The rule.** *The arms must face one world.* Every arm runs a bit-identical
pre-switch phase from the same seed: the same lineage, the same stored
programs, the same switch point, the same damage. The only thing that
differs between the arms is the post-switch policy. Without this rule the
experiment does not measure adaptation — it measures how much damage each
arm happened to receive, which is a property of the arm's search
trajectory rather than of its policy.

**Why the rule was needed.** The first Stage-2 sweep ran to completion and
looked plausible; the exposure analysis then showed the arms' damage was
wildly inconsistent (the incumbent broke in 5 of 5 runs, the joint-context
arm in 1 of 5) for what should have been the same change. Two defects
accounted for it, and both are now regression-tested:

1. **The world leaked between runs.** The injection swaps the
   interpreter's module-level registry and was never uninstalled. A sweep
   driver reuses its worker processes, so the second and later jobs in each
   worker began with the previous job's permuted world installed, and
   evolved their pre-switch programs against the wrong semantics. Fix:
   `injection.restore_world()` is called before and after every run.
2. **The detector perturbed the shared pre-switch phase.** Polling the
   agent's stored solutions costs one candidate-evaluation, which shifts
   every later draw; the detecting arms therefore reached the switch on a
   different trajectory. Fix: polling starts only *after* the switch.

**What this adds to the pre-registration.** It sharpens Section 6.3's
endpoints: because the damage is now identical across arms, the
evals-to-recover comparison is *paired* — same seed, same pre-switch
lineage, same broken programs — and the difference in recovery cost is
attributable to the adaptation policy alone. It also adds a diagnostic the
spec did not have: **exposure** (how many of the agent's own pre-switch
stored programs the change actually broke), which is now measured per run
rather than inferred from the reference solvers.

**The discarded run** is kept at
`experiments/2026-12-08_owl_class1_1m/discarded_first_sweep/`, with the
diagnostics that found it (`analysis/exposure.py`,
`analysis/trajectory_diff.py`). It is not evidence for anything; it is the
record of how the defect was found.

---

## 14. Addendum (2026-12-09) — what E4 can actually host on this rig

Appended **before** E4 runs. Nothing above changes; this section fixes the
operational design that §4.3, §5.7 and §7 left open, and it does so on a
measurement rather than on an assumption. The measurement is
`scripts/owl_class2_feasibility.py`.

### 14.1 The feasibility constraint that shapes everything

Three facts, measured on the training split:

| fact | value |
|---|---|
| frontier subset | 30 tasks, primitive pool **68** (union of the frontier reference solvers' primitives) |
| `geometry` family | **D1 only** — 7 tasks at D1, **0 at D2, 0 at D3** |
| non-frontier D2 tasks | 32; of these **16** pass the Step-D gate *and* use only pool primitives |

By family, the 16 addable tasks are: `size-change` 8, `object-count` 3,
`symmetry-repair` 3, `other` 1, `recolour` 1.

Two consequences, and they are the reason this section exists:

1. **"A family that was absent appears" is not available at a reachable
   depth.** The only family absent from the frontier is `geometry`, and it
   exists solely at D1 — which the deterministic phase-1 closure already
   closes. Class 2 on this rig is therefore a **frequency shift** among
   families the agent has already seen, not the arrival of a new family.
2. **The shift is mild by construction.** Every addable task's reference
   solution uses only primitives already in the pool (that is what makes it
   addable at all — see 14.2), so the new regime is reachable with the
   vocabulary the agent already has. Class 2 here cannot be a strong test
   of adaptation. It is a **transfer** measurement, exactly as §4.3 warns.

### 14.2 The regime (pre-registered)

At the switch, **K = 10** tasks are added, drawn deterministically from the
16 addable ones (fixed seed, proportional to family), through
`Lineage.add_task(..., auxiliary=False)`. Nothing is removed; the primitive
pool is **unchanged**.

The pool constraint is a gate, not a convenience. Extending the pool at the
switch would be a *second*, unannounced world change — the agent would gain
primitives it never had — and would confound the shift with a substrate
change. Tasks whose reference solvers need primitives outside the pool are
therefore excluded, which is what halves the candidate set.

Two plumbing consequences, both load-bearing: the arm loop must iterate
`lin.tasks` rather than the start-of-run task dict, and the verifier must
read `lin.tasks` too. Otherwise the added tasks are invisible to the
scheduler and to the measurement while still consuming budget.

### 14.3 Detection — which rule is pre-registered, and why

§5.7 names class 2's detector as "a drop in solve rate against expectation".
Two rules are available, and they are not equally safe:

- **Rule A (statistical).** A rolling solve rate over the last `W` task
  attempts, compared against the pre-switch rate, firing below `δ`. This is
  §5.7's rule, and its **false-positive rate is the entire experiment**: the
  solve rate decays naturally in the budget tail, so the schedule-only
  control will fire too unless `W` and `δ` are calibrated against the null's
  own distribution. G4 is not a formality here — it is the result.
- **Rule B (direct).** The agent observes that task ids it has never worked
  on have appeared. This is the class-2 analogue of class 1's broken
  witness: direct evidence from the agent's own inputs, not a schedule tell.
  §4.6 forbids *telling* the agent a change occurred; it does not forbid the
  agent observing its own task stream.

**Rule B is pre-registered as the detector**; Rule A is reported only as a
diagnostic. The reason is falsifiability rather than convenience: under
Rule B the null control *cannot* produce a detection (no new tasks ever
arrive there), so G4 is satisfiable by construction, whereas Rule A's
validity is an empirical gamble whose failure would void the stage rather
than inform it.

The honest cost of that choice: with Rule B, detection is close to trivial,
so — consistent with §6.4 — **detection is not the endpoint**. What the
stage measures is the *response*.

### 14.4 Arms

| arm | detects | what it does |
|---|---|---|
| **B5** | no | the incumbent: keeps its schedule, never notices |
| **B5NULL** | yes | the schedule-only control: the switch fires, **no tasks are added** |
| **B5DET** | yes | notices, then re-weights compute toward the newly-arrived tasks |

There is **no repair arm and no context arm for class 2**, per §7: there is
no broken binding to re-bind and no relabeling to infer. Building one would
measure class-1 machinery wearing class-2's label.

### 14.5 Endpoints

Because nothing breaks, `evals-to-recover` is undefined for class 2. The
pre-registered endpoints are instead:

- **Primary — the tax.** Verified solves on the **original 30** tasks at
  equal total budget, injecting arm against the null control. This is the
  only contrast in which the two arms face a comparable world, and it prices
  the shift: the compute the new regime takes from the old one.
- **Secondary — transfer.** Verified solves on the added tasks, reported
  against the phase-1 closure baseline, plus library use on those tasks
  (used-rate and cross-task reuse of pre-switch abstractions).
- **Reported, not primary.** evals-to-detect (Rule B), FP% (0 by
  construction), and the Rule A diagnostic's firing times on both arms.

### 14.6 Null conditions

- **Void** (not null) if the null control ever reports a detection — under
  Rule B this can only happen if the harness leaks, so it is a harness bug
  and not a result.
- **Null** if the injecting arm's tax on the original pool is not
  distinguishable from the control's, or if transfer sits at the closure
  floor. Either would say the shift is free or the shift is worthless; both
  are worth reporting.

### 14.7 The second-novelty test — amended, with a prediction

§8 Stage 3 specifies novelty 2 as being "of a *different* class". Class 3 is
deferred until A3 exists, and class 2 has no repair mechanism and therefore
no `evals-to-recover` to compare. **Amendment:** novelty 2 is a **second
class-1 permutation, disjoint from the first** — drawn from primitives
novelty 1 did not move — fired at the first epoch where verified solves
return to the pre-switch level, or at a fixed fallback fraction of the
remaining budget (censored) if they never do. Ten seeds, paired within seed;
endpoint `evals-to-recover` for novelty 2 against novelty 1.

**Mechanism-level prediction: flat, not lower.** The repair operator is a
fixed procedure and does not learn from having repaired once. The search
space (same-signature classes) and the per-artifact cost are unchanged by
the first repair, so nothing in the arm's state should make the second
repair cheaper. The stopping rule's bar — strictly lower across ≥ 10 seeds
— should therefore be **expected to fail**, and "robustness, not
antifragility" is the likely honest verdict.

Two things could still compound, and both are cheap to log:

- **detection latency** — an arm that raises its polling rate after a break
  notices the second break sooner;
- **exposure** — how many artifacts the second permutation breaks, which a
  repaired model may make better or worse.

**Falsification.** If novelty 2's `evals-to-recover` is strictly lower
across ≥ 10 seeds, the flat prediction is wrong, and something in the arm's
state *does* carry over — which would be a finding about the mechanism
rather than a bug, and the more interesting result of the two.

### 14.8 Revised build order

1. **The second-novelty harness** — two injections per run, disjoint
   permutations, recovery-triggered second switch. It reuses the validated
   class-1 machinery, it is the strand's strongest available claim, and it
   does not depend on A3.
2. **The class-2 regime switch** — K = 10, Rule B, three arms. Cheap, but a
   transfer measurement; it should not carry the strand's headline.
3. **Class 3 stays deferred** until A3's evoker exists (§5.7).

### 14.9 Outcome (2026-12-09) — class 2 built and run

Item 2 of §14.8 was built and run ahead of item 1; the second-novelty
harness is still unbuilt. Because §14's feasibility numbers were computed
against the **frontier** subset while the frozen class-1 sweep actually ran on
**stage-1** (provenance note in
[`experiments/2026-12-08_owl_class1_1m/README.md`](experiments/2026-12-08_owl_class1_1m/README.md)),
both configurations were run, with distinct log prefixes so they cannot
collide: `owl2_` (frontier, pool 68) and `owl2s1_` (stage-1, pool 69).
1M candidate-evaluations × 5 seeds × 3 arms each. Frozen data:
[`experiments/2026-12-09_owl_class2_1m/`](experiments/2026-12-09_owl_class2_1m/).

**Gates passed in both configurations** (§14.6 would have made a failure
void, not null): 16 addable / regime 10 / 0 overlap on frontier and 12 / 10 /
0 on stage-1; closure baseline **0 of 10** in both (81,548 and 33,022 evals);
null control 444 and 392 checks, **0 detections**.

| | frontier (§14 config) | stage-1 (the powered one) |
|---|---|---|
| B5 — original / added | 0.80 ± 0.45 / 0.80 ± 0.45 | 10.20 ± 0.45 / 3.00 ± 0.00 |
| B5NULL — original / added | 0.60 ± 0.55 / 0.00 | 10.40 ± 1.14 / 0.00 |
| B5DET — original / added | 1.00 ± 0.71 / 0.80 ± 0.45 | 9.80 ± 0.84 / 3.80 ± 0.84 |
| tax B5 − NULL | +0.20 (p = 0.32) | **−0.20 (p = 0.68)** |
| tax B5DET − NULL | +0.40 (p = 0.10) | **−0.60 (p = 0.13)** |

- **The tax is null** in the powered configuration — §14.6's null condition,
  met. At 1M on stage-1 the point estimate is −0.2 to −0.6 solves out of 30.
- **Transfer is positive and small**: 3.0 (B5) to 3.8 (B5DET) of the 10 added
  tasks, against a closure baseline of 0 of 10. The pre-switch library does
  carry into a regime the agent had never seen.
- **The detector question §14.3 asked for is settled empirically.** Rule B
  detected in 5 of 5 runs with **0 false positives** (latencies 95, 95, 95,
  532, 2922 evals). Rule A fired in **5 of 5 runs of every arm including the
  null control**, at identical epochs (95, 151, 88, 99, 81) — the solve rate
  decays naturally in the budget tail, so a statistical detector fires on a
  world that never changed. Had §5.7's rule been pre-registered, this stage
  would have been void.
- **The frontier configuration is underpowered**, and that is its verdict: at
  1M the arms solve about one task per run, so the tax contrast is a
  difference of fractions of a solve.
- **Class 2 is a transfer measurement, not an adaptation test**, exactly as
  §4.3 and §14.1 predicted. It does not extend the class-1 result and does not
  carry the strand's headline; §14.8's item 1 is still the strongest
  available claim.
