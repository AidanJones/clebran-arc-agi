"""Sweep driver for the open-world arms.

Runs a set of arms × seeds and writes one JSONL log per run plus a
summary table. Runs are independent, so they are dispatched to a pool of
worker processes; the compute unit inside each run is the
candidate-evaluation, so the pool changes wall-clock only.

``--novelty-class 2`` runs the task-stream regime switch (spec §14) instead
of the primitive-semantics permutation, with its own arm set and its own
log prefix, so the two experiments can never overwrite each other.

Usage::

    uv run python -m clebran.open_world.sweep --arms B5 B5DET B5R B5C B5NULL \
        --seeds 1 2 3 4 5 --budget 1000000 --workers 4

    uv run python -m clebran.open_world.sweep --novelty-class 2 \
        --arms B5 B5NULL B5DET --subset frontier_subset \
        --seeds 1 2 3 4 5 --budget 1000000 --workers 5
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from .arm import ARMS, CLASS2_ARMS, run_owl
from ..run_log import run_with_log

LOG_DIR = Path("logs")


def _run(args: tuple) -> dict:
    arm, seed, budget, run_name, novelty_class, regime_k, subset = args
    t0 = time.time()
    summary = run_owl(arm=arm, seed=seed, budget=budget, run_name=run_name,
                      novelty_class=novelty_class, regime_k=regime_k,
                      subset=subset)
    summary = dict(summary)
    summary["wall_seconds"] = round(time.time() - t0, 1)
    return summary


def sweep(arms: list[str], seeds: list[int], budget: int, workers: int = 4,
          novelty_class: int = 1, regime_k: int = 10,
          log_prefix: str | None = None,
          subset: str | None = None) -> list[dict]:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    prefix = log_prefix or ("owl2" if novelty_class == 2 else "owl")
    jobs = []
    for arm in arms:
        for seed in seeds:
            name = f"{prefix}_{arm.lower()}_{budget}_seed{seed}"
            jobs.append((arm, seed, budget, name, novelty_class, regime_k,
                         subset))
    out: list[dict] = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(_run, j): j for j in jobs}
        for fut in as_completed(futs):
            arm, seed, budget, name, _nc, _k, _subset = futs[fut]
            try:
                s = fut.result()
            except Exception as exc:  # noqa: BLE001
                print(f"FAILED {arm} seed={seed}: {exc}")
                continue
            if novelty_class == 2:
                print(
                    f"{arm:7} seed={seed} evals={s['evals']} "
                    f"orig={s['verified_original']} added={s['verified_added']} "
                    f"detect={s['owl'].get('evals_to_detect')} "
                    f"rule_a={s['owl'].get('rule_a_fired_epoch')} "
                    f"({s['wall_seconds']}s)"
                )
            else:
                print(
                    f"{arm:7} seed={seed} evals={s['evals']} "
                    f"claimed={s['solved']} verified={s['verified']} "
                    f"detect={s['owl'].get('evals_to_detect')} "
                    f"recover={s['owl'].get('evals_to_recover')} "
                    f"nrp={s['owl'].get('nrp')} ({s['wall_seconds']}s)"
                )
            out.append(s)
    (LOG_DIR / f"{prefix}_sweep_{budget}.json").write_text(
        json.dumps(out, indent=2, default=str), encoding="utf-8"
    )
    return out


def table(results: list[dict]) -> str:
    """The per-arm summary table."""
    by_arm: dict[str, list[dict]] = {}
    for r in results:
        by_arm.setdefault(r["arm"], []).append(r)

    def col(rows: list[dict], key: str) -> str:
        vals = [r["owl"].get(key) for r in rows]
        vals = [v for v in vals if v is not None]
        if not vals:
            return "-"
        return f"{statistics.mean(vals):.1f}"

    lines = []
    if results and results[0].get("novelty_class") == 2:
        header = (f"{'arm':8}{'n':>3}{'orig':>7}{'added':>7}{'detect':>9}"
                  f"{'fp':>4}{'rule_a':>8}")
        lines.append(header)
        lines.append("-" * len(header))
        for arm in sorted(by_arm):
            rows = by_arm[arm]
            det = [r["owl"].get("evals_to_detect") for r in rows]
            det = [d for d in det if d is not None]
            fps = sum(1 for r in rows if r["owl"].get("false_positive"))
            fired = sum(1 for r in rows
                        if r["owl"].get("rule_a_fired_epoch") is not None)
            lines.append(
                f"{arm:8}{len(rows):>3}"
                f"{statistics.mean([r['verified_original'] for r in rows]):>7.1f}"
                f"{statistics.mean([r['verified_added'] for r in rows]):>7.1f}"
                f"{(statistics.mean(det) if det else float('nan')):>9.0f}"
                f"{fps:>4}{fired:>8}"
            )
        return "\n".join(lines)

    header = (f"{'arm':8}{'n':>3}{'claimed':>9}{'verified':>10}{'detect':>10}"
              f"{'recover':>10}{'nrp':>8}{'restored':>10}")
    lines.append(header)
    lines.append("-" * len(header))
    for arm in sorted(by_arm):
        rows = by_arm[arm]
        det = [r["owl"].get("evals_to_detect") for r in rows]
        det = [d for d in det if d is not None]
        lines.append(
            f"{arm:8}{len(rows):>3}"
            f"{statistics.mean([r['solved'] for r in rows]):>9.1f}"
            f"{statistics.mean([r['verified'] for r in rows]):>10.1f}"
            f"{(statistics.mean(det) if det else float('nan')):>10.0f}"
            f"{col(rows, 'evals_to_recover'):>10}"
            f"{col(rows, 'nrp'):>8}"
            f"{col(rows, 'n_restored'):>10}"
        )
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", default=None)
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3, 4, 5])
    ap.add_argument("--budget", type=int, default=1_000_000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--novelty-class", type=int, default=1, choices=[1, 2])
    ap.add_argument("--regime-k", type=int, default=10)
    ap.add_argument("--subset", default=None,
                    help="task subset for every run in this sweep — a bare "
                         "name resolved under data/ (e.g. frontier_subset) or "
                         "a path. Omitted means the active subset from "
                         "CLEBRAN_SUBSET, which is stage-1 when that variable "
                         "is unset: say what you mean, because a run that "
                         "means 'frontier' and does not say so runs on stage-1")
    ap.add_argument("--log-prefix", default=None,
                    help="log-name prefix; use a distinct one when the same "
                         "arms are run on a second subset, so the two "
                         "configurations cannot overwrite each other")
    args = ap.parse_args()
    arms = args.arms or sorted(CLASS2_ARMS if args.novelty_class == 2 else ARMS)
    results = sweep(arms, args.seeds, args.budget, args.workers,
                    novelty_class=args.novelty_class, regime_k=args.regime_k,
                    log_prefix=args.log_prefix, subset=args.subset)
    print()
    print(table(results))


if __name__ == "__main__":
    run_with_log("open_world-sweep", main)
