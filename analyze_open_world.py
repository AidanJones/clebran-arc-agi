"""Analyse the open-world experiment.

Reads the per-run JSONL logs under ``logs/`` and produces the tables the
paper uses. Everything printed here is derived from the frozen run logs —
no number in the paper is computed by hand.

Usage::

    uv run python analyze_open_world.py --budget 1000000
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path

LOGS = Path("logs")

ARMS = ["B5", "B5DET", "B5R", "B5C", "B5NULL"]


def load_run(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def collect(budget: int) -> dict[str, list[dict]]:
    """arm -> list of run records, one per seed."""
    out: dict[str, list[dict]] = {}
    for path in sorted(LOGS.glob(f"owl_*_{budget}_seed*.jsonl")):
        recs = load_run(path)
        summary = next((r for r in recs if r.get("event") == "summary"), None)
        if summary is None:
            continue
        arm = summary["arm"]
        out.setdefault(arm, []).append({"summary": summary, "records": recs})
    return out


def _mean(vals):
    vals = [v for v in vals if v is not None]
    return statistics.mean(vals) if vals else None


def _sd(vals):
    vals = [v for v in vals if v is not None]
    return statistics.stdev(vals) if len(vals) > 1 else 0.0


def _num(vals, digits: int = 0) -> str:
    """A mean, or ``-`` when the value is censored (never observed).

    A censored endpoint — an arm that never returned to its pre-switch
    level within the budget — is *not* a missing number: it is a
    measurement, and printing it as one keeps the table honest.
    """
    vals = [v for v in vals if v is not None]
    if not vals:
        return "-"
    return f"{statistics.mean(vals):.{digits}f}"


def _welch(a: list[float], b: list[float]) -> tuple[float, float]:
    """Welch's t and a two-sided p-value (normal approximation)."""
    if len(a) < 2 or len(b) < 2:
        return float("nan"), float("nan")
    ma, mb = statistics.mean(a), statistics.mean(b)
    va, vb = statistics.stdev(a) ** 2, statistics.stdev(b) ** 2
    na, nb = len(a), len(b)
    se = math.sqrt(va / na + vb / nb)
    if se == 0:
        return float("nan"), float("nan")
    t = (ma - mb) / se
    df = (va / na + vb / nb) ** 2 / (
        (va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1)
    )
    # two-sided normal approximation to the t distribution
    p = 2 * (1 - 0.5 * (1 + math.erf(abs(t) / math.sqrt(2))))
    return t, p


def headline_table(by_arm: dict[str, list[dict]]) -> str:
    lines = []
    head = (f"{'arm':9}{'n':>3}{'claimed':>9}{'verified':>10}{'test-exact':>11}"
            f"{'detect':>9}{'recover':>10}{'tax':>9}{'NRP':>8}{'restored':>10}{'unsolved':>10}")
    lines.append(head)
    lines.append("-" * len(head))
    for arm in ARMS:
        runs = by_arm.get(arm)
        if not runs:
            continue
        o = [r["summary"]["owl"] for r in runs]
        det = [x.get("evals_to_detect") for x in o]
        rec = [x.get("evals_to_recover") for x in o]
        tax = [x.get("adaptation_tax") for x in o]
        nrp = [x.get("nrp") for x in o]
        lines.append(
            f"{arm:9}{len(runs):>3}"
            f"{_mean([r['summary']['solved'] for r in runs]):>9.2f}"
            f"{_mean([r['summary']['verified'] for r in runs]):>10.2f}"
            f"{_mean([r['summary']['verified_test_exact'] for r in runs]):>11.2f}"
            f"{_num(det):>9}"
            f"{_num(rec):>10}"
            f"{_num(tax):>9}"
            f"{_num(nrp, 2):>8}"
            f"{_mean([x.get('n_restored') for x in o]):>10.2f}"
            f"{_mean([x.get('n_unsolved') for x in o]):>10.2f}"
        )
    return "\n".join(lines)


