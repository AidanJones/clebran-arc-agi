# A batch of guards: catch a memory error before it happens, and say so (2026-12-17)

**Status:** implemented, verified. The eval-split sweep is being resumed with
the guards in place.

This is the **fifth** hazard of the same sweep, and the first one that is not
a single missing check. The previous four were all fixed by adding one
projection or one bound each
([`2026-12-13_eval_split_stall/`](../2026-12-13_eval_split_stall/README.md),
[`2026-12-16_cartesian_stall/`](../2026-12-16_cartesian_stall/README.md),
[`2026-12-16_quadratic_cost/`](../2026-12-16_quadratic_cost/README.md)).
The fifth one was different: the guards were not missing, they were
**escapable**.

---

## What happened

`eval_split_b0_13m_seed3` was resumed from its checkpoint (epoch 60) and
grew to **17.7 GB** of resident memory in about four minutes — 1.1 GB on one
sample, 8.9 GB on the next, and still climbing. The chunk's own 2,500 MB
ceiling could not fire: the ceiling is checked between tasks, and the memory
went up inside a single one. The driver and the chunk were killed by hand to
protect the machine; B3 (running alongside) was unaffected.

The first two attempts at diagnosing this were *wrong*, and it is worth
recording why, because the wrongness is instructive:

- The crash was reported as a Windows **access violation** with a
  faulthandler dump pointing at `loader.py`, `lineage.py:611`,
  `_tournament`, `genome.py:140` and `dsl.py:1494 in cellwise`. Line 1494 is
  inside `compress`, not `cellwise` — the frames were corrupted. The
  *unpatched* production chunk did **not** crash: it ballooned to 17.3 GB
  and had to be killed. The access violation was an artefact of the
  diagnostic instrumentation.
- `faulthandler.dump_traceback_later` changes the failure mode and reports
  scattered, wrong frames. It must not be used to identify the culprit.

What worked was tracing **every primitive call to a flushed file** and
freezing the trace when the process ran out of memory. The trace stopped at
call 658,513:

```
658509 height   ['grid[rows=30 w0=30 true=900]']
658510 hsplit   ['grid[rows=30 w0=30 true=900]', 'n/a']
658511 power    ['n/a', 'n/a']
658512 greater  ['n/a', 'n/a']
658513 valmax   ['grid[rows=30 w0=30 true=900]', 'n/a']
```

with the trace's byte-length unchanged while RSS climbed from 1.1 GB to
8.9 GB. The candidate, reconstructed from the register trace:

```
x0 = height(I)
x1 = hsplit(I, x0)
x2 = power(asobject, x0)      # asobject applied 30 times
x3 = greater(x0, x0)
x4 = valmax(x1, x2)           # called once per split, plus once more
```

## Why it blew up

`asobject` is

```python
frozenset((v, (i, j)) for i, r in enumerate(grid) for j, v in enumerate(r))
```

It enumerates the container and then enumerates **each element of it**. For a
grid, each element is a row, so it yields one entry per cell. For an
**object**, each element is a `(value, (row, col))` pair — a 2-tuple — so it
yields **two** entries per cell. `asobject` applied to an object therefore
**doubles** it, and applied *n* times it asks for `2**n` times the memory.

`power(asobject, 30)` on a 30-cell strip asks for `30 * 2**30` elements.
`valmax` calls the closure once per split (30 of them) plus once more on the
winner. The first call was already fatal.

## Why the guards did not catch it

**Every guard the interpreter had was looking at the wrong call.**

The interpreter's checks ran inside `_invoke`, on the *outermost* call. But
`valmax` is

```python
def valmax(container, compfunc):
    return compfunc(max(container, key=compfunc, default=0))
```

— the call to `compfunc` happens **inside** the primitive, and `compfunc` is
a closure built by `power`/`lbind`/`rbind`/`compose` out of the **raw**
primitive function. So the interpreter never saw a single one of the thirty
`asobject` calls. `max(..., key=compfunc)` calls the key function once per
element, and `valmax` then calls it once more.

This is not specific to `valmax`. Every higher-order primitive in the DSL —
`lbind`, `rbind`, `compose`, `chain`, `fork`, `power`, `matcher`, `apply`,
`rapply`, `mapply`, `papply`, `mpapply`, `prapply`, `valmax`, `valmin`,
`argmax`, `argmin`, `order`, `sortby` — calls back into user code, and every
one of them did so **unguarded**.

