"""Did the joint-context arm actually recover the world's change?

The context arm searches for one global relabeling ``sigma`` shared by every
artifact. If it found the *true* inverse of the injected permutation, then
the context hypothesis did not fail for lack of signal — the context was
identifiable, and the null is about what paying for it costs, not about
whether the context exists.

This script compares each seed's inferred ``sigma`` against the true
restoration map: the name whose *new* implementation is the one the program
originally called.

Usage::

    uv run python experiments/2026-12-08_owl_class1_1m/analysis/context_check.py
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from clebran.baselines.common import subset_pool, subset_tasks
from clebran.open_world.injection import choose_permutation, probe_grids

LOGS = Path("logs")


def true_restoration(perm: dict[str, str]) -> dict[str, str]:
    """``name -> the name to write instead`` so the program keeps its meaning.

    The injection makes the name ``n`` perform the implementation
    ``perm[n]``. A program that called ``n`` and wanted the old behaviour of
    ``n`` must now call the name whose *new* implementation is old-``n`` —
    that is, the name ``m`` with ``perm[m] == n``.
    """
    out: dict[str, str] = {}
    for src, dst in perm.items():
        if src != dst:
            out[dst] = src
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=1_000_000)
    args = ap.parse_args()

    tasks = subset_tasks()
    pool = subset_pool()
    grids = probe_grids(tasks)

    lines: list[str] = []

    def emit(line: str = "") -> None:
        print(line)
        lines.append(line)

    emit("=== joint-context arm: inferred sigma vs the true restoration ===")
    for seed in range(1, 6):
        path = LOGS / f"owl_b5c_{args.budget}_seed{seed}.jsonl"
        if not path.exists():
            continue
        recs = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
        adapt = next((r for r in recs if r.get("event") == "adapt"), None)
        if adapt is None:
            continue
        sigma = dict(adapt.get("sigma") or {})
        perm = choose_permutation(random.Random(seed * 7919 + 13), pool, grids)
        truth = true_restoration(perm)
        # the entries of sigma that the true map also fixes, and the rest
        agree = {k: v for k, v in sigma.items() if truth.get(k) == v}
        wrong = {k: v for k, v in sigma.items() if truth.get(k) != v}
        missing = {k: v for k, v in truth.items() if k not in sigma}
        emit(f"seed {seed}: sigma={json.dumps(sigma, sort_keys=True)}")
        emit(f"  true   ={json.dumps(truth, sort_keys=True)}")
        emit(f"  correct {len(agree)}/{len(sigma)} entries"
             f" | wrong {json.dumps(wrong, sort_keys=True)}"
             f" | not-inferred {json.dumps(missing, sort_keys=True)}")

    out = Path(__file__).with_name("context_check.txt")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
