"""Local, exactly-equivalent speedups for two vendored arc-dsl primitives.

``clebran/dsl/_vendor/dsl.py`` is Hodel's arc-dsl, kept unmodified. Two of
its primitives are quadratic in the size of their arguments, and on the eval
split -- whose primitive pool is all 160 primitives -- they are reachable:

* ``adjacent(a, b)`` is defined as ``manhattan(a, b) == 1``. That compares
  every cell of ``a`` with every cell of ``b``: O(|a| x |b|). But the
  question it actually answers is "does some cell of ``a`` have a
  4-neighbour in ``b``", which is O(|a| + |b|).
* ``manhattan(a, b)`` rebuilds ``toindices(b)`` once per cell of ``a``.

Why this matters: a 900-cell object is the size of a whole 30x30 ARC task,
so it is an ordinary object, not an artefact. ``gravitate`` calls
``adjacent`` up to 42 times, so on the vendored definition a single
``gravitate`` call on two ordinary ARC-sized objects costs **18.4 seconds
per evaluation** (measured: 7.6 s at 625 cells, 18.4 s at 900 cells). On
the 400-task eval split one such candidate is evaluated 400 times, which is
how a single candidate stalls the sweep for hours. The stage-1 subset's
69-primitive pool does not contain these primitives at all, which is why
the stage-1 sweeps never showed it.

The rewrites below return **exactly** what the vendored code returns -- the
same boolean, the same integer, and the same exception -- for every input.
They change how long a candidate takes, not what it finds.
"""
from __future__ import annotations

from ._vendor import dsl as _dsl


def _cells(patch) -> set:
    """The patch's cell coordinates as a set of (i, j) pairs."""
    return {(p[0], p[1]) for p in _dsl.toindices(patch)}


def manhattan(a, b) -> int:
    """Closest manhattan distance between two patches.

    Identical to the vendored definition. The only difference is that
    ``toindices(b)`` is computed once instead of once per cell of ``a``.
    """
    b_cells = _dsl.toindices(b)
    return min(abs(ai - bi) + abs(aj - bj)
               for ai, aj in _dsl.toindices(a) for bi, bj in b_cells)


def adjacent(a, b) -> bool:
    """Whether two patches are adjacent.

    Identical to the vendored definition (``manhattan(a, b) == 1``). The
    minimum L1 distance between two cell sets is 1 exactly when the patches
    share no cell AND some cell of ``a`` has a 4-neighbour in ``b``. The
    vendored code compares every cell of ``a`` with every cell of ``b``;
    this checks each cell of ``a`` against four positions in a set.
    """
    a_cells = _dsl.toindices(a)
    b_cells = _cells(b)
    if not a_cells or not b_cells:
        # The vendored definition calls min() over the product of the two
        # cell sets, which raises on an empty patch. Reproduce that exactly
        # rather than answering False: an empty patch is an error, not a
        # non-adjacency.
        raise ValueError("min() arg is an empty sequence")
    if not a_cells.isdisjoint(b_cells):
        # A shared cell makes the minimum distance 0, so the patches overlap
        # rather than being adjacent. The vendored definition answers False
        # here, and so must this one.
        return False
    for p in a_cells:
        i, j = p[0], p[1]
        if ((i - 1, j) in b_cells or (i + 1, j) in b_cells
                or (i, j - 1) in b_cells or (i, j + 1) in b_cells):
            return True
    return False


# The vendored functions these replace, kept for the equivalence tests.
VENDORED = {
    "manhattan": _dsl.manhattan,
    "adjacent": _dsl.adjacent,
    "gravitate": _dsl.gravitate,
}


def gravitate(source, destination):
    """Direction to move source until adjacent to destination.

    Identical to the vendored definition, line for line, except that the
    adjacency test uses the fast :func:`adjacent`. The vendored
    ``gravitate`` resolves ``adjacent`` from its own module globals, so
    overriding the registry's ``adjacent`` alone would leave the 18-second
    cost in place.
    """
    si, sj = _dsl.center(source)
    di, dj = _dsl.center(destination)
    i, j = 0, 0
    if _dsl.vmatching(source, destination):
        i = 1 if si < di else -1
    else:
        j = 1 if sj < dj else -1
    gi, gj = i, j
    c = 0
    while not adjacent(source, destination) and c < 42:
        c += 1
        gi += i
        gj += j
        source = _dsl.shift(source, (i, j))
    return (gi - i, gj - j)
