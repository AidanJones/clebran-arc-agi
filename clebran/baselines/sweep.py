"""Restartable sweep driver — one command to (re)start a whole sweep.

The repo's shell scripts (``scripts/run_20seed_4m.sh``,
``scripts/run_b5_2m.ps1``) already skip runs that finished, but they are
per-experiment, and a run that died *mid-flight* is simply restarted from
scratch. This driver is the general version, built for a machine that
crashes:

* it writes a **plan** before it starts, so "what was I supposed to be
  running?" is answerable after the fact;
* it **skips** runs whose log already has a summary;
* it **resumes** runs that left a checkpoint (the arms with checkpoint
  support continue from their last saved epoch);
* it **retries** a run that failed, which is cheap because the retry
  resumes rather than restarts;
* it records every finished run's summary in ``logs/sweep_results.jsonl``.

Because all of that is idempotent, recovery from a crash is just
re-running the same command. After a laptop reboot:

    python -m clebran.baselines.sweep --arms B0 B5 --seeds 1 2 3 --budget 13000000

and to see what was in flight without running anything:

    python -m clebran.baselines.recover status --plan logs/plan_b0_b5_13m.json

Runs are named ``<subset-prefix><arm>_<budget>_seed<seed>`` (e.g.
``eval_split_b5_13m_seed1``), so different subsets, budgets and arms
never collide.

Seeds can be run in parallel with ``--parallel N``, which spawns N child
processes; if a child dies hard (an OOM kill, say), the parent finishes
that child's slice by itself.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from . import common
from .arms import run_arm
from .b0 import _budget_suffix
from .common import run_prefix
from .status import classify


def results_path() -> Path:
    return common.LOG_DIR / "sweep_results.jsonl"


@dataclass(frozen=True)
class PlannedRun:
    """One (arm, seed) run and the file names it owns."""

    arm: str
    seed: int
    budget: int
    run_name: str
    pop_size: int = 100
    n_lineages: int = 3

    def as_dict(self) -> dict:
        return asdict(self)

    @property
    def command(self) -> str:
        """The command that resumes this run."""
        return (f"python -m clebran.baselines.sweep --arms {self.arm} "
                f"--seeds {self.seed} --budget {self.budget} "
                f"--pop {self.pop_size}")


def build_plan(arms: list[str], seeds: list[int], budget: int,
               pop_size: int = 100, n_lineages: int = 3) -> list[PlannedRun]:
    prefix = run_prefix()
    tag = _budget_suffix(budget)
    return [
        PlannedRun(
            arm=arm,
            seed=seed,
            budget=budget,
            run_name=f"{prefix}{arm.lower()}_{tag}_seed{seed}",
            pop_size=pop_size,
            n_lineages=n_lineages,
        )
        for arm in arms for seed in seeds
    ]


def plan_path(arms: list[str], budget: int, explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    tag = "_".join(a.lower() for a in arms)
    return common.LOG_DIR / f"plan_{tag}_{_budget_suffix(budget)}.json"


def write_plan(path: Path, plan: list[PlannedRun], meta: dict) -> None:
    path.parent.mkdir(exist_ok=True)
    payload = dict(meta)
    payload["runs"] = [p.as_dict() for p in plan]
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def read_plan(path: Path) -> list[PlannedRun]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return [PlannedRun(**row) for row in payload["runs"]]


def run_one(plan: PlannedRun, retries: int = 1, delay: float = 5.0) -> dict:
    """Run one planned run: skip if done, resume if possible, retry on failure."""
    state = classify(plan.run_name)["state"]
    if state == "done":
        return {"run": plan.as_dict(), "status": "skipped",
                "detail": "already complete"}
    error = None
    for attempt in range(1, retries + 2):
        try:
            summary = run_arm(plan.arm, plan.seed, plan.budget,
                              pop_size=plan.pop_size,
                              n_lineages=plan.n_lineages,
                              run_name=plan.run_name)
            return {"run": plan.as_dict(), "status": "ok", "summary": summary}
        except Exception as exc:  # a crash can be anything
            error = repr(exc)
            if attempt > retries:
                break
            print(f"    attempt {attempt} failed ({error}) - retrying in "
                  f"{delay:.0f}s (the run resumes from its checkpoint)",
                  flush=True)
            time.sleep(delay)
    return {"run": plan.as_dict(), "status": "failed", "error": error}


def _record(result: dict) -> None:
    """Append a finished run's summary to the results file."""
    summary = result.get("summary")
    if not summary:
        return
    with results_path().open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(summary) + "\n")


def _report(result: dict) -> None:
    run = result["run"]
    status = result["status"]
    if status == "ok":
        s = result.get("summary") or {}
        print(f"  [ok]      {run['run_name']}: solved "
              f"{s.get('solved', s.get('n_solved'))} evals={s.get('evals')}",
              flush=True)
    elif status == "skipped":
        print(f"  [skip]    {run['run_name']}: {result.get('detail')}",
              flush=True)
    else:
        print(f"  [FAILED]  {run['run_name']}: {result.get('error')}", flush=True)


