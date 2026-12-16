# The eval-split sweep stalled a third time, on a quadratic primitive (2026-12-16)

**Status:** diagnosed, fixed, verified. The sweep is being resumed from its
checkpoint.

Reproduction: the measurement script below is quoted inline; the permanent
checks are [`tests/test_fast_primitives.py`](../../tests/test_fast_primitives.py)
and the 400-solver gate.

This is the **third** stall of the same run, and the third distinct hazard.
The first two are recorded in
[`2026-12-13_eval_split_stall/`](../2026-12-13_eval_split_stall/README.md)
(memory and time: an oversized grid, and `manhattan`/`gravitate` on a
44,100-cell patch) and
[`2026-12-16_cartesian_stall/`](../2026-12-16_cartesian_stall/README.md)
(the cartesian product). Both of those were *guards*: they refuse a call
before it runs. This one is different, and the difference is the point.

---

## What happened

With the 2026-12-13 and 2026-12-16 guards in place, the eval-split sweep
reached `eval_split_b0_13m_seed3`, resumed from epoch 60, wrote epoch 61 —
and then grew to **10.6 GB** of resident memory over the next three minutes
and had to be killed to keep the machine usable. The chunk's own 2,500 MB
ceiling never fired, because the ceiling is checked between tasks and the
memory went up inside one of them.

## The diagnosis

The eval-split's primitive pool is **all 160 primitives**; the stage-1
subset's is 69. That difference matters, and it retroactively weakens the
December fix's justification:

> A direct measurement on stage-1 (B0, 300k evals, instrumented) found the
> largest patch handed to the quadratic family was 900 cells — a whole grid
> — and no `manhattan`/`adjacent`/`gravitate` call at all.
> — `2026-12-13_eval_split_stall/README.md`

`manhattan`, `adjacent` and `gravitate` are **not in stage-1's pool at
all**. That measurement could not have observed them. The guard was
justified against a subset on which the primitives are unreachable, while
the eval split — the only sweep that uses all 160 — had them in reach the
whole time.

The second measurement is the one that matters:

```
n= 400  manhattan   0.116s   gravitate    2.584s
n= 625  manhattan   0.294s   gravitate    7.576s
n= 900  manhattan   0.519s   gravitate   18.386s
```

**900 cells is the size of a whole 30×30 ARC task.** An object that big is
an ordinary object, not an artefact, and December's guard explicitly allows
it (its ceiling is 1,000 cells). But `gravitate` calls `adjacent` up to 42
times, and `adjacent` is defined as `manhattan(a, b) == 1` — which compares
every cell of `a` with every cell of `b`. So one `gravitate` call on two
ordinary ARC-sized objects costs **18.4 seconds per evaluation**.

The eval split evaluates every candidate on **400 tasks**. One such
candidate therefore costs 400 × 18.4 s ≈ **2 hours**, and it also churns
through enough transient allocations to push the process into gigabytes of
unreturned allocator memory. That is the 10.6 GB, and that is the stall.

## The fix

Not a guard. The three primitives are quadratic for a reason that can be
removed rather than policed, so
[`clebran/dsl/fast.py`](../../clebran/dsl/fast.py) reimplements them with
the same answers and a fraction of the cost. The vendored
`clebran/dsl/_vendor/dsl.py` is Hodel's arc-dsl and is left **unmodified**;
the registry substitutes the local versions.

**`adjacent(a, b)`** — the vendored definition asks "is the minimum L1
distance exactly 1?". That is answered by "do the patches share no cell, and
does some cell of `a` have a 4-neighbour in `b`?" — which is
O(|a| + |b|) with set lookups, instead of O(|a| × |b|).

The shared-cell clause is the part a naive rewrite gets wrong: the vendored
answer is False for overlapping patches, because their minimum distance is 0.
The first draft of the rewrite missed it; the equivalence test caught it on
2,736 of 4,000 random pairs, and it is now pinned by
`test_overlapping_patches_are_not_adjacent`.

**`manhattan(a, b)`** — identical definition, except `toindices(b)` is
computed once instead of once per cell of `a`.

**`gravitate(source, destination)`** — identical line for line, except the
adjacency test uses the fast `adjacent`. This override is necessary on its
own: the vendored `gravitate` resolves `adjacent` from its own module
globals, so replacing the registry's `adjacent` alone would have left the
18-second cost in place.

### The result

| | vendored | fast | speedup |
|---|---|---|---|
| `gravitate` on a 625-cell object | 7.95 s | 0.034 s | **236×** |
| `gravitate` on a 900-cell object | 20.41 s | 0.047 s | **435×** |

18.4 seconds per evaluation becomes 47 milliseconds.

## Why this does not change any frozen result

This is the strong kind of change: it returns the **same values**, so the
accept/reject set is untouched and no candidate's outcome differs.

**Equivalence, over many random shapes:**

| primitive | random pairs checked | mismatches |
|---|---|---|
| `adjacent` | 6,000 (incl. 327 empty-patch error cases) | **0** |
| `manhattan` | 2,000 | **0** |
| `gravitate` | 2,500 | **0** |

**The 400-solver reproduction gate**, fast vs vendored, solver by solver:

```
solvers parsed            : 400
reproduce exactly (fast)  : 399
reproduce exactly (vendor): 399
results that differ       : 0
VERDICT: identical
```

The substrate still reproduces Hodel's 399/400 solvers, and the fast
primitives produce byte-identical results to the vendored ones on every
solver.

**The frozen runs.** `scripts/verify_guards_against_frozen.py` replays every
program a frozen run actually solved, against the task's own input grid,
and compares the outcome with the guards on and off: 675 programs, 2,163
program × grid comparisons, **0 outcomes differ**.

## Verification

- `tests/test_fast_primitives.py` — 7 tests: equivalence with the vendored
  definitions for all three primitives over thousands of random shapes;
  overlapping patches are not adjacent; an empty patch is an error in both;
  the registry really uses the local versions; `gravitate` on a 900-cell
  object finishes in under a second.
- `tests/test_stage0.py` — the Stage-0 gate still passes.
- The full suite: 168 tests, all passing.

## What this does not change

- No frozen artefact was rewritten.
- No published text changed.
- The B3 replication is unaffected: stage-1's 69-primitive pool does not
  contain these primitives, so its search is byte-identical to before.
- The change makes the eval split's primitives *cheaper*, not different, so
  the sweep's results are the same numbers it would have produced — only
  the wall clock to get there collapses.
