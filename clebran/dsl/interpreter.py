"""Deterministic, exception-guarded interpreter for the linear program IR.

Execution either returns a Grid or raises ExecutionError. Anything else a
buggy candidate can do (type errors inside primitives, unhashable args,
infinite-ish blowups) is converted to ExecutionError so fitness evaluation
can treat all failures uniformly.

Every guard here answers the same question: *could this candidate make the
process run out of memory?* The guards run BEFORE the allocation whenever
the size of the result can be computed from the arguments, because a guard
that runs afterwards is a guard that arrives too late -- the allocation has
already happened by then.

The guards also keep score. Every refusal is counted by reason, so a run
can report which bad shapes its search kept proposing instead of failing
them silently.
"""
from __future__ import annotations

from typing import Callable

from .program import Program
from .registry import PRIMITIVES, CONSTANTS

Grid = tuple  # tuple of tuples of int


class ExecutionError(Exception):
    pass


# Guard against pathological memory blowups from candidates (e.g. repeated
# upscale). ARC grids are ≤30×30 but reference solvers build intermediate
# grids up to ~10× that (verified: all 400 solvers stay under these caps).
_MAX_GRID_CELLS = 400 * 400
_MAX_COLLECTION = 500_000

# A grid taller than this is measured exactly rather than by its bounding
# box. Grids produced by the primitives are always rectangular, so the
# bounding box is the truth in every normal case; the exact measurement
# only matters for a ragged grid, which cannot be produced by a primitive
# but can be supplied by a malformed task file.
_RAGGED_SCAN_ROWS = 64

# Per-evaluation budget. One candidate evaluation may materialise a few
# large intermediates, but not an unbounded number of them: the size guard
# bounds each value, and this bounds their SUM. It is the backstop for
# compositions the per-value guards cannot see -- e.g. a closure applied to
# a hundred thousand elements, where every single result is small.
_MAX_EVAL_CELLS = 4_000_000

# Per-evaluation ceiling on primitive calls. This is a TIME backstop, not a
# memory one: it bounds how many times a candidate can make the interpreter
# call into a primitive, which is what a fan-out (`valmax` over a huge
# collection, `apply` over a huge collection) actually does.
_MAX_EVAL_CALLS = 1_000_000


# ---------------------------------------------------------------------------
# Guard feedback.
#
# A refused candidate is a *normal* outcome -- it just scores zero -- so
# without a counter the operator cannot tell a search that is healthy from
# one that is grinding against a wall. Every refusal is counted by reason.
# ---------------------------------------------------------------------------

_GUARD_REFUSALS: dict[str, int] = {}
_GUARD_REFUSAL_TOTAL = 0


def guard_stats() -> dict[str, int]:
    """How many candidates each guard has refused, by reason."""
    return dict(_GUARD_REFUSALS)


def guard_refusal_total() -> int:
    """How many candidates the guards have refused, in total.

    A single integer, so it can be read cheaply -- the evaluator reads
    it once per candidate to work out how many refusals belong to its
    own run.
    """
    return _GUARD_REFUSAL_TOTAL


def reset_guard_stats() -> None:
    """Forget the refusal counters (used by tests)."""
    global _GUARD_REFUSAL_TOTAL
    _GUARD_REFUSALS.clear()
    _GUARD_REFUSAL_TOTAL = 0


def _refuse(reason: str, detail: str) -> None:
    """Record a refusal and fail the candidate with an explanatory message.

    The message says what was refused, how big it was, and what the limit
    is: "grid too large: 44100 cells (cap 160000)" tells the reader both
    that the candidate was bad and why.
    """
    global _GUARD_REFUSAL_TOTAL
    _GUARD_REFUSALS[reason] = _GUARD_REFUSALS.get(reason, 0) + 1
    _GUARD_REFUSAL_TOTAL += 1
    raise ExecutionError(f"{reason}: {detail}")


