"""Analyze the B3 stage-1 replication of paper 1's eight-arm ranking.

Roadmap §B3 (``roadmap.md``) asks whether paper 1's headline verdict — the
central library (B5) beats every gossiping arm at matched compute — holds on
**stage-1**, the subset that papers 3/4/5 actually ran on while their text
said "frontier" (STATUS.md §M).

The two training subsets are different regimes, not relabels of each other:

  stage-1   10 D1 + 15 D2 + 5 D3, 69-primitive pool, ~30 % free closure
  frontier  25 D2 + 5 D3,       68-primitive pool, no free closure

Frontier is stage-1 with the D1 bucket removed, so the arms are compared
against a different mix of easy and contested tasks.

This script reads the replication's own logs
(``logs/stage1_replication_<arm>_4m_seed<N>.jsonl``), and prints:

  1. the per-arm table, in the same shape as paper 1's frozen analysis;
  2. the evolution-phase contrasts, **paired by seed** (both arms use the
     same seed, so the task order is identical — a paired test is the
     right one, and the frontier analysis used unpaired se's);
  3. the compute audit (eval spread across arms);
  4. the frontier values side by side, because the question is whether the
     *ordering* survives the substrate change.

Usage::

    python scripts/analyze_b3_stage1.py
    python scripts/analyze_b3_stage1.py --out experiments/2026-12-13_b3_stage1_replication/analysis.txt

Read-only: touches no run state.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics as st
from collections import defaultdict
from pathlib import Path
from _run_log import run_with_log

LOG_DIR = Path("logs")
PATTERN = "stage1_replication_{arm}_4m_seed{seed}.jsonl"

ARMS = ["B0", "B1", "B2", "B6", "B7", "B8", "B9", "B5"]

# The frontier values this replication is compared against — paper 1's frozen
# 20-seed x 4M table (experiments/2026-08-29_cost_axis/analysis_frontier.txt
# and experiments/2026-07-22_frontier_recovered_scaled/analysis.txt).
FRONTIER = {
    #                evo-solved   evals/solve
    "B5": (2.65, 1.31, 1_920_053),
    "B0": (2.25, 1.07, 2_333_510),
    "B7": (1.85, 1.04, 2_579_205),
    "B6": (1.80, 1.06, 2_631_779),
    "B9": (1.65, 0.75, 2_649_320),
    "B8": (1.60, 0.75, 2_737_451),
    "B2": (1.60, 0.99, 2_748_344),
    "B1": (1.45, 0.94, 3_140_693),
}

# The contrasts paper 1 reported, so the replication can be read against it.
CONTRASTS = [
    ("B5", "B6", "the central library beats the recovered-primitive channel (headline)"),
    ("B5", "B0", "the central library beats the single agent without a library"),
    ("B6", "B1", "recovered-primitive transfer helps"),
    ("B6", "B2", "recovered vs given-primitive transfer"),
    ("B6", "B7", "the constraint matters for a discovered vocabulary (H3)"),
    ("B2", "B1", "given-primitive transfer helps (H2)"),
]


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def load_summaries() -> dict[str, dict[int, dict]]:
    """arm -> seed -> summary record."""
    out: dict[str, dict[int, dict]] = defaultdict(dict)
    for arm in ARMS:
        for log in sorted(LOG_DIR.glob(PATTERN.format(arm=arm.lower(), seed="*"))):
            seed = int(log.stem.rsplit("seed", 1)[1])
            summary = None
            for line in log.read_text(encoding="utf-8").splitlines():
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if rec.get("event") == "summary":
                    summary = rec
            if summary is not None:
                out[arm][seed] = summary
    return out


def _frontier_solves(rec: dict) -> int:
    """Tasks the lineage reports as solved at the end.

    Single-agent arms (B0, B5) report ``solved``; multi-agent arms report
    ``solved_union``.
    """
    val = rec.get("solved")
    if val is None:
        val = rec.get("solved_union", 0)
    return int(val or 0)


def _evo_solves(rec: dict) -> int:
    return len(rec.get("solved_evolution") or [])


def _test_exact(rec: dict) -> int:
    return int(rec.get("test_exact") or 0)


def _reuse(rec: dict) -> float | None:
    if rec.get("reuse_rate") is not None:
        return float(rec["reuse_rate"])
    return None


def _fmt_pm(values: list[float]) -> str:
    if not values:
        return "     -      "
    mean = st.mean(values)
    sd = st.stdev(values) if len(values) > 1 else 0.0
    return f"{mean:5.2f} ± {sd:4.2f}"


def paired(a: list[float], b: list[float]) -> tuple[float, float, float]:
    """mean difference (a-b), se of the difference, two-sided p."""
    if len(a) < 2:
        return 0.0, 0.0, 1.0
    d = [x - y for x, y in zip(a, b)]
    mean = st.mean(d)
    sd = st.stdev(d)
    se = sd / math.sqrt(len(d)) if sd else 0.0
    if se == 0:
        p = 0.0 if mean else 1.0
    else:
        p = 2.0 * (1.0 - _norm_cdf(abs(mean / se)))
    return mean, se, p


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=None,
                    help="also write the report to this file")
    args = ap.parse_args()

    data = load_summaries()
    lines: list[str] = []

    def emit(s: str = "") -> None:
        lines.append(s)
        print(s)

    total = sum(len(v) for v in data.values())
    emit("=" * 78)
    emit("B3 - paper 1's eight-arm ranking, replicated on the stage-1 subset")
    emit("=" * 78)
    emit("")
    emit(f"runs found: {total} "
         f"({', '.join(f'{a}={len(data.get(a, {}))}' for a in ARMS)})")
    if total == 0:
        emit("")
        emit("No runs found yet. Logs are written by the sweep driver as")
        emit("logs/stage1_replication_<arm>_4m_seed<N>.jsonl.")
        return 1
    emit("")

    # -- per-arm table ---------------------------------------------------
    emit("arm   n    solved/30   evo-solved     test-exact   reuse      evals/solve")
    evo_by_arm: dict[str, list[float]] = {}
    for arm in ARMS:
        recs = data.get(arm, {})
        if not recs:
            continue
        seeds = sorted(recs)
        frontier = [_frontier_solves(recs[s]) for s in seeds]
        evo = [_evo_solves(recs[s]) for s in seeds]
        tex = [_test_exact(recs[s]) for s in seeds]
        reuse = [r for r in (_reuse(recs[s]) for s in seeds) if r is not None]
        eps = [recs[s]["evals"] / max(1, _frontier_solves(recs[s])) for s in seeds]
        evo_by_arm[arm] = evo
        emit(f"{arm:<5} {len(seeds):<4} {_fmt_pm([float(v) for v in frontier]):<12} "
             f"{_fmt_pm([float(v) for v in evo]):<14} {_fmt_pm([float(v) for v in tex]):<12} "
             f"{(_fmt_pm(reuse) if reuse else '     -      '):<10} {_fmt_pm(eps)}")
    emit("")

    # -- compute audit ----------------------------------------------------
    means = []
    for arm in ARMS:
        recs = data.get(arm, {})
        if recs:
            means.append(st.mean([float(recs[s]["evals"]) for s in sorted(recs)]))
    if means:
        spread = (max(means) - min(means)) / st.mean(means) * 100.0
        emit(f"compute audit: eval spread {spread:.2f}% "
             f"({'PASS' if spread <= 1.0 else 'FAIL'} ≤1%)")
        emit("")

    # -- contrasts, paired by seed ---------------------------------------
    emit("evolution-phase solve comparisons (paired by seed):")
    for a, b, why in CONTRASTS:
        if a not in evo_by_arm or b not in evo_by_arm:
            continue
        common = sorted(set(data[a]) & set(data[b]))
        if len(common) < 2:
            continue
        av = [float(_evo_solves(data[a][s])) for s in common]
        bv = [float(_evo_solves(data[b][s])) for s in common]
        diff, se, p = paired(av, bv)
        sig = "significant" if p < 0.05 else "not significant"
        emit(f"  {a}-{b} = {diff:+.2f} ({sig}; se {se:.2f}, p = {p:.3f}, "
             f"n = {len(common)})   [{why}]")
    emit("")

    # -- against the frontier table ---------------------------------------
    emit("stage-1 (this replication) vs frontier (paper 1), evo-solved:")
    emit("arm   stage-1 mean ± sd      frontier mean ± sd    delta    ordering")
    stage1_order = sorted(evo_by_arm, key=lambda a: -st.mean(evo_by_arm[a]))
    frontier_order = sorted(FRONTIER, key=lambda a: -FRONTIER[a][0])
    for arm in ARMS:
        if arm not in evo_by_arm:
            continue
        vals = evo_by_arm[arm]
        m, sd = st.mean(vals), (st.stdev(vals) if len(vals) > 1 else 0.0)
        fm, fsd = FRONTIER[arm][0], FRONTIER[arm][1]
        emit(f"{arm:<5} {m:8.2f} ± {sd:4.2f}      {fm:8.2f} ± {fsd:4.2f}    "
             f"{m - fm:+5.2f}")
    emit("")
    emit("stage-1 order (best first):  " + " > ".join(stage1_order))
    emit("frontier order (paper 1):    " + " > ".join(frontier_order))
    same = stage1_order == frontier_order
    emit("")
    emit(f"ordering preserved: {'YES' if same else 'NO'}")
    if not same:
        emit("  -> the arm ordering does NOT survive the substrate change; "
             "read this as a scoping result, not a footnote.")
    emit("")
    emit("Pre-registered readings (subset-robustness-spec.md §R1):")
    emit("  significant on both subsets  -> the verdict is substrate-robust")
    emit("  significant on frontier, null on stage-1 -> the verdict is")
    emit("      closure-dependent (stage-1 gives ~30 % of its tasks away free)")
    emit("  null on both -> the paper-1 headline does not survive replication")

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    def _main():
        raise SystemExit(main())
    raise SystemExit(run_with_log("analyze_b3_stage1", _main))
