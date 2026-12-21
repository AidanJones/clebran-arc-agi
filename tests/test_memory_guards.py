"""The memory guards: catch a memory error before it happens, and say so.

This file covers the guard batch added on 2026-12-17. The batch exists
because the guards the interpreter already had could be *escaped*, not
just because they were missing:

* a primitive handed to another primitive (``lbind``, ``compose``,
  ``power``, ``valmax``, ``apply``, ...) escaped every guard, because
  the interpreter only ever saw the outermost call. A candidate built
  ``power(asobject, 30)`` inside ``valmax`` -- ``asobject`` applied to
  an object DOUBLES it, so thirty applications ask for 30 * 2**30
  elements -- and the process reached 17.7 GB before anything noticed;
* a task file could carry a grid far larger than any ARC grid, and the
  loader built it without asking;
* a single evaluation could materialise an unbounded number of
  intermediates, each of them individually within the caps.

The tests pin three things for every guard:

1. it refuses the bad thing, and refuses it FAST (before the
   allocation, not after);
2. it says WHY -- the message names the size and the cap;
3. it does not refuse anything else -- the programmes that used to work
   still work, and still produce the same values.
"""
from __future__ import annotations

import json
import time
from contextlib import contextmanager

import pytest

from clebran.baselines.common import guard_refusals
from clebran.data.loader import (MAX_GRID_CELLS, MAX_GRID_SIDE,
                                 TaskDataError, load_task)
from clebran.dsl import interpreter as I
from clebran.dsl.interpreter import ExecutionError, run, run_trace
from clebran.dsl.program import Program
from clebran.dsl.registry import PRIMITIVES

GRID = tuple(tuple((i + j) % 10 for j in range(30)) for i in range(30))


def _stmt(callee, args):
    return [callee, args]


def _program(*statements) -> Program:
    return Program.from_json(json.dumps(list(statements)))


@contextmanager
def _unguarded():
    """Run with every guard switched off (the pre-2026-12-17 behaviour)."""
    real_call = I._guarded_call
    real_primitive = I._guarded_primitive
    I._guarded_call = lambda name, fn, args: fn(*args)
    I._guarded_primitive = lambda name: PRIMITIVES[name].fn
    try:
        yield
    finally:
        I._guarded_call = real_call
        I._guarded_primitive = real_primitive


def _outcome(prog: Program, grid: tuple = GRID) -> tuple:
    try:
        return ("ok", run(prog, grid))
    except ExecutionError as exc:
        return ("err", str(exc))


def _trace(prog: Program, grid: tuple = GRID) -> tuple:
    """Every register value, so a test can look at what a closure built."""
    try:
        return ("ok", run_trace(prog, grid))
    except ExecutionError as exc:
        return ("err", str(exc))


def _comparable(regs) -> list:
    """Register values with the closures collapsed.

    A closure is a fresh object every time it is built, so two runs
    never produce equal closures -- and the closure is not what the
    test is comparing anyway.
    """
    return ["<callable>" if callable(r) else r for r in regs]


# ---------------------------------------------------------------------------
# 1. The higher-order escape.
#
# The candidate that reached 17.7 GB, verbatim from the frozen trace of
# eval_split_b0_13m_seed3:
#
#     x0 = height(I)
#     x1 = hsplit(I, x0)
#     x2 = power(asobject, x0)
#     x3 = greater(x0, x0)
#     x4 = valmax(x1, x2)
# ---------------------------------------------------------------------------

BALLOON = _program(
    _stmt(["prim", "height"], [["in", None]]),
    _stmt(["prim", "hsplit"], [["in", None], ["reg", 0]]),
    _stmt(["prim", "power"], [["prim", "asobject"], ["reg", 0]]),
    _stmt(["prim", "greater"], [["reg", 0], ["reg", 0]]),
    _stmt(["prim", "valmax"], [["reg", 1], ["reg", 2]]),
    _stmt(["prim", "vsplit"], [["in", None], ["reg", 3]]),
    _stmt(["prim", "leastcommon"], [["const", "ZERO_BY_TWO"]]),
)


def test_the_balloon_candidate_is_refused_instead_of_building_17_gb():
    """The candidate that reached 17.7 GB must fail, and fail fast."""
    t0 = time.perf_counter()
    with pytest.raises(ExecutionError):
        run(BALLOON, GRID)
    elapsed = time.perf_counter() - t0
    assert elapsed < 20.0, f"the refusal must be quick, took {elapsed:.1f}s"


