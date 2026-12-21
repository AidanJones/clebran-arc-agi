"""Class-2 feasibility probe: which task families can be *added* to the
frontier pool at a regime switch without changing the primitive pool?

Injection class 2 (spec §4.3) changes the distribution over situations, not
the primitives. The rig's lineage is constructed with a fixed primitive
pool — the solver-derived union of the active subset — so a task added at
the switch is only reachable if its reference solver uses primitives that
are already in that pool. This probe measures, per coarse tag family, how
many depth-D2 training tasks outside the frontier subset

* pass the Step-D reproduction gate (``_passes_gate``), and
* use only primitives already in the frontier pool,

and therefore how much room a regime switch actually has. D2 is the
bucket evolution is known to reach (roadmap: the 2M reachability probe);
D1 would be closed by the deterministic phase-1 closure and D3 is out of
reach at 1M.

Usage::

    uv run python scripts/owl_class2_feasibility.py
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

# Make sure we run from the repo root regardless of cwd.
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from clebran.data.loader import load_split  # noqa: E402
from clebran.dsl.solver_parse import parse_all_solvers  # noqa: E402
from clebran.subset import _bucket, _passes_gate, tag_task  # noqa: E402
from _run_log import run_with_log

FRONTIER = REPO_ROOT / "data" / "frontier_subset.json"


def main() -> None:
    man = json.loads(FRONTIER.read_text())
    frontier = {r["task_id"] for r in man["tasks"]}
    progs = parse_all_solvers()
    tasks = load_split("training")

    pool: set[str] = set()
    for tid in frontier:
        pool |= set(progs[tid].primitives_used())
    print(f"frontier tasks: {len(frontier)}   primitive pool: {len(pool)}")
    print("frontier primary-tag histogram:",
          dict(collections.Counter(r["tags"][0] for r in man["tasks"])))
    print()

    rows: dict[str, dict] = collections.defaultdict(
        lambda: {"n": 0, "gate": 0, "pool_ok": 0, "both": 0, "ids": []}
    )
    for tid in sorted(tasks):
        if tid in frontier:
            continue
        if _bucket(len(progs[tid])) != "D2":
            continue
        tag = tag_task(tasks[tid])[0]
        r = rows[tag]
        r["n"] += 1
        gate = _passes_gate(tasks[tid], progs[tid])
        in_pool = set(progs[tid].primitives_used()) <= pool
        r["gate"] += gate
        r["pool_ok"] += in_pool
        if gate and in_pool:
            r["both"] += 1
            r["ids"].append(tid)

    print(f"{'family':16s} {'D2':>4s} {'gate':>5s} {'pool':>5s} {'both':>5s}")
    for tag in sorted(rows):
        r = rows[tag]
        print(f"{tag:16s} {r['n']:4d} {r['gate']:5d} {r['pool_ok']:5d} {r['both']:5d}")
    total = sum(r["both"] for r in rows.values())
    print(f"\ntotal addable D2 tasks (gate + pool-compatible): {total}")
    for tag in sorted(rows):
        ids = rows[tag]["ids"]
        if ids:
            print(f"  {tag}: {len(ids)} -> {', '.join(ids[:6])}"
                  f"{' ...' if len(ids) > 6 else ''}")

    # Where the families live at all: a regime switch can only introduce a
    # family that exists at a depth evolution can reach.
    print("\nfamily x depth bucket, whole training split (primary tag):")
    buckets = ("D1", "D2", "D3")
    table: dict[str, dict[str, int]] = collections.defaultdict(
        lambda: dict.fromkeys(buckets, 0)
    )
    for tid in sorted(tasks):
        b = _bucket(len(progs[tid]))
        if b is None:
            continue
        table[tag_task(tasks[tid])[0]][b] += 1
    print(f"{'family':16s} " + " ".join(f"{b:>4s}" for b in buckets))
    for tag in sorted(table):
        print(f"{tag:16s} " + " ".join(f"{table[tag][b]:4d}" for b in buckets))


if __name__ == "__main__":
    def _main():
        main()
    raise SystemExit(run_with_log("owl_class2_feasibility", _main))
