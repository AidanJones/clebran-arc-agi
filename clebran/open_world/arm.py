"""The open-world arms: what happens when the world's rules change mid-run.

Five arms, one ladder:

============  =========================================================
arm           what it does when the world changes
============  =========================================================
``B5``        the incumbent: nothing. It never notices, so its stored
              solutions stay broken and its lineage keeps counting them
              as solved. The floor.
``B5DET``     notices (its detector re-runs a stored solution and sees it
              stop working) but has no model update: it un-solves the
              broken tasks and re-learns them from scratch. The cost of
              *reacting without understanding*.
``B5R``      notices and repairs its world model by **local** repair:
              each artifact is patched on its own, against its own
              witness. Nothing forces the patches to agree.
``B5C``      notices and infers a **joint context**: one global
              relabeling shared by every artifact, searched to explain
              all the evidence at once.
``B5NULL``   the validity control: the same schedule, the same detector,
              but the world does not change. It must produce no
              detections and no collapse.
============  =========================================================

The interesting comparison is B5R against B5C. Both are charged the same
currency and search the same space; they differ in whether the repaired
model has to be *coherent* (one context for everything) or merely locally
plausible (each artifact patched against its own witness).

The solve rate that matters is the **verified** one: for each task the
lineage claims to have solved, the stored solution is re-run on the
task's demonstration pairs and counted only if it still reproduces them.
Bookkeeping is not truth — under a changed world ``pop.solved`` stays set
while the program behind it is broken, so an arm that never notices would
otherwise look perfect. The verification runs on a separate evaluator and
never feeds back into the agent's decisions; it is measurement, not
behaviour.
"""
from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path

from ..fitness import Evaluator
from ..lineage import Lineage
from ..metrics.recovery import abstraction_stats
from ..dsl.interpreter import run_abstraction
from .adapt import Artifact, joint_context, local_repair
from .detect import ArrivalDetector, Detector, SolveRateDropDiagnostic
from .injection import (
    NullInjection,
    PermutationInjection,
    choose_permutation,
    name_to_group_map,
    probe_grids,
    restore_world,
)
from .metrics import owl_metrics, regime_metrics
from .regime import DEFAULT_K, RegimeInjection, choose_regime
from ..run_log import run_with_log

ARMS: dict[str, dict] = {
    # arm:      detect  mechanism   inject
    "B5":     dict(detect=False, mechanism=None,      inject=True),
    "B5DET":  dict(detect=True,  mechanism=None,      inject=True),
    "B5R":    dict(detect=True,  mechanism="repair",  inject=True),
    "B5C":    dict(detect=True,  mechanism="context", inject=True),
    "B5NULL": dict(detect=True,  mechanism=None,      inject=False),
}

# Injection class 2 — the task-stream regime switch (spec §14.4). There is
# no repair arm and no context arm: nothing is broken, so there is no
# binding to re-bind and no relabeling to infer. The only lever an agent
# has when the *distribution* changes is where it spends compute, so the
# detecting arm's response is to prioritise the newly-arrived tasks.
CLASS2_ARMS: dict[str, dict] = {
    "B5":     dict(detect=False, mechanism=None,       inject=True),
    "B5NULL": dict(detect=True,  mechanism=None,       inject=False),
    "B5DET":  dict(detect=True,  mechanism="reweight", inject=True),
}

LOG_DIR = Path("logs")


def _log_name(arm: str, seed: int, budget: int, novelty_class: int = 1) -> str:
    if budget % 1_000_000 == 0:
        suffix = f"{budget // 1_000_000}m"
    elif budget % 1_000 == 0:
        suffix = f"{budget // 1_000}k"
    else:
        suffix = str(budget)
    # Class-2 runs get their own prefix so they cannot overwrite the frozen
    # class-1 logs (the arms share names across the two classes).
    prefix = "owl2" if novelty_class == 2 else "owl"
    return f"{prefix}_{arm.lower()}_{suffix}_seed{seed}"


class _Log:
    """Minimal JSONL run log (the open-world arm does not need the
    checkpoint/resume machinery of the long-running arms yet)."""

    def __init__(self, name: str):
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        self.path = LOG_DIR / f"{name}.jsonl"
        self.path.write_text("")

    def write(self, record: dict) -> None:
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")

    def close(self) -> None:
        pass


