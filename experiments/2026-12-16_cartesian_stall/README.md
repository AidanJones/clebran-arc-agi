# The eval-split sweep stalled a second time, on a cartesian product (2026-12-16)

**Status:** diagnosed, fixed, verified. The sweep is running again.

Reproduction: [`scripts/repro_interpreter_blowup.py`](../../scripts/repro_interpreter_blowup.py)
(hazard 3). Tests: [`tests/test_interpreter_size_guard.py`](../../tests/test_interpreter_size_guard.py).
Frozen-artifact check: [`scripts/verify_guards_against_frozen.py`](../../scripts/verify_guards_against_frozen.py).

This is the second stall of the same run, and it is a *different* hazard from
the one recorded in
[`2026-12-13_eval_split_stall/`](../2026-12-13_eval_split_stall/README.md).
The first fix was necessary but not sufficient: it closed the memory blow-up
and the quadratic-time primitives, and the sweep then made another five hours
of progress before stopping dead in exactly the same way.

---

## What happened

The sweep was resumed on 2026-12-16 at 08:33 with the 2026-12-13 fix in
place. It picked up `eval_split_b0_13m_seed2` from its checkpoint (epoch 240,
12,717,131 evals), wrote epoch 241 in 68.7 s — and then nothing for two
hours and forty-five minutes, while the process grew to **18 GB** of resident
memory. The machine was at the point where the sweep had to be killed.

The crash is reproducible from the run's checkpoint, exactly as in December:
resuming the chunk regenerates the same candidates in the same order and
reaches the same candidate.

## The diagnosis

The chunk was re-run under `faulthandler`, which dumped the stack every
30 s. Across 182 dumps the picture was unambiguous: 19 of them were inside

```
clebran/dsl/_vendor/dsl.py:420 in product
```

which is

```python
def product(a: Container, b: Container) -> FrozenSet:
    """ cartesian product """
    return frozenset((i, j) for j in b for i in a)
```

The candidate was the same shape as December's, one step further on:

```
upscale(in, SEVEN)          -> a 210x210 grid, 44,100 cells
asobject(reg0)              -> an object with 44,100 cells
product(reg1, reg1)         -> 44,100 x 44,100 = 1.9e9 pairs
```

**1.9 billion pairs**, each a two-element tuple, built into a `frozenset`
before anything could refuse them. That is the 18 GB.

The December fix did not catch it because it was looking in the wrong place:
`_check_projected` covers the primitives that *grow a grid* (upscale, canvas,
concat, repeat), and `_check_quadratic` covers the primitives that *compare
two patches cell by cell* (manhattan, adjacent, gravitate). `product` does
neither — it is a **cartesian** primitive, and it was unguarded.

`prapply(fn, a, b)` has the identical shape (`frozenset(fn(i, j) for j in b
for i in a)`) and was equally unguarded.

## The fix

A third guard, `_check_cartesian`, in
[`clebran/dsl/interpreter.py`](../../clebran/dsl/interpreter.py), again running
*before* the primitive.

**For `product` the refusal is exact.** The number of *distinct* pairs in the
result is exactly

```
distinct(a) x distinct(b)
```

because `(i, j)` equals `(i', j')` exactly when `i` equals `i'` and `j`
equals `j'`. The post-call collection guard refuses when the result has more
than `_MAX_COLLECTION` (500,000) elements; the pre-call projection refuses
when `distinct(a) x distinct(b)` exceeds the same number. **The two decisions
are identical for every possible input** — the set is simply never built. The
accept/reject set of the interpreter is unchanged.

**For `prapply` the refusal is a work bound.** Its result size depends on the
function (it may collapse distinct pairs onto one value), so the bound is on
the cartesian *iteration* rather than on the result. This is the same kind of
bound as `_check_quadratic`: it refuses calls whose iteration cannot finish
inside one evaluation.

With the guard on, the stalling candidate is refused in **48 ms**.

## Why this does not change any frozen result

**Direct check.** `scripts/verify_guards_against_frozen.py` replays every
program that a frozen run actually solved — every `solve` event in
`logs/*.jsonl`, against the task's own input grid — and compares the
outcome with the guards on and with them off:

```
solve events found in frozen logs : 642
program x grid comparisons run    : 2062
outcomes that differ              : 0
```

Not one frozen solved program changes its result, its error, or its error
message.

**The algebraic check.** For `product` the guard is exact, so no candidate
anywhere — not just the solved ones — can change its accept/reject decision.

**For `prapply`, the bound is a work bound**, so the argument is the one the
December fix already used. The primitive census over the replayed frozen
solved programs:

| primitive | uses in frozen solved programs |
|---|---|
| `product` | 2 |
| `prapply` | **0** |
| `manhattan` | 0 |
| `adjacent` | 0 |
| `gravitate` | 0 |

`prapply` appears in none of them, so no frozen run's solved program is
affected. And the bound only refuses calls that iterate more than 500,000
times — over half a second of work *per evaluation*. A frozen run managed
4M evaluations in ~28 minutes, i.e. ~0.4 ms per evaluation; a single
candidate costing half a second would have dominated the run, so no frozen
run can have contained one.

**Caveat, stated plainly.** As in December, the frozen logs record the
programs that were *solved*, not every candidate that was evaluated. For
`product` this does not matter — the guard is exact. For `prapply` the
statement is "no frozen run's solved program used it, and no frozen run can
have contained a candidate slow enough to be refused", which is the strongest
statement the artefacts support.

## Verification

- `tests/test_interpreter_size_guard.py` — 11 tests. The four new ones: the
  stalling candidate is refused in under a second; the accept/reject set for
  `product` is **unchanged** across five collection shapes, compared against
  the pre-fix behaviour with the same error message; a product that fits is
  still accepted and still evaluates; `prapply`'s work bound refuses the
  huge cartesian iteration immediately.
- `scripts/repro_interpreter_blowup.py` — now reports three hazards; the
  third is the cartesian product, refused in 48 ms.
- `scripts/verify_guards_against_frozen.py` — 642 programs, 0 differences.

## What this does not change

- No frozen artefact was rewritten. The fix reads them; it does not edit them.
- No published text changed.
- The B3 replication is unaffected: it runs on stage-1, where the guards do
  not fire (the largest patch stage-1 ever hands to a guarded primitive is
  900 cells, a whole grid).
- The eval-split sweep's first two runs (B0 seed 1 and seed 4) were completed
  under the December interpreter; the rest are produced under the current
  one. That is recorded in §P of STATUS.md. The comparison the sweep exists
  to make — B0 vs B5 at matched compute — is between arms, and both arms of
  the remaining runs are produced under the same interpreter.