# ---------------------------------------------------------------------------
# Size metrics.
#
# Three shapes, three metrics, because one metric cannot describe all of
# them:
#
#   a GRID is a tuple of rows of ints -- its area is rows x width;
#   a COLLECTION is a tuple/frozenset of things -- its size is its length;
#   a COLLECTION OF COLLECTIONS (a tuple of grids, a set of objects)
#       holds cells in its ELEMENTS -- its size is the sum over the
#       elements of what they hold.
#
# The old check measured only the first two, and measured a collection of
# grids by its top-level length: a thousand 30x30 grids passed as a
# "collection of 1000" when they hold a million cells.
# ---------------------------------------------------------------------------


def _first(item):
    """The first element of a tuple, list or set (None when empty)."""
    if isinstance(item, tuple):
        return item[0] if item else None
    if isinstance(item, (frozenset, set, list)):
        for element in item:
            return element
    return None


def _element_cells(item, depth: int = 0) -> int:
    """Cells held by one element of a nested collection."""
    if depth > 2:
        return 0
    if isinstance(item, tuple) and item:
        first = item[0]
        if isinstance(first, tuple):
            if first and isinstance(first[0], tuple):
                # a tuple of grids: sum the parts
                return sum(_element_cells(part, depth + 1) for part in item)
            # a grid: rows x width (a grid may have zero-width rows)
            return len(item) * len(first)
        return 0
    if isinstance(item, (frozenset, set, list)):
        # an object: one (value, (row, col)) pair per cell, so two
        # references per cell
        return 2 * len(item)
    return 0


def _is_nested(value) -> bool:
    """Does this collection hold collections (and therefore cells)?

    Decided in O(1): look at the first element only.
    """
    if not value:
        return False
    first = _first(value)
    if not isinstance(first, (tuple, frozenset, list)) or not first:
        return False
    inner = _first(first)
    return isinstance(inner, (tuple, frozenset, list))


def _nested_cells(value) -> int:
    """Total cells held by a collection's elements."""
    return sum(_element_cells(item) for item in value)


def _materialised_cells(value) -> int:
    """Cells materialised by a value (0 for a collection of scalars)."""
    if isinstance(value, tuple) and value and isinstance(value[0], tuple):
        first = value[0]
        if first and isinstance(first[0], tuple):
            # a tuple of grids
            return sum(_element_cells(part) for part in value)
        # a grid
        return len(value) * len(first)
    if isinstance(value, (frozenset, tuple)) and _is_nested(value):
        return _nested_cells(value)
    return 0


def _check_size(value) -> None:
    """Refuse a value that is too large to hold in memory.

    A grid is measured by its area; a grid tall enough to be ragged is
    measured exactly, so a malformed task grid cannot hide behind a short
    first row. A collection is measured by its length.

    A collection whose ELEMENTS hold cells (a tuple of grids, a set of
    objects) is deliberately NOT measured here: those cells are shared
    references, already counted when they were built, so the length is
    the honest measure of what the collection itself costs. The sum over
    an evaluation is bounded by the per-evaluation budget instead.
    """
    if isinstance(value, tuple) and value and isinstance(value[0], tuple):
        rows, width = len(value), len(value[0])
        if rows > _RAGGED_SCAN_ROWS:
            area = sum(map(len, value))
        else:
            area = rows * width
        if area > _MAX_GRID_CELLS:
            _refuse("grid too large", f"{area} cells (cap {_MAX_GRID_CELLS})")
        return
    if isinstance(value, (frozenset, tuple)):
        if len(value) > _MAX_COLLECTION:
            _refuse("collection too large",
                    f"{len(value)} elements (cap {_MAX_COLLECTION})")


# The guard above runs *after* a primitive has materialised its output. A
# candidate can therefore ask for a grid far larger than the machine can
# allocate, and the allocation kills the process with an access violation
# before the guard ever sees it. (Found 2026-12-13: the eval-split sweep
# stalled for five hours on one such candidate; the crash is reproducible
# from the run's checkpoint, so every retry of that chunk died the same way.)
#
# The projections below compute the size a primitive is about to produce and
# refuse the call when it exceeds the same cap the post-call guard applies.
# They reproduce the post-call metric exactly, so the set of accepted
# programs is unchanged -- the allocation simply never happens.

