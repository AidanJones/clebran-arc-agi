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
processes and dispatches the plan's runs to them DYNAMICALLY - the next
unfinished run starts as soon as a worker frees up, so a 9-run plan on 4
workers does not leave one worker with three runs and another with one.
If a run fails it is re-queued (the retry resumes from its checkpoint,
so it is cheap).

Bounded-memory chunks
---------------------

A long run accumulates allocator memory that is never returned to the OS
(~3-7 GB/hour per process, measured on the 400-task eval split). Left
alone, a 13M-evaluation run reaches tens of GB and sends the machine into
swap thrash - we stopped a 4-worker sweep at 44k pages/s of paging with
one worker at 22.7 GB RSS.

So every planned run is executed as a series of bounded chunks, each in a
FRESH child process:

* ``--chunk-evals N`` (default 1.5M) stops a chunk at the first epoch
  boundary at/after N evaluations;
* ``--max-rss-mb N`` (default 4096) stops a chunk that exceeds N MB of
  resident memory, whatever the evaluation count says.

The chunk leaves a checkpoint and the next child resumes it. The
round-trip is exact - ``tests/test_chunked_runs.py`` asserts a chunked
run reproduces the uninterrupted summary exactly - so this changes how a
run is scheduled, not what it finds. Pass ``--chunk-evals 0
--max-rss-mb 0`` to run the old way, in the driver process.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from . import common
from .arms import run_arm
from .b0 import _budget_suffix
from .common import (MAX_RSS_ENV, STOP_EVALS_ENV, STOPPED_EARLY, run_prefix)
from .status import classify, read_header, read_summary
from ..run_log import run_with_log

# Child exit code meaning "stopped at a chunk boundary, more work to do".
# The parent then launches a fresh child to continue from the checkpoint.
CHUNK_EXIT = 75

# Default chunk size (evaluations) and RSS ceiling (MB) for a chunked run.
# 1.5M evaluations is ~23 minutes at the measured 1076 evals/s on the
# 400-task eval split, which keeps the observed 3-7 GB/hour of unreturned
# allocator memory to roughly 1-2 GB per chunk.
DEFAULT_CHUNK_EVALS = 1_500_000
DEFAULT_MAX_RSS_MB = 4096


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


def _child_command(plan: PlannedRun) -> list[str]:
    """The command that runs ONE chunk of a planned run in a fresh process."""
    return [sys.executable, "-m", "clebran.baselines.sweep",
            "--chunk", plan.run_name,
            "--arms", plan.arm,
            "--seeds", str(plan.seed),
            "--budget", str(plan.budget),
            "--pop", str(plan.pop_size),
            "--lineages", str(plan.n_lineages)]


def _run_one_child(plan: PlannedRun) -> int:
    """Child-process entry point: run one chunk of one planned run.

    Exits 0 when the run finished and 75 (CHUNK_EXIT) when the runner
    stopped at a chunk boundary and the parent should launch another
    child to continue from the checkpoint.
    """
    summary = run_arm(plan.arm, plan.seed, plan.budget,
                      pop_size=plan.pop_size,
                      n_lineages=plan.n_lineages,
                      run_name=plan.run_name)
    print(json.dumps(summary, default=str), flush=True)
    return CHUNK_EXIT if summary.get(STOPPED_EARLY) else 0


def _run_one_chunked(plan: PlannedRun, retries: int, delay: float,
                     chunk_evals: int, max_rss_mb: int,
                     max_chunks: int = 5000) -> dict:
    """Run one planned run as a series of bounded chunks.

    Every chunk gets a FRESH process: that is the whole point, because the
    allocator memory a run accumulates is process-local (a resumed process
    starts flat again at ~1 GB). The chunk stops at an epoch boundary,
    leaves a checkpoint, and the next child resumes it.
    """
    error = None
    for attempt in range(1, retries + 2):
        chunks = 0
        try:
            while True:
                state = classify(plan.run_name)["state"]
                if state == "done":
                    summary = read_summary(plan.run_name)
                    return {"run": plan.as_dict(), "status": "ok",
                            "summary": summary, "chunks": chunks}
                if chunks >= max_chunks:
                    raise RuntimeError(
                        f"chunk limit ({max_chunks}) reached without finishing")
                header = read_header(plan.run_name) or {}
                before = int(header.get("evaluations") or 0)
                env = dict(os.environ)
                if chunk_evals:
                    env[STOP_EVALS_ENV] = str(before + chunk_evals)
                if max_rss_mb:
                    env[MAX_RSS_ENV] = str(max_rss_mb)
                proc = subprocess.run(_child_command(plan), env=env,
                                      stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, text=True)
                chunks += 1
                # The child's diagnostics belong in this process's log
                # too - otherwise they are only visible when the chunk
                # fails, and the warning that explains WHY it failed is
                # exactly what is worth keeping.
                if proc.stderr:
                    sys.stderr.write(proc.stderr)
                    sys.stderr.flush()
                after = int((read_header(plan.run_name) or {}).get("evaluations")
                            or 0)
                if proc.returncode == 0:
                    if classify(plan.run_name)["state"] != "done":
                        raise RuntimeError("child exited 0 but the run is "
                                           "not finished")
                    summary = read_summary(plan.run_name)
                    return {"run": plan.as_dict(), "status": "ok",
                            "summary": summary, "chunks": chunks}
                if proc.returncode != CHUNK_EXIT:
                    # Keep the child's own diagnostics - they are usually
                    # the traceback that explains the failure.
                    detail = (proc.stderr or proc.stdout or "").strip()
                    raise RuntimeError(
                        f"child exited {proc.returncode}\n{detail[-2000:]}")
                if after <= before:
                    raise RuntimeError(
                        f"chunk made no progress (evaluations stuck at "
                        f"{after})")
        except Exception as exc:  # a crash can be anything
            error = repr(exc)
            if attempt > retries:
                break
            print(f"    attempt {attempt} failed ({error}) - retrying in "
                  f"{delay:.0f}s (the run resumes from its checkpoint)",
                  flush=True)
            time.sleep(delay)
    return {"run": plan.as_dict(), "status": "failed", "error": error}