def _run_slice(plan: list[PlannedRun], retries: int, delay: float) -> list[dict]:
    results = []
    for p in plan:
        res = run_one(p, retries=retries, delay=delay)
        _record(res)
        _report(res)
        results.append(res)
    return results


def _spawn_workers(plan_path: Path, plan: list[PlannedRun], parallel: int,
                   retries: int, delay: float) -> list[dict]:
    """Run the plan across N child processes. A child that dies hard is
    finished by the parent instead."""
    children = []
    for index in range(parallel):
        cmd = [sys.executable, "-m", "clebran.baselines.sweep",
               "--worker-plan", str(plan_path),
               "--worker-index", str(index),
               "--worker-count", str(parallel),
               "--retries", str(retries),
               "--retry-delay", str(delay)]
        print(f"  launching worker {index + 1}/{parallel}", flush=True)
        children.append((index, subprocess.Popen(cmd)))

    results: list[dict] = []
    failed_slices: list[int] = []
    for index, proc in children:
        code = proc.wait()
        if code != 0:
            print(f"  worker {index} exited with {code} - finishing its slice "
                  f"in this process", flush=True)
            failed_slices.append(index)
        else:
            out = common.LOG_DIR / f"sweep_worker_{index}.json"
            if out.exists():
                results.extend(json.loads(out.read_text(encoding="utf-8")))

    for index in failed_slices:
        slice_ = [p for i, p in enumerate(plan) if i % parallel == index]
        results.extend(_run_slice(slice_, retries, delay))
    return results


def sweep(arms: list[str], seeds: list[int], budget: int,
          pop_size: int = 100, n_lineages: int = 3, retries: int = 1,
          delay: float = 5.0, parallel: int = 1,
          plan_file: str | None = None) -> list[dict]:
    """Run (or resume) a whole sweep. Safe to re-run after a crash."""
    plan = build_plan(arms, seeds, budget, pop_size, n_lineages)
    path = plan_path(arms, budget, plan_file)
    write_plan(path, plan, {
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "arms": arms,
        "seeds": seeds,
        "budget": budget,
        "pop_size": pop_size,
        "n_lineages": n_lineages,
        "subset_prefix": run_prefix(),
    })
    print(f"plan: {path} ({len(plan)} runs)", flush=True)

    if parallel > 1 and len(plan) > 1:
        results = _spawn_workers(path, plan, parallel, retries, delay)
    else:
        results = _run_slice(plan, retries, delay)

    n_ok = sum(1 for r in results if r["status"] in ("ok", "skipped"))
    print(f"\n{n_ok}/{len(results)} runs complete "
          f"({sum(1 for r in results if r['status'] == 'failed')} failed)",
          flush=True)
    for r in results:
        if r["status"] == "failed":
            print(f"  still failing: {r['run']['run_name']}", flush=True)
            print(f"    re-run it with: {PlannedRun(**r['run']).command}",
                  flush=True)
    return results


def _worker(plan_file: str, index: int, count: int, retries: int,
            delay: float) -> None:
    """Child-process entry point: run every Nth entry of the plan."""
    plan = read_plan(Path(plan_file))
    slice_ = [p for i, p in enumerate(plan) if i % count == index]
    results = _run_slice(slice_, retries, delay)
    out = common.LOG_DIR / f"sweep_worker_{index}.json"
    out.write_text(json.dumps(results, default=str), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--arms", nargs="+", default=["B0", "B5"])
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--budget", type=int, default=1_000_000)
    ap.add_argument("--pop", type=int, default=100)
    ap.add_argument("--lineages", type=int, default=3)
    ap.add_argument("--retries", type=int, default=1,
                    help="extra attempts after a failed run (the retry "
                         "resumes from the checkpoint)")
    ap.add_argument("--retry-delay", type=float, default=5.0)
    ap.add_argument("--parallel", type=int, default=1,
                    help="number of seed workers to run concurrently")
    ap.add_argument("--plan", default=None,
                    help="plan file (default: logs/plan_<arms>_<budget>.json)")
    ap.add_argument("--worker-plan", default=None, help=argparse.SUPPRESS)
    ap.add_argument("--worker-index", type=int, default=0, help=argparse.SUPPRESS)
    ap.add_argument("--worker-count", type=int, default=1, help=argparse.SUPPRESS)
    args = ap.parse_args()

    if args.worker_plan:
        _worker(args.worker_plan, args.worker_index, args.worker_count,
                args.retries, args.retry_delay)
        return 0

    sweep(args.arms, args.seeds, args.budget,
          pop_size=args.pop, n_lineages=args.lineages,
          retries=args.retries, delay=args.retry_delay,
          parallel=args.parallel, plan_file=args.plan)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
