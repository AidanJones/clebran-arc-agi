"""Change detection: the agent noticing that its own solutions stopped working.

The agent receives no signal when the world changes. What it has is its
memory: the programs it solved tasks with, and the outputs those
programs produced. The cheapest honest detector therefore *re-runs* a
stored solution on the task's demonstration inputs and checks it still
reproduces the outputs it produced before. A mismatch is direct evidence
that the world changed — not a heuristic, not a proxy.

Two properties matter for the honesty of the experiment:

* **The cost of noticing is charged to the agent.** Each check goes
  through the evaluator, so it consumes a candidate-evaluation — the
  rig's compute unit. The agent cannot detect novelty for free, and the
  "evals-to-detect" endpoint is measured in the same currency as
  everything else.
* **Detection is not the claim.** On this substrate a stored program
  that stops reproducing its own witness is strong evidence, so
  detection is nearly free (spec §6.4). It is reported as a sanity
  check and a ceiling; the primary endpoints are in
  :mod:`clebran.open_world.metrics`.

The null-injection control arm (the schedule fires, nothing changes)
uses this same detector and must produce **no** detections. If it does,
the harness is invalid rather than null (spec §4.6).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..dsl.program import Program


@dataclass
class Detector:
    """Re-verifies the lineage's stored solutions, round-robin."""

    lineage: object
    tasks: dict
    evaluator: object
    checks_per_epoch: int = 1
    _cursor: int = 0
    _checked: list[str] = field(default_factory=list)
    n_checks: int = 0
    n_checks_failed: int = 0
    detected_at_evals: int | None = None
    detected_task: str | None = None

    # ---------- the agent's stored solutions ----------

    def solved_ids(self) -> list[str]:
        """Task ids the lineage believes it has solved."""
        pops = getattr(self.lineage, "pops", {})
        return sorted(t for t, p in pops.items() if p.solved and p.solution is not None)

    def solution_for(self, tid: str) -> Program | None:
        pop = self.lineage.pops.get(tid)
        if pop is None or not pop.solved or pop.solution is None:
            return None
        return pop.solution.prog

    # ---------- the check ----------

    def verify(self, tid: str) -> bool:
        """Re-run the stored solution for ``tid``. True if it still solves.

        Costs one candidate-evaluation (the evaluator counts it). The
        evaluator's cache is keyed on the world version, so a check after
        the switch cannot return a stale pre-switch fitness.
        """
        prog = self.solution_for(tid)
        task = self.tasks.get(tid)
        if prog is None or task is None:
            return True
        fit = self.evaluator.evaluate(prog, task)
        self.n_checks += 1
        if tid not in self._checked:
            self._checked.append(tid)
        if not fit.solved_all:
            self.n_checks_failed += 1
            return False
        return True

    def poll(self) -> str | None:
        """Check up to ``checks_per_epoch`` stored solutions.

        Returns the task id whose solution broke (the detection), or None.
        Checks are round-robin over the solved tasks, so the agent learns
        of the change at a rate it pays for.
        """
        ids = self.solved_ids()
        if not ids:
            return None
        for _ in range(self.checks_per_epoch):
            tid = ids[self._cursor % len(ids)]
            self._cursor += 1
            if not self.verify(tid):
                if self.detected_at_evals is None:
                    self.detected_at_evals = self.evaluator.evaluations
                    self.detected_task = tid
                return tid
        return None

    # ---------- reporting ----------

    def break_rate(self) -> float:
        """Fraction of checks that reported a break.

        In an arm where the world changed, a break is a *true* positive.
        In the null arm it is a false positive. Which one it is depends
        on the arm, so this module reports the raw rate and the metrics
        layer decides.
        """
        if not self.n_checks:
            return 0.0
        return self.n_checks_failed / self.n_checks

    def summary(self) -> dict:
        return {
            "n_checks": self.n_checks,
            "n_checks_failed": self.n_checks_failed,
            "break_rate": self.break_rate(),
            "detected_at_evals": self.detected_at_evals,
            "detected_task": self.detected_task,
        }


