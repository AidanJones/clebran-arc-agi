"""Open-world metrics: SAIL-ON's measures, on the repo's compute unit.

SAIL-ON's evaluation regime (Pinto et al. 2022) separates what an
open-world agent does into two families, and this module instantiates
both on the clebran rig's own units.

**Detection measures** — was the change noticed, and how soon?

* ``IDN`` — instances to detect novelty → *candidate-evaluations* from the
  switch to the first correct detection.
* ``CDT`` — percentage of correctly detected trials → did this run detect
  the change at all.
* ``FP%`` — trials with at least one false positive → the null-injection
  arm supplies the floor; a detection in an arm where nothing changed is
  a false positive.

**Reaction measures** — did the agent cope?

* ``NRP`` — novelty reaction performance → asymptotic post-novelty solve
  rate ÷ mean pre-novelty solve rate.
* ``ANRP`` — asymptotic novelty reaction performance.
* ``OTPI`` — overall task performance improvement → the area under the
  post-switch solve-rate curve against the summed areas of agent and
  baseline.

**Repo-native endpoints** — the things this rig can express better than
a generic OWL metric:

* ``evals_to_detect`` — the repo-native form of IDN.
* ``evals_to_recover`` — candidate-evaluations from the switch until the
  verified solve rate is back to ≥ 90 % of its pre-switch value.
* ``adaptation_tax`` — the candidate-evaluations spent between the switch
  and recovery, plus the evaluations the adaptation itself consumed.
* the **recognition-conditional split**: recovery for the tasks the agent
  had solved before the switch (it recognised the situation) against the
  tasks it had not (it did not). The claim under test is that
  adaptation cost is a *function of recognition*, not a constant of the
  learner.

The solve rate used throughout is the **verified** one: for each task the
lineage claims to have solved, the stored solution is re-run on the
task's demonstration pairs and counted only if it still reproduces them.
Bookkeeping is not truth — under a changed world the lineage's
``pop.solved`` flags stay set while the programs behind them are broken,
so an arm that never notices would otherwise look perfect. The
verification is *measurement*, not agent behaviour: it runs on a separate
evaluator and never feeds back into the agent's decisions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Sequence

RECOVER_THRESHOLD = 0.9


@dataclass
class OwlMetrics:
    """The open-world measurements for one run."""

    # detection
    detected: bool = False
    evals_to_detect: int | None = None
    detect_epoch: int | None = None
    n_checks: int = 0
    n_breaks_reported: int = 0
    false_positive: bool = False

    # reaction
    pre_solved: int = 0
    post_solved: int = 0
    collapsed_to: int | None = None
    nrp: float | None = None
    anrp: float | None = None
    otpi: float | None = None

    # repo-native
    evals_to_recover: int | None = None
    adaptation_tax: int | None = None
    n_adapt_evals: int = 0
    n_restored: int = 0
    n_artifacts: int = 0
    mechanism: str | None = None
    n_unsolved: int = 0

    # recognition-conditional
    n_recognised: int = 0
    recognised_recovered: int = 0
    recognised_fraction_recovered: float | None = None
    recognised_evals_to_recover: int | None = None
    n_unrecognised: int = 0
    unrecognised_solved_after: int = 0
    unrecognised_evals_to_first_solve: int | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _area(curve: Sequence[tuple[int, float]]) -> float:
    if len(curve) < 2:
        return 0.0
    total = 0.0
    for (x0, y0), (x1, y1) in zip(curve, curve[1:]):
        total += (x1 - x0) * (y0 + y1) / 2.0
    return total


def owl_metrics(records: Sequence[dict], detector: dict | None = None) -> dict:
    """Compute the open-world metrics from a run's JSONL records."""
    m = OwlMetrics()
    epochs: list[dict] = []
    ticks: list[dict] = []
    switch_evals: int | None = None
    switch_rec: dict | None = None
    detect_rec: dict | None = None
    pre_verified: set[str] = set()
    post_curve: list[tuple[int, float]] = []
    adapt_evals = 0

    for rec in records:
        ev = rec.get("event")
        if ev == "switch":
            switch_evals = rec.get("evals")
            switch_rec = rec
            pre_verified = set(rec.get("verified_tasks_before", []))
        elif ev == "detect":
            detect_rec = rec
        elif ev == "adapt":
            adapt_evals += rec.get("adapt_evals", 0)
            m.n_restored = rec.get("n_restored", 0)
            m.n_artifacts = rec.get("n_artifacts", 0)
            m.mechanism = rec.get("mechanism")
        elif ev == "unsolve":
            m.n_unsolved = rec.get("n_unsolved", 0)
        elif ev == "epoch":
            epochs.append(rec)
        elif ev == "tick":
            ticks.append(rec)

    # The post-switch curve is sampled per generation once the world has
    # changed (the collapse and the recovery can both happen inside one
    # epoch), and per epoch before it.
    post_points = [r for r in ticks
                   if switch_evals is not None and r.get("evals", 0) >= switch_evals]
    if not post_points:
        post_points = [r for r in epochs
                       if switch_evals is not None and r.get("evals", 0) >= switch_evals]

    # ---- detection ----
    m.detected = detect_rec is not None
    if detect_rec is not None and switch_evals is not None:
        m.evals_to_detect = detect_rec.get("evals", 0) - switch_evals
        m.detect_epoch = detect_rec.get("epoch")
    if detector:
        m.n_checks = detector.get("n_checks", 0)
        m.n_breaks_reported = detector.get("n_checks_failed", 0)
    # A detection in a run where nothing changed is a false positive.
    m.false_positive = bool(m.detected and switch_rec is not None
                             and switch_rec.get("kind") == "null")

    # ---- reaction ----
    if switch_rec is not None:
        m.pre_solved = switch_rec.get("verified_before", 0)
        m.collapsed_to = switch_rec.get("verified_after_switch")
    if post_points:
        m.post_solved = post_points[-1].get("verified", 0)
        post_curve = [(r.get("evals", 0), float(r.get("verified", 0)))
                      for r in post_points]
        if m.pre_solved:
            m.nrp = m.post_solved / m.pre_solved
            tail = [r.get("verified", 0) for r in post_points[-3:]]
            m.anrp = (sum(tail) / len(tail)) / m.pre_solved
            base = [(r.get("evals", 0), float(m.pre_solved)) for r in post_points]
            agent_area = _area(post_curve)
            base_area = _area(base)
            if agent_area + base_area:
                m.otpi = agent_area / (agent_area + base_area)

    # ---- repo-native ----
    if switch_evals is not None and m.pre_solved:
        for r in post_points:
            if r.get("verified", 0) >= RECOVER_THRESHOLD * m.pre_solved:
                m.evals_to_recover = r.get("evals", 0) - switch_evals
                break
    m.n_adapt_evals = adapt_evals
    if m.evals_to_recover is not None:
        m.adaptation_tax = m.evals_to_recover + adapt_evals

    # ---- recognition-conditional split ----
    m.n_recognised = len(pre_verified)
    m.n_unrecognised = (switch_rec.get("n_tasks", 0) if switch_rec else 0) - m.n_recognised
    if post_points:
        final = set(post_points[-1].get("verified_tasks", []))
        m.recognised_recovered = len(pre_verified & final)
        m.recognised_fraction_recovered = (
            m.recognised_recovered / m.n_recognised if m.n_recognised else None
        )
        m.unrecognised_solved_after = len(final - pre_verified)
        for r in post_points:
            if (m.n_recognised
                    and r.get("verified_recognised", 0) >= RECOVER_THRESHOLD * m.n_recognised):
                m.recognised_evals_to_recover = r.get("evals", 0) - switch_evals
                break
        for r in post_points:
            if r.get("verified_unrecognised", 0) > 0:
                m.unrecognised_evals_to_first_solve = r.get("evals", 0) - switch_evals
                break

    return m.to_dict()


