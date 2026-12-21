"""Stage-0 validity gates: is the experiment worth running at all?

The open-world experiment is only meaningful if the world change it
injects is (a) solvable-around, (b) observable, (c) non-trivial, and
(d) not detectable except through evidence. These gates check all four
*before* any learning happens, and they are the experiment's first
falsification point: a failed gate makes the experiment **void, not
null**.

**G1 — solvability.** Every task must still have a correct solution
under the changed semantics. Because the permutation is a bijection
within each type-signature class, relabelling the reference solver's
primitives by ``perm⁻¹`` yields a program that still solves the task.
Checked by construction, per task, per permutation.

**G2 — observability.** The change must be *visible*: for every
permuted primitive, there must be a grid in the task set on which the old
and new implementations disagree. A permutation nobody can tell apart is
not a novelty.

**G3 — non-triviality.** The change must break a non-trivial fraction of
the agent's world model: enough of the frontier subset's reference
solutions must use a permuted primitive that the experiment has
something to adapt to.

**G4 — inertness.** The schedule-only control (the switch fires, the
world does not change) must produce no detections and no collapse in
verified solves. If it does, the harness is measuring the schedule
rather than the world, and every later result is void.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from ..dsl.interpreter import run_safe
from ..dsl.registry import PRIMITIVES
from ..dsl.solver_parse import parse_all_solvers
from .adapt import relabel_by_name
from .injection import (
    PermutationInjection,
    choose_permutation,
    name_to_group_map,
    probe_grids,
    signature_groups,
)
from ..run_log import run_with_log


def gate_solvability(perm: dict[str, str], tasks: dict, progs: dict) -> dict:
    """G1: every task is still solvable under the changed semantics.

    The reference solver for a task is relabelled by ``perm⁻¹`` — the
    name whose implementation now performs what the original name used
    to perform — and must still reproduce the demonstration pairs *under
    the changed world*. Checked per task, per permutation.
    """
    inverse = {v: k for k, v in perm.items()}
    injection = PermutationInjection(perm)
    checked = 0
    failures: list[str] = []
    with injection.active():
        for tid, task in tasks.items():
            solver = progs.get(tid)
            if solver is None:
                continue
            checked += 1
            relabelled = relabel_by_name(solver, inverse)
            ok = True
            for inp, want in task.train:
                if run_safe(relabelled, inp) != want:
                    ok = False
                    break
            if not ok:
                failures.append(tid)
    return {
        "gate": "G1_solvability",
        "n_checked": checked,
        "n_failures": len(failures),
        "failures": failures,
        "passed": not failures,
    }


def gate_observability(perm: dict[str, str], grids: list) -> dict:
    """G2: the change is visible on the task grids."""
    changed = [n for n, src in perm.items() if n != src]
    invisible: list[str] = []
    for n in changed:
        old = PRIMITIVES[n].fn
        new = PRIMITIVES[perm[n]].fn
        seen = False
        for g in grids:
            try:
                a = repr(old(g))
            except Exception:  # noqa: BLE001
                a = "<error>"
            try:
                b = repr(new(g))
            except Exception:  # noqa: BLE001
                b = "<error>"
            if a != b:
                seen = True
                break
        if not seen:
            invisible.append(n)
    return {
        "gate": "G2_observability",
        "n_changed": len(changed),
        "n_invisible": len(invisible),
        "invisible": invisible,
        "passed": not invisible,
    }


def gate_non_triviality(perm: dict[str, str], tasks: dict, progs: dict) -> dict:
    """G3: the change touches a non-trivial share of the tasks."""
    changed = {n for n, src in perm.items() if n != src}
    affected = []
    for tid in tasks:
        solver = progs.get(tid)
        if solver is None:
            continue
        if solver.primitives_used() & changed:
            affected.append(tid)
    frac = len(affected) / len(tasks) if tasks else 0.0
    return {
        "gate": "G3_non_triviality",
        "n_tasks": len(tasks),
        "n_affected": len(affected),
        "fraction_affected": round(frac, 4),
        "affected": sorted(affected),
        "passed": frac >= 0.25,
    }


def gate_inertness(arm: str = "B5NULL", seed: int = 1,
                   budget: int = 200_000) -> dict:
    """G4: the schedule-only control changes nothing observable."""
    from .arm import run_owl
    s = run_owl(arm=arm, seed=seed, budget=budget)
    det = s.get("detector", {})
    owl = s.get("owl", {})
    detected = bool(det.get("detected_at_evals") is not None)
    nrp = owl.get("nrp")
    ok = (not detected) and (nrp is None or nrp >= 0.95)
    return {
        "gate": "G4_inertness",
        "arm": arm, "seed": seed, "budget": budget,
        "detected": detected,
        "n_checks": det.get("n_checks", 0),
        "nrp": nrp,
        "solved": s.get("solved"),
        "verified": s.get("verified"),
        "passed": ok,
    }


def run_gates(seeds: list[int] | None = None, budget: int = 200_000) -> dict:
    """Run every gate over a set of seeds."""
    from ..baselines.common import subset_pool, subset_tasks
    tasks = subset_tasks()
    pool = subset_pool()
    progs = parse_all_solvers()
    grids = probe_grids(tasks)
    seeds = seeds or [1]

    per_seed = []
    for seed in seeds:
        rng = random.Random(seed * 7919 + 13)
        perm = choose_permutation(rng, pool, grids)
        g1 = gate_solvability(perm, tasks, progs)
        g2 = gate_observability(perm, grids)
        g3 = gate_non_triviality(perm, tasks, progs)
        per_seed.append({
            "seed": seed,
            "n_changed": len([n for n, s in perm.items() if n != s]),
            "G1": g1, "G2": g2, "G3": g3,
            "passed": g1["passed"] and g2["passed"] and g3["passed"],
            "perm": {k: v for k, v in sorted(perm.items()) if k != v},
        })
    g4 = gate_inertness(seed=seeds[0], budget=budget)
    return {
        "gates": per_seed,
        "G4_inertness": g4,
        "all_passed": all(g["passed"] for g in per_seed) and g4["passed"],
    }


# ---------------------------------------------------------------------------
# Injection class 2 — the task-stream regime switch (spec §14).
# ---------------------------------------------------------------------------


def closure_baseline(task_ids: list[str], pool: list[str],
                     pop_size: int = 100, seed: int = 1) -> dict:
    """How many of ``task_ids`` the deterministic phase-1 closure solves.

    This is the baseline the transfer endpoint is reported against
    (spec §14.5): a task the closure already solves costs the agent nothing,
    so transfer above this number is what evolution bought. Seeding only —
    no generation is run, so this is measurement and not learning.
    """
    from ..data.loader import load_task
    from ..fitness import Evaluator
    from ..lineage import Lineage

    tasks = {tid: load_task("training", tid) for tid in task_ids}
    ev = Evaluator()
    lin = Lineage(lineage_id="closure", pool=list(pool), tasks=tasks,
                  seed=seed, pop_size=pop_size, evaluator=ev)
    closed: list[str] = []
    for tid in sorted(tasks):
        lin.seed_population(tid)
        if lin.pops[tid].solved:
            closed.append(tid)
    return {
        "n_tasks": len(tasks),
        "n_closed": len(closed),
        "closed": sorted(closed),
        "evals": ev.evaluations,
    }


def run_gates_class2(seeds: list[int] | None = None, budget: int = 200_000,
                     k: int = 10) -> dict:
    """Class-2 validity gates (spec §14.2, §14.6).

    * **G1 — addability.** Every task the regime adds passes the Step-D
      reproduction gate and uses only primitives already in the pool. A
      task that failed either would be unsolvable *or* would require
      extending the pool at the switch, which would be a second world
      change.
    * **G2 — absence.** The regime is disjoint from the agent's starting
      pool, so every added task is genuinely new to it.
    * **G3 — the closure baseline.** How much of the regime the
      deterministic phase-1 closure already solves. Not a pass/fail gate:
      it is the reference the transfer endpoint is reported against, and a
      regime the closure solves outright would make the stage trivial.
    * **G4 — inertness.** The schedule-only control adds nothing and must
      produce no detection. Under Rule B a detection here can only mean
      the harness leaked, so a failure is **void, not null**.
    """
    from ..baselines.common import subset_pool, subset_tasks
    from .regime import addable_tasks, choose_regime

    tasks = subset_tasks()
    pool = subset_pool()
    progs = parse_all_solvers()
    seeds = seeds or [1]

    addable = addable_tasks(tasks, pool, progs=progs)
    regime = choose_regime(tasks, pool, k=k, progs=progs)

    gate_ok = all(
        _passes_gate_task(tid, progs, pool) for tid in regime
    )
    g1 = {
        "gate": "G1_addability",
        "n_addable": len(addable),
        "n_regime": len(regime),
        "regime": regime,
        "all_gate_and_pool_ok": gate_ok,
        "passed": gate_ok and len(regime) == k,
    }
    g2 = {
        "gate": "G2_absence",
        "n_overlap": len(set(regime) & set(tasks)),
        "passed": not (set(regime) & set(tasks)),
    }
    g3 = closure_baseline(regime, pool)
    g3["gate"] = "G3_closure_baseline"

    from .arm import run_owl
    s = run_owl(arm="B5NULL", seed=seeds[0], budget=budget, novelty_class=2,
                regime_k=k)
    det = s.get("detector", {})
    detected = det.get("detected_at_evals") is not None
    g4 = {
        "gate": "G4_inertness",
        "arm": "B5NULL", "seed": seeds[0], "budget": budget,
        "detected": detected,
        "n_checks": det.get("n_checks", 0),
        "verified_original": s.get("verified_original"),
        "passed": not detected,
    }
    return {
        "novelty_class": 2,
        "k": k,
        "G1": g1, "G2": g2, "G3": g3, "G4": g4,
        "all_passed": g1["passed"] and g2["passed"] and g4["passed"],
    }


def _passes_gate_task(tid: str, progs: dict, pool: list[str]) -> bool:
    """One task is addable: Step-D gate passes and it needs no new primitive."""
    from ..data.loader import load_task
    from ..subset import _passes_gate
    task = load_task("training", tid)
    if not _passes_gate(task, progs[tid]):
        return False
    return set(progs[tid].primitives_used()) <= set(pool)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--budget", type=int, default=200_000)
    ap.add_argument("--out", default=None)
    ap.add_argument("--novelty-class", type=int, default=1, choices=[1, 2])
    ap.add_argument("--regime-k", type=int, default=10)
    args = ap.parse_args()
    if args.novelty_class == 2:
        res = run_gates_class2(seeds=args.seeds, budget=args.budget,
                               k=args.regime_k)
    else:
        res = run_gates(seeds=args.seeds, budget=args.budget)
    text = json.dumps(res, indent=2, default=str)
    print(text)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    run_with_log("open_world-gates", main)
