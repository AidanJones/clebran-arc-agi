"""The local fast primitives must be indistinguishable from the vendored ones.

``clebran/dsl/_vendor/dsl.py`` is Hodel's arc-dsl. Three of its primitives
are quadratic in the size of their arguments and are reachable on the eval
split, whose primitive pool is all 160:

* ``adjacent(a, b)`` is ``manhattan(a, b) == 1`` -- O(|a| x |b|);
* ``manhattan(a, b)`` rebuilds ``toindices(b)`` once per cell of ``a``;
* ``gravitate`` calls ``adjacent`` up to 42 times.

On a 900-cell object -- the size of a whole 30x30 ARC task, so an ordinary
object rather than an artefact -- a single vendored ``gravitate`` call costs
**18.4 seconds per evaluation** (measured: 7.6 s at 625 cells). The eval
split evaluates every candidate on 400 tasks, so one such candidate stalls
the sweep for hours. The stage-1 subset's 69-primitive pool does not contain
these primitives at all, which is why the stage-1 sweeps never showed it.

``clebran/dsl/fast.py`` reimplements the three with the same answers and a
fraction of the cost. These tests pin the equivalence, which is what makes
the change safe: it changes how long a candidate takes, not what it finds.
"""
from __future__ import annotations

import random
import time

import pytest

from clebran.dsl import fast
from clebran.dsl._vendor import dsl as V
from clebran.dsl.registry import PRIMITIVES


def _rand_patch(rng, n, coords=14):
    """A random object: (value, (i, j)) pairs."""
    return frozenset((rng.randrange(8), (rng.randrange(coords), rng.randrange(coords)))
                      for _ in range(n))


def _rand_indices(rng, n, coords=14):
    """A random index collection: (i, j) pairs."""
    return frozenset((rng.randrange(coords), rng.randrange(coords))
                      for _ in range(n))


def _call(fn, a, b):
    try:
        return ("ok", fn(a, b))
    except Exception as exc:  # noqa: BLE001 -- the error itself is the contract
        return ("err", type(exc).__name__)


def test_adjacent_matches_the_vendored_definition():
    """Same boolean for every shape, including the empty-patch error."""
    rng = random.Random(20261216)
    checked = 0
    for _ in range(3000):
        n1 = rng.randrange(0, 40)
        n2 = rng.randrange(0, 40)
        maker = (lambda n: _rand_patch(rng, n)) if rng.random() < 0.5 \
            else (lambda n: _rand_indices(rng, n))
        maker2 = (lambda n: _rand_patch(rng, n)) if rng.random() < 0.5 \
            else (lambda n: _rand_indices(rng, n))
        a, b = maker(n1), maker2(n2)
        assert _call(fast.adjacent, a, b) == _call(V.adjacent, a, b), (
            f"adjacent disagrees on {n1}/{n2} cells")
        checked += 1
    assert checked == 3000


def test_manhattan_matches_the_vendored_definition():
    """Same integer for every shape."""
    rng = random.Random(20261217)
    for _ in range(1500):
        n1 = rng.randrange(1, 30)
        n2 = rng.randrange(1, 30)
        a, b = _rand_patch(rng, n1), _rand_patch(rng, n2)
        assert fast.manhattan(a, b) == V.manhattan(a, b)


def test_gravitate_matches_the_vendored_definition():
    """Same direction for every shape."""
    rng = random.Random(20261218)
    for _ in range(1500):
        n1 = rng.randrange(1, 30)
        n2 = rng.randrange(1, 30)
        a, b = _rand_patch(rng, n1), _rand_patch(rng, n2)
        assert _call(fast.gravitate, a, b) == _call(V.gravitate, a, b), (
            f"gravitate disagrees on {n1}/{n2} cells")


def test_overlapping_patches_are_not_adjacent():
    """The vendored definition is "the minimum distance is exactly 1".

    A shared cell makes the minimum distance 0, so overlapping patches are
    not adjacent. This is the case a naive 4-neighbour rewrite gets wrong.
    """
    shared = frozenset({(1, (0, 0)), (1, (0, 1))})
    other = frozenset({(1, (0, 0)), (1, (2, 2))})
    assert V.adjacent(shared, other) is False
    assert fast.adjacent(shared, other) is False


def test_an_empty_patch_is_an_error_in_both():
    """min() over an empty product raises; the rewrite must raise too."""
    assert _call(fast.adjacent, frozenset(), frozenset({(1, (0, 0))})) == \
        _call(V.adjacent, frozenset(), frozenset({(1, (0, 0))}))
    assert _call(fast.adjacent, frozenset({(1, (0, 0))}), frozenset()) == \
        _call(V.adjacent, frozenset({(1, (0, 0))}), frozenset())


def test_the_registry_uses_the_fast_primitives():
    """The optimisation has to be reachable from the interpreter."""
    assert PRIMITIVES["adjacent"].fn is fast.adjacent
    assert PRIMITIVES["manhattan"].fn is fast.manhattan
    assert PRIMITIVES["gravitate"].fn is fast.gravitate


def test_gravitate_on_an_arc_sized_object_is_not_a_stall():
    """A 900-cell object is a whole 30x30 task, not an artefact.

    The vendored implementation needs ~18 s for one call; the fast one must
    finish in well under a second, so a candidate that uses it cannot stall
    the sweep.
    """
    obj = frozenset((1, (i // 30, i % 30)) for i in range(900))
    t0 = time.perf_counter()
    fast.gravitate(obj, obj)
    fast_dt = time.perf_counter() - t0
    assert fast_dt < 1.0, f"gravitate on a 900-cell object took {fast_dt:.2f}s"