def spread_table(by_arm: dict[str, list[dict]]) -> str:
    """Mean ± SD for the endpoints the paper headlines."""
    lines = ["", "Mean ± SD (per seed):"]
    head = (f"{'arm':9}{'n':>3}{'pre':>8}{'post':>8}{'detect':>16}"
            f"{'recover':>18}{'tax':>16}")
    lines.append(head)
    lines.append("-" * len(head))
    for arm in ARMS:
        runs = by_arm.get(arm)
        if not runs:
            continue
        o = [r["summary"]["owl"] for r in runs]

        def cell(vals):
            vals = [v for v in vals if v is not None]
            if not vals:
                return f"{'-':>8}"
            return f"{statistics.mean(vals):>8.0f}±{_sd(vals):<7.0f}"

        det = [x.get("evals_to_detect") for x in o]
        rec = [x.get("evals_to_recover") for x in o]
        tax = [x.get("adaptation_tax") for x in o]
        pre = [x.get("pre_solved") for x in o]
        post = [x.get("post_solved") for x in o]
        lines.append(
            f"{arm:9}{len(runs):>3}{cell(pre):>8}{cell(post):>8}"
            f"{cell(det):>16}{cell(rec):>18}{cell(tax):>16}"
        )
    return "\n".join(lines)


def ratio_table(by_arm: dict[str, list[dict]]) -> str:
    """The headline ratio: how much cheaper is inference than re-learning?

    The comparison is at matched *total* compute (every arm gets the same
    1M-eval budget); the adapting arms' head start comes from the library
    they built before the switch, which is the entire point of the
    comparison.
    """
    lines = ["", "Recovery cost ratios (mean evals-to-recover):"]

    def mean_rec(arm):
        runs = by_arm.get(arm) or []
        vals = [r["summary"]["owl"].get("evals_to_recover") for r in runs]
        vals = [v for v in vals if v is not None]
        return statistics.mean(vals) if vals else None

    def n_rec(arm):
        runs = by_arm.get(arm) or []
        vals = [r["summary"]["owl"].get("evals_to_recover") for r in runs]
        return sum(1 for v in vals if v is not None)

    for slow, fast in (("B5DET", "B5R"), ("B5DET", "B5C"),
                        ("B5", "B5R"), ("B5", "B5C"),
                        ("B5R", "B5C")):
        a, b = mean_rec(slow), mean_rec(fast)
        n_slow, n_fast = n_rec(slow), n_rec(fast)
        if a is None or b is None or b == 0:
            why = "never recovered within budget (censored)" if a is None \
                else "no recovered runs"
            lines.append(
                f"  {slow} / {fast}: {a:.0f} / {b:.0f} — no ratio "
                f"({why}; recovered {n_slow}/{n_fast} runs)"
                if a is not None and b is not None else
                f"  {slow} / {fast}: "
                f"{'censored' if a is None else f'{a:.0f}'} / "
                f"{'censored' if b is None else f'{b:.0f}'} — no ratio "
                f"(recovered {n_slow}/{n_fast} runs)"
            )
            continue
        lines.append(
            f"  {slow} / {fast}: {a:.0f} / {b:.0f} = {a / b:.1f}x "
            f"(recovered {n_slow}/{n_fast} runs)"
        )
    return "\n".join(lines)


def paired_tests(by_arm: dict[str, list[dict]]) -> str:
    """Paired comparisons on the two endpoints that matter."""
    lines = ["", "Paired comparisons (same seeds):"]

    def series(arm, key):
        runs = sorted(by_arm.get(arm, []), key=lambda r: r["summary"]["seed"])
        return [r["summary"]["owl"].get(key) for r in runs]

    def paired(arm_a, arm_b, key):
        a, b = series(arm_a, key), series(arm_b, key)
        pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
        if len(pairs) < 2:
            return None
        diffs = [x - y for x, y in pairs]
        t, p = _welch([x for x, _ in pairs], [y for _, y in pairs])
        return {
            "n": len(pairs),
            "mean_a": statistics.mean([x for x, _ in pairs]),
            "mean_b": statistics.mean([y for _, y in pairs]),
            "mean_diff": statistics.mean(diffs),
            "sd_diff": statistics.stdev(diffs),
            "t": t, "p": p,
        }

    for key, label in (("evals_to_recover", "evals-to-recover"),
                       ("nrp", "NRP")):
        for a, b in (("B5R", "B5C"), ("B5C", "B5DET"), ("B5C", "B5")):
            r = paired(a, b, key)
            if not r:
                continue
            lines.append(
                f"  {label:18} {a} vs {b}: n={r['n']} "
                f"mean {r['mean_a']:.3f} vs {r['mean_b']:.3f} "
                f"diff={r['mean_diff']:+.3f} (sd {r['sd_diff']:.3f}) "
                f"t={r['t']:+.2f} p={r['p']:.3f}"
            )
    return "\n".join(lines)