def _dims(value) -> tuple[int, int] | None:
    """(rows, width) of a rectangular grid, or None for anything else.

    An *object* is a set of ``(value, (row, col))`` pairs, so its elements
    are pairs whose second entry is a tuple; it must not be mistaken for a
    grid of width 2.
    """
    if not (isinstance(value, tuple) and value and isinstance(value[0], tuple)):
        return None
    first = value[0]
    if not first:
        return None
    if isinstance(first[0], tuple) or not all(isinstance(v, int) for v in first[:2]):
        return None
    return len(value), len(first)


def _object_cells(value) -> int | None:
    """Number of cells in an object, or None when the value is not one.

    An object is a collection of ``(value, (row, col))`` pairs. It is a
    *collection*, not a grid, so ``_check_size`` caps it by element count
    rather than by area -- and a candidate can multiply an object's cell
    count without bound (see ``_projected_collection``).
    """
    if not isinstance(value, (frozenset, tuple, list)) or not value:
        return None
    first = next(iter(value))
    if not (isinstance(first, tuple) and len(first) == 2
            and isinstance(first[1], tuple)):
        return None
    return len(value)


def _patch_cells(value) -> int | None:
    """Number of cells in a patch, or None when the value is not one.

    A patch is either an object (``(value, (row, col))`` pairs) or a set of
    indices (``(row, col)`` pairs).
    """
    if not isinstance(value, (frozenset, tuple, list)) or not value:
        return None
    first = next(iter(value))
    if not isinstance(first, tuple) or len(first) != 2:
        return None
    if isinstance(first[1], tuple):
        return len(value)
    if all(isinstance(v, int) for v in first):
        return len(value)
    return None


def _bbox_cells(value) -> int | None:
    """Area of the bounding box of a patch, or None when unknown.

    ``backdrop`` and ``delta`` build a set of every cell inside a patch's
    bounding box, which can be far larger than the patch itself: two cells
    at opposite corners of a grid give a box of the whole grid. The area is
    exact, so the projection reproduces the post-call guard's decision.
    """
    if not isinstance(value, (frozenset, tuple, list)) or not value:
        return None
    first = next(iter(value))
    if not isinstance(first, tuple) or len(first) != 2:
        return None
    if isinstance(first[1], tuple):
        rows = [p[1][0] for p in value]
        cols = [p[1][1] for p in value]
    elif all(isinstance(v, int) for v in first):
        rows = [p[0] for p in value]
        cols = [p[1] for p in value]
    else:
        return None
    return (max(rows) - min(rows) + 1) * (max(cols) - min(cols) + 1)


def _asobject_size(value) -> int | None:
    """Elements ``asobject(value)`` produces, or None when unknown.

    ``asobject`` is ``frozenset((v, (i, j)) for i, r in
    enumerate(grid) for j, v in enumerate(r))``: it enumerates the
    container and then enumerates each element of it, so the result holds
    one entry per element-of-element -- exactly ``sum(len(e) for e in
    value)``.

    The count is exact: no two entries can collide, because the second
    component of every entry is the unique (outer index, inner index)
    pair it was built from. So the projection reproduces the post-call
    collection guard's decision call for call.

    The shape of the count is what makes this dangerous. ``asobject`` of
    a GRID yields one entry per cell; ``asobject`` of an OBJECT yields
    TWO entries per cell, because a cell of an object is a 2-tuple. So
    applying ``asobject`` n times to an object asks for 2**n times the
    memory -- and the n-th application is invisible to any guard that
    only looks at the outermost call.
    """
    if not isinstance(value, (tuple, frozenset, list)):
        return None
    try:
        return sum(map(len, value))
    except TypeError:
        return None


