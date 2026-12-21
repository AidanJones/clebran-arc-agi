"""Analyse the §B1 eval-split sweep: B0 vs B5 on ARC-AGI-1's 400 eval tasks.

Protocol (fixed before the sweep ran - roadmap §B1):

* arms      B0 (single population, all compute) and B5 (single population
            + central abstraction library), matched compute
* seeds     1..5, paired
* tasks     all 400 eval tasks (the whole split - no reference solver
            exists for any eval task, so there is no leak-free way to
            bucket them and no task is selected or dropped)
* budget    13M candidate-evaluations per run (33k/task)

Primary metric: **evolution-phase solves**. The phase-1 closure solves
0.5% of eval tasks against ~30% of training tasks, so on this split
almost every solve has to come from evolution and the closure cannot
swamp the contrast the way it did on the training subsets.

What this script does NOT do: it does not claim the eval split is
"solved", it does not compare against the training-split headline
numbers (different task pool, different primitive pool - the eval split
uses the full 160-primitive registry), and with n=5 seeds it reports
the paired delta with its spread rather than a p-value dressed up as a
verdict.

Usage:  uv run python scripts/analyze_b1_eval_split.py
"""
from __future__ import annotations

import json
import statistics
from pathlib import Path
from _run_log import run_with_log

LOG_DIR = Path("logs")
SUBSET = "eval_split"
BUDGET = 13_000_000
SEEDS = [1, 2, 3, 4, 5]
ARMS = ["B0", "B5"]


def summaries(run_name: str) -> list[dict]:
    """Every summary event in a run's log.

    A chunked run writes a ``chunk_end`` event per chunk and exactly one
    ``summary`` event, at the end - so this is the run's result, and
    there is only one of it.
    """
    path = LOG_DIR / f"{run_name}.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("event") == "summary":
            out.append(d)
    return out


def final_summary(run_name: str) -> dict | None:
    rows = summaries(run_name)
    return rows[-1] if rows else None


def run_name(arm: str, seed: int) -> str:
    return f"{SUBSET}_{arm.lower()}_13m_seed{seed}"


def _mean_sd(xs: list[float]) -> str:
    if not xs:
        return "-"
    if len(xs) == 1:
        return f"{xs[0]:.2f}"
    return f"{statistics.mean(xs):.2f} ± {statistics.stdev(xs):.2f}"


def main() -> int:
    rows: dict[str, dict[int, dict]] = {a: {} for a in ARMS}
    for arm in ARMS:
        for seed in SEEDS:
            s = final_summary(run_name(arm, seed))
            if s is not None:
                rows[arm][seed] = s

    complete = [s for s in SEEDS if all(s in rows[a] for a in ARMS)]
    print(f"B1 eval-split sweep: B0 vs B5, {BUDGET:,} evals/run, "
          f"all 400 eval tasks")
    print(f"complete paired seeds: {complete if complete else 'none yet'}")
    if not complete:
        for arm in ARMS:
            missing = [s for s in SEEDS if s not in rows[arm]]
            if missing:
                print(f"  {arm}: missing seeds {missing}")
        return 1

    # Per-seed table.
    print()
    print(f"{'seed':>4s}  {'arm':>4s}  {'solved':>6s}  {'phase1':>6s}  "
          f"{'evol':>5s}  {'t-exact':>7s}  {'evals':>10s}")
    for seed in complete:
        for arm in ARMS:
            s = rows[arm][seed]
            print(f"{seed:>4d}  {arm:>4s}  {s.get('solved', 0):>6d}  "
                  f"{len(s.get('solved_phase1') or []):>6d}  "
                  f"{len(s.get('solved_evolution') or []):>5d}  "
                  f"{s.get('test_exact', 0):>7d}  {s.get('evals', 0):>10,d}")

    # Budget audit - every arm must have landed on the same compute.
    print()
    budgets = {rows[a][sd].get("budget") for a in ARMS for sd in complete}
    evals = [rows[a][sd].get("evals", 0) for a in ARMS for sd in complete]
    print(f"budgets requested: {sorted(budgets)}")
    print(f"evaluations used: {min(evals):,} .. {max(evals):,} "
          f"({(max(evals) - min(evals)) / BUDGET * 100:.2f}% spread)")

    # Per-arm aggregate.
    print()
    for arm in ARMS:
        solved = [rows[arm][sd].get("solved", 0) for sd in complete]
        p1 = [len(rows[arm][sd].get("solved_phase1") or []) for sd in complete]
        evo = [len(rows[arm][sd].get("solved_evolution") or []) for sd in complete]
        te = [rows[arm][sd].get("test_exact", 0) for sd in complete]
        print(f"  {arm}: solved {_mean_sd(solved)}  "
              f"phase1 {_mean_sd(p1)}  evolution {_mean_sd(evo)}  "
              f"test-exact {_mean_sd(te)}")

    # The paired contrast - the point of the sweep.
    b0_evo = [len(rows["B0"][sd].get("solved_evolution") or [])
              for sd in complete]
    b5_evo = [len(rows["B5"][sd].get("solved_evolution") or [])
              for sd in complete]
    deltas = [b - a for a, b in zip(b0_evo, b5_evo)]
    n = len(deltas)
    mean_d = statistics.mean(deltas)
    sd_d = statistics.stdev(deltas) if n > 1 else 0.0
    se = sd_d / (n ** 0.5) if n > 1 else 0.0
    print()
    print(f"  paired delta (B5 - B0 evolution solves): {mean_d:+.2f}")
    print(f"    per seed: {deltas}")
    print(f"    sd {sd_d:.2f}, SE {se:.2f}, n={n}")
    if se:
        print(f"    t = {abs(mean_d) / se:.2f} "
              f"(positive means B5 > B0; with n={n} this is a direction, "
              f"not a verdict)")
    print(f"    seeds where B5 > B0: {sum(1 for d in deltas if d > 0)}/{n}")

    # Which tasks each arm found, and whether they found the same ones.
    def solved_set(arm: str) -> set:
        out: set = set()
        for sd in complete:
            out |= set(rows[arm][sd].get("solved_tasks") or [])
        return out

    b0_set, b5_set = solved_set("B0"), solved_set("B5")
    print()
    print(f"  tasks solved by B0 (any seed): {len(b0_set)}")
    print(f"  tasks solved by B5 (any seed): {len(b5_set)}")
    print(f"  both: {len(b0_set & b5_set)}   B0 only: {sorted(b0_set - b5_set)}")
    print(f"  B5 only: {sorted(b5_set - b0_set)}")

    # The library's own health check - the mechanism, not the score.
    print()
    print("  B5 library (abstraction_stats):")
    for sd in complete:
        stats = (rows["B5"][sd].get("abstraction_stats") or {})
        for _, v in stats.items():
            print(f"    seed {sd}: n={v.get('n')} used={v.get('used')} "
                  f"reused_across_tasks={v.get('reused_across_tasks')} "
                  f"topsim={v.get('topsim')}")

    print()
    print("  Scope: one held-out split, one budget, n="
          f"{n} paired seeds. This is a generalisation check on the §B1 "
          "protocol, not a claim that the eval split is solved.")
    return 0


if __name__ == "__main__":
    def _main():
        raise SystemExit(main())
    raise SystemExit(run_with_log("analyze_b1_eval_split", _main))