def mechanism_table(by_arm: dict[str, list[dict]]) -> str:
    """What each arm actually did at the switch."""
    lines = ["", "Per-arm mechanism detail:"]
    for arm in ARMS:
        runs = by_arm.get(arm)
        if not runs:
            continue
        lines.append(f"  {arm}:")
        for r in sorted(runs, key=lambda r: r["summary"]["seed"]):
            s = r["summary"]
            o = s["owl"]
            sw = next((x for x in r["records"] if x.get("event") == "switch"), None)
            ad = next((x for x in r["records"] if x.get("event") == "adapt"), None)
            det = next((x for x in r["records"] if x.get("event") == "detect"), None)
            bits = [
                f"seed={s['seed']}",
                f"changed={s.get('n_changed_primitives')}",
                f"pre={sw['verified_before'] if sw else '-'}",
                f"post={sw['verified_after_switch'] if sw else '-'}",
                f"detect_evals={o.get('evals_to_detect')}",
                f"recover_evals={o.get('evals_to_recover')}",
            ]
            if det:
                bits.append(f"detect_verified={det.get('verified_at_detection')}")
            if ad:
                bits.append(f"restored={ad.get('n_restored')}/{ad.get('n_artifacts')}")
                bits.append(f"adapt_evals={ad.get('adapt_evals')}")
                if ad.get("sigma"):
                    bits.append(f"sigma={json.dumps(ad['sigma'], sort_keys=True)}")
            lines.append("    " + "  ".join(bits))
    return "\n".join(lines)


def recognition_table(by_arm: dict[str, list[dict]]) -> str:
    """The recognition-conditional split."""
    lines = ["", "Recognition-conditional recovery:"]
    head = (f"{'arm':9}{'n':>3}{'recognised':>11}{'recovered':>10}"
            f"{'frac':>8}{'rec_evals':>11}{'unrec_solved':>14}"
            f"{'unrec_first_solve':>18}")
    lines.append(head)
    lines.append("-" * len(head))
    for arm in ARMS:
        runs = by_arm.get(arm)
        if not runs:
            continue
        o = [r["summary"]["owl"] for r in runs]
        lines.append(
            f"{arm:9}{len(runs):>3}"
            f"{_mean([x.get('n_recognised') for x in o]):>11.2f}"
            f"{_mean([x.get('recognised_recovered') for x in o]):>10.2f}"
            f"{(_mean([x.get('recognised_fraction_recovered') for x in o]) or 0):>8.2f}"
            f"{(_mean([x.get('recognised_evals_to_recover') for x in o]) or 0):>11.0f}"
            f"{_mean([x.get('unrecognised_solved_after') for x in o]):>14.2f}"
            f"{(_mean([x.get('unrecognised_evals_to_first_solve') for x in o]) or 0):>18.0f}"
        )
    return "\n".join(lines)


def detection_table(by_arm: dict[str, list[dict]]) -> str:
    """Detection measures, and the null arm's false-positive floor."""
    lines = ["", "Detection (CDT / IDN / FP%):"]
    for arm in ARMS:
        runs = by_arm.get(arm)
        if not runs:
            continue
        det = [r["summary"]["owl"].get("detected") for r in runs]
        n_det = sum(1 for d in det if d)
        idn = [r["summary"]["owl"].get("evals_to_detect") for r in runs]
        checks = [r["summary"]["detector"].get("n_checks") for r in runs]
        lines.append(
            f"  {arm:9} detected {n_det}/{len(runs)} runs | "
            f"IDN(evals) mean={_num(idn) if _num(idn) != '-' else 'n/a (never detected)'} | "
            f"checks/run={_mean(checks):.1f}"
        )
    return "\n".join(lines)


