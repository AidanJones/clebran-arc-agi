"""Aggregate the A2 (operator self-modification) experiment logs.

Compares B5A2 (B5 + adaptive within-mutation sub-operator
selection) against B5 (control) and B5L1 / B5L1P (the
other A1 / A3 L1-related arms — null at 1M × 5 seeds). The
A2 hypothesis is that the adaptive re-weighting of the six
within-mutation sub-operators (swap_fn / mut_arg / mut_grow /
mut_insert / mut_delete / mut_const) — based on each
sub-operator's exponentially-decayed win rate — gives the
lineage a way to *self-modify* its own mutation distribution
(roadmap §A2, #6 Operator self-modification).

Inputs:
* logs/b5a2_seed{1..5}.jsonl (this experiment)
* logs/b5_1m_seed{1..5}.jsonl (B5 control, frozen 2026-08-31
  to 2026-09-24)
* logs/b5l1_seed{1..5}.jsonl (A1 L1-proposer, null)
* logs/b5l1p_seed{1..5}.jsonl (A3 L1-rollout-planner, null)

Output: experiments/2026-10-14_a2_operator_self_mod/analysis/analysis.txt
"""
from __future__ import annotations

import json
import statistics
from pathlib import Path
from _run_log import run_with_log


REPO = Path(__file__).resolve().parent.parent
LOG_DIR = REPO / "logs"
ANALYSIS = REPO / "experiments" / "2026-10-14_a2_operator_self_mod" / "analysis"


def _extract_field(s: dict, primary: str, aliases: list[str]) -> any:
    for f in [primary] + aliases:
        if f in s:
            return s[f]
    return None


def read_summaries(log_paths: list[Path]) -> list[dict]:
    summaries = []
    for p in log_paths:
        if not p.exists():
            print(f"  WARNING: {p} not found, skipping")
            continue
        last_event = None
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("event") == "summary":
                last_event = ev
        if last_event is not None:
            summaries.append(last_event)
    return summaries


def stats(summaries: list[dict], primary: str,
          aliases: list[str] = ()) -> tuple[float, float, int]:
    vals = [_extract_field(s, primary, list(aliases))
            for s in summaries]
    vals = [v for v in vals if v is not None]
    if not vals:
        return 0.0, 0.0, 0
    mean = statistics.mean(vals)
    sd = statistics.stdev(vals) if len(vals) > 1 else 0.0
    se = sd / (len(vals) ** 0.5) if len(vals) > 1 else 0.0
    return mean, se, len(vals)