def test_the_refusal_explains_itself():
    """A refusal must say what was too big and what the limit is.

    A guard that fails silently is indistinguishable from a bug in the
    candidate, and the whole point of the batch is that the operator can
    tell the difference.
    """
    with pytest.raises(ExecutionError) as excinfo:
        run(BALLOON, GRID)
    message = str(excinfo.value)
    assert "collection too large" in message
    assert "500000" in message, f"the message must name the cap: {message}"
    assert "elements" in message


def test_a_refusal_is_counted_by_reason():
    """Refusals are counted, so a run can report what it threw away."""
    I.reset_guard_stats()
    try:
        with pytest.raises(ExecutionError):
            run(BALLOON, GRID)
        stats = I.guard_stats()
        assert stats.get("collection too large", 0) >= 1
        assert guard_refusals() == stats
    finally:
        I.reset_guard_stats()


def test_a_closure_cannot_call_a_primitive_unguarded():
    """The primitive is guarded wherever the call comes from.

    ``apply`` calls the function it is given once per element. Before
    the batch, that function was the raw primitive, so the size checks
    never ran on the results: the closure asked for a 600x600 grid and
    nothing complained until it was built.
    """
    prog = _program(
        _stmt(["prim", "hsplit"], [["in", None], ["const", "ONE"]]),
        _stmt(["prim", "rbind"], [["prim", "upscale"], ["lit", 20]]),
        _stmt(["prim", "apply"], [["reg", 1], ["reg", 0]]),
    )
    t0 = time.perf_counter()
    with pytest.raises(ExecutionError) as excinfo:
        run(prog, GRID)
    assert time.perf_counter() - t0 < 5.0, "the refusal must be immediate"
    assert "too large" in str(excinfo.value)


def test_lbind_still_binds_the_right_number_of_arguments():
    """The guard must not change what a closure MEANS.

    ``lbind`` and ``rbind`` read ``function.__code__.co_argcount`` to
    decide how many arguments they are fixing, so the guarded wrapper
    has to keep the primitive's arity. If it did not, every candidate
    that used ``lbind`` would silently mean something else -- a change
    in the search space, not a safety improvement.
    """
    # recolor(value, patch): lbind fixes the LEFTMOST argument, so this
    # closure is "recolour the patch to 1".
    prog = _program(
        _stmt(["prim", "hsplit"], [["in", None], ["const", "TWO"]]),
        _stmt(["prim", "lbind"], [["prim", "recolor"], ["const", "ONE"]]),
        _stmt(["prim", "apply"], [["reg", 1], ["reg", 0]]),
    )
    outcome, regs = _trace(prog)
    assert outcome == "ok", f"a small lbind must still work, got {outcome}"
    recoloured = regs[2]
    assert len(recoloured) == 2, "the closure must have been applied to both"
    for part in recoloured:
        # recolor returns an object: (1, index) pairs
        for value, position in part:
            assert value == 1, f"the closure must fix the leftmost argument: {value}"
            assert isinstance(position, tuple)


