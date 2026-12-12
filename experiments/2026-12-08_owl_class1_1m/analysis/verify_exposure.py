"""Does the injected world change actually alter the agent's programs?

The exposure analysis counts a task as *exposed* when its stored program
mentions a changed primitive. This script asks the sharper question: for
each such program, does the **output** actually change under the
permuted world? A primitive can be permuted and still compute the same
thing on a particular grid — a 1-row grid's ``bottomhalf`` is the whole
grid, and ``rot180`` of a 1x1 grid is the identity — in which case the
world change is invisible to that task and the task does not break.

Usage::

    uv run python experiments/2026-12-08_owl_class1_1m/analysis/verify_exposure.py \
        --budget 1000000
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from clebran.baselines.common import subset_pool, subset_tasks
from clebran.dsl.interpreter import run_safe
from clebran.dsl.program import Program
from clebran.open_world.injection import (
    PermutationInjection,
    choose_permutation,
    name_to_group_map,
    probe_grids,
)

LOGS = Path("logs")


def evaluate(prog: Program, task, abstractions: dict) -> tuple[bool, list]:
    """Does the program reproduce the task's demonstration pairs?"""
    ok = True
    outs = []
    for inp, out in task.train:
        got = run_safe(prog, inp, abstractions)
        outs.append(got)
        if got != out:
            ok = False
    return ok, outs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=1_000_000)
    args = ap.parse_args()

    tasks = subset_tasks()
    pool = subset_pool()
    grids = probe_grids(tasks)
    name_to_group = name_to_group_map(pool)

    for arm in ("b5", "b5det", "b5r", "b5c"):
        for seed in range(1, 6):
            path = LOGS / f"owl_{arm}_{args.budget}_seed{seed}.jsonl"
            recs = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
            switch = next((r for r in recs if r["event"] == "switch"), None)
            summary = next((r for r in recs if r["event"] == "summary"), None)
            if switch is None or summary is None:
                continue
            perm = choose_permutation(
                random.Random(seed * 7919 + 13), pool, grids
            )
            changed = {n for n, s in perm.items() if n != s}
            latest = {}
            for r in recs:
                if r["event"] == "solve" and r["evals"] < switch["evals"]:
                    latest[r["task"]] = r
            rows = []
            for task_id, rec in sorted(latest.items()):
                prog = Program.from_json(rec["program"])
                used = prog.primitives_used() & changed
                if not used:
                    continue
                # old world
                ok_old, _ = evaluate(prog, tasks[task_id], {})
                # new world: the *same* installation the experiment uses,
                # so the comparison is exactly the one the run faced
                injection = PermutationInjection(perm)
                injection.install()
                try:
                    ok_new, _ = evaluate(prog, tasks[task_id], {})
                finally:
                    injection.uninstall()
                rows.append((task_id, sorted(used), ok_old, ok_new))
            if not rows:
                continue
            broke = sum(1 for r in rows if r[2] and not r[3])
            print(f"{arm.upper()} seed{seed}: exposed={len(rows)} "
                  f"actually_broke={broke}")
            for task_id, used, ok_old, ok_new in rows:
                flag = "BROKE" if (ok_old and not ok_new) else (
                    "no-op" if ok_old and ok_new else "already-bad")
                print(f"    {task_id}: {','.join(used):24s} old_ok={ok_old} "
                      f"new_ok={ok_new}  {flag}")


if __name__ == "__main__":
    main()