def _projected_cells(name: str, args: list):
    """Cells the primitive is about to produce, or None when unknown.

    Mirrors the metric ``_check_size`` applies to the primitive's output:
    ``rows * width`` for a grid, ``len(value)`` for a collection.
    """
    if name in ("upscale", "hupscale", "vupscale"):
        if len(args) < 2 or not isinstance(args[1], int) or args[1] < 0:
            return None
        d = _dims(args[0])
        if d is None:
            return None
        rows, width = d
        if name == "upscale":
            return rows * args[1] * (width * args[1])
        if name == "hupscale":
            return rows * (width * args[1])
        return (rows * args[1]) * width
    if name == "canvas":
        # canvas(value, (rows, width))
        if len(args) < 2:
            return None
        dims = args[1]
        if (isinstance(dims, tuple) and len(dims) == 2
                and all(isinstance(d, int) and d >= 0 for d in dims)):
            return dims[0] * dims[1]
        return None
    if name == "hconcat":
        if len(args) < 2:
            return None
        a, b = _dims(args[0]), _dims(args[1])
        if a is None or b is None:
            return None
        return max(a[0], b[0]) * (a[1] + b[1])
    if name == "vconcat":
        if len(args) < 2:
            return None
        a, b = _dims(args[0]), _dims(args[1])
        if a is None or b is None:
            return None
        return (a[0] + b[0]) * max(a[1], b[1])
    if name == "repeat":
        # repeat(item, num) -> a tuple of ``num`` copies of ``item``.
        if len(args) < 2 or not isinstance(args[1], int) or args[1] < 0:
            return None
        if isinstance(args[0], tuple):
            # The result is a tuple of grids, so ``_check_size`` applies the
            # GRID metric to it: len(result) * len(result[0]) -- that is
            # num * the WIDTH of the item, not its height.
            if not args[0]:
                return None
            return args[1] * len(args[0][0])
        return None
    if name == "cellwise":
        # cellwise(a, b, fallback) -> a grid with a's shape: one row per
        # row of ``a`` and one cell per cell of its first row. The
        # projection is exact.
        if len(args) < 1:
            return None
        d = _dims(args[0])
        if d is None:
            return None
        rows, width = d
        return rows * width
    return None


def _projected_collection(name: str, args: list):
    """Elements the primitive is about to produce as a collection.

    Mirrors the metric ``_check_size`` applies to a collection result:
    ``len(value)``. The count is exact, so the projection reproduces the
    post-call guard's decision.
    """
    if name == "upscale":
        # upscale accepts an OBJECT as well as a grid, and the object branch
        # replaces each of the object's cells with factor x factor cells --
        # so the result has exactly cells * factor * factor elements.
        #
        # The grid branch is covered by _projected_cells, but the object
        # branch was not covered at all: the projection only recognised
        # grids, so a candidate could upscale an object past the
        # collection cap and build millions of cells before the post-call
        # guard ever saw them (found 2026-12-16: the eval-split sweep
        # stalled on upscale(upscale(asobject(in), 10), 10)).
        if len(args) < 2 or not isinstance(args[1], int) or args[1] < 0:
            return None
        cells = _object_cells(args[0])
        if cells is None:
            return None
        return cells * args[1] * args[1]
    if name in ("backdrop", "delta"):
        if len(args) < 1:
            return None
        area = _bbox_cells(args[0])
        if area is None:
            return None
        if name == "delta":
            # delta(patch) = backdrop(patch) - toindices(patch)
            cells = _patch_cells(args[0])
            if cells is None:
                return None
            return area - cells
        return area
    if name == "asobject":
        # asobject(value) produces exactly sum(len(e) for e in value)
        # elements. It enumerates the container and then enumerates each
        # element of it, so the result holds one entry per
        # element-of-element.
        #
        # This is the projection that matters most. asobject applied to
        # an OBJECT doubles it -- a cell of an object is a 2-tuple, so it
        # yields two entries -- so a candidate that applies it n times
        # asks for 2**n times the memory. One did exactly that on
        # 2026-12-16: ``power(asobject, 30)`` inside ``valmax`` reached
        # 17.7 GB before anything noticed.
        if len(args) < 1:
            return None
        return _asobject_size(args[0])
    if name == "merge":
        # merge(containers) concatenates every container. The peak memory
        # is the sum of their lengths -- even when the result is a
        # frozenset that deduplicates, because the duplicate-free set is
        # built from the whole concatenation.
        if len(args) < 1:
            return None
        containers = args[0]
        if not isinstance(containers, (tuple, frozenset, list)):
            return None
        total = 0
        for container in containers:
            try:
                total += len(container)
            except TypeError:
                return None
        return total
    return None


