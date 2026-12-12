"""Where do two arms' pre-switch trajectories diverge?

The arms are supposed to reach the switch with identical lineages, so that
the comparison between them is a comparison between adaptation policies and
not between worlds. This script runs two arms at a small budget and reports
the first record where their trajectories part company.

Usage::

    uv run python experiments/2026-12-08_owl_class1_1m/analysis/trajectory_diff.py
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from clebran.open_world import arm as arm_mod


def run(arm_name: str, seed: int, budget: int, out: Path) -> list[dict]:
    arm_mod.LOG_DIR = out
    arm_mod.run_owl(arm=arm_name, seed=seed, budget=budget,
                    run_name=f"diff_{arm_name}_{seed}")
    path = out / f"diff_{arm_name}_{seed}.jsonl"
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()
            if l.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm-a", default="B5")
    ap.add_argument("--arm-b", default="B5DET")
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--budget", type=int, default=8000)
    args = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        a = run(args.arm_a, args.seed, args.budget, out)
        b = run(args.arm_b, args.seed, args.budget, out)

    def key(rec: dict) -> tuple:
        return (rec.get("event"), rec.get("epoch"))

    sa = {key(r): r for r in a}
    sb = {key(r): r for r in b}
    sa_switch = next(r for r in a if r["event"] == "switch")
    sb_switch = next(r for r in b if r["event"] == "switch")
    print(f"A switch at {sa_switch['evals']}, "
          f"B switch at {sb_switch['evals']}")
    sa_start = next(r for r in a if r["event"] == "start")
    sb_start = next(r for r in b if r["event"] == "start")
    print(f"A switch_at {sa_start['switch_at_evals']}, "
          f"B {sb_start['switch_at_evals']}")

    print("\npre-switch solve events:")
    for name, recs in ((args.arm_a, a), (args.arm_b, b)):
        evs = [(r["task"], r["evals"], r["len"])
               for r in recs
               if r["event"] == "solve" and r["evals"] < sa_switch["evals"]]
        print(f"  {name}: {evs}")

    shared = sorted(set(sa) & set(sb), key=lambda k: (k[1] if k[1] is not None else 0))
    for k in shared:
        ra, rb = sa[k], sb[k]
        if ra.get("evals") != rb.get("evals"):
            print(f"first divergence at {k}: "
                  f"{args.arm_a} evals={ra.get('evals')} | "
                  f"{args.arm_b} evals={rb.get('evals')}")
            print("  A:", json.dumps(ra)[:400])
            print("  B:", json.dumps(rb)[:400])
            return
    print("no divergence in the shared epoch records")


if __name__ == "__main__":
    main()
