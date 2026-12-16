# The eval-split sweep stalled for five hours on one candidate (2026-12-13)

**Status:** diagnosed, fixed, verified. The sweep is being resumed from its
checkpoint after the 2026-12-16 machine restart.

> **Follow-up (2026-12-16):** this fix was necessary but **not sufficient**.
> The sweep ran another five hours and then stalled again, on a *third*
> hazard in a family this fix did not cover: the cartesian primitives
> `product` and `prapply`. See
> [`2026-12-16_cartesian_stall/`](../2026-12-16_cartesian_stall/README.md).

Reproduction: [`scripts/repro_interpreter_blowup.py`](../../scripts/repro_interpreter_blowup.py).
Tests: [`tests/test_interpreter_size_guard.py`](../../tests/test_interpreter_size_guard.py).

---

## What happened

The eval-split sweep (roadmap §B1) was restarted on 2026-12-13 and made
progress to `eval_split_b0_13m_seed2`, epoch 8, 1,737,748 evals — then
nothing. The chunk wrote no further log line for **4 h 51 min** while
burning a core at 100 %, and the plan never moved on.

It was not a slow machine and not the checkpoint machinery: the chunk had
written its checkpoint at 1,502,039 evals, the chunk worker was alive and
accumulating CPU, and the plan's status was correct.

**The crash is reproducible from the run's checkpoint.** Resuming that chunk
regenerates the same candidates in the same order and dies in the same
place, so every retry of the chunk was a guaranteed five-hour stall. That
is why the sweep looked "parked" rather than "failing".

## The diagnosis

Two hazards, both in the interpreter's guard on candidate programs, both
found by running the chunk under `faulthandler`:

**Hazard 1 — memory.** The size guard ran *after* the primitive had
materialised its output:

```python
out = _invoke(st.fn, args, regs, abstractions)
_check_size(out)            # <- too late
```

`upscale` factors compose across statements, so a nine-statement program
can ask for a grid far larger than the machine can allocate. The allocation
kills the process with a Windows access violation before the guard sees it.
The faulthandler dump caught it inside a grid-building generator.

**Hazard 2 — time.** `manhattan` compares every cell of one patch with
every cell of the other, and `gravitate` calls `adjacent` (which calls
`manhattan`) up to 42 times:

```python
def manhattan(a, b):
    return min(abs(ai - bi) + abs(aj - bj)
               for ai, aj in toindices(a) for bi, bj in toindices(b))
```

The candidate that stalled the sweep was

```
upscale(in, SEVEN)          -> a 210x210 grid, 44,100 cells
asobject(reg0)              -> an object with 44,100 cells
gravitate(reg1, reg1)        -> 44,100 x 44,100 comparisons, up to 42 times
```

≈ 8 × 10¹⁰ cell comparisons **per evaluation**. The second faulthandler dump
caught the process inside `manhattan` → `toindices`.

## The fix

Two guards, both **before** the primitive runs, in
`clebran/dsl/interpreter.py`:

1. `_check_projected` — computes the size a primitive is about to produce
   for the primitives that can grow a grid (`upscale`, `hupscale`,
   `vupscale`, `canvas`, `hconcat`, `vconcat`, `repeat`) and refuses the
   call when it exceeds the same cap the post-call guard applies.
2. `_check_quadratic` — refuses `manhattan`, `adjacent` and `gravitate`
   when either patch has more than 1,000 cells. An ARC object has at most
   as many cells as the grid it came from (≤ 900 for a 30×30 task), so a
   larger patch is a scaled-up artefact rather than an object.

With the guards on, the stalling candidate is refused in **19 ms**.

## Why this does not change any frozen result

The project keeps frozen artefacts (paper 1's 160 frontier runs, the 15
stage-1 B5-4M logs, the eval-split pilot) and compares new runs against
them. So the fix has to be behaviour-preserving for everything that
already ran.

**The pre-call projection reproduces the post-call guard's metric exactly**
(`rows × width` for a grid), so for every candidate it refuses exactly the
calls the old code refused — the allocation simply never happens. The
accept/reject set is unchanged; only the timing of the refusal moves.

**The work bound bites only where the old code hung.** A frozen run
completed 4M evals in ~28 min, i.e. ~2,400 evals/s, ~0.4 ms per
evaluation. A candidate that takes hours — let alone the ~8 × 10¹⁰
comparisons above — cannot have been in those runs. And the frozen logs'
`primitive_usage` shows **no run ever solved a task with `manhattan`,
`adjacent` or `gravitate`** (frontier: 160 runs; stage-1: 15 runs; eval
split: 2 runs).

A direct measurement on stage-1 (B0, 300k evals, instrumented) found the
largest patch handed to the quadratic family was **900 cells** — a whole
grid — and no `manhattan`/`adjacent`/`gravitate` call at all. The 1,000-cell
bound is therefore above everything stage-1 does, and it refuses only the
44,100-cell object that caused the stall.

> **Correction (2026-12-16).** That measurement was taken on the wrong
> subset to justify a guard for the eval split. Stage-1's primitive pool is
> **69 primitives**; `manhattan`, `adjacent` and `gravitate` are **not in
> it**, so the instrumented run could not have observed them — "no call at
> all" was guaranteed by the pool, not by the search. The eval split's pool
> is **all 160 primitives**, so it had all three in reach the whole time,
> and a 900-cell object — an ordinary 30×30 task's worth of cells — costs
> **18.4 seconds** per `gravitate` call. The guard's 1,000-cell ceiling
> allows exactly that. The fix was to make the three primitives fast rather
> than to police them; see
> [`2026-12-16_quadratic_cost/`](../2026-12-16_quadratic_cost/README.md).

**Caveat, stated plainly:** the frozen logs record the programs that were
*solved*, not every candidate that was evaluated, so the argument above is
"no frozen run could have contained a candidate slow enough to be
refused", not a direct enumeration. It is the strongest statement the
artefacts support.

## Verification

- `scripts/repro_interpreter_blowup.py` — both hazards, with the guards on
  and off.
- `tests/test_interpreter_size_guard.py` — 7 tests: the stalling candidate
  is refused in under a second; a grid under the cap is still accepted and
  evaluates; the accept/reject set is unchanged for 12 representative
  programs; an oversized canvas and an oversized repeat are refused.
- **End to end:** the chunk that had stalled for five hours was re-run
  under the fix and **reached epoch 9** (1,795,785 evals) and went on to
  epoch 11, where the old run never got.
- Overhead: the guards are free. 4,000 programs timed with and without the
  projection: 0.151 s vs 0.180 s — within noise.

## What this does not change

- No frozen artefact was rewritten. The fix reads them; it does not edit
  them.
- No published text changed. The paper's tables are unaffected: the
  headline arms' numbers come from runs that finished, and the fix refuses
  nothing those runs contained.
- The B3 replication (roadmap §B3) is unaffected: it runs on stage-1,
  where the guards do not fire.
- The eval-split sweep's *own* numbers are new (its first two runs were
  completed under the old interpreter; the rest are being produced under
  the new one). That is recorded in §P of STATUS.md, because the
  comparison the sweep exists to make — B0 vs B5 at matched compute — is
  between arms, not between code versions, and both arms of the remaining
  runs are produced under the same interpreter.

## Also worth recording

**The ETA I gave before this was wrong.** I reported the sweep running at
~370 evals/s and finishing in 2–4 days. The measured wall-clock rate is
**1,164 evals/s** (a 150-second sample), so the sweep was always about a
day out, not four. The corrected figure is what makes running B3 and the
sweep at the same time worth considering.