def run_owl(
    arm: str = "B5C",
    seed: int = 1,
    budget: int = 1_000_000,
    pop_size: int = 100,
    run_name: str | None = None,
    lam_mdl: float = 1.05,
    p_fragment: float = 0.15,
    mine_every: int = 5,
    switch_lo: float = 0.35,
    switch_hi: float = 0.65,
    checks_per_epoch: int = 1,
    max_rounds: int = 4,
    subset: str | None = None,
    novelty_class: int = 1,
    regime_k: int = DEFAULT_K,
) -> dict:
    """Run one open-world arm for one seed. Returns the summary record.

    ``novelty_class`` selects the injection: 1 is the primitive-semantics
    permutation (arms in :data:`ARMS`), 2 is the task-stream regime switch
    (arms in :data:`CLASS2_ARMS`, spec §14).

    ``subset`` selects the task subset for this run: a bare name resolved
    under ``data/`` (e.g. ``"frontier_subset"``) or a path. ``None`` — the
    default — uses whatever ``CLEBRAN_SUBSET`` says, which is the **stage-1**
    subset when the variable is unset. When given, the variable is set for
    the duration of the run and restored afterwards, so a run can never
    silently disagree with the subset it was asked for.

    This argument used to be accepted and **ignored**, which is why the
    frozen class-1 sweep ran on stage-1 while describing itself as frontier
    (see ``STATUS.md`` §M and ``scripts/subset_provenance_audit.py``). Every
    run now records the subset it actually used, and its ``pool_size``, in
    the log's ``start`` record.

    The world's semantics are restored before the run starts and again when
    it ends, whatever happens. A permutation that is installed and never
    uninstalled leaks into the next run in the same process, and a sweep
    driver reuses its worker processes — so without this the second job in
    a worker would start with the previous job's permuted world, and its
    pre-switch phase would evolve programs against the wrong semantics.
    The arms must be paired to the evaluation, so the world has to be
    restored between runs.
    """
    prev_subset = os.environ.get("CLEBRAN_SUBSET")
    if subset is not None:
        os.environ["CLEBRAN_SUBSET"] = subset
    restore_world()
    try:
        return _run_owl(
            arm=arm, seed=seed, budget=budget, pop_size=pop_size,
            run_name=run_name, lam_mdl=lam_mdl, p_fragment=p_fragment,
            mine_every=mine_every, switch_lo=switch_lo, switch_hi=switch_hi,
            checks_per_epoch=checks_per_epoch, max_rounds=max_rounds,
            novelty_class=novelty_class, regime_k=regime_k,
        )
    finally:
        restore_world()
        if subset is not None:
            if prev_subset is None:
                os.environ.pop("CLEBRAN_SUBSET", None)
            else:
                os.environ["CLEBRAN_SUBSET"] = prev_subset