def _check_projected(name: str, args: list) -> None:
    """Refuse a call whose output would exceed the size caps.

    Same accept/reject decisions as the post-call guard, decided before the
    primitive runs. The message is worded exactly like the post-call
    guard's, so a caller cannot tell from the error which of the two
    caught it -- only from the fact that the allocation never happened.
    """
    if name == "repeat":
        # A scalar item makes repeat's result a collection: the post-call
        # guard caps it at _MAX_COLLECTION elements.
        if len(args) >= 2 and isinstance(args[1], int) and args[1] >= 0:
            if not isinstance(args[0], tuple) and args[1] > _MAX_COLLECTION:
                _refuse("collection too large",
                        f"{args[1]} elements (cap {_MAX_COLLECTION})")
        return
    projected = _projected_cells(name, args)
    if projected is not None and projected > _MAX_GRID_CELLS:
        _refuse("grid too large", f"{projected} cells (cap {_MAX_GRID_CELLS})")
    collection = _projected_collection(name, args)
    if collection is not None and collection > _MAX_COLLECTION:
        _refuse("collection too large",
                f"{collection} elements (cap {_MAX_COLLECTION})")


# manhattan and adjacent compare every cell of one patch with every cell of
# the other, and gravitate calls adjacent up to 42 times. The cost of the
# call is therefore quadratic in the cell count: a candidate that upscales a
# grid and then gravitates one object towards another asks for billions of
# cell comparisons per evaluation. On 2026-12-13 that stalled the
# eval-split sweep for five hours on exactly this candidate, reproducibly
# from the run's checkpoint, so every retry of that chunk died the same way.
#
# An ARC object has at most as many cells as the grid it came from (<= 900
# for a 30x30 task), so a larger patch is a scaled-up artefact rather than an
# object. The bound below refuses those calls before they run.
_MAX_PATCH_CELLS = 1000
_QUADRATIC = ("manhattan", "adjacent", "gravitate")


def _check_quadratic(name: str, args: list) -> None:
    """Refuse a quadratic-cost call on a patch bigger than an ARC object."""
    if name not in _QUADRATIC or len(args) < 2:
        return
    for arg in args[:2]:
        try:
            n = len(arg)
        except TypeError:
            return
        if n > _MAX_PATCH_CELLS:
            _refuse("patch too large", f"{n} cells (cap {_MAX_PATCH_CELLS})")


# product and prapply iterate the CARTESIAN product of two collections, so
# their cost is |a| x |b| and their result is a set of pairs. On 2026-12-16
# the eval-split sweep stalled again -- this time at epoch 242 of
# eval_split_b0_13m_seed2 -- on exactly this shape: upscale(in, SEVEN) ->
# asobject gives a 44,100-cell object, and product(obj, obj) asks for 1.9
# billion pairs. The process reached 18 GB before it was killed. The
# post-call collection guard could not see it, because the set was already
# built by then.
#
# For product the refusal can be EXACT: the number of distinct pairs is
# distinct(a) x distinct(b), because (i, j) equals (i', j') exactly when i
# equals i' and j equals j'. So the projection below reproduces the
# post-call guard's decision call for call -- the same calls are refused,
# only the refusal moves earlier.
#
# prapply's result size depends on the function (it may collapse distinct
# pairs onto one value), so there the product size is a WORK bound. It
# refuses the calls whose cartesian iteration is too large to finish inside
# one evaluation -- the same kind of bound as _check_quadratic above.

