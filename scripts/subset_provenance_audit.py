"""Which subset did a frozen run actually use?

Every baseline run writes a ``start`` record carrying ``pool_size`` — the
size of the solver-derived primitive pool for the *active* subset (see
``clebran.baselines.common.subset_pool``). The pool is a fingerprint of the
subset: it is the union of the primitives used by the subset tasks'
reference solvers, so two different 30-task subsets almost never produce the
same pool size.

This matters because the rig reads the active subset from the
``CLEBRAN_SUBSET`` environment variable and several drivers accept a
``subset=`` argument that is *not* wired to it. A run that meant to use the
frontier subset but did not export the variable silently ran on the default
stage-1 subset.

Usage::

    uv run python scripts/subset_provenance_audit.py            # manifests + logs
    uv run python scripts/subset_provenance_audit.py --logs     # logs only

Read-only: touches no run state and writes nothing.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from clebran.dsl.solver_parse import parse_all_solvers  # noqa: E402
from _run_log import run_with_log

LOG_DIR = REPO_ROOT / "logs"


def manifest_ids(obj: dict) -> list[str]:
    return [row["task_id"] for row in obj["tasks"]]


def pool_size(task_ids: list[str], progs) -> int:
    pool: set[str] = set()
    for tid in task_ids:
        pool |= progs[tid].primitives_used()
    return len(pool)


def load_manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def git_manifest(rev: str) -> dict | None:
    """A manifest as it was at ``rev`` (``git show <rev>:<path>``)."""
    try:
        out = subprocess.run(
            ["git", "show", rev],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return None


def report_manifests(progs) -> None:
    print("== subset fingerprints (pool = primitives used by the tasks' solvers) ==")
    rows = [
        ("stage1_subset.json (the default)", REPO_ROOT / "data/stage1_subset.json", None),
        ("stage1_replication_subset.json (B3: same tasks as stage-1)",
         REPO_ROOT / "data/stage1_replication_subset.json", None),
        ("frontier_subset.json (current)", REPO_ROOT / "data/frontier_subset.json", None),
        ("frontier_subset.json @ c62c9be^ (pre-reweight)",
         None, "c62c9be^:data/frontier_subset.json"),
    ]
    for label, path, rev in rows:
        obj = load_manifest(path) if path else git_manifest(rev)
        if obj is None:
            print(f"  {label:<52} unavailable")
            continue
        ids = manifest_ids(obj)
        buckets = defaultdict(int)
        for row in obj["tasks"]:
            buckets[row.get("bucket", "?")] += 1
        mix = ", ".join(f"{k}={v}" for k, v in sorted(buckets.items()))
        print(f"  {label:<52} tasks={len(ids):<3} pool={pool_size(ids, progs):<4} {mix}")


def report_logs() -> None:
    print("\n== frozen run logs: pool_size recorded in each start record ==")
    groups: dict[tuple, list[str]] = defaultdict(list)
    for path in sorted(LOG_DIR.glob("*.jsonl")):
        try:
            with path.open(encoding="utf-8") as fh:
                first = fh.readline()
        except OSError:
            continue
        if not first.strip():
            continue
        try:
            rec = json.loads(first)
        except json.JSONDecodeError:
            continue
        if rec.get("event") != "start":
            continue
        key = (rec.get("arm", "?"), rec.get("budget", "?"), rec.get("pool_size", "?"))
        groups[key].append(path.name)
    for key in sorted(groups, key=lambda k: (str(k[0]), str(k[1]), str(k[2]))):
        arm, budget, pool = key
        names = groups[key]
        print(f"  arm={arm:<8} budget={budget:<9} pool={pool:<5} n={len(names):<3} "
              f"e.g. {names[0]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--logs", action="store_true",
                    help="survey the frozen logs only (skips the manifests)")
    args = ap.parse_args()
    if not args.logs:
        report_manifests(parse_all_solvers())
    if LOG_DIR.is_dir():
        report_logs()
    else:
        print("\n(no logs/ directory: raw run logs are local-only and gitignored)")


if __name__ == "__main__":
    def _main():
        main()
    raise SystemExit(run_with_log("subset_provenance_audit", _main))
