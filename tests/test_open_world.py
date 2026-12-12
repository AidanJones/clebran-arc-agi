"""The open-world machinery: injection, detection, and the two adaptations.

These tests pin the properties the experiment's validity rests on. If any
of them breaks, the experiment measures something other than what it
claims, so they are written as assertions about *mechanism* rather than
about numbers.

* **The injection is a well-typed bijection** within each type-signature
  class, so every task stays solvable (the reference solver relabelled by
  ``perm⁻¹`` still works). A task that became unsolvable would measure
  solvability, not adaptation.
* **The injection is observable and reversible.** A permutation nobody can
  distinguish is not a novelty; and the original semantics must come back
  exactly when the injection is uninstalled.
* **The detector is evidence-based.** It fires when a stored solution
  stops reproducing its witness, and stays silent when nothing changed.
* **Repair and context differ in what they guarantee.** Local repair
  patches each artifact against its own witness; joint context infers one
  global relabeling that explains every artifact at once.
* **The evaluator's cache cannot survive a world change.** A cached
  fitness computed against the old world would silently mask the change.

Run with:  uv run python -m pytest tests/test_open_world.py
"""
from __future__ import annotations

import random

import pytest

from clebran.dsl.interpreter import run_safe
from clebran.dsl.program import Program
from clebran.dsl.registry import PRIMITIVES
from clebran.dsl.solver_parse import parse_all_solvers
from clebran.fitness import Evaluator
from clebran.open_world.adapt import (
    Artifact,
    joint_context,
    local_repair,
    primitive_positions,
    relabel_at,
    relabel_by_name,
)
from clebran.open_world.detect import Detector
from clebran.open_world.injection import (
    NullInjection,
    PermutationInjection,
    behavioral_classes,
    choose_permutation,
    name_to_group_map,
    probe_grids,
    signature_groups,
)

POOL = ["rot90", "rot180", "rot270", "tophalf", "bottomhalf", "trim", "compress"]


def _grid():
    return ((1, 2, 3), (4, 5, 6), (7, 8, 9))


def test_signature_groups_partition_the_pool():
    groups = signature_groups(POOL)
    members = [m for v in groups.values() for m in v]
    assert sorted(members) == sorted(POOL)
    # every member of a group shares a signature
    for key, ms in groups.items():
        for m in ms:
            sig = PRIMITIVES[m]
            assert (sig.params, sig.returns) == key


def test_permutation_is_a_bijection_within_signature_classes():
    groups = signature_groups(POOL)
    perm = choose_permutation(random.Random(1), POOL, [_grid()])
    for key, members in groups.items():
        targets = [perm[m] for m in members]
        assert sorted(targets) == sorted(members), "permutation must stay inside its class"
    # a name never maps outside its own signature class
    for m, src in perm.items():
        assert PRIMITIVES[m].params == PRIMITIVES[src].params
        assert PRIMITIVES[m].returns == PRIMITIVES[src].returns


def test_injection_changes_behaviour_and_restores_it():
    perm = {"rot90": "rot180", "rot180": "rot90"}
    inj = PermutationInjection(perm)
    prog = Program.from_json(
        '[[["prim", "rot90"], [["in", null]]]]'
    )
    before = run_safe(prog, _grid())
    with inj.active():
        during = run_safe(prog, _grid())
    after = run_safe(prog, _grid())
    assert during != before, "the injected semantics must change what the program does"
    assert after == before, "uninstalling must restore the original semantics exactly"


def test_null_injection_changes_nothing():
    inj = NullInjection()
    prog = Program.from_json('[[["prim", "rot90"], [["in", null]]]]')
    before = run_safe(prog, _grid())
    with inj.active():
        assert run_safe(prog, _grid()) == before
    assert inj.changed_names() == []


def test_injection_keeps_tasks_solvable():
    """G1: the reference solver, relabelled by perm^-1, still solves."""
    from clebran.baselines.common import subset_tasks
    tasks = subset_tasks()
    progs = parse_all_solvers()
    pool = sorted({p for t in tasks for p in progs[t].primitives_used()})
    perm = choose_permutation(random.Random(7), pool, probe_grids(tasks))
    inverse = {v: k for k, v in perm.items()}
    inj = PermutationInjection(perm)
    with inj.active():
        for tid, task in tasks.items():
            relabelled = relabel_by_name(progs[tid], inverse)
            for inp, want in task.train:
                assert run_safe(relabelled, inp) == want, f"{tid} became unsolvable"