@dataclass
class ArrivalDetector:
    """Class 2's detector (spec §14.3, Rule B): new task ids have appeared.

    Class 1's detector re-runs a stored solution and finds it broken. Under
    a regime switch nothing breaks — the agent's programs still do what they
    did — so there is no witness to re-run. What the agent can observe is
    its own task stream: task ids it has never worked on are now in its
    pool. That is direct evidence from the agent's own inputs, not a
    schedule tell (spec §4.6 forbids *telling* the agent a change occurred;
    it does not forbid the agent looking at its own tasks).

    Two properties follow, and both are why this rule is pre-registered
    over the statistical alternative:

    * **It cannot fire on the null control.** No tasks arrive there, so the
      false-positive rate is zero by construction and gate G4 is
      satisfiable rather than a gamble.
    * **It costs nothing.** Unlike a witness re-run it consumes no
      candidate-evaluations, so it cannot perturb the shared pre-switch
      trajectory. Detection is therefore near-trivial here — which is why
      detection is *not* the endpoint for class 2 (spec §6.4, §14.5).
    """

    lineage: object
    known_ids: set[str] = field(default_factory=set)
    evaluator: object | None = None
    n_checks: int = 0
    n_arrivals_seen: int = 0
    detected_at_evals: int | None = None
    detected_task: str | None = None

    def poll(self) -> str | None:
        """Look at the agent's own task list. Returns a new task id, or None."""
        self.n_checks += 1
        tasks = getattr(self.lineage, "tasks", {})
        new = sorted(t for t in tasks if t not in self.known_ids)
        if not new:
            return None
        self.n_arrivals_seen += len(new)
        if self.detected_at_evals is None:
            self.detected_at_evals = (
                self.evaluator.evaluations if self.evaluator is not None else 0
            )
            self.detected_task = new[0]
        return new[0]

    def summary(self) -> dict:
        return {
            "kind": "arrival",
            "n_checks": self.n_checks,
            "n_arrivals_seen": self.n_arrivals_seen,
            "detected_at_evals": self.detected_at_evals,
            "detected_task": self.detected_task,
        }


@dataclass
class SolveRateDropDiagnostic:
    """Rule A, reported but never acted on (spec §14.3, §14.5).

    §5.7 names class 2's detector as "a drop in solve rate against
    expectation". This is that rule, fixed *before* any class-2 run so its
    parameters are not tuned on the data: over a window of ``window``
    epochs, if the agent's new verified solves fall below ``delta`` times
    its pre-switch rate, the diagnostic fires.

    It is deliberately **not** the detector. The solve rate decays naturally
    in the budget tail, so this rule is expected to fire on the null control
    too — which is the whole reason Rule B was pre-registered instead. Its
    firing times on both arms are reported as a measurement of that
    false-positive problem, not as a detection result.
    """

    window: int = 3
    delta: float = 0.5
    baseline: float | None = None
    fired_at_epoch: int | None = None
    _recent: list[int] = field(default_factory=list)

    def set_baseline(self, mean_new_solves_per_epoch: float) -> None:
        """The pre-switch rate this rule compares against."""
        self.baseline = mean_new_solves_per_epoch * self.window

    def update(self, epoch: int, new_solves: int) -> bool:
        """Feed one epoch's new verified solves. True if it fires now.

        A baseline of zero (nothing was solved before the switch) disables
        the rule: there is no rate to fall below, and a rule that fires on
        "0 < 0.5 * 0" would be an artefact rather than a detection.
        """
        self._recent.append(new_solves)
        if len(self._recent) > self.window:
            self._recent.pop(0)
        if not self.baseline or self.fired_at_epoch is not None:
            return False
        if len(self._recent) < self.window:
            return False
        if sum(self._recent) < self.delta * self.baseline:
            self.fired_at_epoch = epoch
            return True
        return False

    def summary(self) -> dict:
        return {
            "kind": "solve_rate_drop",
            "window": self.window,
            "delta": self.delta,
            "baseline": self.baseline,
            "fired_at_epoch": self.fired_at_epoch,
        }
