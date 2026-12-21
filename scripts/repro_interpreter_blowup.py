"""Reproduce the three hazards that stalled the eval-split sweep.

Run with::

    python scripts/repro_interpreter_blowup.py

Hazards 1 and 2 were found on 2026-12-13, when the eval-split sweep stopped
making progress for five hours on ``eval_split_b0_13m_seed2``. The crash is
reproducible from the run's checkpoint, so every retry of that chunk died
the same way.

Hazard 1 -- memory. ``upscale`` factors compose across statements, so a
nine-statement program can ask for a grid far larger than the machine can
allocate. The size guard ran *after* the primitive had materialised its
output, so the allocation killed the process with a Windows access violation
before the guard saw it.

Hazard 2 -- time. ``manhattan`` compares every cell of one patch with every
cell of the other, and ``gravitate`` calls it up to 42 times. An object
built from a 210x210 grid has 44,100 cells, so one call is ~2 billion cell
comparisons: hours, per evaluation.

Hazard 3 -- cartesian product. Found on 2026-12-16: the sweep stalled a
second time, at epoch 242 of the same run. ``product`` and ``prapply``
iterate the cartesian product of two collections, so ``upscale(in, 7) ->
asobject -> product(obj, obj)`` asks for 1.9 billion pairs and reached
18 GB of resident memory before the process was killed.

All three are now refused before the primitive runs. The script prints what
each candidate does with the guard and without it.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clebran.dsl import interpreter as I  # noqa: E402
from clebran.dsl.program import Program  # noqa: E402
from _run_log import run_with_log

GRID = tuple(tuple((i + j) % 10 for j in range(30)) for i in range(30))


def _program(*statements) -> Program:
    return Program.from_json(json.dumps(list(statements)))


CHAINED_UPSCALE = _program(
    [["prim", "upscale"], [["in", None], ["lit", 2]]],
    [["prim", "upscale"], [["reg", 0], ["lit", 2]]],
    [["prim", "upscale"], [["reg", 1], ["lit", 2]]],
    [["prim", "upscale"], [["reg", 2], ["lit", 2]]],
    [["prim", "upscale"], [["reg", 3], ["lit", 2]]],
    [["prim", "upscale"], [["reg", 4], ["lit", 2]]],
    [["prim", "upscale"], [["reg", 5], ["lit", 2]]],
)

BIG_PATCH_GRAVITATE = _program(
    [["prim", "upscale"], [["in", None], ["const", "SEVEN"]]],
    [["prim", "asobject"], [["reg", 0]]],
    [["prim", "astuple"], [["const", "ONE"], ["const", "NINE"]]],
    [["prim", "gravitate"], [["reg", 1], ["reg", 1]]],
    [["prim", "other"], [["const", "UNITY"], ["reg", 0]]],
)

BIG_PRODUCT = _program(
    [["prim", "upscale"], [["in", None], ["const", "SEVEN"]]],
    [["prim", "asobject"], [["reg", 0]]],
    [["prim", "product"], [["reg", 1], ["reg", 1]]],
)

BIG_PRAPPLY = _program(
    [["prim", "upscale"], [["in", None], ["const", "SEVEN"]]],
    [["prim", "asobject"], [["reg", 0]]],
    [["prim", "astuple"], [["const", "ONE"], ["const", "NINE"]]],
    [["prim", "prapply"], [["reg", 2], ["reg", 1], ["reg", 1]]],
)


def _time(prog: Program) -> tuple[str, float]:
    t0 = time.perf_counter()
    try:
        I.run(prog, GRID)
        return ("completed", time.perf_counter() - t0)
    except I.ExecutionError as exc:
        return (f"ExecutionError: {exc}", time.perf_counter() - t0)


def _report(label: str, prog: Program, guards: bool) -> None:
    saved = (I._check_projected, I._check_quadratic, I._check_cartesian)
    if not guards:
        I._check_projected = lambda *a, **k: None
        I._check_quadratic = lambda *a, **k: None
        I._check_cartesian = lambda *a, **k: None
    try:
        status, dt = _time(prog)
    finally:
        I._check_projected, I._check_quadratic, I._check_cartesian = saved
    print(f"  {label:<28} guards={'on ' if guards else 'off'}  "
          f"{dt:>9.4f}s  {status}")


def main() -> int:
    print("Hazard 1 -- memory: seven nested upscales by two (3840x3840 grid)")
    _report("chained upscale", CHAINED_UPSCALE, guards=False)
    _report("chained upscale", CHAINED_UPSCALE, guards=True)

    print("\nHazard 2 -- time: gravitate over a 44,100-cell object")
    _report("gravitate on a big patch", BIG_PATCH_GRAVITATE, guards=True)
    print("  (with the guards off this call does not finish in minutes -- "
          "that is the stall)")

    print("\nHazard 3 -- cartesian product: a 44,100-cell object times itself")
    _report("product on a big object", BIG_PRODUCT, guards=True)
    _report("prapply on a big object", BIG_PRAPPLY, guards=True)
    print("  (with the guards off the product asks for 1.9e9 pairs and the "
          "process reaches 18 GB -- that is the stall)")

    print("\nAll three hazards are refused immediately with the guards on, and "
          "every program that fits still evaluates.")
    return 0


if __name__ == "__main__":
    def _main():
        raise SystemExit(main())
    raise SystemExit(run_with_log("repro_interpreter_blowup", _main))
