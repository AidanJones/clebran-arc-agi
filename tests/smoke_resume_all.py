"""Crash-and-resume round-trip test for every arm that supports it.

Each arm is run three times with identical arguments:

  1. reference - an uninterrupted run. This is the ground truth.
  2. crash     - the same run, killed immediately after the FIRST
                 checkpoint is written. This is the hard-kill equivalent
                 of a power cut / laptop crash.
  3. resume    - the same command again. It must find the checkpoint,
                 continue from the saved epoch, and finish with a summary
                 IDENTICAL to the reference.

Step 3 is the test that matters. The resumed run can only reproduce the
reference if the checkpoint round-trip preserved everything the search
depends on: the Lineage (including its per-task RNG substreams), the
Evaluator, the scheduler RNG and every arm-specific counter. A resume
that silently restarts from scratch, or that restores a partial state,
changes the search trajectory and fails the comparison.

The previous version of this script only re-ran *completed* runs. A
successful run clears its checkpoint, so those runs always started from
scratch - the script passed even if resume was completely broken. It
never produced a single ``resume`` event. This version actually kills a
run mid-flight and resumes it.

Run with:  uv run python -m tests.smoke_resume_all
           uv run python -m tests.smoke_resume_all --arm b5a2
           uv run python -m tests.smoke_resume_all --budget 200000
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Callable

from clebran.baselines.b0 import run_b5, run_b5_dream, run_b5_dream_near_miss
from clebran.baselines.b5_a2 import run_single as run_b5a2
from clebran.baselines.b5_l1_planner import run_single as run_b5l1p
from clebran.baselines.b5_l1_proposer import run_single as run_b5l1
from clebran.baselines.b5_planner import run_single as run_b5planner
from clebran.baselines.common import Checkpoint

SEED = 7701
LOGS = Path("logs")

# Per-arm budgets. The b0 family clears its frontier subset cheaply; the
# L1 arms need a budget above their ~130k-eval seeding phase, otherwise
# the very first epoch already exhausts the budget and there is nothing
# left for the resumed run to do.
ARMS: dict[str, tuple[Callable[..., dict], int]] = {
    "b5": (run_b5, 120_000),
    "b5d": (run_b5_dream, 120_000),
    "b5dnm": (run_b5_dream_near_miss, 120_000),
    "b5p": (run_b5planner, 220_000),
    "b5a2": (run_b5a2, 220_000),
    "b5l1": (run_b5l1, 220_000),
    "b5l1p": (run_b5l1p, 220_000),
}


class _SimulatedCrash(RuntimeError):
    """Emulates a hard kill (power loss) right after a checkpoint write."""


def _cleanup(name: str) -> None:
    for ext in (".jsonl", ".ckpt.pkl", ".ckpt.pkl.tmp"):
        p = LOGS / f"{name}{ext}"
        if p.exists():
            p.unlink()


def _events(name: str) -> list[dict]:
    path = LOGS / f"{name}.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def _run_until_crash(fn: Callable[..., dict], **kwargs) -> int:
    """Run ``fn`` but abort it right after the FIRST checkpoint is written.

    The checkpoint itself is written for real, so the resumed run has
    genuine state to load; only the process is then killed. Returns the
    number of checkpoints written before the kill (0 means the arm never
    checkpointed, e.g. because its seeding phase already blew the
    budget).
    """
    original_save = Checkpoint.save
    written = {"n": 0}

    def save_then_crash(self, *args, **kw):
        original_save(self, *args, **kw)
        written["n"] += 1
        raise _SimulatedCrash("simulated hard kill after checkpoint write")

    Checkpoint.save = save_then_crash
    try:
        fn(**kwargs)
    except _SimulatedCrash:
        pass
    finally:
        Checkpoint.save = original_save
    return written["n"]


def _check_arm(name: str, runner: Callable[..., dict], budget: int) -> bool:
    """Run one arm through reference -> crash -> resume and compare."""
    run_name = f"smoke_resume_{name}"
    ckpt_path = LOGS / f"{run_name}.ckpt.pkl"
    ok = True

    # --- 1. reference: an uninterrupted run ------------------------------
    _cleanup(run_name)
    t0 = time.time()
    ref = runner(seed=SEED, budget=budget, run_name=run_name)
    t_ref = time.time() - t0
    if ckpt_path.exists():
        print(f"  [FAIL] {name}: checkpoint survived a successful run")
        ok = False

    # --- 2. crash: same run, killed after the first checkpoint -----------
    _cleanup(run_name)
    t0 = time.time()
    n_ckpts = _run_until_crash(
        runner, seed=SEED, budget=budget, run_name=run_name
    )
    t_crash = time.time() - t0
    if n_ckpts == 0:
        print(f"  [FAIL] {name}: no checkpoint was written - nothing to resume "
              f"(raise the budget?)")
        return False
    if not ckpt_path.exists():
        print(f"  [FAIL] {name}: the crash left no checkpoint on disk")
        return False

    # --- 3. resume: must continue from the checkpoint and match ----------
    t0 = time.time()
    res = runner(seed=SEED, budget=budget, run_name=run_name)
    t_res = time.time() - t0

    # The summary carries "t" (seconds since the log was opened), which is
    # wall-clock and therefore legitimately smaller on a resumed run: it
    # skips the seeding phase. Every other field must match exactly.
    volatile = {"t"}
    ref_cmp = {k: v for k, v in ref.items() if k not in volatile}
    res_cmp = {k: v for k, v in res.items() if k not in volatile}
    if res_cmp != ref_cmp:
        ok = False
        print(f"  [FAIL] {name}: resumed summary != reference summary")
        for key in sorted(set(ref_cmp) | set(res_cmp)):
            if ref_cmp.get(key) != res_cmp.get(key):
                print(f"         {key}: reference={ref_cmp.get(key)!r} "
                      f"resumed={res_cmp.get(key)!r}")

    if ckpt_path.exists():
        ok = False
        print(f"  [FAIL] {name}: checkpoint not cleared after a successful resume")

    events = _events(run_name)
    resumes = [e for e in events if e.get("event") == "resume"]
    starts = [e for e in events if e.get("event") == "start"]
    if not resumes:
        ok = False
        print(f"  [FAIL] {name}: the resumed run logged no 'resume' event")
    if len(starts) != 1:
        ok = False
        print(f"  [FAIL] {name}: expected exactly 1 'start' event "
              f"(the resume must not re-seed), got {len(starts)}")
    if resumes and resumes[0].get("from_evals", 0) >= budget:
        ok = False
        print(f"  [FAIL] {name}: the crash landed at/after the budget "
              f"({resumes[0].get('from_evals')} >= {budget}) - the resume had "
              f"no work left to do (raise the budget?)")

    print(f"  [{'OK' if ok else 'FAIL'}] {name}: "
          f"solved={ref.get('solved', ref.get('n_solved'))} "
          f"evals={ref.get('evals')} "
          f"resumed_from={resumes[0].get('from_evals') if resumes else '-'} "
          f"t_ref={t_ref:.0f}s t_crash={t_crash:.0f}s t_resume={t_res:.0f}s")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--arm", action="append", choices=sorted(ARMS),
                    help="only test this arm (repeatable)")
    ap.add_argument("--budget", type=int, default=None,
                    help="override the per-arm budget")
    args = ap.parse_args()

    selected = args.arm or list(ARMS)
    results = []
    for name in selected:
        runner, default_budget = ARMS[name]
        budget = args.budget or default_budget
        print(f"[{name}] budget={budget}")
        results.append(_check_arm(name, runner, budget))
        _cleanup(f"smoke_resume_{name}")

    n_ok = sum(1 for r in results if r)
    print()
    print(f"{n_ok}/{len(results)} arms passed the crash-and-resume round-trip.")
    return 0 if n_ok == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