def test_behavioural_classes_group_indistinguishable_members():
    # a 1x1 grid is invariant under every rotation, so rot90/rot180/rot270
    # are indistinguishable on it and must land in the same class.
    classes = behavioral_classes(["rot90", "rot180", "rot270"], [((1,),)])
    assert classes["rot90"] == classes["rot180"] == classes["rot270"]
    # on an asymmetric grid they are distinguishable
    classes = behavioral_classes(["rot90", "rot180", "rot270"], [_grid()])
    assert len({classes[m] for m in classes}) == 3


def test_detector_fires_only_on_a_broken_solution():
    from clebran.baselines.common import subset_tasks
    tasks = subset_tasks()
    task = tasks[sorted(tasks)[0]]
    prog = Program.from_json('[[["prim", "trim"], [["in", null]]]]')

    class FakePop:
        solved = True
        solution = None

    class FakeLineage:
        def __init__(self):
            self.pops = {task.task_id: FakePop()}
            self.pops[task.task_id].solution = type("S", (), {"prog": prog})()

    lin = FakeLineage()
    ev = Evaluator()
    det = Detector(lin, tasks, ev)
    # the solution does not solve the task, so the detector reports a break
    assert det.verify(task.task_id) is False
    assert det.n_checks == 1


def test_detector_stays_silent_when_nothing_changed():
    from clebran.baselines.common import subset_tasks
    from clebran.dsl.solver_parse import parse_all_solvers
    tasks = subset_tasks()
    progs = parse_all_solvers()
    tid = sorted(tasks)[0]
    prog = progs[tid]

    class FakePop:
        solved = True
        solution = None

    class FakeLineage:
        def __init__(self):
            self.pops = {tid: FakePop()}
            self.pops[tid].solution = type("S", (), {"prog": prog})()

    lin = FakeLineage()
    ev = Evaluator()
    det = Detector(lin, tasks, ev)
    assert det.verify(tid) is True
    assert det.n_checks_failed == 0
    assert det.break_rate() == 0.0


def test_evaluator_cache_does_not_survive_a_world_change():
    """A cached fitness from the old world must not be returned after the
    world changes — that would mask the change entirely."""
    from clebran.baselines.common import subset_tasks
    tasks = subset_tasks()
    tid = sorted(tasks)[0]
    task = tasks[tid]
    prog = parse_all_solvers()[tid]
    ev = Evaluator()
    first = ev.evaluate(prog, task)
    assert first.solved_all
    ev.invalidate_world()
    # a different program that is not a solver must not hit the cache
    other = Program.from_json('[[["prim", "trim"], [["in", null]]]]')
    second = ev.evaluate(other, task)
    assert not second.solved_all


def test_relabel_by_name_rewrites_every_occurrence():
    prog = Program.from_json(
        '[[["prim", "rot90"], [["in", null]]],'
        ' [["prim", "trim"], [["reg", 0]]]]'
    )
    out = relabel_by_name(prog, {"rot90": "rot180"})
    assert "rot180" in out.to_json()
    assert "rot90" not in out.to_json()


def test_primitive_positions_finds_heads_and_primitive_args():
    prog = Program.from_json(
        '[[["prim", "compose"], [["in", null], ["prim", "rot90"]]]]'
    )
    positions = primitive_positions(prog)
    names = sorted(n for _i, n, _h in positions)
    assert names == ["compose", "rot90"]
    heads = [h for _i, _n, h in positions]
    assert heads.count(True) == 1


def test_local_repair_restores_a_relabelled_program():
    """A program whose primitive was permuted can be repaired against its
    own witness."""
    from clebran.baselines.common import subset_tasks
    tasks = subset_tasks()
    tid = sorted(tasks)[0]
    task = tasks[tid]
    solver = parse_all_solvers()[tid]
    positions = primitive_positions(solver)
    name = positions[0][1]
    group = name_to_group_map(sorted(PRIMITIVES))[name]
    other = [g for g in group if g != name][0]

    # break it: relabel the program so it uses a different primitive
    broken = relabel_at(solver, positions[0], other)
    ev = Evaluator()
    art = Artifact(kind="solution", key=tid, prog=broken, task=task)
    res = local_repair([art], name_to_group_map(sorted(PRIMITIVES)), ev, {})
    assert res["n_restored"] == 1
    restored = res["artifacts"][0]
    assert restored.prog is not None
    # The repair must be *baked into* the returned program: a label that
    # is merely recorded but not applied is a repair that never happened.
    assert ev.evaluate(restored.prog, task).solved_all, (
        "the returned artifact must actually solve the task"
    )
    assert restored.label == {}


