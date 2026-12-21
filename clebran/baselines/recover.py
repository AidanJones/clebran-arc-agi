"""Crash recovery: what was running, and how do I pick it back up?

    python -m clebran.baselines.recover status              # scan logs/
    python -m clebran.baselines.recover status --plan FILE  # check a sweep plan
    python -m clebran.baselines.recover resume --plan FILE  # resume it

``status`` never unpickles a checkpoint (they can be hundreds of MB) —
it reads the small ``.ckpt.json`` header written next to each one, and
the run's JSONL log. For every run it reports one of four states:

    done        the run finished (its log has a summary event)
    resumable   a checkpoint is on disk - the run continues from it
    incomplete  a log but no summary and no checkpoint - it never
                reached its first checkpoint, so it has to start over
    new         nothing on disk - never started

``resume`` re-runs the unfinished entries of a sweep plan. Because the
arms with checkpoint support continue from their last saved epoch, a
resume is cheap: re-running the same command is always safe.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import common
from .status import classify, read_summary
from .sweep import (DEFAULT_CHUNK_EVALS, DEFAULT_MAX_RSS_MB, read_plan,
                    run_one)
from ..run_log import run_with_log

STATE_ORDER = {"resumable": 0, "crashed": 1, "new": 2, "done": 3}


def _fmt(info: dict) -> str:
    state = info["state"]
    if state == "done":
        summary = read_summary(info["run_name"]) or {}
        solved = summary.get("solved", summary.get("n_solved", "?"))
        return f"done       solved={solved} evals={summary.get('evals', '?')}"
    if state == "resumable":
        pct = f"{info.get('fraction', 0) * 100:.1f}%" if info.get("fraction") is not None else "?"
        return (f"resumable  epoch={info.get('epoch')} "
                f"evals={info.get('evaluations')} ({pct}) "
                f"last saved {info.get('saved_at')}")
    if state == "incomplete":
        return "incomplete  no checkpoint - must restart from scratch"
    return "new        not started"


def status_for_plan(plan_file: Path) -> int:
    plan = read_plan(plan_file)
    infos = [classify(p.run_name) for p in plan]
    counts: dict[str, int] = {}
    for info in infos:
        counts[info["state"]] = counts.get(info["state"], 0) + 1
    print(f"plan: {plan_file}  ({len(plan)} runs)")
    print("  " + "  ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    print()
    for p, info in zip(plan, infos):
        print(f"  [{info['state']:9}] {p.run_name}")
        print(f"      {_fmt(info)}")
        if info["state"] in ("resumable", "crashed", "new"):
            print(f"      resume with: {p.command}")
    unfinished = [i for i in infos if i["state"] != "done"]
    print(f"\n{len(plan) - len(unfinished)}/{len(plan)} runs complete")
    return 0 if not unfinished else 1


def status_all() -> int:
    """Scan every log for in-flight or interrupted runs."""
    pending = []
    for header in sorted(common.LOG_DIR.glob("*.ckpt.json")):
        run_name = header.stem.removesuffix(".ckpt")
        info = classify(run_name)
        if info["state"] == "resumable":
            pending.append(info)
    crashed = []
    for log in sorted(common.LOG_DIR.glob("*.jsonl")):
        run_name = log.stem
        info = classify(run_name)
        if info["state"] == "incomplete":
            crashed.append(info)

    print(f"in-flight checkpoints: {len(pending)}")
    for info in pending:
        print(f"  [resumable] {info['run_name']}")
        print(f"      {_fmt(info)}")
        print(f"      resume with: python -m clebran.baselines.sweep "
              f"--arms {info.get('arm')} --seeds {info.get('seed')} "
              f"--budget {info.get('budget')}")
    print(f"\nincomplete logs (no summary, no checkpoint): {len(crashed)}")
    for info in crashed[:50]:
        print(f"  [incomplete] {info['run_name']}  ({info['log']})")
    if len(crashed) > 50:
        print(f"  ... and {len(crashed) - 50} more")
    return 0 if not pending and not crashed else 1


def resume_plan(plan_file: Path, retries: int = 1, delay: float = 5.0,
                chunk_evals: int = DEFAULT_CHUNK_EVALS,
                max_rss_mb: int = DEFAULT_MAX_RSS_MB) -> int:
    plan = read_plan(plan_file)
    unfinished = [p for p in plan if classify(p.run_name)["state"] != "done"]
    print(f"{len(unfinished)}/{len(plan)} runs need work", flush=True)
    failures = 0
    for p in unfinished:
        res = run_one(p, retries=retries, delay=delay,
                      chunk_evals=chunk_evals, max_rss_mb=max_rss_mb)
        if res["status"] == "failed":
            failures += 1
            print(f"  [FAILED] {p.run_name}: {res.get('error')}", flush=True)
        else:
            print(f"  [{res['status']}] {p.run_name}", flush=True)
    print(f"\n{failures} run(s) still failing")
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_status = sub.add_parser("status", help="report what was in flight")
    p_status.add_argument("--plan", default=None,
                           help="a sweep plan file (default: scan logs/)")
    p_resume = sub.add_parser("resume", help="resume the unfinished runs")
    p_resume.add_argument("--plan", required=True, help="a sweep plan file")
    p_resume.add_argument("--retries", type=int, default=1)
    p_resume.add_argument("--retry-delay", type=float, default=5.0)
    p_resume.add_argument("--chunk-evals", type=int, default=DEFAULT_CHUNK_EVALS,
                           help="evaluations per chunk, each in a fresh "
                                "process (0 = no chunking)")
    p_resume.add_argument("--max-rss-mb", type=int, default=DEFAULT_MAX_RSS_MB,
                           help="stop a chunk above this resident size (0 = "
                                "no cap)")
    args = ap.parse_args()

    if args.cmd == "status":
        if args.plan:
            return status_for_plan(Path(args.plan))
        return status_all()
    return resume_plan(Path(args.plan), retries=args.retries,
                       delay=args.retry_delay,
                       chunk_evals=args.chunk_evals,
                       max_rss_mb=args.max_rss_mb)


if __name__ == "__main__":
    raise SystemExit(run_with_log("baselines-recover", main))