def main() -> int:
    b5a2_logs = sorted(LOG_DIR.glob("b5a2_seed*.jsonl"))
    b5_logs = sorted(LOG_DIR.glob("b5_1m_seed*.jsonl"))
    b5l1_logs = sorted(LOG_DIR.glob("b5l1_seed*.jsonl"))
    b5l1p_logs = sorted(LOG_DIR.glob("b5l1p_seed*.jsonl"))
    print(f"B5A2 logs:               {len(b5a2_logs)}")
    print(f"B5 (control) logs:       {len(b5_logs)}")
    print(f"B5L1 (proposer) logs:    {len(b5l1_logs)}")
    print(f"B5L1P (rollout) logs:    {len(b5l1p_logs)}")

    b5a2_summaries = read_summaries(b5a2_logs)
    b5_summaries = read_summaries(b5_logs)
    b5l1_summaries = read_summaries(b5l1_logs)
    b5l1p_summaries = read_summaries(b5l1p_logs)
    print(f"B5A2 summaries:          {len(b5a2_summaries)}")
    print(f"B5 summaries:             {len(b5_summaries)}")
    print(f"B5L1 summaries:           {len(b5l1_summaries)}")
    print(f"B5L1P summaries:          {len(b5l1p_summaries)}")

    if not b5a2_summaries:
        print("No B5A2 logs yet — exiting")
        return 0

    out_lines = []
    out_lines.append("=" * 72)
    out_lines.append("A2 — #6 Operator self-modification (2026-10-14)")
    out_lines.append("=" * 72)
    out_lines.append("")
    out_lines.append("Per-arm frontier solves / 30 (mean ± SE):")
    b5a2_mean, b5a2_se, _ = stats(b5a2_summaries, "n_solved")
    b5_mean, b5_se, _ = stats(b5_summaries, "n_solved", ["solved"])
    b5l1_mean, b5l1_se, _ = stats(b5l1_summaries, "n_solved")
    b5l1p_mean, b5l1p_se, _ = stats(b5l1p_summaries, "n_solved")
    out_lines.append(f"  B5A2 (B5 + adaptive sub-ops):  {b5a2_mean:5.2f} ± {b5a2_se:.2f}")
    out_lines.append(f"  B5L1P (B5 + L1-rollout):        {b5l1p_mean:5.2f} ± {b5l1p_se:.2f}")
    out_lines.append(f"  B5L1  (B5 + L1-proposer):       {b5l1_mean:5.2f} ± {b5l1_se:.2f}")
    out_lines.append(f"  B5    (control):                {b5_mean:5.2f} ± {b5_se:.2f}")
    out_lines.append(f"  delta (B5A2 - B5):              {b5a2_mean - b5_mean:+.2f}")
    out_lines.append("")
    out_lines.append("Per-arm evo-solved / 30 (mean ± SE):")
    b5a2_e, b5a2_e_se, _ = stats(b5a2_summaries, "n_evo_solved")
    b5_e, b5_e_se, _ = stats(b5_summaries, "n_evo_solved",
                              ["evo_solved_count"])
    if b5_e == 0 and b5_summaries and "solved_evolution" in b5_summaries[0]:
        b5_e_vals = [len(s.get("solved_evolution", [])) for s in b5_summaries]
        b5_e = statistics.mean(b5_e_vals)
        b5_e_se = statistics.stdev(b5_e_vals) / (len(b5_e_vals) ** 0.5) if len(b5_e_vals) > 1 else 0.0
    b5l1_e, b5l1_e_se, _ = stats(b5l1_summaries, "n_evo_solved")
    b5l1p_e, b5l1p_e_se, _ = stats(b5l1p_summaries, "n_evo_solved")
    out_lines.append(f"  B5A2:  {b5a2_e:5.2f} ± {b5a2_e_se:.2f}")
    out_lines.append(f"  B5L1P: {b5l1p_e:5.2f} ± {b5l1p_e_se:.2f}")
    out_lines.append(f"  B5L1:  {b5l1_e:5.2f} ± {b5l1_e_se:.2f}")
    out_lines.append(f"  B5:    {b5_e:5.2f} ± {b5_e_se:.2f}")
    out_lines.append(f"  delta: {b5a2_e - b5_e:+.2f}")
    out_lines.append("")
    out_lines.append("Per-arm test-exact / 30 (mean ± SE):")
    b5a2_te, b5a2_te_se, _ = stats(b5a2_summaries, "n_test_exact")
    b5_te, b5_te_se, _ = stats(b5_summaries, "n_test_exact",
                                ["test_exact"])
    b5l1_te, b5l1_te_se, _ = stats(b5l1_summaries, "n_test_exact")
    b5l1p_te, b5l1p_te_se, _ = stats(b5l1p_summaries, "n_test_exact")
    out_lines.append(f"  B5A2:  {b5a2_te:5.2f} ± {b5a2_te_se:.2f}")
    out_lines.append(f"  B5L1P: {b5l1p_te:5.2f} ± {b5l1p_te_se:.2f}")
    out_lines.append(f"  B5L1:  {b5l1_te:5.2f} ± {b5l1_te_se:.2f}")
    out_lines.append(f"  B5:    {b5_te:5.2f} ± {b5_te_se:.2f}")
    out_lines.append(f"  delta: {b5a2_te - b5_te:+.2f}")
    out_lines.append("")
    out_lines.append("Per-seed frontier solves / 30:")
    out_lines.append("  seed  | B5A2 | B5L1P | B5L1 | B5  | delta")
    out_lines.append("  ------+------+-------+------+-----+------")
    by_seed_b5a2 = {s["seed"]: _extract_field(s, "n_solved", [])
                    for s in b5a2_summaries}
    by_seed_b5l1p = {s["seed"]: _extract_field(s, "n_solved", [])
                     for s in b5l1p_summaries}
    by_seed_b5l1 = {s["seed"]: _extract_field(s, "n_solved", [])
                    for s in b5l1_summaries}
    by_seed_b5 = {s["seed"]: _extract_field(s, "n_solved", ["solved"])
                  for s in b5_summaries}
    seeds = sorted(set(by_seed_b5a2.keys()) | set(by_seed_b5l1p.keys())
                   | set(by_seed_b5l1.keys()) | set(by_seed_b5.keys()))
    for seed in seeds:
        b5a2_v = by_seed_b5a2.get(seed, "-")
        b5l1p_v = by_seed_b5l1p.get(seed, "-")
        b5l1_v = by_seed_b5l1.get(seed, "-")
        b5_v = by_seed_b5.get(seed, "-")
        delta = (b5a2_v - b5_v) if (isinstance(b5a2_v, (int, float)) and isinstance(b5_v, (int, float))) else "-"
        out_lines.append(f"  {seed:>4d}  | {b5a2_v!s:>4} | {b5l1p_v!s:>5} | {b5l1_v!s:>4} | {b5_v!s:>3} | {delta!s:>5}")
    out_lines.append("")
    b5a2_tasks = set()
    for s in b5a2_summaries:
        b5a2_tasks.update(s.get("solved", []))
    b5_tasks = set()
    for s in b5_summaries:
        b5_tasks.update(s.get("solved_tasks", s.get("solved", [])))
    unique_b5a2 = b5a2_tasks - b5_tasks
    unique_b5 = b5_tasks - b5a2_tasks
    overlap = b5a2_tasks & b5_tasks
    out_lines.append(f"Tasks solved by any B5A2 seed:    {len(b5a2_tasks)} ({sorted(b5a2_tasks)})")
    out_lines.append(f"Tasks solved by any B5 seed:     {len(b5_tasks)} ({sorted(b5_tasks)})")
    out_lines.append(f"Overlap:                          {len(overlap)}")
    out_lines.append(f"Unique to B5A2:                   {len(unique_b5a2)} ({sorted(unique_b5a2)})")
    out_lines.append(f"Unique to B5:                     {len(unique_b5)} ({sorted(unique_b5)})")
    out_lines.append("")

    text = "\n".join(out_lines)
    print(text)
    ANALYSIS.mkdir(parents=True, exist_ok=True)
    (ANALYSIS / "analysis.txt").write_text(text, encoding="utf-8")
    print()
    print(f"wrote {ANALYSIS / 'analysis.txt'}")
    return 0


if __name__ == "__main__":
    def _main():
        import sys
        sys.exit(main())
    raise SystemExit(run_with_log("aggregate_a2", _main))