And the hazard is not confined to the eval split. Stage-1's 69-primitive pool
contains `apply`, `argmax`, `argmin`, `compose`, `lbind`, `mapply`, `papply`
and `rbind`. It does **not** contain `asobject`, `power` or `valmax` — which
is why this particular candidate is eval-split-only — but the *class* of
hazard is reachable from stage-1.

## The batch

Six guards, in four places.

### 1. The guarded primitive (`clebran/dsl/interpreter.py`)

A primitive handed to another primitive is now handed over as a **guarded
wrapper**: it re-runs the pre-call checks with the arguments it is really
called with, and checks the result before it can be kept. Every primitive
call in the system — outermost or nested — now goes through the same checks.

The wrapper keeps the primitive's **arity**, because `lbind` and `rbind` read
`function.__code__.co_argcount` to decide how many arguments they are fixing.
A wrapper with the wrong arity would silently change what a candidate's
program *means*, which would be a change to the search space rather than a
safety improvement. `tests/test_memory_guards.py` pins this.

### 2. The `asobject` projection

The number of elements `asobject(value)` produces is exactly
`sum(len(e) for e in value)` — it enumerates the container, then enumerates
each element of it. No two entries can collide (the second component of every
entry is the unique outer/inner index pair it was built from), so the count
is **exact**, and the pre-call projection reproduces the post-call guard's
decision call for call.

With it, the doubling chain is refused at the point where it would cross the
collection cap — the 17.7 GB balloon becomes a **3.2-second refusal**.