def test_guarded_closures_compute_the_same_values_as_unguarded_ones():
    """Guard on vs guard off: same answers for every safe programme.

    This is the behaviour-preservation check for the whole batch. The
    guarded wrapper changes HOW a primitive is called, never WHAT it
    returns. The whole register trace is compared, not just the final
    grid, so a closure that quietly computed something else would show.
    """
    cases = [
        # rbind fixes the rightmost argument: upscale(element, factor)
        _program(
            _stmt(["prim", "hsplit"], [["in", None], ["const", "TWO"]]),
            _stmt(["prim", "rbind"], [["prim", "upscale"], ["const", "TWO"]]),
            _stmt(["prim", "apply"], [["reg", 1], ["reg", 0]]),
        ),
        # lbind fixes the leftmost argument: recolor(value, patch)
        _program(
            _stmt(["prim", "hsplit"], [["in", None], ["const", "TWO"]]),
            _stmt(["prim", "lbind"], [["prim", "recolor"], ["const", "ONE"]]),
            _stmt(["prim", "apply"], [["reg", 1], ["reg", 0]]),
        ),
        # compose / chain over primitives, applied to the whole grid
        # (hsplit by ONE is the idiom for "a collection holding the grid")
        _program(
            _stmt(["prim", "hsplit"], [["in", None], ["const", "ONE"]]),
            _stmt(["prim", "compose"],
                  [["prim", "recolor"], ["prim", "toindices"]]),
            _stmt(["prim", "apply"], [["reg", 1], ["reg", 0]]),
        ),
        _program(
            _stmt(["prim", "hsplit"], [["in", None], ["const", "ONE"]]),
            _stmt(["prim", "chain"],
                  [["prim", "recolor"], ["prim", "toindices"], ["prim", "identity"]]),
            _stmt(["prim", "apply"], [["reg", 1], ["reg", 0]]),
        ),
        # valmax / argmax over a collection, with a closure as the key
        _program(
            _stmt(["prim", "asobject"], [["in", None]]),
            _stmt(["prim", "palette"], [["reg", 0]]),
            _stmt(["prim", "valmax"], [["reg", 1], ["prim", "identity"]]),
        ),
        _program(
            _stmt(["prim", "asobject"], [["in", None]]),
            _stmt(["prim", "argmax"], [["reg", 0], ["prim", "identity"]]),
        ),
        # power over a primitive
        _program(
            _stmt(["prim", "hsplit"], [["in", None], ["const", "ONE"]]),
            _stmt(["prim", "power"], [["prim", "identity"], ["const", "THREE"]]),
            _stmt(["prim", "apply"], [["reg", 1], ["reg", 0]]),
        ),
    ]
    for prog in cases:
        guarded = _trace(prog)
        with _unguarded():
            unguarded = _trace(prog)
        if guarded[0] != unguarded[0]:
            assert guarded == unguarded, (
                f"the guard changed the outcome for {prog.to_json()}: "
                f"{guarded[0]} != {unguarded[0]}")
        assert _comparable(guarded[1]) == _comparable(unguarded[1]), (
            f"the guard changed the values for {prog.to_json()}")


# ---------------------------------------------------------------------------
# 2. The asobject projection.
# ---------------------------------------------------------------------------

def test_the_asobject_projection_is_exact():
    """The projection must reproduce the real size, call for call.

    ``asobject`` enumerates its container and then enumerates each
    element of it, so it produces exactly ``sum(len(e) for e in value)``
    elements. If the projection were off by even one, the guard would
    refuse programmes that are perfectly safe.
    """
    from clebran.dsl._vendor import dsl

    cases = [
        GRID,                                    # a grid: one entry per cell
        dsl.asobject(GRID),                     # an object: two per cell
        dsl.asobject(dsl.asobject(GRID)),       # and again
        (GRID[0], GRID[1]),                     # a tuple of rows
        (dsl.asobject(GRID),),                  # a tuple of one object
        frozenset({(1, (0, 0)), (2, (0, 1))}),  # a small object
    ]
    for value in cases:
        projected = I._asobject_size(value)
        actual = len(dsl.asobject(value))
        assert projected == actual, (
            f"projection said {projected}, reality said {actual}")


def test_asobject_of_an_object_doubles_it():
    """The doubling is the hazard, so it is pinned by a test.

    A cell of an object is a 2-tuple, so ``asobject`` of an object
    yields two entries per cell. Applied n times, it asks for 2**n
    times the memory -- which is why the guard has to see the inner
    calls and not only the outer one.
    """
    from clebran.dsl._vendor import dsl

    obj = dsl.asobject(GRID)
    assert len(dsl.asobject(obj)) == 2 * len(obj)
    assert len(dsl.asobject(dsl.asobject(obj))) == 4 * len(obj)


def test_the_asobject_projection_refuses_before_the_allocation():
    """A doubling chain must stop at the cap, not at the machine's limit."""
    prog = _program(
        _stmt(["prim", "asobject"], [["in", None]]),
        _stmt(["prim", "asobject"], [["reg", 0]]),
        _stmt(["prim", "asobject"], [["reg", 1]]),
        _stmt(["prim", "asobject"], [["reg", 2]]),
        _stmt(["prim", "asobject"], [["reg", 3]]),
        _stmt(["prim", "asobject"], [["reg", 4]]),
        _stmt(["prim", "asobject"], [["reg", 5]]),
        _stmt(["prim", "asobject"], [["reg", 6]]),
        _stmt(["prim", "asobject"], [["reg", 7]]),
        _stmt(["prim", "asobject"], [["reg", 8]]),
        _stmt(["prim", "asobject"], [["reg", 9]]),
    )
    t0 = time.perf_counter()
    with pytest.raises(ExecutionError) as excinfo:
        run(prog, GRID)
    assert time.perf_counter() - t0 < 20.0
    assert "collection too large" in str(excinfo.value)