def _distinct_count(value) -> int | None:
    """Number of distinct elements in a collection, or None if unknown.

    Only containers are counted: calling ``set()`` on a generator would
    consume it.
    """
    if not isinstance(value, (tuple, frozenset, list)):
        return None
    try:
        return len(set(value))
    except TypeError:
        return None


def _check_cartesian(name: str, args: list) -> None:
    """Refuse a cartesian-product call that is too large to finish."""
    if name == "product":
        # product(a, b) -> frozenset((i, j) for j in b for i in a)
        if len(args) < 2:
            return
        da = _distinct_count(args[0])
        db = _distinct_count(args[1])
        if da is None or db is None:
            return
        if da * db > _MAX_COLLECTION:
            # Worded like the post-call guard's message, because for
            # product the two counts are the same number: the result is a
            # frozenset of distinct pairs, so it holds exactly
            # distinct(a) x distinct(b) elements.
            _refuse("collection too large",
                    f"{da * db} elements (cap {_MAX_COLLECTION})")
        return
    if name == "prapply":
        # prapply(fn, a, b) -> frozenset(fn(i, j) for j in b for i in a)
        if len(args) < 3:
            return
        try:
            work = len(args[1]) * len(args[2])
        except TypeError:
            return
        if work > _MAX_COLLECTION:
            _refuse("collection too large",
                    f"{work} pairs (cap {_MAX_COLLECTION})")


# ---------------------------------------------------------------------------
# The guarded primitive.
#
# Until now the interpreter's guards only ever saw the OUTERMOST call. A
# candidate that handed a primitive to another primitive -- ``lbind``,
# ``rbind``, ``compose``, ``chain``, ``fork``, ``power``, ``matcher``,
# ``apply``, ``valmax``, ``argmax``, ... -- handed over the RAW function,
# so every call the closure made afterwards escaped every guard there is.
#
# That is not a theoretical hole. On 2026-12-16 a candidate built
#
#     x0 = height(I)
#     x1 = hsplit(I, x0)
#     x2 = power(asobject, x0)      # asobject applied 30 times
#     x4 = valmax(x1, x2)           # called once per split, plus once more
#
# ``asobject`` applied to an OBJECT DOUBLES it (a cell of an object is a
# 2-tuple, so it yields two entries), so the thirty applications asked
# for 30 * 2**30 elements. The interpreter never saw a single one of
# them: ``valmax``'s call to ``compfunc`` is inside the primitive. The
# process reached 17.7 GB before it was killed.
#
# So a primitive handed to another primitive is now handed over as a
# GUARDED wrapper: it re-runs the pre-call checks with the arguments it
# is actually called with, and checks the result before it can be kept.
# Every primitive call in the system -- outermost or nested -- now goes
# through the same checks.
# ---------------------------------------------------------------------------


class _Budget:
    """What one candidate evaluation has spent so far."""

    __slots__ = ("cells", "calls")

    def __init__(self):
        self.cells = 0
        self.calls = 0

    def reset(self):
        self.cells = 0
        self.calls = 0


_BUDGET = _Budget()


def _guarded_call(name: str, fn: Callable, args: tuple):
    """Call a primitive with every guard in force."""
    _BUDGET.calls += 1
    if _BUDGET.calls > _MAX_EVAL_CALLS:
        _refuse("too many calls",
                f"{_BUDGET.calls} primitive calls in one evaluation "
                f"(cap {_MAX_EVAL_CALLS})")
    _check_projected(name, args)
    _check_quadratic(name, args)
    _check_cartesian(name, args)
    out = fn(*args)
    _check_size(out)
    _BUDGET.cells += _materialised_cells(out)
    if _BUDGET.cells > _MAX_EVAL_CELLS:
        _refuse("evaluation too large",
                f"{_BUDGET.cells} cells materialised in one evaluation "
                f"(cap {_MAX_EVAL_CELLS})")
    return out