def test_joint_context_finds_a_global_relabeling():
    """Two artifacts that disagree locally are fixed by one shared context."""
    from clebran.baselines.common import subset_tasks
    tasks = subset_tasks()
    tid = sorted(tasks)[0]
    task = tasks[tid]
    solver = parse_all_solvers()[tid]
    positions = primitive_positions(solver)
    name = positions[0][1]
    group = name_to_group_map(sorted(PRIMITIVES))[name]
    other = [g for g in group if g != name][0]

    broken = relabel_at(solver, positions[0], other)
    ev = Evaluator()
    art = Artifact(kind="solution", key=tid, prog=broken, task=task)
    res = joint_context([art], name_to_group_map(sorted(PRIMITIVES)), ev, {})
    assert res["n_restored"] == 1
    assert res["sigma"], "the context arm must infer a relabeling"


def test_a_run_restores_the_worlds_semantics(tmp_path, monkeypatch):
    """A run must not leave the world changed for the next one.

    The interpreter dispatches through a module-level registry, so an
    installed permutation that is never uninstalled *leaks into the next run
    in the same process*. A sweep driver reuses its worker processes, so the
    second job in a worker would start with the previous job's permuted
    world and evolve its pre-switch programs against the wrong semantics.
    The experiment would then compare different worlds rather than
    different adaptation policies.
    """
    from clebran.dsl import interpreter as interp
    from clebran.dsl import registry
    from clebran.open_world import arm as arm_mod

    monkeypatch.setattr(arm_mod, "LOG_DIR", tmp_path)
    before = interp.PRIMITIVES

    arm_mod.run_owl(arm="B5C", seed=5, budget=8000,
                    run_name="test_leak_5")

    assert interp.PRIMITIVES is before, (
        "the run left a permuted registry installed: the next run in this "
        "process would start in the wrong world")
    # and the canonical semantics are actually back, not a look-alike
    assert interp.PRIMITIVES is registry.PRIMITIVES


def test_arms_share_an_identical_pre_switch_state(tmp_path, monkeypatch):
    """Every arm must face the same damage, or the comparison is void.

    A check of the agent's stored solutions costs a candidate-evaluation.
    If an arm polled *before* the switch, that evaluation would shift every
    later draw, and the arms would reach the switch with different lineages,
    different stored programs and different amounts of damage — the
    comparison between them would then be a comparison between *worlds*
    rather than between adaptation policies.

    This pins the property: with the same seed, every arm runs a
    bit-identical pre-switch phase, and the switch lands at the same
    evaluation with the same verified task set.
    """
    import json

    from clebran.open_world import arm as arm_mod

    monkeypatch.setattr(arm_mod, "LOG_DIR", tmp_path)

    def pre_switch(arm_name: str, seed: int = 3, budget: int = 8000) -> dict:
        summary = arm_mod.run_owl(arm=arm_name, seed=seed, budget=budget,
                                  run_name=f"test_{arm_name}_{seed}")
        path = tmp_path / f"test_{arm_name}_{seed}.jsonl"
        recs = [json.loads(line) for line in
                path.read_text(encoding="utf-8").splitlines() if line.strip()]
        switch = next(r for r in recs if r["event"] == "switch")
        solves = [(r["task"], r["program"]) for r in recs
                  if r["event"] == "solve" and r["evals"] < switch["evals"]]
        return {"switch": switch, "solves": solves, "summary": summary}

    reference = pre_switch("B5")
    for arm_name in ("B5DET", "B5R", "B5C", "B5NULL"):
        other = pre_switch(arm_name)
        assert other["switch"]["evals"] == reference["switch"]["evals"], (
            f"{arm_name} reached the switch at a different evaluation than "
            "B5: the arms did not share a pre-switch trajectory")
        assert (other["switch"]["verified_tasks_before"]
                == reference["switch"]["verified_tasks_before"]), (
            f"{arm_name} reached the switch with a different verified task "
            "set than B5")
        assert other["solves"] == reference["solves"], (
            f"{arm_name} solved different tasks, or different programs for "
            "them, before the switch")


# ---------------------------------------------------------------------------
# Injection class 2 — the task-stream regime switch (spec §14).
# ---------------------------------------------------------------------------


def test_regime_is_deterministic_addable_and_absent(monkeypatch):
    """The regime is frozen, solvable in-pool, and new to the agent."""
    monkeypatch.setenv("CLEBRAN_SUBSET", "frontier_subset")
    from clebran.baselines.common import subset_pool, subset_tasks
    from clebran.open_world.regime import choose_regime

    tasks = subset_tasks()
    pool = subset_pool()
    first = choose_regime(tasks, pool, k=10)
    second = choose_regime(tasks, pool, k=10)

    assert first == second, "the regime must be deterministic"
    assert len(first) == 10
    assert not (set(first) & set(tasks)), (
        "a regime task the agent already had is not a novelty")
    progs = parse_all_solvers()
    for tid in first:
        assert set(progs[tid].primitives_used()) <= set(pool), (
            f"{tid} needs a primitive outside the pool: adding it would be a "
            "second, unannounced world change")


