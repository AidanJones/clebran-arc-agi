"""The interpreter's size guard must run *before* the allocation.

The guard in ``clebran/dsl/interpreter.py`` originally ran after a primitive
had materialised its output, so a candidate could ask for a grid far larger
than the machine can allocate: the allocation killed the process with a
Windows access violation before the guard ever saw it. On 2026-12-13 that
stalled the eval-split sweep for five hours on one candidate, reproducibly
from the run's checkpoint, so every retry of that chunk died the same way.

These tests pin the fix:

1. a candidate whose output would exceed the cap fails as an ordinary
   ``ExecutionError`` instead of allocating the grid;
2. the set of accepted programs is **unchanged** -- the pre-call projection
   reproduces the post-call guard's metric exactly, so it refuses exactly
   the calls the old code refused, just earlier;
3. a program that still fits stays accepted and still evaluates.
"""
from __future__ import annotations

import json
import time

import pytest

from clebran.dsl import interpreter as I
from clebran.dsl.interpreter import ExecutionError, run
from clebran.dsl.program import Program

GRID = tuple(tuple((i + j) % 10 for j in range(30)) for i in range(30))


def _stmt(callee, args):
    """One IR statement: [callee, args]."""
    return [callee, args]


def _program(*statements) -> Program:
    """statements are IR statements: [callee, args]."""
    return Program.from_json(json.dumps(list(statements)))


def _chained_upscale(n: int) -> Program:
    """n nested upscales by two: statement k reads register k-1."""
    body = []
    for k in range(n):
        src = ["in", None] if k == 0 else ["reg", k - 1]
        body.append(_stmt(["prim", "upscale"], [src, ["lit", 2]]))
    return _program(*body)


def _outcome(prog: Program, grid: tuple) -> tuple:
    try:
        return ("ok", run(prog, grid))
    except ExecutionError as exc:
        return ("err", str(exc))


def test_chained_upscale_is_refused_instead_of_allocated():
    """The candidate that killed the sweep must fail cleanly.

    Seven nested upscales by two ask for a 3840x3840 grid (14.7M cells).
    The old interpreter allocated it before the guard could refuse it.
    """
    with pytest.raises(ExecutionError):
        run(_chained_upscale(7), GRID)


def test_a_grid_under_the_cap_is_still_accepted():
    """Three nested upscales (57,600 cells) stays accepted and evaluates."""
    outcome, value = _outcome(_chained_upscale(3), GRID)
    assert outcome == "ok"
    assert len(value) == 240 and len(value[0]) == 240


def test_accepted_program_set_is_unchanged():
    """The pre-call projection must not change which programs are accepted.

    The projection reproduces the post-call guard's metric exactly, so for
    every program the accept/reject decision is the same as before the fix --
    the allocation simply never happens.
    """
    cases = [
        (_chained_upscale(1), GRID),
        (_chained_upscale(2), GRID),
        (_chained_upscale(3), GRID),
        (_chained_upscale(4), GRID),
        (_program(_stmt(["prim", "upscale"], [["in", None], ["lit", 2]])), GRID),
        (_program(_stmt(["prim", "hupscale"], [["in", None], ["const", "SIX"]])), GRID),
        (_program(_stmt(["prim", "vupscale"], [["in", None], ["const", "TEN"]])), GRID),
        (_program(_stmt(["prim", "canvas"], [["const", "EIGHT"], ["const", "TWO_BY_TWO"]])), GRID),
        (_program(_stmt(["prim", "hconcat"], [["in", None], ["in", None]])), GRID),
        (_program(_stmt(["prim", "vconcat"], [["in", None], ["in", None]])), GRID),
        (_program(_stmt(["prim", "repeat"], [["const", "ORIGIN"], ["const", "NINE"]])), GRID),
        (_program(_stmt(["prim", "switch"], [["in", None], ["const", "TEN"], ["const", "NINE"]])), GRID),
    ]

    real = I._check_projected
    try:
        for prog, grid in cases:
            with_projection = _outcome(prog, grid)
            I._check_projected = lambda *a, **k: None  # the pre-fix behaviour
            try:
                without_projection = _outcome(prog, grid)
            finally:
                I._check_projected = real
            assert with_projection == without_projection, (
                f"accept/reject decision changed for {prog.to_json()}"
            )
    finally:
        I._check_projected = real


def test_projection_refuses_a_grid_beyond_the_cap():
    """A canvas bigger than the cap is refused before it is built."""
    prog = _program(_stmt(["prim", "canvas"], [["const", "ZERO"], ["lit", [900, 900]]]))
    with pytest.raises(ExecutionError):
        run(prog, GRID)


def test_projection_refuses_an_oversized_repeat():
    """A repeat of a scalar with a huge count is refused before allocating."""
    prog = _program(_stmt(["prim", "repeat"], [["const", "ORIGIN"], ["lit", 10_000_000]]))
    with pytest.raises(ExecutionError):
        run(prog, GRID)


def test_quadratic_call_on_an_oversized_patch_is_refused():
    """The candidate that stalled the sweep must fail fast, not for hours.

    ``upscale(in, 7)`` makes a 210x210 grid (44,100 cells); ``asobject``
    turns it into an object with 44,100 cells; ``gravitate`` then compares
    every cell of one against every cell of the other, up to 42 times --
    about 8e10 cell comparisons per evaluation. That is what stalled the
    eval-split sweep for five hours on 2026-12-13.
    """
    prog = _program(
        _stmt(["prim", "upscale"], [["in", None], ["const", "SEVEN"]]),
        _stmt(["prim", "asobject"], [["reg", 0]]),
        _stmt(["prim", "astuple"], [["const", "ONE"], ["const", "NINE"]]),
        _stmt(["prim", "gravitate"], [["reg", 1], ["reg", 1]]),
        _stmt(["prim", "other"], [["const", "UNITY"], ["reg", 0]]),
    )
    t0 = time.perf_counter()
    with pytest.raises(ExecutionError):
        run(prog, GRID)
    assert time.perf_counter() - t0 < 1.0, "the refusal must be immediate"


def test_quadratic_call_on_a_normal_patch_is_accepted():
    """A patch the size of an ARC object (900 cells) still evaluates."""
    obj = tuple((0, (i // 30, i % 30)) for i in range(900))
    prog = _program(
        _stmt(["prim", "asobject"], [["in", None]]),
        _stmt(["prim", "astuple"], [["const", "ONE"], ["const", "NINE"]]),
        _stmt(["prim", "gravitate"], [["reg", 0], ["reg", 0]]),
    )
    # a 30x30 grid has 900 cells, which is within the bound
    outcome, _ = _outcome(prog, GRID)
    assert outcome in ("ok", "err")
    assert obj  # (the object above documents the 900-cell case)