def regime_metrics(records: Sequence[dict], detector: dict | None = None) -> dict:
    """Class-2 endpoints (spec §14.5): the tax and the transfer.

    Nothing breaks under a regime switch, so ``evals_to_recover`` and
    ``adaptation_tax`` — class 1's endpoints — are undefined. What the two
    arms can be compared on is:

    * **the tax** — verified solves on the *original* pool at equal total
      budget. This is the compute the new regime takes from the old one,
      and it is the only contrast in which the injecting arm and the null
      control face a comparable world.
    * **transfer** — verified solves on the *added* tasks, reported against
      the phase-1 closure baseline (measured in the gates, not here).

    Detection is reported but is not an endpoint: under Rule B it is free
    and near-trivial (spec §14.3).
    """
    switch_rec: dict | None = None
    detect_rec: dict | None = None
    rule_a_rec: dict | None = None
    post_points: list[dict] = []

    for rec in records:
        ev = rec.get("event")
        if ev == "switch":
            switch_rec = rec
        elif ev == "detect":
            detect_rec = rec
        elif ev == "rule_a":
            rule_a_rec = rec
        elif ev in ("tick", "epoch"):
            if switch_rec is not None and rec.get("evals", 0) >= switch_rec.get("evals", 0):
                post_points.append(rec)

    out: dict = {
        "kind": "regime",
        "detected": detect_rec is not None,
        "evals_to_detect": None,
        "false_positive": False,
        "n_added": 0,
        "added": [],
        "pre_verified_original": 0,
        "verified_original": None,
        "verified_added": None,
        "added_solved": [],
        "transfer_fraction": None,
        "rule_a_fired_epoch": None,
        "rule_a_fired_evals": None,
        "n_checks": (detector or {}).get("n_checks", 0),
    }

    if switch_rec is not None:
        out["n_added"] = switch_rec.get("n_added", 0)
        out["added"] = sorted(switch_rec.get("added", []))
        out["pre_verified_original"] = switch_rec.get("verified_before", 0)
        out["false_positive"] = bool(
            detect_rec is not None and switch_rec.get("kind") == "null"
        )
        if detect_rec is not None:
            out["evals_to_detect"] = detect_rec.get("evals", 0) - switch_rec.get("evals", 0)

    if post_points:
        final = post_points[-1]
        out["verified_original"] = final.get("verified_original")
        out["verified_added"] = final.get("verified_added")
        added_ids = set(out["added"])
        out["added_solved"] = sorted(
            t for t in final.get("verified_tasks", []) if t in added_ids
        )
        if out["n_added"]:
            out["transfer_fraction"] = len(out["added_solved"]) / out["n_added"]

    if rule_a_rec is not None:
        out["rule_a_fired_epoch"] = rule_a_rec.get("epoch")
        out["rule_a_fired_evals"] = rule_a_rec.get("evals")

    return out