def test_regime_injection_adds_real_tasks_and_changes_no_primitive(monkeypatch):
    monkeypatch.setenv("CLEBRAN_SUBSET", "frontier_subset")
    from clebran.baselines.common import subset_pool, subset_tasks
    from clebran.lineage import Lineage
    from clebran.open_world.regime import RegimeInjection, choose_regime

    tasks = subset_tasks()
    pool = subset_pool()
    lin = Lineage(lineage_id="t", pool=pool, tasks=tasks, seed=1,
                  pop_size=10, evaluator=Evaluator())
    ids = choose_regime(tasks, pool, k=10)
    inj = RegimeInjection(ids, lineage=lin)

    assert inj.changed_names() == [], (
        "class 2 changes no primitive, so no cached fitness may be retired")
    before = set(lin.tasks)
    inj.install()
    assert set(lin.tasks) - before == set(ids)
    assert not (set(ids) & lin.aux_task_ids), (
        "arrived tasks must count as real tasks, or they vanish from the "
        "solve rate and from the scheduler's accounting")


def test_arrival_detector_fires_only_on_a_new_task():
    """Rule B: new task ids in the agent's own pool, and nothing else."""
    from clebran.open_world.detect import ArrivalDetector

    class FakeLineage:
        def __init__(self):
            self.tasks = {"a": None, "b": None}

    lin = FakeLineage()
    det = ArrivalDetector(lin, known_ids={"a", "b"})
    assert det.poll() is None, "no arrival, no detection"
    lin.tasks["c"] = None
    assert det.poll() == "c"
    assert det.detected_task == "c"
    assert det.summary()["n_arrivals_seen"] == 1


def test_solve_rate_drop_diagnostic_fires_once_below_the_bar():
    """Rule A is a diagnostic: it fires on a drop, and only once."""
    from clebran.open_world.detect import SolveRateDropDiagnostic

    steady = SolveRateDropDiagnostic(window=3, delta=0.5)
    steady.set_baseline(2.0)          # 2 new solves/epoch -> 6 per window
    for epoch in range(3):
        assert steady.update(epoch, 2) is False
    assert steady.fired_at_epoch is None

    dropping = SolveRateDropDiagnostic(window=3, delta=0.5)
    dropping.set_baseline(2.0)
    dropping.update(0, 1)
    dropping.update(1, 0)
    assert dropping.update(2, 0) is True, "1 < 0.5 * 6 must fire"
    assert dropping.fired_at_epoch == 2
    assert dropping.update(3, 0) is False, "the diagnostic fires once"


def test_class2_null_arm_never_detects(tmp_path, monkeypatch):
    """G4 for class 2: no tasks arrive, so nothing may be detected."""
    monkeypatch.setenv("CLEBRAN_SUBSET", "frontier_subset")
    from clebran.open_world import arm as arm_mod

    monkeypatch.setattr(arm_mod, "LOG_DIR", tmp_path)
    s = arm_mod.run_owl(arm="B5NULL", seed=2, budget=8000, novelty_class=2,
                        run_name="test_c2_null")

    assert s["n_added"] == 0
    assert s["detector"]["detected_at_evals"] is None
    assert s["owl"]["detected"] is False
    assert s["owl"]["false_positive"] is False


def test_class2_switch_adds_the_whole_regime(tmp_path, monkeypatch):
    monkeypatch.setenv("CLEBRAN_SUBSET", "frontier_subset")
    from clebran.open_world import arm as arm_mod

    monkeypatch.setattr(arm_mod, "LOG_DIR", tmp_path)
    s = arm_mod.run_owl(arm="B5", seed=2, budget=8000, novelty_class=2,
                        run_name="test_c2_b5")

    assert s["n_added"] == 10
    assert s["verified_added"] <= 10