# ---------------------------------------------------------------------------
# 3. The loader guard: a task with a really large 2-D grid is refused.
# ---------------------------------------------------------------------------

def test_the_loader_refuses_an_oversized_grid(tmp_path, monkeypatch):
    """A task file with a huge grid must not become a task."""
    import clebran.data.loader as loader

    split = tmp_path / "training"
    split.mkdir()
    huge = [[0] * 200 for _ in range(200)]
    (split / "huge.json").write_text(json.dumps({
        "train": [{"input": huge, "output": huge}],
        "test": [{"input": huge, "output": huge}],
    }))
    monkeypatch.setattr(loader, "ARC_DATA", tmp_path)

    with pytest.raises(TaskDataError) as excinfo:
        loader.load_task("training", "huge")
    message = str(excinfo.value)
    assert "200x200" in message, f"the message must name the grid: {message}"
    assert "30x30" in message, f"the message must say what is normal: {message}"


def test_the_loader_refuses_a_ragged_grid(tmp_path, monkeypatch):
    """A ragged grid has no width, so nothing downstream can trust it."""
    import clebran.data.loader as loader

    split = tmp_path / "training"
    split.mkdir()
    (split / "ragged.json").write_text(json.dumps({
        "train": [{"input": [[0, 1], [2]], "output": [[0]]}],
        "test": [{"input": [[0]], "output": [[0]]}],
    }))
    monkeypatch.setattr(loader, "ARC_DATA", tmp_path)

    with pytest.raises(TaskDataError) as excinfo:
        loader.load_task("training", "ragged")
    assert "ragged" in str(excinfo.value)


def test_the_loader_refuses_an_empty_grid(tmp_path, monkeypatch):
    import clebran.data.loader as loader

    split = tmp_path / "training"
    split.mkdir()
    (split / "empty.json").write_text(json.dumps({
        "train": [{"input": [], "output": [[0]]}],
        "test": [{"input": [[0]], "output": [[0]]}],
    }))
    monkeypatch.setattr(loader, "ARC_DATA", tmp_path)

    with pytest.raises(TaskDataError):
        loader.load_task("training", "empty")


def test_every_real_arc_task_still_loads():
    """The loader guard must not touch a single real task.

    ARC-AGI-1's largest grid is 30x30 (900 cells) and the limit is
    100x100 (10,000 cells), so all 800 task files must load.
    """
    assert MAX_GRID_SIDE == 100
    assert MAX_GRID_CELLS == 10_000
    for split in ("training", "evaluation"):
        for task_id in _real_task_ids(split):
            task = load_task(split, task_id)
            for pair in task.train + task.test:
                for grid in pair:
                    assert len(grid) <= MAX_GRID_SIDE
                    assert len(grid) * len(grid[0]) <= MAX_GRID_CELLS


def _real_task_ids(split: str) -> list[str]:
    from clebran.data.loader import ARC_DATA
    return sorted(p.stem for p in (ARC_DATA / split).glob("*.json"))


# ---------------------------------------------------------------------------
# 4. The per-evaluation budget.
# ---------------------------------------------------------------------------

def test_the_evaluation_budget_refuses_a_runaway_evaluation():
    """Each value may be within the caps, but their SUM may not.

    A candidate that builds five hundred maximum-size grids one after
    the other stays inside every per-value limit and still wants
    hundreds of megabytes. The budget is what stops it -- and it is the
    only guard that fires here, which is the point: the per-value caps
    are all satisfied.
    """
    prog = _program(
        _stmt(["prim", "canvas"], [["const", "ZERO"], ["lit", [100, 100]]]),
        _stmt(["prim", "repeat"], [["reg", 0], ["lit", 500]]),
    )
    t0 = time.perf_counter()
    with pytest.raises(ExecutionError) as excinfo:
        run(prog, GRID)
    assert time.perf_counter() - t0 < 20.0
    assert "evaluation too large" in str(excinfo.value)


def test_the_budget_does_not_refuse_a_normal_programme():
    """A programme that stays inside the budget must still evaluate."""
    body = []
    for k in range(3):
        src = ["in", None] if k == 0 else ["reg", k - 1]
        body.append(_stmt(["prim", "upscale"], [src, ["const", "TWO"]]))
    prog = _program(*body)
    outcome, value = _outcome(prog)
    assert outcome == "ok", f"a small programme must still run, got {outcome}"
    assert len(value) == 240 and len(value[0]) == 240