def run_one(plan: PlannedRun, retries: int = 1, delay: float = 5.0,
            chunk_evals: int = DEFAULT_CHUNK_EVALS,
            max_rss_mb: int = DEFAULT_MAX_RSS_MB) -> dict:
    """Run one planned run: skip if done, resume if possible, retry on failure.

    With chunking enabled (the default) the run is executed as a series of
    bounded chunks, each in a fresh child process, so a long run cannot
    grow the machine's memory without bound. ``chunk_evals=0`` and
    ``max_rss_mb=0`` turn that off and run the arm in this process.
    """
    state = classify(plan.run_name)["state"]
    if state == "done":
        return {"run": plan.as_dict(), "status": "skipped",
                "detail": "already complete"}
    if chunk_evals or max_rss_mb:
        return _run_one_chunked(plan, retries, delay, chunk_evals, max_rss_mb)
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
        chunks = result.get("chunks")
        chunk_note = f" in {chunks} chunks" if chunks else ""
        print(f"  [ok]      {run['run_name']}: solved "
              f"{s.get('solved', s.get('n_solved'))} evals={s.get('evals')}"
              f"{chunk_note}",
              flush=True)
    elif status == "skipped":
        print(f"  [skip]    {run['run_name']}: {result.get('detail')}",
              flush=True)
    else:
        print(f"  [FAILED]  {run['run_name']}: {result.get('error')}", flush=True)


def _run_slice(plan: list[PlannedRun], retries: int, delay: float,
               chunk_evals: int, max_rss_mb: int) -> list[dict]:
    results = []
    for p in plan:
        res = run_one(p, retries=retries, delay=delay,
                      chunk_evals=chunk_evals, max_rss_mb=max_rss_mb)
        _record(res)
        _report(res)
        results.append(res)
    return results


def _spawn_workers(plan_path: Path, plan: list[PlannedRun], parallel: int,
                   retries: int, delay: float, chunk_evals: int,
                   max_rss_mb: int) -> list[dict]:
    """Run the plan across N concurrent child processes.

    Work is dispatched DYNAMICALLY: the next unfinished run starts as
    soon as a worker frees up. A static round-robin split of a 10-run
    plan over 4 workers gives one worker three runs and another one,
    which costs hours of wall clock for no reason - and the runs are
    hours long here.

    Each worker child runs one planned run to completion (in bounded
    chunks, in fresh processes of its own) and reports the result as one
    JSON line on stdout.
    """
    results: list[dict] = []
    pending: list[PlannedRun] = []
    for p in plan:
        if classify(p.run_name)["state"] == "done":
            results.append({"run": p.as_dict(), "status": "skipped",
                            "detail": "already complete"})
        else:
            pending.append(p)
    attempts: dict[str, int] = {}
    running: dict[subprocess.Popen, PlannedRun] = {}

    def _launch(p: PlannedRun) -> None:
        cmd = [sys.executable, "-m", "clebran.baselines.sweep",
               "--run-one", p.run_name,
               "--arms", p.arm,
               "--seeds", str(p.seed),
               "--budget", str(p.budget),
               "--pop", str(p.pop_size),
               "--lineages", str(p.n_lineages),
               "--retries", str(retries),
               "--retry-delay", str(delay),
               "--chunk-evals", str(chunk_evals),
               "--max-rss-mb", str(max_rss_mb)]
        running[subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                 text=True)] = p

    while pending or running:
        while pending and len(running) < parallel:
            _launch(pending.pop(0))
        finished = [(proc, p, proc.poll())
                    for proc, p in running.items() if proc.poll() is not None]
        if not finished:
            time.sleep(1.0)
            continue
        for proc, p, code in finished:
            running.pop(proc)
            out = proc.stdout.read() if proc.stdout else ""
            result = None
            for line in reversed(out.splitlines()):
                try:
                    result = json.loads(line)
                    break
                except json.JSONDecodeError:
                    continue
            if result is None:
                result = {"run": p.as_dict(), "status": "failed",
                          "error": f"worker exited with {code}"}
            _record(result)
            _report(result)
            results.append(result)
            if result["status"] == "failed":
                n = attempts.get(p.run_name, 0) + 1
                attempts[p.run_name] = n
                if n <= retries:
                    # A retry resumes from the checkpoint, so it is cheap.
                    print(f"  re-queueing {p.run_name} after a failure",
                          flush=True)
                    pending.append(p)
    return results