def test_class2_solving_an_added_task_does_not_crash(tmp_path, monkeypatch):
    """A solve on an *arrived* task must not index the start-of-run dict.

    The first class-2 sweep lost 8 of its 10 injecting runs to a KeyError
    here: the solve-event logger and the verifier still indexed the task
    dict captured when the run began, which by definition has no entry for
    a task that arrived at the switch. The null arm was unaffected, which is
    what made it look like a lineage problem rather than a plumbing one.
    """
    monkeypatch.setenv("CLEBRAN_SUBSET", "frontier_subset")
    from clebran.lineage import Lineage
    from clebran.open_world import arm as arm_mod

    monkeypatch.setattr(arm_mod, "LOG_DIR", tmp_path)
    real_step = Lineage.step_generation
    prog = Program.from_json('[[["prim", "trim"], [["in", null]]]]')

    def fake_step(self, tid):
        real_step(self, tid)
        if not hasattr(self, "_initial_ids"):
            self._initial_ids = set(self.tasks)
        if tid not in self._initial_ids and not self.pops[tid].solved:
            pop = self.pops[tid]
            pop.solved = True
            pop.solution = type("S", (), {
                "prog": prog,
                "fit": type("F", (), {
                    "length": 1, "solved_all": False, "solved_frac": 0.0,
                    "key": (0.0, 0.0),
                })(),
            })()

    monkeypatch.setattr(Lineage, "step_generation", fake_step)
    summary = arm_mod.run_owl(arm="B5", seed=2, budget=8000, novelty_class=2,
                              run_name="test_c2_solve_added")

    assert summary["n_added"] == 10
    assert summary["switched"] is True


def test_class2_arms_share_an_identical_pre_switch_state(tmp_path, monkeypatch):
    """The paired-design rule applies to class 2 exactly as to class 1.

    Rule B costs no candidate-evaluations, so it cannot perturb the shared
    pre-switch trajectory the way class 1's witness re-run could — but the
    property is pinned anyway, because the whole comparison rests on it.
    """
    import json

    monkeypatch.setenv("CLEBRAN_SUBSET", "frontier_subset")
    from clebran.open_world import arm as arm_mod

    monkeypatch.setattr(arm_mod, "LOG_DIR", tmp_path)

    def pre_switch(arm_name: str, seed: int = 3, budget: int = 8000) -> dict:
        summary = arm_mod.run_owl(arm=arm_name, seed=seed, budget=budget,
                                  novelty_class=2,
                                  run_name=f"test_c2_{arm_name}_{seed}")
        path = tmp_path / f"test_c2_{arm_name}_{seed}.jsonl"
        recs = [json.loads(line) for line in
                path.read_text(encoding="utf-8").splitlines() if line.strip()]
        switch = next(r for r in recs if r["event"] == "switch")
        solves = [(r["task"], r["program"]) for r in recs
                  if r["event"] == "solve" and r["evals"] < switch["evals"]]
        return {"switch": switch, "solves": solves, "summary": summary}

    reference = pre_switch("B5")
    for arm_name in ("B5NULL", "B5DET"):
        other = pre_switch(arm_name)
        assert other["switch"]["evals"] == reference["switch"]["evals"], (
            f"{arm_name} reached the switch at a different evaluation than B5")
        assert (other["switch"]["verified_tasks_before"]
                == reference["switch"]["verified_tasks_before"]), (
            f"{arm_name} reached the switch with a different verified set")
        assert other["solves"] == reference["solves"], (
            f"{arm_name} solved different tasks, or different programs, "
            "before the switch")


def test_subset_argument_selects_the_subset_and_is_restored(tmp_path, monkeypatch):
    """``subset=`` must actually select the substrate, and must not leak.

    It used to be accepted and **ignored**, which is why the frozen class-1
    sweep ran on stage-1 while describing itself as frontier (``STATUS.md``
    §M). The run also has to restore the environment it was given, or a
    sweep worker would carry one job's subset into the next.
    """
    import json
    import os

    monkeypatch.delenv("CLEBRAN_SUBSET", raising=False)
    from clebran.open_world import arm as arm_mod

    monkeypatch.setattr(arm_mod, "LOG_DIR", tmp_path)

    def start_record(name: str) -> dict:
        path = tmp_path / f"{name}.jsonl"
        return json.loads(path.read_text(encoding="utf-8").splitlines()[0])

    arm_mod.run_owl(arm="B5NULL", seed=1, budget=2000,
                    run_name="test_subset_default")
    default = start_record("test_subset_default")

    arm_mod.run_owl(arm="B5NULL", seed=1, budget=2000,
                    subset="random15_subset", run_name="test_subset_arg")
    chosen = start_record("test_subset_arg")

    assert default["subset"] == "stage1_subset.json"
    assert chosen["subset"] == "random15_subset.json"
    assert chosen["pool_size"] != default["pool_size"], (
        "subset= must change the substrate, not just the label")
    assert "CLEBRAN_SUBSET" not in os.environ, (
        "the run must restore the environment it was given")
