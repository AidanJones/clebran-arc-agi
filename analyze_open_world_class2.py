"""Analyse the class-2 open-world experiment (the task-stream regime switch).

Reads the per-run JSONL logs under ``logs/`` (prefix ``owl2_``) and produces
the tables the write-up uses. Every number is derived from the frozen run
logs — nothing is computed by hand.

The endpoints are class 2's own (spec §14.5): the **tax** (verified solves
on the original pool at equal total budget, injecting arm against the null
control) and **transfer** (verified solves on the added tasks, against the
phase-1 closure baseline). Detection is reported but is not an endpoint:
under Rule B it is free and near-trivial.

Usage::

    uv run python analyze_open_world_class2.py --budget 1000000 \
        --gates experiments/2026-12-09_owl_class2_1m/analysis/stage0_gates.json \
        --out-dir experiments/2026-12-09_owl_class2_1m/analysis
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path

LOGS = Path("logs")
ARMS = ["B5", "B5NULL", "B5DET"]


def load_run(path: Path) -> list[dict]:
    return [json.loads(line) for line in
            path.read_text(encoding="utf-8").splitlines() if line.strip()]


def collect(budget: int, prefix: str = "owl2") -> dict[str, list[dict]]:
    """arm -> list of runs, one per seed."""
    out: dict[str, list[dict]] = {}
    for path in sorted(LOGS.glob(f"{prefix}_*_{budget}_seed*.jsonl")):
        recs = load_run(path)
        summary = next((r for r in recs if r.get("event") == "summary"), None)
        if summary is None:
            continue
        out.setdefault(summary["arm"], []).append(
            {"summary": summary, "records": recs, "path": path.name}
        )
    return out


def _mean(vals):
    vals = [v for v in vals if v is not None]
    return statistics.mean(vals) if vals else None


def _sd(vals):
    vals = [v for v in vals if v is not None]
    return statistics.stdev(vals) if len(vals) > 1 else 0.0


def _fmt(vals, digits: int = 2) -> str:
    vals = [v for v in vals if v is not None]
    if not vals:
        return "-"
    m = statistics.mean(vals)
    sd = statistics.stdev(vals) if len(vals) > 1 else 0.0
    return f"{m:.{digits}f} ± {sd:.{digits}f}"


def _p_two_sided(t: float) -> float:
    """Two-sided p-value under the normal approximation."""
    return 2 * (1 - 0.5 * (1 + math.erf(abs(t) / math.sqrt(2))))


def _paired(a: list[float], b: list[float]) -> tuple[float, float, float, float]:
    """Paired difference a-b: (mean, sd, t, p)."""
    d = [x - y for x, y in zip(a, b)]
    if len(d) < 2:
        return float("nan"), float("nan"), float("nan"), float("nan")
    m = statistics.mean(d)
    sd = statistics.stdev(d)
    t = m / (sd / math.sqrt(len(d))) if sd else float("nan")
    return m, sd, t, _p_two_sided(t)


def _by_seed(runs: list[dict], key: str) -> dict[int, float]:
    out = {}
    for r in runs:
        s = r["summary"]
        out[s["seed"]] = s.get(key)
    return out


def build(by_arm: dict[str, list[dict]], gates: dict | None) -> str:
    lines: list[str] = []

    # ---- per-arm table ----
    lines.append("=== class 2 (task-stream regime switch) — per arm ===")
    header = (f"{'arm':8}{'n':>3}{'orig/30':>14}{'added/10':>14}"
              f"{'transfer':>10}{'detect':>9}{'fp':>4}{'ruleA':>7}")
    lines.append(header)
    lines.append("-" * len(header))
    for arm in ARMS:
        runs = by_arm.get(arm, [])
        if not runs:
            continue
        orig = [r["summary"]["verified_original"] for r in runs]
        added = [r["summary"]["verified_added"] for r in runs]
        det = [r["summary"]["owl"].get("evals_to_detect") for r in runs]
        det = [d for d in det if d is not None]
        fps = sum(1 for r in runs if r["summary"]["owl"].get("false_positive"))
        fired = sum(1 for r in runs
                    if r["summary"]["owl"].get("rule_a_fired_epoch") is not None)
        lines.append(
            f"{arm:8}{len(runs):>3}{_fmt(orig):>14}{_fmt(added):>14}"
            f"{(_mean(added) / 10 if added else float('nan')):>10.2f}"
            f"{(statistics.mean(det) if det else float('nan')):>9.0f}"
            f"{fps:>4}{fired:>7}"
        )
    lines.append("")

    # ---- the tax: paired against the null control ----
    null = _by_seed(by_arm.get("B5NULL", []), "verified_original")
    lines.append("=== the tax — verified solves on the ORIGINAL pool ===")
    lines.append("(paired by seed; the null control adds no tasks, so the")
    lines.append(" difference is the compute the regime took from the old pool)")
    for arm in ("B5", "B5DET"):
        arm_vals = _by_seed(by_arm.get(arm, []), "verified_original")
        seeds = sorted(set(arm_vals) & set(null))
        if len(seeds) < 2:
            lines.append(f"{arm} − B5NULL: not enough paired seeds")
            continue
        a = [arm_vals[s] for s in seeds]
        b = [null[s] for s in seeds]
        m, sd, t, p = _paired(a, b)
        lines.append(
            f"{arm} − B5NULL = {m:+.2f} (sd {sd:.2f}, t = {t:.2f}, "
            f"p = {p:.3f}, n = {len(seeds)} paired seeds)"
        )
        lines.append("  per seed: " + ", ".join(
            f"s{s}: {arm_vals[s]:.0f} vs {null[s]:.0f}" for s in seeds))
    lines.append("")

    # ---- transfer against the closure baseline ----
    lines.append("=== transfer — verified solves on the ADDED tasks ===")
    if gates:
        g3 = gates.get("G3", {})
        lines.append(
            f"phase-1 closure baseline: {g3.get('n_closed', '?')} of "
            f"{g3.get('n_tasks', '?')} added tasks closed at seeding "
            f"({g3.get('evals', '?')} evals)"
        )
    for arm in ARMS:
        runs = by_arm.get(arm, [])
        if not runs:
            continue
        added = [r["summary"]["verified_added"] for r in runs]
        lines.append(f"{arm:8} added solves: {_fmt(added)}")
    lines.append("")

    # ---- pairing check ----
    lines.append("=== pairing check (the arms must face one world) ===")
    seeds = sorted({r["summary"]["seed"] for runs in by_arm.values()
                    for r in runs})
    ok = True
    for seed in seeds:
        switch_evals = {}
        before = {}
        for arm in ARMS:
            for r in by_arm.get(arm, []):
                if r["summary"]["seed"] != seed:
                    continue
                sw = next((x for x in r["records"] if x.get("event") == "switch"),
                          None)
                if sw is None:
                    continue
                switch_evals[arm] = sw.get("evals")
                before[arm] = sw.get("verified_tasks_before")
        if len(set(switch_evals.values())) > 1:
            ok = False
            lines.append(f"seed {seed}: switch evals differ {switch_evals}")
        if len({json.dumps(v) for v in before.values()}) > 1:
            ok = False
            lines.append(f"seed {seed}: pre-switch verified sets differ")
    lines.append("paired: " + ("yes — every arm switched at the same "
                               "evaluation on the same verified set"
                               if ok else "NO — see above"))
    lines.append("")

    # ---- Rule A diagnostic ----
    lines.append("=== Rule A diagnostic (reported, never acted on) ===")
    lines.append("fires when new verified solves over 3 epochs fall below")
    lines.append("half the pre-switch rate. It is expected to fire on the")
    lines.append("null control too — that is why Rule B is the detector.")
    for arm in ARMS:
        runs = by_arm.get(arm, [])
        fired = [(r["summary"]["seed"], r["summary"]["owl"].get("rule_a_fired_epoch"))
                 for r in runs
                 if r["summary"]["owl"].get("rule_a_fired_epoch") is not None]
        lines.append(f"{arm:8} fired in {len(fired)}/{len(runs)} runs"
                     + (f" at epochs {fired}" if fired else ""))
    lines.append("")

    # ---- detection ----
    lines.append("=== detection (Rule B — not an endpoint) ===")
    for arm in ARMS:
        runs = by_arm.get(arm, [])
        det = [r["summary"]["owl"].get("evals_to_detect") for r in runs]
        n_det = sum(1 for d in det if d is not None)
        fps = sum(1 for r in runs if r["summary"]["owl"].get("false_positive"))
        lines.append(f"{arm:8} detected {n_det}/{len(runs)} runs, "
                     f"false positives {fps}")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=1_000_000)
    ap.add_argument("--gates", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--prefix", default="owl2",
                    help="log-name prefix of the configuration to analyse")
    args = ap.parse_args()

    by_arm = collect(args.budget, prefix=args.prefix)
    if not by_arm:
        raise SystemExit(f"no class-2 runs found for budget {args.budget}")
    gates = json.loads(Path(args.gates).read_text(encoding="utf-8")) \
        if args.gates else None

    text = build(by_arm, gates)
    print(text)

    if args.out_dir:
        out = Path(args.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "analysis.txt").write_text(text, encoding="utf-8")
        summaries = [r["summary"] for arm in ARMS for r in by_arm.get(arm, [])]
        (out / "sweep_summary.json").write_text(
            json.dumps(summaries, indent=2, default=str), encoding="utf-8"
        )
        print(f"\nwrote {out / 'analysis.txt'}")
        print(f"wrote {out / 'sweep_summary.json'}")


if __name__ == "__main__":
    main()
