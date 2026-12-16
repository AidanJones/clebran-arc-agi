"""Deterministic, exception-guarded interpreter for the linear program IR.

Execution either returns a Grid or raises ExecutionError. Anything else a
buggy candidate can do (type errors inside primitives, unhashable args,
infinite-ish blowups) is converted to ExecutionError so fitness evaluation
can treat all failures uniformly.
"""
from __future__ import annotations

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


def _check_size(value) -> None:
    if isinstance(value, tuple) and value and isinstance(value[0], tuple):
        if len(value) * len(value[0]) > _MAX_GRID_CELLS:
            raise ExecutionError("grid too large")
    elif isinstance(value, (frozenset, tuple)) and len(value) > _MAX_COLLECTION:
        raise ExecutionError("collection too large")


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
    return None


def _check_projected(name: str, args: list) -> None:
    """Refuse a call whose output would exceed the size caps.

    Same accept/reject decisions as the post-call guard, decided before the
    primitive runs.
    """
    if name == "repeat":
        # A scalar item makes repeat's result a collection: the post-call
        # guard caps it at _MAX_COLLECTION elements.
        if len(args) >= 2 and isinstance(args[1], int) and args[1] >= 0:
            if not isinstance(args[0], tuple) and args[1] > _MAX_COLLECTION:
                raise ExecutionError("collection too large")
        return
    projected = _projected_cells(name, args)
    if projected is not None and projected > _MAX_GRID_CELLS:
        raise ExecutionError("grid too large")
    collection = _projected_collection(name, args)
    if collection is not None and collection > _MAX_COLLECTION:
        raise ExecutionError("collection too large")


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
            raise ExecutionError("patch too large")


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
            raise ExecutionError("collection too large")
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
            raise ExecutionError("collection too large")


def _invoke(callee, argvals: list, regs: list, abstractions: dict):
    """Call a ("prim"|"abstr"|"reg", ...) callee on already-evaluated args."""
    fkind, fpayload = callee
    if fkind == "prim":
        _check_projected(fpayload, argvals)
        _check_quadratic(fpayload, argvals)
        _check_cartesian(fpayload, argvals)
        return PRIMITIVES[fpayload].fn(*argvals)
    if fkind == "abstr":
        if fpayload not in abstractions:
            raise ExecutionError(f"unknown abstraction {fpayload}")
        return _run_body(abstractions[fpayload], argvals, abstractions)
    if fkind == "reg":
        fn = regs[fpayload]
        if not callable(fn):
            raise ExecutionError("callee register not callable")
        return fn(*argvals)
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
                args.append(PRIMITIVES[payload].fn)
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
                    args.append(PRIMITIVES[payload].fn)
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
        return _run_body(abstr, list(params), abstractions or {})
    except ExecutionError:
        return None


def run_trace(
    program: Program, grid: Grid, abstractions: dict | None = None
) -> list[object]:
    """Execute like run() but return every intermediate register value
    (for visualization). Raises ExecutionError on failure."""
    abstractions = abstractions or {}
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
                    args.append(PRIMITIVES[payload].fn)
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
