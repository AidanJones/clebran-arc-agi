"""The two §B1 write-up items the pre-registration requires.

`subset-robustness-spec.md` §7 (R4) says the eval-split write-up must
contain, besides the arm contrast:

1. "the **cross-task reuse rate** (the pilot said 0 %; does it stay
   0 % at 13M, or does more budget start to produce reuse?)";
2. "the **400-task task-family breakdown** (by the solver-free tags), so
   that 'does it hold on a different set of tasks' has a per-family
   answer, not only an aggregate one."

This produces both from the frozen run logs. It is analysis only - it
runs no new experiments.

Usage:
    python analysis/families_and_reuse.py            # print
    python analysis/families_and_reuse.py --json out.json
"""
from __future__ import annotations

import argparse
import json
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LOGS = REPO / "logs"
MANIFEST = REPO / "data" / "eval_split.json"
ARMS = ("B0", "B5")
SEEDS = (1, 2, 3, 4, 5)


def summary(arm: str, seed: int) -> dict:
    path = LOGS / f"eval_split_{arm.lower()}_13m_seed{seed}.jsonl"
    recs = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()]
    return next(r for r in reversed(recs) if r["event"] == "summary")


def library_stats(rows: list[dict]) -> dict:
    """B5's library health: mined, used, reused across tasks, topsim."""
    out = []
    for row in rows:
        for _, st_ in (row.get("abstraction_stats") or {}).items():
            out.append({
                "n": st_.get("n"),
                "used": st_.get("used"),
                "used_rate": st_.get("used_rate"),
                "reused_across_tasks": st_.get("reused_across_tasks"),
                "topsim": st_.get("topsim"),
            })
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    rows = {arm: [summary(arm, s) for s in SEEDS] for arm in ARMS}
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    tasks = {t["task_id"]: t for t in manifest["tasks"]}

    print("=" * 74)
    print("1. CROSS-TASK REUSE - the library's own health check")
    print("=" * 74)
    print()
    print("The pilot (B5, seed 1, 4M) mined 8 abstractions, used 1 (12.5%),")
    print("and reused 0 across tasks. Does more budget start to produce reuse?")
    print()
    print("  seed   mined  used  used%   reused-across-tasks   topsim")
    libs = []
    for row in rows["B5"]:
        for s in library_stats([row]):
            libs.append(s)
            print(f"  {len(libs):>4}   {s['n']:>5}  {s['used']:>4}  "
                  f"{100 * (s['used_rate'] or 0):>5.1f}%  {s['reused_across_tasks']:>18}   "
                  f"{s['topsim']}")
    reused = [s["reused_across_tasks"] for s in libs]
    print()
    print(f"  mean abstractions mined      : {st.mean(s['n'] for s in libs):.1f}")
    print(f"  mean used                    : {st.mean(s['used'] for s in libs):.1f}")
    print(f"  mean cross-task reuse        : {st.mean(reused):.2f}")
    print(f"  mean topsim                  : {st.mean(s['topsim'] for s in libs):.3f}")
    print()
    print("  reference points for the same metric:")
    print("    eval split, 4M pilot, B5 seed 1 : 0 reused across tasks (8 mined)")
    print("    frontier, 4M, B5                : 0.15 reused across tasks")
    print()

    print("=" * 74)
    print("2. TASK-FAMILY BREAKDOWN - by the solver-free tags")
    print("=" * 74)
    print()
    tag_tasks = defaultdict(set)
    for tid, t in tasks.items():
        for tag in t.get("tags") or ["(untagged)"]:
            tag_tasks[tag].add(tid)
    solved_by = {arm: set() for arm in ARMS}
    for arm in ARMS:
        for row in rows[arm]:
            solved_by[arm] |= set(row.get("solved_tasks") or [])

    print(f"  {'family':22} {'tasks':>6} {'B0':>5} {'B5':>5} {'B5-B0':>6}")
    print("  " + "-" * 48)
    for tag in sorted(tag_tasks, key=lambda x: (-len(tag_tasks[x]), x)):
        ids = tag_tasks[tag]
        b0 = len(ids & solved_by["B0"])
        b5 = len(ids & solved_by["B5"])
        print(f"  {tag:22} {len(ids):>6} {b0:>5} {b5:>5} {b5 - b0:>+6}")
    print()
    print("  (a task carries several tags, so the columns sum to more than")
    print("   the 400 tasks; the per-arm sets are the union over 5 seeds)")
    print()

    # The honest distinct-task view: how much of the split is out of reach
    # for BOTH arms, and how much of it the contrast is actually made of.
    any_arm = solved_by["B0"] | solved_by["B5"]
    unreached = set(tasks) - any_arm
    unreachable_families = {"symmetry-repair", "recolour"}
    in_those = {t for t in tasks
                if unreachable_families & set(tasks[t].get("tags") or [])}
    print("  distinct tasks (not tag instances):")
    print(f"    the split                          : {len(tasks)}")
    print(f"    solved by at least one arm, any seed: {len(any_arm)}")
    print(f"    solved by NOBODY                   : {len(unreached)}"
          f"   ({100 * len(unreached) / len(tasks):.1f} % of the split)")
    print(f"    tagged symmetry-repair or recolour : {len(in_those)}")
    print(f"    ...of which solved by nobody       : {len(in_those & unreached)}")
    print()
    print("  So the B0-vs-B5 contrast is made entirely inside the families")
    print("  that are reachable at all; the rest of the split is a floor")
    print("  that neither arm moves.")
    print()

    print("  per-family solve RATE per seed (fraction of that family's tasks)")
    print(f"  {'family':22} " + " ".join(f"{a}{s:<3}" for a in ARMS for s in SEEDS))
    for tag in sorted(tag_tasks, key=lambda x: (-len(tag_tasks[x]), x)):
        ids = tag_tasks[tag]
        cells = []
        for arm in ARMS:
            for seed in SEEDS:
                srow = summary(arm, seed)
                got = len(ids & set(srow.get("solved_tasks") or []))
                cells.append(f"{got / len(ids):.3f}")
        print(f"  {tag:22} " + " ".join(cells))
    print()

    if args.json:
        Path(args.json).write_text(json.dumps({
            "library": libs,
            "families": {tag: {"tasks": sorted(ids),
                               "b0": len(ids & solved_by["B0"]),
                               "b5": len(ids & solved_by["B5"])}
                         for tag, ids in tag_tasks.items()},
        }, indent=2), encoding="utf-8")
        print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