def sweep(arms: list[str], seeds: list[int], budget: int,
          pop_size: int = 100, n_lineages: int = 3, retries: int = 1,
          delay: float = 5.0, parallel: int = 1,
          plan_file: str | None = None,
          chunk_evals: int = DEFAULT_CHUNK_EVALS,
          max_rss_mb: int = DEFAULT_MAX_RSS_MB) -> list[dict]:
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
        "chunk_evals": chunk_evals,
        "max_rss_mb": max_rss_mb,
    })
    print(f"plan: {path} ({len(plan)} runs)", flush=True)

    if parallel > 1 and len(plan) > 1:
        results = _spawn_workers(path, plan, parallel, retries, delay,
                                 chunk_evals, max_rss_mb)
    else:
        results = _run_slice(plan, retries, delay, chunk_evals, max_rss_mb)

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
            delay: float, chunk_evals: int, max_rss_mb: int) -> None:
    """Child-process entry point: run every Nth entry of the plan."""
    plan = read_plan(Path(plan_file))
    slice_ = [p for i, p in enumerate(plan) if i % count == index]
    results = _run_slice(slice_, retries, delay, chunk_evals, max_rss_mb)
    out = common.LOG_DIR / f"sweep_worker_{index}.json"
    out.write_text(json.dumps(results, default=str), encoding="utf-8")


def _run_top_level(args) -> int:
    """Run the whole sweep. Split out so the top level can be logged."""
    sweep(args.arms, args.seeds, args.budget,
          pop_size=args.pop, n_lineages=args.lineages,
          retries=args.retries, delay=args.retry_delay,
          parallel=args.parallel, plan_file=args.plan,
          chunk_evals=args.chunk_evals, max_rss_mb=args.max_rss_mb)
    return 0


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
    ap.add_argument("--chunk-evals", type=int, default=DEFAULT_CHUNK_EVALS,
                    help="run each planned run as chunks of this many "
                         "evaluations, each in a fresh process, so a long "
                         "run cannot grow the machine's memory without "
                         "bound (0 = no chunking)")
    ap.add_argument("--max-rss-mb", type=int, default=DEFAULT_MAX_RSS_MB,
                    help="stop a chunk when its process exceeds this much "
                         "RAM (0 = no cap)")
    ap.add_argument("--run-one", default=None, help=argparse.SUPPRESS)
    ap.add_argument("--chunk", default=None, help=argparse.SUPPRESS)
    ap.add_argument("--worker-plan", default=None, help=argparse.SUPPRESS)
    ap.add_argument("--worker-index", type=int, default=0, help=argparse.SUPPRESS)
    ap.add_argument("--worker-count", type=int, default=1, help=argparse.SUPPRESS)
    args = ap.parse_args()

    if args.chunk:
        # One chunk of one run, in this process. The parent re-launches
        # us until the run is finished.
        plan = PlannedRun(arm=args.arms[0], seed=args.seeds[0],
                          budget=args.budget, run_name=args.chunk,
                          pop_size=args.pop, n_lineages=args.lineages)
        return _run_one_child(plan)

    if args.run_one:
        # One planned run, chunked, in this process.
        plan = PlannedRun(arm=args.arms[0], seed=args.seeds[0],
                          budget=args.budget, run_name=args.run_one,
                          pop_size=args.pop, n_lineages=args.lineages)
        res = run_one(plan, retries=args.retries, delay=args.retry_delay,
                      chunk_evals=args.chunk_evals,
                      max_rss_mb=args.max_rss_mb)
        print(json.dumps(res, default=str), flush=True)
        return 0 if res["status"] in ("ok", "skipped") else 1

    if args.worker_plan:
        _worker(args.worker_plan, args.worker_index, args.worker_count,
                args.retries, args.retry_delay,
                args.chunk_evals, args.max_rss_mb)
        return 0

    # The top-level sweep writes to a timestamped log file. The internal
    # child processes (--chunk, --run-one) do not: their output is
    # folded into this process's log, and one file per chunk would bury
    # the log directory in thousands of files.
    name = "sweep_" + "_".join(a.lower() for a in args.arms)
    name += "_" + _budget_suffix(args.budget)
    return run_with_log(name, _run_top_level, args)


if __name__ == "__main__":
    raise SystemExit(main())