def _run_owl(
    arm: str = "B5C",
    seed: int = 1,
    budget: int = 1_000_000,
    pop_size: int = 100,
    run_name: str | None = None,
    lam_mdl: float = 1.05,
    p_fragment: float = 0.15,
    mine_every: int = 5,
    switch_lo: float = 0.35,
    switch_hi: float = 0.65,
    checks_per_epoch: int = 1,
    max_rounds: int = 4,
    novelty_class: int = 1,
    regime_k: int = DEFAULT_K,
) -> dict:
    """Run one open-world arm for one seed. Returns the summary record.

    The active subset comes from ``CLEBRAN_SUBSET``; :func:`run_owl` is the
    entry point that can set it for the duration of a run.
    """
    spec = (CLASS2_ARMS if novelty_class == 2 else ARMS)[arm]
    from ..baselines.common import subset_pool, subset_tasks
    from ..baselines.b0 import _budget_suffix  # noqa: F401 — naming parity
    from ..subset import active_subset_path

    tasks = subset_tasks()
    pool = subset_pool()
    name_to_group = name_to_group_map(pool)

    # --- the world, and the schedule on which it changes ---
    inj_rng = random.Random(seed * 7919 + 13)
    perm = choose_permutation(inj_rng, pool, probe_grids(tasks))
    injection = None
    if novelty_class == 1:
        injection = (
            PermutationInjection(perm) if spec["inject"] else NullInjection()
        )
    sched_rng = random.Random(seed * 104729 + 7)
    switch_at = int(budget * sched_rng.uniform(switch_lo, switch_hi))

    ev = Evaluator(lam_mdl=lam_mdl)           # the agent's budget
    meas_ev = Evaluator(lam_mdl=lam_mdl)      # measurement only, separate budget
    lin = Lineage(
        lineage_id=f"{arm.lower()}-s{seed}",
        pool=pool,
        tasks=tasks,
        seed=seed,
        pop_size=pop_size,
        evaluator=ev,
        p_fragment=p_fragment,
    )
    meas_ev.abstractions = lin.abstractions

    # The tasks the agent starts with. Everything else in ``lin.tasks``
    # after the switch is an arrival (class 2) — the original pool is what
    # the tax endpoint is measured on.
    original_ids = set(tasks)
    added_ids: set[str] = set()
    arrived_ids: list[str] = []
    if novelty_class == 2:
        regime_ids = choose_regime(tasks, pool, k=regime_k)
        injection = (
            RegimeInjection(regime_ids, lineage=lin) if spec["inject"]
            else NullInjection()
        )

    log = _Log(run_name or _log_name(arm, seed, budget, novelty_class))
    log.write({
        "event": "start", "arm": arm, "seed": seed, "budget": budget,
        "novelty_class": novelty_class,
        # Provenance: which subset this run actually used, and the pool size
        # that fingerprints it (stage-1 = 69, frontier = 68).
        "subset": active_subset_path().name,
        "pool_size": len(pool), "pop_size": pop_size,
        "detect": spec["detect"], "mechanism": spec["mechanism"],
        "inject": spec["inject"], "switch_at_evals": switch_at,
        "n_changed_primitives": len(injection.changed_names()),
        "n_added": len(getattr(injection, "task_ids", []) or []),
        "added": sorted(getattr(injection, "task_ids", []) or []),
    })

    if novelty_class == 2:
        # Rule B (spec §14.3): the agent notices that task ids it has never
        # worked on are in its pool. Free, and it cannot fire on the null.
        detector = ArrivalDetector(lin, known_ids=set(tasks), evaluator=ev)
    else:
        detector = Detector(lin, tasks, ev, checks_per_epoch=checks_per_epoch)
    # Rule A is reported, never acted on (spec §14.3, §14.5).
    rule_a = SolveRateDropDiagnostic()
    witnesses: dict[str, tuple] = {}       # abstraction name -> (grid, expected)
    switched = False
    adapted = False
    pre_verified: set[str] | None = None
    adapt_record: dict | None = None
    sched = random.Random(seed + 777)
    epoch = 0
    records: list[dict] = []
    prev_verified: set[str] = set()
    pre_new_solves: list[int] = []

    def probe_grid() -> tuple:
        solved = sorted(lin.solved_tasks())
        source = solved[0] if solved else sorted(lin.tasks)[0]
        return lin.tasks[source].train[0][0]

    def record_witnesses() -> None:
        """The agent's memory of what its abstractions compute.

        Recorded when an abstraction is acquired, so it reflects the world
        the abstraction was mined in. A witness computed after the switch
        describes the *new* world, which is exactly right: an abstraction
        mined after the change is not broken.
        """
        if novelty_class == 2:
            # No repair mechanism, so no witnesses are needed — and
            # recording them would spend the agent's budget on evidence it
            # never uses.
            return
        grid = probe_grid()
        for name, abstr in list(lin.abstractions.items()):
            if name in witnesses:
                continue
            if (len(abstr.params) != 1 or abstr.params[0] != "Grid"
                    or abstr.returns != "Grid"):
                continue
            out = run_abstraction(abstr, [grid], lin.abstractions)
            ev.evaluations += 1
            witnesses[name] = (grid, out)

    def build_artifacts() -> list[Artifact]:
        arts: list[Artifact] = []
        for name, abstr in lin.abstractions.items():
            w = witnesses.get(name)
            if w is None:
                continue
            arts.append(Artifact(kind="abstraction", key=name, abstr=abstr, probe=w))
        for tid in sorted(lin.pops):
            pop = lin.pops[tid]
            if not pop.solved or pop.solution is None:
                continue
            arts.append(Artifact(kind="solution", key=tid, prog=pop.solution.prog,
                                  task=tasks[tid]))
        return arts

    def install(repaired: list[Artifact]) -> None:
        for a in repaired:
            if a.kind == "abstraction":
                lin.abstractions[a.key] = a.abstr
            else:
                pop = lin.pops.get(a.key)
                if pop is not None and pop.solution is not None:
                    pop.solution.prog = a.prog

    def unsolve_broken() -> int:
        """Put back the tasks whose solutions do not reproduce their
        witness, so the lineage re-attempts them. Charged to the agent."""
        n = 0
        for tid in sorted(lin.pops):
            pop = lin.pops[tid]
            if not pop.solved or pop.solution is None:
                continue
            fit = ev.evaluate(pop.solution.prog, tasks[tid])
            if not fit.solved_all:
                pop.solved = False
                n += 1
        return n

    def do_switch() -> None:
        nonlocal switched, pre_verified
        # Measure the world *before* it changes: this is the pre-novelty
        # baseline the reaction measures are ratios against.
        before, _te = measure()
        switched = True
        pre_verified = set(before)
        injection.install()
        # The world's semantics changed: every cached fitness was computed
        # against the old world and is now meaningless. (The null control
        # changes nothing, so its cache is still valid — invalidating it
        # would only waste the control's budget.)
        if injection.changed_names():
            ev.invalidate_world()
            meas_ev.invalidate_world()
        # Measure the world *after* it changes but before any adaptation:
        # this is the collapse the agent has to notice.
        after, _te = measure()
        added_ids.update(t for t in lin.tasks if t not in original_ids)
        if pre_new_solves:
            rule_a.set_baseline(sum(pre_new_solves) / len(pre_new_solves))
        rec = {
            "event": "switch", "evals": ev.evaluations, "epoch": epoch,
            "kind": injection.label,
            "n_changed": len(injection.changed_names()),
            "changed": injection.changed_names(),
            "verified_before": len(before),
            "verified_after_switch": len(after),
            "verified_tasks_before": sorted(before),
            "solved_before": len(lin.solved_tasks()),
            "n_tasks": len(lin.tasks),
            "n_added": len(added_ids),
            "added": sorted(added_ids),
        }
        log.write(rec)
        records.append(rec)

    def do_detect(tid: str) -> None:
        nonlocal adapted, adapt_record, arrived_ids
        at_detection, _te = measure()
        rec = {"event": "detect", "evals": ev.evaluations, "epoch": epoch,
               "task": tid, "verified_at_detection": len(at_detection)}
        log.write(rec)
        records.append(rec)
        mechanism = spec["mechanism"]
        if novelty_class == 2:
            # Nothing is broken, so there is nothing to repair and nothing
            # to un-solve. The only response available to an agent whose
            # *distribution* changed is where it spends compute: the
            # pre-registered policy is that arrived tasks take the maximum
            # weight among the unsolved tasks (spec §14.4).
            arrived_ids = sorted(t for t in lin.tasks if t not in original_ids)
            adapt_record = {
                "event": "adapt", "evals": ev.evaluations, "epoch": epoch,
                "mechanism": "reweight",
                "policy": "arrived tasks take the max unsolved weight",
                "n_arrived": len(arrived_ids),
                "arrived": arrived_ids,
                "adapt_evals": 0,
            }
            log.write(adapt_record)
            records.append(adapt_record)
            adapted = True
            return
        if mechanism is not None:
            arts = build_artifacts()
            if mechanism == "repair":
                # The *strongest* local-repair baseline: abstractions are
                # patched first (a solution depends on the library it
                # calls), and each artifact is still patched against its
                # own witness, with no constraint tying the patches
                # together. Nothing here imposes global consistency —
                # that is exactly what the context arm adds.
                abstr_arts = [a for a in build_artifacts() if a.kind == "abstraction"]
                res_a = local_repair(abstr_arts, name_to_group, ev,
                                     lin.abstractions, max_rounds=max_rounds)
                install(res_a["artifacts"])
                sol_arts = [a for a in build_artifacts() if a.kind == "solution"]
                res_s = local_repair(sol_arts, name_to_group, ev,
                                     lin.abstractions, max_rounds=max_rounds)
                install(res_s["artifacts"])
                res = {
                    "n_restored": res_a["n_restored"] + res_s["n_restored"],
                    "n_artifacts": res_a["n_artifacts"] + res_s["n_artifacts"],
                    "evals": res_a["evals"] + res_s["evals"],
                    "n_abstractions_restored": res_a["n_restored"],
                    "n_solutions_restored": res_s["n_restored"],
                    "sigma": {},
                }
            else:
                arts = build_artifacts()
                res = joint_context(arts, name_to_group, ev, lin.abstractions,
                                    max_rounds=max_rounds)
                install(res["artifacts"])
            adapt_record = {
                "event": "adapt", "evals": ev.evaluations, "epoch": epoch,
                "mechanism": mechanism,
                "n_restored": res.get("n_restored", 0),
                "n_artifacts": res.get("n_artifacts", len(arts)),
                "adapt_evals": res.get("evals", 0),
                "sigma": res.get("sigma", {}),
                "n_abstractions_restored": res.get("n_abstractions_restored"),
                "n_solutions_restored": res.get("n_solutions_restored"),
            }
            log.write(adapt_record)
            records.append(adapt_record)
        n_unsolved = unsolve_broken()
        rec2 = {"event": "unsolve", "evals": ev.evaluations, "epoch": epoch,
                "n_unsolved": n_unsolved}
        log.write(rec2)
        records.append(rec2)
        adapted = True

    def measure(with_test_exact: bool = True) -> tuple[list[str], int]:
        """The ground-truth solve rate: which of the lineage's claimed
        solutions still reproduce their demonstration pairs.

        Runs on the measurement evaluator, so it never consumes the
        agent's budget and never feeds back into its decisions.
        """
        verified: list[str] = []
        n_te = 0
        for tid in sorted(lin.pops):
            pop = lin.pops[tid]
            if not pop.solved or pop.solution is None:
                continue
            fit = meas_ev.evaluate(pop.solution.prog, lin.tasks[tid])
            if fit.solved_all:
                verified.append(tid)
                if with_test_exact and meas_ev.test_exact(pop.solution.prog, lin.tasks[tid]):
                    n_te += 1
        return verified, n_te

    while ev.evaluations < budget:
        unsolved = [t for t in lin.tasks if not lin.pops[t].solved]
        if not unsolved:
            break
        w = lin.task_weights()
        if arrived_ids and spec["mechanism"] == "reweight":
            # The detecting arm's whole response (spec §14.4): arrived tasks
            # are scheduled at least as often as the most promising task the
            # agent already had.
            top = max(w.values()) if w else 0.15
            for t in arrived_ids:
                if t in w:
                    w[t] = top
        picks = sched.choices(
            unsolved, weights=[w.get(t, 0.15) for t in unsolved], k=len(unsolved)
        )
        for tid in picks:
            if ev.evaluations >= budget:
                break
            if not switched and ev.evaluations >= switch_at:
                do_switch()
            before = lin.pops[tid].solved
            lin.step_generation(tid)
            if lin.pops[tid].solved and not before:
                sol = lin.pops[tid].solution
                log.write({
                    "event": "solve", "task": tid, "epoch": epoch,
                    "evals": ev.evaluations, "len": sol.fit.length,
                    "phase": lin.pops[tid].solved_phase,
                    "test_exact": ev.test_exact(sol.prog, lin.tasks[tid]),
                    "program": sol.prog.to_json(),
                })
            # The agent polls its own stored solutions for a break. Polling
            # per generation (not per epoch) keeps the detection latency
            # inside the agent's control: every check costs one
            # candidate-evaluation, and the agent may spend as many as it
            # likes.
            #
            # Polling starts only *after* the switch, and that is load-
            # bearing rather than incidental. A check before the switch
            # would consume candidate-evaluations, which would shift every
            # later draw and give the detecting arms a *different* pre-
            # switch trajectory from the arms that do not detect. The arms
            # would then face different worlds, different broken programs
            # and different amounts of damage, and the comparison between
            # them would no longer be a comparison between adaptation
            # policies. With polling post-switch only, all five arms run a
            # bit-identical pre-switch phase from the same seed, so they
            # reach the switch with the *same* lineage, the same stored
            # programs and the same damage — and the only thing that
            # differs is what each arm does about it.
            if spec["detect"] and not adapted and switched:
                broke = detector.poll()
                if broke is not None:
                    do_detect(broke)
            if switched:
                # Fine-grained measurement after the world changed: the
                # collapse and the recovery can both happen inside a single
                # epoch, so the epoch boundary is too coarse to see them.
                v, _t = measure(with_test_exact=False)
                tick = {
                    "event": "tick", "epoch": epoch, "evals": ev.evaluations,
                    "verified": len(v),
                    "verified_tasks": v,
                    "verified_recognised": len(set(v) & (pre_verified or set())),
                    "verified_unrecognised": len(set(v) - (pre_verified or set())),
                    "verified_original": len(set(v) & original_ids),
                    "verified_added": len(set(v) - original_ids),
                    "claimed": len(lin.solved_tasks()),
                }
                log.write(tick)
                records.append(tick)
        if not switched and ev.evaluations >= switch_at:
            do_switch()
        if epoch % mine_every == 0:
            lin.mine_own_abstractions()
        record_witnesses()
        verified, n_te = measure()
        rec = {
            "event": "epoch", "epoch": epoch, "evals": ev.evaluations,
            "solved": len(lin.solved_tasks()),
            "verified": len(verified),
            "verified_tasks": verified,
            "verified_test_exact": n_te,
            "verified_original": len(set(verified) & original_ids),
            "verified_added": len(set(verified) - original_ids),
            "phase": "post" if switched else "pre",
        }
        if pre_verified is not None:
            vset = set(verified)
            rec["verified_recognised"] = len(vset & pre_verified)
            rec["verified_unrecognised"] = len(vset - pre_verified)
        log.write(rec)
        records.append(rec)

        # Rule A bookkeeping (spec §14.3): the pre-switch rate sets the
        # baseline, the post-switch epochs are tested against it, and a
        # firing is *logged only* — no arm ever acts on it.
        vset_now = set(verified)
        new_verified = len(vset_now - prev_verified)
        prev_verified = vset_now
        if not switched:
            pre_new_solves.append(new_verified)
        elif rule_a.update(epoch, new_verified):
            rule_a_rec = {"event": "rule_a", "epoch": epoch,
                          "evals": ev.evaluations}
            log.write(rule_a_rec)
            records.append(rule_a_rec)
        epoch += 1

    solved = lin.solved_tasks()
    verified, n_te = measure()
    metrics = (
        regime_metrics(records, detector.summary()) if novelty_class == 2
        else owl_metrics(records, detector.summary())
    )
    summary = {
        "event": "summary", "arm": arm, "seed": seed,
        "novelty_class": novelty_class,
        "evals": ev.evaluations, "budget": budget,
        "guard_refusals": ev.guard_refusals(),
        "solved": len(solved), "solved_tasks": sorted(solved),
        "verified": len(verified), "verified_tasks": verified,
        "verified_test_exact": n_te,
        "test_exact": n_te,
        "verified_original": len(set(verified) & original_ids),
        "verified_added": len(set(verified) - original_ids),
        "switched": switched,
        "switch_at_evals": switch_at,
        "adapted": adapted,
        "adapt": adapt_record,
        "detector": detector.summary(),
        "rule_a": rule_a.summary(),
        "owl": metrics,
        "n_changed_primitives": len(injection.changed_names()),
        "changed_primitives": injection.changed_names(),
        "n_added": len(added_ids),
        "added": sorted(added_ids),
        "abstraction_stats": abstraction_stats(lin),
        "primitive_usage": lin.primitive_usage(),
    }
    log.write(summary)
    log.close()
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="B5C",
                    choices=sorted(set(ARMS) | set(CLASS2_ARMS)))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--budget", type=int, default=1_000_000)
    ap.add_argument("--pop", type=int, default=100)
    ap.add_argument("--run-name", default=None)
    ap.add_argument("--novelty-class", type=int, default=1, choices=[1, 2])
    ap.add_argument("--regime-k", type=int, default=DEFAULT_K)
    ap.add_argument("--subset", default=None,
                    help="task subset for this run — a bare name resolved "
                         "under data/ (e.g. frontier_subset) or a path. "
                         "Omitted means the active subset from CLEBRAN_SUBSET, "
                         "which is stage-1 when that variable is unset")
    args = ap.parse_args()
    s = run_owl(arm=args.arm, seed=args.seed, budget=args.budget,
                pop_size=args.pop, run_name=args.run_name,
                novelty_class=args.novelty_class, regime_k=args.regime_k,
                subset=args.subset)
    print(json.dumps({k: v for k, v in s.items()
                      if k not in ("primitive_usage", "changed_primitives")},
                     indent=2, default=str))


if __name__ == "__main__":
    run_with_log("open_world-arm", main)