def _make_guarded(name: str, fn: Callable, arity: int) -> Callable:
    """Build the guarded wrapper for a primitive of the given arity.

    The arity is preserved because ``lbind`` and ``rbind`` read
    ``function.__code__.co_argcount`` to decide how many arguments they
    are fixing -- a wrapper with the wrong arity would silently change
    what the candidate's program means.
    """
    if arity == 0:
        def call():
            return _guarded_call(name, fn, ())
    elif arity == 1:
        def call(a):
            return _guarded_call(name, fn, (a,))
    elif arity == 2:
        def call(a, b):
            return _guarded_call(name, fn, (a, b))
    elif arity == 3:
        def call(a, b, c):
            return _guarded_call(name, fn, (a, b, c))
    elif arity == 4:
        def call(a, b, c, d):
            return _guarded_call(name, fn, (a, b, c, d))
    else:
        raise ExecutionError(f"primitive {name} has an unsupported arity")
    call.__name__ = name
    return call


# name -> (the function the wrapper was built around, the wrapper).
#
# The function is stored alongside the wrapper because the registry is
# REPLACEABLE: the open-world experiment swaps the whole registry to
# change the world's semantics (``_interp.PRIMITIVES = ...``). A cache
# keyed by name alone would keep handing out the wrapper built around
# the OLD implementation, and the world change would silently not
# happen for any primitive that was reached through a closure.
_GUARDED: dict[str, tuple[Callable, Callable]] = {}


def _guarded_primitive(name: str) -> Callable:
    """The guarded wrapper for a primitive, built once and reused."""
    signature = PRIMITIVES[name]
    fn = signature.fn
    cached = _GUARDED.get(name)
    if cached is not None and cached[0] is fn:
        return cached[1]
    # The wrapper's arity is the ARITY OF THE FUNCTION, not of the
    # registry entry: `lbind` and `rbind` read it off the function, so
    # this is what keeps a relabelled primitive meaning the same thing.
    arity = getattr(getattr(fn, "__code__", None), "co_argcount", None)
    if arity is None:
        arity = signature.arity
    wrapper = _make_guarded(name, fn, arity)
    _GUARDED[name] = (fn, wrapper)
    return wrapper


def primitive_name_of(value) -> str | None:
    """The name of the primitive a callable is, or None if it is not one.

    A callable can be the raw primitive function or the GUARDED wrapper
    the interpreter hands to closures -- both name the same primitive.
    The world-model planner classifies argument values back into IR, so
    it has to recognise both; otherwise a primitive that reached it
    through a closure would be classified as an opaque literal.
    """
    for name, signature in PRIMITIVES.items():
        if signature.fn is value:
            return name
    for name, (_fn, wrapper) in _GUARDED.items():
        if wrapper is value:
            return name
    return None


def _invoke(callee, argvals: list, regs: list, abstractions: dict):
    """Call a ("prim"|"abstr"|"reg", ...) callee on already-evaluated args."""
    fkind, fpayload = callee
    if fkind == "prim":
        # Every primitive call goes through the guarded wrapper, so the
        # pre-call checks run with the arguments the primitive is really
        # called with and the result is checked before it is kept.
        return _guarded_call(fpayload, PRIMITIVES[fpayload].fn, tuple(argvals))
    if fkind == "abstr":
        if fpayload not in abstractions:
            raise ExecutionError(f"unknown abstraction {fpayload}")
        return _run_body(abstractions[fpayload], argvals, abstractions)
    if fkind == "reg":
        fn = regs[fpayload]
        if not callable(fn):
            raise ExecutionError("callee register not callable")
        out = fn(*argvals)
        _check_size(out)
        return out
    raise ExecutionError(f"bad callee kind {fkind}")


def _run_body(abstr, params: list, abstractions: dict):
    """Inline-execute an abstraction body. ("param", k) resolves to the
    bound call argument; the abstraction stays a single statement in the
    genome (one mutation/MDL unit) but expands here at run time."""
    regs: list[object] = []
    for st in abstr.body:
        args = []
        for kind, payload in st.args:
            if kind == "param":
                args.append(params[payload])
            elif kind == "reg":
                args.append(regs[payload])
            elif kind == "const":
                args.append(CONSTANTS[payload][0])
            elif kind == "prim":
                args.append(_guarded_primitive(payload))
            elif kind == "lit":
                args.append(payload)
            else:
                raise ExecutionError(f"bad body arg kind {kind}")
        out = _invoke(st.fn, args, regs, abstractions)
        _check_size(out)
        regs.append(out)
    if not regs:
        raise ExecutionError("empty abstraction body")
    return regs[-1]


