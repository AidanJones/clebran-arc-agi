"""Re-score a solved-count table under the held-out (test-exact) rule.

Why this exists
---------------
The reward counts a task as solved when a program reproduces **every train
pair**. The held-out check (``Evaluator.test_exact``) asks a different
question: does the program also reproduce the **test** pair? Both numbers
are written into every run log, but the headline tables in
``experiments/2026-08-29_cost_axis/analysis_frontier.txt`` are built on the
train-fit count.

This script re-scores a set of frozen run logs under both rules and reports
whether the conclusions move. It is a re-score: no new runs.

It self-checks before it is trusted: pointed at the frontier logs it must
reproduce the frozen ``analysis_frontier.txt`` table exactly (arms, solved/30,
evo-solved, evals/solve). If it does not, the script exits non-zero rather
than printing numbers nobody should read.

Usage
-----
    python scripts/analyze_test_exact_robustness.py
    python scripts/analyze_test_exact_robustness.py --glob "logs/eval_split_b0_13m_seed*.jsonl" --no-selfcheck
"""

from __future__ import annotations

import argparse
import json
import re
import statistics as st
from collections import defaultdict
from pathlib import Path
from _run_log import run_with_log

REPO = Path(__file__).resolve().parents[1]
LOGS = REPO / "logs"

# The frozen table, verbatim from experiments/2026-08-29_cost_axis/analysis_frontier.txt.
# (arm, solved_per_30, evo_solved, evals_per_solve) -- used only as a self-check.
FROZEN_FRONTIER = {
    "b0": (2.25, 2.25, 2_333_510),
    "b1": (1.50, 1.45, 3_140_693),
    "b2": (1.65, 1.60, 2_748_344),
    "b5": (2.65, 2.65, 1_920_053),
    "b6": (1.85, 1.80, 2_631_779),
    "b7": (1.90, 1.85, 2_579_205),
    "b8": (1.65, 1.60, 2_737_451),
    "b9": (1.70, 1.65, 2_649_320),
}

# The contrasts paper 1 actually reads off the table (paired by seed, n=20).
PRE_REGISTERED_CONTRASTS = [
    ("b6", "b1"), ("b6", "b2"), ("b6", "b7"), ("b2", "b1"),
    ("b5", "b0"), ("b7", "b0"), ("b2", "b0"), ("b8", "b2"),
    ("b9", "b2"), ("b6", "b0"), ("b7", "b1"),
]

# The arms whose order paper 1's cost axis puts first, second and last.
HEADLINE_ARMS = ("b5", "b0", "b1")


def _arm_from_stem(stem: str) -> str:
    """Extract the arm label from a run-log stem.

    Log names are ``<prefix>_<arm>_<budgettag>_seed<N>`` where the budget tag
    is a number with a magnitude suffix (4m, 13m, 1m, 20k). The arm is the
    last token left once the budget tag is removed::

        frontier_b0_seed1        -> b0
        eval_split_b0_13m_seed1  -> b0
        b5_4m_seed6              -> b5
        hard15_b5_1m_seed2       -> b5
    """
    left = stem.split("_seed")[0]
    tokens = left.split("_")
    if len(tokens) > 1 and re.fullmatch(r"\d+[km]", tokens[-1]):
        tokens = tokens[:-1]
    return tokens[-1]


def load_runs(pattern: str) -> dict[str, dict[int, dict]]:
    """Read run logs into {arm: {seed: per-seed record}}."""
    runs: dict[str, dict[int, dict]] = defaultdict(dict)
    for path in sorted(LOGS.glob(pattern)):
        stem = path.stem
        # frontier_b0_seed1 -> arm "b0", seed 1
        try:
            tail = stem.split("seed")[-1]
            seed = int(tail.split(".")[0])
        except ValueError:
            continue
        arm = _arm_from_stem(stem)
        summary = None
        te_tasks: set[str] = set()
        real_tasks: set[str] = set()
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            event = rec.get("event")
            if event == "summary":
                summary = rec
            elif event == "solve":
                tid = rec.get("task")
                if not str(tid).startswith("gen_"):
                    real_tasks.add(tid)
                if rec.get("test_exact"):
                    te_tasks.add(tid)
        if summary is None:
            continue
        n_solved = summary.get("solved_union")
        if n_solved is None:
            n_solved = len(summary.get("solved_tasks") or real_tasks)
        n_te = summary.get("test_exact")
        if n_te is None:
            n_te = len(te_tasks)
        runs[arm][seed] = {
            "solved": n_solved,
            "evo_solved": len(summary.get("solved_evolution") or []),
            "test_exact": n_te,
            "evals": summary.get("evals") or 0,
        }
    return runs


def mean_sd(values: list[float]) -> tuple[float, float]:
    if not values:
        return float("nan"), float("nan")
    sd = st.stdev(values) if len(values) > 1 else 0.0
    return st.mean(values), sd


def evals_per_solve(runs: dict, arm: str, key: str) -> list[float]:
    """Per-seed evals / solves, over seeds that solved at least one task.

    Matches ``clebran/metrics/cost.py``: seeds with zero solves have an
    undefined ratio and are excluded (they are reported as n_unsolved).
    """
    out = []
    for seed in sorted(runs[arm]):
        rec = runs[arm][seed]
        n = rec[key] or 0
        if n > 0:
            out.append(rec["evals"] / n)
    return out


def paired_diff(runs: dict, a: str, b: str, key: str) -> tuple[float, int]:
    seeds = sorted(set(runs[a]) & set(runs[b]))
    diffs = [runs[a][s][key] - runs[b][s][key] for s in seeds]
    return (st.mean(diffs) if diffs else float("nan")), len(seeds)