Also added: an exact projection for `cellwise` (the result has `a`'s shape)
and a peak-memory projection for `merge` (the sum of its containers' lengths,
which is what the concatenation costs even when the result deduplicates).

### 3. The per-evaluation budget

Each value is capped, but their **sum** was not. A candidate that builds
five hundred maximum-size grids one after the other satisfies every per-value
limit and still wants hundreds of megabytes. The budget counts the cells
materialised by one evaluation (4,000,000 — about 32 MB of cells) and the
primitive calls it makes (1,000,000 — a time backstop for fan-out).

### 4. The size metric

The grid metric was `rows x (width of the first row)`. A grid whose first row
is one cell wide but whose other rows are wide was measured as if it were
tiny. A grid tall enough to be ragged is now measured exactly. (No primitive
produces a ragged grid — they are all rectangular — so this is defence in
depth against malformed *data*, which is what the loader guard below is for.)

### 5. The loader guard (`clebran/data/loader.py`)

Loading a task is the first place a grid enters the process, so it is the
first place a grid can be **refused**. A task file whose grid is over
100×100 (10,000 cells), or that is ragged, or that is empty, is refused with
a message that names the file, the grid, and the limit:

```
training/huge: grid is 200x200, over the 100x100 limit (an ARC-AGI-1 grid is at most 30x30)
```

ARC-AGI-1's largest grid across all 800 task files is 30×30 (900 cells), so
no real task is affected — verified by loading all 800.

### 6. The feedback channel

A refused candidate is an ordinary outcome: it scores zero. Without a
counter, a search grinding against a wall looks exactly like a healthy one.
So every refusal is counted by reason, and the counts ride along on **every
record the run log writes**:

```json
{"event": "epoch", "epoch": 61, "evals": 4537130, "solved": 8,
 "guard_refusals": {"collection too large": 14, "grid too large": 3}}
```

Differencing consecutive records gives the refusals of any single epoch.

The run's **total** refusal count is a different thing, and it is kept
where the run's contract needs it: in the evaluator, which travels with
the checkpoint. A long run is executed as a series of chunks in fresh
processes, and the interpreter's counters are per process — so a count
read from them would differ between a chunked run and an uninterrupted
one, and `tests/test_chunked_runs.py` requires the two summaries to
match field for field. The evaluator's count is carried across the chunk
boundary in the checkpoint, so both report the same total.

`Evaluator.guard_refusals()` exposes the count programmatically.

## The refusals explain themselves

Every guard says what was too big and what the limit is:

```
collection too large: 983040 elements (cap 500000)
grid too large: 360000 cells (cap 160000)
evaluation too large: 5000000 cells materialised in one evaluation (cap 4000000)
patch too large: 44100 cells (cap 1000)
```

## What this does not change

The batch adds refusals, so it is *stricter* than the code it replaces. The
argument that it does not change any result is therefore an empirical one,
and it is checked two ways.

**The frozen runs.** `scripts/verify_guards_against_frozen.py` replays every
program a frozen run actually solved, against the task's own input grid, and
compares the outcome with the **whole batch** on and off — the guarded
primitive goes back to calling the raw function, and a primitive handed to
another primitive is handed over raw again, exactly as it was before:

| check | result |
|---|---|
| solve events found in frozen logs | 4,779 |
| program × grid comparisons run | 14,600 |
| **outcomes that differ** | **0** |
| guard refusals raised while replaying | none |

**The behaviour-preservation tests.** `tests/test_memory_guards.py` runs a
battery of higher-order programmes (lbind, rbind, compose, chain, power,
apply, valmax, argmax) with the guards on and off, and compares the whole
register trace, not just the final grid — so a closure that quietly computed
something else would show.

## Verification

- `tests/test_memory_guards.py` — 20 new tests: the balloon candidate is
  refused in seconds; the refusal explains itself; refusals are counted; a
  closure cannot call a primitive unguarded; `lbind` still binds the right
  number of arguments; guarded and unguarded closures compute the same
  values; the `asobject` projection is exact against reality; the loader
  refuses an oversized, a ragged and an empty grid and loads all 800 real
  tasks; the budget refuses a runaway evaluation and leaves a normal one
  alone; a ragged grid is measured by its real size; **the guard follows a
  replaced registry** (the open-world experiment changes the world's
  semantics by swapping the primitive registry, and a wrapper cached by
  name would have kept calling the old implementation).
- `tests/test_interpreter_size_guard.py` — 14 tests, unchanged and green:
  the earlier guards' accept/reject sets are still unchanged.
- `tests/test_fast_primitives.py` — 7 tests, unchanged and green.
- The frozen replay: 14,600 comparisons, 0 differences.
- All 800 ARC task files load under the new loader guard.

### Two bugs the verification found, and what they say

Both were found by the checks above, not by reading the code.

**A stale wrapper cache.** The wrapper for a primitive is cached — building
one per call would be wasteful. But the registry is *replaceable*: the
open-world experiment swaps the whole registry to change the world's
semantics. A cache keyed by name alone kept handing out the wrapper built
around the OLD implementation, so the world change silently did not happen
for any primitive reached through a closure. The cache now stores the
function it was built around and rebuilds when that changes. The open-world
test (`test_injection_keeps_tasks_solvable`) caught this.

**An empty row.** The new size metric looks at the first row of a grid to
decide what shape it is, and it indexed that row without checking that it
had one. A grid with zero-width rows (which `hsplit` produces when the
split count exceeds the width) raised `IndexError` instead of being
measured. The frozen replay caught this, on a program a frozen run had
actually solved.

Both are the kind of bug a guard batch is supposed to be free of, and both
were caught by a check that compares the new behaviour against the old one
on real data. That is the argument for running the frozen replay after
every change to the interpreter, and it is why the replay is a script in
the repository rather than a thing that was done once.

### The cost

The guards are on the hot path — every primitive call, every evaluation.
Measured against the same code with the whole batch switched off, on
programs of the shape the search actually evaluates:

| program | guarded | unguarded | overhead |
|---|---|---|---|
| `asobject` + `palette` | 599.7 µs | 590.2 µs | **+1.6%** |
| `upscale` by 2 | 1630.0 µs | 1607.3 µs | **+1.4%** |
| `mostcolor` | 287.4 µs | 294.5 µs | **−2.4%** |
| `objects` | 3.3 µs | 3.4 µs | **−1.3%** |

(The first measurement of this said +58%, and it was wrong: the two
variants were always run in the same order, so the first one in each pair
paid the warm-up cost. Interleaving the order and keeping the minimum of
five repetitions per variant is what makes the number mean something.)

## What this does not change

- No frozen artefact was rewritten.
- No published text changed.
- The B3 replication is unaffected: its 69-primitive pool cannot build the
  doubling chain (`asobject`, `power` and `valmax` are not in it), and the
  frozen replay confirms that every program it solved evaluates identically.
- The guards only ever *refuse* candidates; they never change the value a
  candidate computes.