def run(program: Program, grid: Grid, abstractions: dict | None = None) -> Grid:
    abstractions = abstractions or {}
    _BUDGET.reset()
    regs: list[object] = []
    for st in program.statements:
        try:
            args = []
            for kind, payload in st.args:
                if kind == "in":
                    args.append(grid)
                elif kind == "reg":
                    args.append(regs[payload])
                elif kind == "const":
                    args.append(CONSTANTS[payload][0])
                elif kind == "prim":
                    # A primitive handed to another primitive is handed
                    # over guarded: the closure it becomes must not be
                    # able to call it unguarded.
                    args.append(_guarded_primitive(payload))
                elif kind == "lit":
                    args.append(payload)
                else:
                    raise ExecutionError(f"bad arg kind {kind}")
            out = _invoke(st.fn, args, regs, abstractions)
            _check_size(out)
            regs.append(out)
        except ExecutionError:
            raise
        except RecursionError:
            raise ExecutionError("recursion")
        except Exception as e:  # noqa: BLE001 — candidate programs fail freely
            raise ExecutionError(f"{st.fn!r}: {type(e).__name__}") from None
    if not regs:
        raise ExecutionError("empty program")
    result = regs[-1]
    # Grid validation, O(rows + width) rather than O(cells): a real grid is a
    # non-empty tuple of equal-length tuples whose first row is all ints. This
    # rejects non-grids (1D tuples, frozensets, TupleTuple with a non-int first
    # row) cheaply; a malformed grid that slips through can never *equal* a
    # target grid downstream, so exactness of solves is preserved. (Was a full
    # per-cell isinstance scan — 79.5M calls / 32s in profiling.)
    if not (
        isinstance(result, tuple)
        and result
        and isinstance(result[0], tuple)
        and result[0]
    ):
        raise ExecutionError("result is not a grid")
    w = len(result[0])
    for row in result:
        if not isinstance(row, tuple) or len(row) != w:
            raise ExecutionError("result is not a rectangular grid")
    for v in result[0]:
        if not isinstance(v, int):
            raise ExecutionError("result is not an integer grid")
    return result


def run_safe(program: Program, grid: Grid, abstractions: dict | None = None) -> Grid | None:
    try:
        return run(program, grid, abstractions)
    except ExecutionError:
        return None


def run_abstraction(abstr, params: list, abstractions: dict | None = None):
    """Execute an abstraction's body directly with the given parameter values.

    The open-world arm uses this to evaluate an abstraction on a probe
    grid — its "witness", i.e. the record of what the abstraction
    computed when it was mined. Returns None on any execution error.
    """
    try:
        _BUDGET.reset()
        return _run_body(abstr, list(params), abstractions or {})
    except ExecutionError:
        return None


def run_trace(
    program: Program, grid: Grid, abstractions: dict | None = None
) -> list[object]:
    """Execute like run() but return every intermediate register value
    (for visualization). Raises ExecutionError on failure."""
    abstractions = abstractions or {}
    _BUDGET.reset()
    regs: list[object] = []
    for st in program.statements:
        try:
            args = []
            for kind, payload in st.args:
                if kind == "in":
                    args.append(grid)
                elif kind == "reg":
                    args.append(regs[payload])
                elif kind == "const":
                    args.append(CONSTANTS[payload][0])
                elif kind == "prim":
                    args.append(_guarded_primitive(payload))
                else:
                    args.append(payload)
            out = _invoke(st.fn, args, regs, abstractions)
            _check_size(out)
            regs.append(out)
        except ExecutionError:
            raise
        except Exception as e:  # noqa: BLE001
            raise ExecutionError(f"{st.fn!r}: {type(e).__name__}") from None
    return regs