def pairing_check(by_arm: dict[str, list[dict]]) -> str:
    """Did every arm face the same world?

    The arms must share a bit-identical pre-switch phase: the same switch
    point, the same verified task set before the change, and therefore the
    same damage. If they do not, the comparison between arms is a
    comparison between worlds rather than between adaptation policies, and
    the experiment's numbers cannot be read as they are claimed.
    """
    lines = ["", "Pairing check (same seed = same world):"]
    by_seed: dict[int, list[tuple[str, dict]]] = {}
    for arm, runs in by_arm.items():
        for r in runs:
            sw = next((x for x in r["records"] if x.get("event") == "switch"),
                      None)
            if sw is None:
                continue
            by_seed.setdefault(r["summary"]["seed"], []).append((arm, sw))
    ok = True
    for seed in sorted(by_seed):
        rows = by_seed[seed]
        # The null control changes nothing by design, so it is not part of
        # the "same changed set" comparison; it is checked separately.
        injecting = [(a, sw) for a, sw in rows if sw.get("n_changed")]
        nulls = [(a, sw) for a, sw in rows if not sw.get("n_changed")]
        evals = {sw["evals"] for _arm, sw in rows}
        before = {tuple(sorted(sw["verified_tasks_before"])) for _arm, sw in rows}
        changed = {tuple(sorted(sw["changed"])) for _arm, sw in injecting}
        same = (len(evals) == 1 and len(before) == 1 and len(changed) == 1
                and len(injecting) > 0)
        null_ok = all(not sw.get("changed") for _a, sw in nulls)
        ok = ok and same and null_ok
        arms = ", ".join(sorted(a for a, _ in rows))
        lines.append(
            f"  seed {seed}: {len(rows)} arms ({arms}) | "
            f"switch at {sorted(evals)} | "
            f"verified-before {'identical' if len(before) == 1 else 'DIFFERENT'} | "
            f"changed set {'identical' if len(changed) == 1 else 'DIFFERENT'} | "
            f"null control changed nothing: {null_ok} | "
            f"{'OK' if same and null_ok else 'MISMATCH'}"
        )
    lines.append(f"  => all arms faced the same world: {ok}")
    return "\n".join(lines)


def censoring_table(by_arm: dict[str, list[dict]]) -> str:
    """Lower bounds for the arms that never recovered.

    An arm whose verified solve rate never returned to 90 % of its
    pre-switch value has an evals-to-recover that is **censored**, not
    missing: it is at least as large as the budget it had left. Reporting
    that bound is the honest way to compare against an arm that did
    recover, and it is the difference between "we did not measure it" and
    "we measured that it is at least this big".
    """
    lines = ["", "Censored runs (recovery cost lower bounds):"]
    head = (f"{'arm':9}{'n':>3}{'censored':>10}{'min bound (evals)':>19}"
            f"{'mean bound':>12}{'recovered':>11}")
    lines.append(head)
    lines.append("-" * len(head))
    for arm in ARMS:
        runs = by_arm.get(arm)
        if not runs:
            continue
        bounds, n_rec = [], 0
        for r in runs:
            recs = r["records"]
            sw = next((x for x in recs if x.get("event") == "switch"), None)
            if sw is None:
                continue
            if r["summary"]["owl"].get("evals_to_recover") is not None:
                n_rec += 1
                continue
            ticks = [x.get("evals", 0) for x in recs
                     if x.get("event") in ("tick", "epoch")]
            last = max(ticks) if ticks else sw["evals"]
            bounds.append(last - sw["evals"])
        if not bounds and n_rec == len(runs):
            continue
        lines.append(
            f"{arm:9}{len(runs):>3}{len(bounds):>10}"
            f"{(min(bounds) if bounds else 0):>19}"
            f"{(statistics.mean(bounds) if bounds else 0):>12.0f}"
            f"{n_rec:>11}"
        )
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=1_000_000)
    ap.add_argument("--out-dir", default=None,
                    help="also write analysis.txt and sweep_summary.json here")
    args = ap.parse_args()
    by_arm = collect(args.budget)
    if not by_arm:
        raise SystemExit(f"no open-world logs for budget {args.budget}")
    parts = [
        f"=== open-world experiment, budget {args.budget} ===",
        pairing_check(by_arm),
        headline_table(by_arm),
        spread_table(by_arm),
        detection_table(by_arm),
        recognition_table(by_arm),
        ratio_table(by_arm),
        censoring_table(by_arm),
        paired_tests(by_arm),
        mechanism_table(by_arm),
    ]
    text = "\n".join(parts) + "\n"
    print(text, end="")
    if args.out_dir:
        out = Path(args.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "analysis.txt").write_text(text, encoding="utf-8")
        summaries = [r["summary"] for arm in ARMS for r in by_arm.get(arm, [])]
        (out / "sweep_summary.json").write_text(
            json.dumps(summaries, indent=2, default=str), encoding="utf-8"
        )
        print(f"wrote {out / 'analysis.txt'}")
        print(f"wrote {out / 'sweep_summary.json'}")


if __name__ == "__main__":
    main()