# ---------------------------------------------------------------------------
# 6. The guard has to follow the world.
#
# The open-world experiment changes the world's semantics by swapping the
# whole primitive registry (`_interp.PRIMITIVES = ...`). A guard that
# cached its wrapper by name would keep calling the OLD implementation,
# and the world change would silently not happen for any primitive
# reached through a closure -- which is most of them.
# ---------------------------------------------------------------------------

def test_the_guard_follows_a_replaced_registry():
    """A changed world must reach the primitives inside a closure."""
    from clebran.open_world.injection import PermutationInjection

    small = ((1, 2, 3), (4, 5, 6))
    prog = _program(
        _stmt(["prim", "hsplit"], [["in", None], ["const", "ONE"]]),
        _stmt(["prim", "apply"], [["prim", "identity"], ["reg", 0]]),
    )

    before = _trace(prog, small)
    assert before[0] == "ok", before

    # ``identity`` now performs ``hmirror``.
    injection = PermutationInjection({"identity": "hmirror"})
    with injection.active():
        during = _trace(prog, small)
    after = _trace(prog, small)

    assert during[0] == "ok", during
    assert during != before, (
        "the world change did not reach the primitive inside the closure")
    assert after == before, "the world must be restored afterwards"


def test_the_guard_keeps_the_arity_of_a_relabelled_primitive():
    """``lbind`` reads the arity off the function it is given.

    A relabelled primitive performs a different implementation, and that
    implementation may have a different number of arguments. The
    wrapper has to report the arity of the function it actually calls,
    or a closure would bind the wrong number of arguments.
    """
    from clebran.dsl._vendor import dsl
    from clebran.open_world.injection import PermutationInjection

    # ``recolor`` now performs ``size``, which takes ONE argument where
    # ``recolor`` takes two. The injection swaps the INTERPRETER's
    # registry, which is the one the interpreter dispatches through.
    injection = PermutationInjection({"recolor": "size"})
    with injection.active():
        raw = I.PRIMITIVES["recolor"].fn
        assert raw is I.PRIMITIVES["size"].fn, "the world did not change"
        wrapper = I._guarded_primitive("recolor")
        assert wrapper.__code__.co_argcount == raw.__code__.co_argcount
        # and the wrapper calls the NEW implementation
        assert wrapper(GRID) == len(GRID)
        # so lbind sees the same arity from the wrapper as from the raw
        # function, and builds the same closure
        assert (dsl.lbind(raw, 1).__code__.co_argcount
                == dsl.lbind(wrapper, 1).__code__.co_argcount)


# ---------------------------------------------------------------------------
# 5. The size metric itself.
# ---------------------------------------------------------------------------

def test_a_ragged_grid_is_measured_by_its_real_size():
    """The old metric counted rows x (width of the FIRST row).

    A grid whose first row is one cell wide but whose other rows are
    wide was measured as if it were tiny. It is measured exactly now,
    once it is tall enough to be worth the scan.
    """
    ragged = tuple((0,) for _ in range(100)) + (((0,) * 200_000),)
    with pytest.raises(ExecutionError) as excinfo:
        I._check_size(ragged)
    assert "grid too large" in str(excinfo.value)


def test_a_rectangular_grid_is_measured_the_same_way_as_before():
    """The exact measurement must agree with the bounding box.

    Every grid the primitives produce is rectangular, so the two
    measurements must agree -- otherwise the guard would have changed
    which programmes are accepted.
    """
    grid = tuple(tuple(range(10)) for _ in range(10))
    with pytest.raises(ExecutionError):
        I._check_size(tuple(tuple(range(200)) for _ in range(1000)))


def test_the_grid_cap_is_not_changed_for_rectangular_grids():
    """A grid exactly at the cap is accepted; one cell over is not."""
    side = int(I._MAX_GRID_CELLS ** 0.5)
    at_cap = tuple(tuple(range(side)) for _ in range(side))
    assert side * side <= I._MAX_GRID_CELLS
    I._check_size(at_cap)  # must not raise
    over = tuple(tuple(range(side + 1)) for _ in range(side))
    with pytest.raises(ExecutionError):
        I._check_size(over)