def selfcheck(runs: dict) -> bool:
    """The script must reproduce the frozen frontier table before it is trusted."""
    ok = True
    for arm, (solved, evo, eps) in FROZEN_FRONTIER.items():
        if arm not in runs:
            print(f"  SELFCHECK FAIL: arm {arm} missing from the logs")
            ok = False
            continue
        got_solved, _ = mean_sd([runs[arm][s]["solved"] for s in sorted(runs[arm])])
        got_evo, _ = mean_sd([runs[arm][s]["evo_solved"] for s in sorted(runs[arm])])
        got_eps = st.mean(evals_per_solve(runs, arm, "solved"))
        checks = [
            ("solved/30", got_solved, solved, 0.005),
            ("evo-solved", got_evo, evo, 0.005),
            ("evals/solve", got_eps, eps, 1.0),
        ]
        for label, got, want, tol in checks:
            if abs(got - want) > tol:
                print(f"  SELFCHECK FAIL: {arm} {label}: got {got:,.2f}, frozen {want:,.2f}")
                ok = False
    print(f"  self-check vs analysis_frontier.txt: {'PASS' if ok else 'FAIL'}")
    return ok


def report(runs: dict) -> None:
    arms = sorted(runs)
    print(f"arms: {', '.join(arms)}   seeds/arm: "
          f"{min(len(runs[a]) for a in arms)}-{max(len(runs[a]) for a in arms)}\n")

    print("SOLVED COUNTS (distinct real tasks per seed)")
    print(f"{'arm':>5} {'solved (train-fit)':>24} {'test-exact (held-out)':>26}")
    for arm in arms:
        seeds = sorted(runs[arm])
        s_m, s_sd = mean_sd([runs[arm][s]["solved"] for s in seeds])
        t_m, t_sd = mean_sd([runs[arm][s]["test_exact"] for s in seeds])
        print(f"{arm:>5} {s_m:>14.2f} +/- {s_sd:>6.2f} {t_m:>15.2f} +/- {t_sd:>7.2f}")

    print("\nACQUISITION COST (evals/solve -- the roadmap section 9 endpoint)")
    print(f"{'arm':>5} {'train-fit rule':>26} {'test-exact rule':>26} {'shift':>18}")
    cost = {}
    for arm in arms:
        f = evals_per_solve(runs, arm, "solved")
        t = evals_per_solve(runs, arm, "test_exact")
        fm = st.mean(f) if f else float("nan")
        tm = st.mean(t) if t else float("nan")
        cost[arm] = (fm, tm)
        shift = f"{tm - fm:>+11,.0f} ({tm / fm:.3f}x)" if f and t else "n/a"
        fs = f"{fm:>14,.0f} (n={len(f):>2})" if f else f"{'n/a':>14} (n= 0)"
        ts = f"{tm:>14,.0f} (n={len(t):>2})" if t else f"{'n/a':>14} (n= 0)"
        print(f"{arm:>5} {fs:>26} {ts:>26} {shift:>18}")

    order_f = [a for a, _ in sorted(cost.items(), key=lambda kv: kv[1][0] if kv[1][0] == kv[1][0] else 1e18)]
    order_t = [a for a, _ in sorted(cost.items(), key=lambda kv: kv[1][1] if kv[1][1] == kv[1][1] else 1e18)]
    print(f"\n  order (train-fit)   : {' > '.join(a.upper() for a in order_f)}")
    print(f"  order (test-exact)  : {' > '.join(a.upper() for a in order_t)}")
    print(f"  identical ordering  : {order_f == order_t}")
    if order_f != order_t:
        for i, (x, y) in enumerate(zip(order_f, order_t), 1):
            if x != y:
                print(f"    rank {i}: train-fit {x.upper()}  vs  test-exact {y.upper()}")
    if all(a in cost for a in HEADLINE_ARMS):
        head_f = [a for a in order_f if a in HEADLINE_ARMS]
        head_t = [a for a in order_t if a in HEADLINE_ARMS]
        print(f"  headline arms (first/second/last) preserved: {head_f == head_t}"
              f"  [{', '.join(a.upper() for a in head_f)}]")

    print("\nPAIRED-BY-SEED CONTRASTS (n=20)")
    print(f"{'contrast':>10} {'train-fit':>11} {'test-exact':>11} {'sign kept':>10}")
    for a, b in PRE_REGISTERED_CONTRASTS:
        if a not in runs or b not in runs:
            continue
        d1, n = paired_diff(runs, a, b, "solved")
        d2, _ = paired_diff(runs, a, b, "test_exact")
        kept = (d1 > 0) == (d2 > 0)
        flag = "" if kept else "   <-- SIGN FLIP"
        print(f"{a.upper() + '-' + b.upper():>10} {d1:>+11.3f} {d2:>+11.3f} {str(kept):>10}{flag}  (n={n})")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", default="frontier_b*_seed*.jsonl",
                    help="log glob relative to logs/")
    ap.add_argument("--no-selfcheck", action="store_true",
                    help="skip the reproduction check against analysis_frontier.txt")
    args = ap.parse_args()

    runs = load_runs(args.glob)
    if not runs:
        print(f"no run logs matched {args.glob!r} under {LOGS}")
        return 1

    print(f"=== test-exact robustness re-score ===")
    print(f"logs: logs/{args.glob}\n")

    if not args.no_selfcheck:
        print("Self-check (the frozen table must reproduce before we read anything):")
        if not selfcheck(runs):
            print("\nRefusing to print re-scored numbers: the script does not reproduce "
                  "the frozen table.")
            return 2
        print()

    report(runs)
    return 0


if __name__ == "__main__":
    def _main():
        raise SystemExit(main())
    raise SystemExit(run_with_log("analyze_test_exact_robustness", _main))
