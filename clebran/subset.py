"""Stage-1 subset selection — the deterministic recipe of §4.1.

Step A: depth proxy d from Hodel's solvers (solver_parse.solver_depths).
Step B: coarse reasoning-type tags from grid statistics.
Step C: 30 tasks (10×D1, 15×D2, 5×D3), tag-stratified, fixed seed.
Step D: sanity gate — reference solver must reproduce all demonstration
        pairs through our interpreter; failures are dropped and backfilled.

Output: data/stage1_subset.json
"""
from __future__ import annotations

import json
import os
import random
import random
from collections import Counter
from pathlib import Path

from .data.loader import Task, load_split, REPO_ROOT
from .dsl.interpreter import run_safe
from .dsl.solver_parse import parse_all_solvers
from .run_log import run_with_log

DATA_DIR = REPO_ROOT / "data"
SUBSET_PATH = DATA_DIR / "stage1_subset.json"
SEED = 20260718  # fixed: date the subset was frozen

# Which subset a run operates on. Set CLEBRAN_SUBSET to a path (or a bare
# name resolved under data/) to point every runner, the gate, and the
# report at a different subset — e.g. the frontier subset — without
# threading an argument through every call site.
def active_subset_path() -> Path:
    env = os.environ.get("CLEBRAN_SUBSET")
    if not env:
        return SUBSET_PATH
    p = Path(env)
    if not p.suffix:
        p = DATA_DIR / f"{env}.json"
    elif not p.is_absolute():
        p = DATA_DIR / p
    return p


Grid = tuple


# ---------- Step B: reasoning-type tags (heuristics for stratification) ----

def _dims(g: Grid) -> tuple[int, int]:
    return len(g), len(g[0])


def _dihedral(g: Grid):
    def vm(x):  # vertical mirror
        return tuple(row[::-1] for row in x)

    def hm(x):
        return x[::-1]

    def tr(x):
        return tuple(zip(*x))

    yield vm(g); yield hm(g); yield tr(g)
    yield hm(vm(g))                # rot180
    yield tuple(zip(*g[::-1]))     # rot90
    yield tuple(zip(*g))[::-1]     # rot270
    yield vm(tr(g))                # anti-transpose-ish
    yield hm(tr(g))


def _bg(g: Grid) -> int:
    return Counter(v for row in g for v in row).most_common(1)[0][0]


def _mask(g: Grid, bg: int) -> frozenset:
    return frozenset(
        (i, j) for i, row in enumerate(g) for j, v in enumerate(row) if v != bg
    )


def tag_task(task: Task) -> list[str]:
    tags: set[str] = set()
    pairs = task.train
    if all(_dims(i) != _dims(o) for i, o in pairs):
        tags.add("size-change")
    if all(_dims(i) == _dims(o) for i, o in pairs):
        if all(i != o and any(t == o for t in _dihedral(i)) for i, o in pairs):
            tags.add("geometry")
        bgs = [_bg(i) for i, _ in pairs]
        if all(
            _mask(i, b) == _mask(o, b) and i != o
            for (i, o), b in zip(pairs, bgs)
        ):
            tags.add("recolour")
        if all(
            _mask(i, b) < _mask(o, b)
            for (i, o), b in zip(pairs, bgs)
        ):
            tags.add("symmetry-repair")
    if all(
        _dims(o)[0] * _dims(o)[1] <= 9 or len({v for r in o for v in r}) == 1
        for _, o in pairs
    ):
        tags.add("object-count")
    if not tags:
        tags.add("other")
    return sorted(tags)


# ---------- Steps C + D: selection with sanity gate ----------

def _bucket(d: int) -> str | None:
    if d <= 2:
        return "D1"
    if d <= 5:
        return "D2"
    if d <= 10:
        return "D3"
    return None  # D4 excluded


def _passes_gate(task: Task, prog) -> bool:
    return all(run_safe(prog, i) == o for i, o in task.train) and all(
        run_safe(prog, i) == o for i, o in task.test
    )


# Named subset compositions (bucket -> task count). The §4.1 stage-1 set is
# the default; the frontier set drops the now-deterministic D1 bucket and
# loads deep tasks, where isolated lineages fail and communication could
# plausibly help (§ roadmap item 1).
STAGE1 = {"D1": 10, "D2": 15, "D3": 5}
# D2-heavy: a 2M-eval B0 reachability probe found evolution solves only D2
# tasks (depth 3-5); D3 (depth 6-10) is unreachable and would just add a
# floor of zeros. D2 is the spec's own "sweet spot where H2/H3 should first
# show signal". A few D3 kept as stretch markers.
FRONTIER = {"D2": 25, "D3": 5}


def build_subset(
    composition: dict[str, int] = STAGE1,
    path: Path = SUBSET_PATH,
    recipe: str = "spec §4.1 v1.1",
    write: bool = True,
) -> dict:
    progs = parse_all_solvers()
    assert len(progs) == 400, "expected one solver per training task"
    assert all(len(p) >= 1 for p in progs.values()), "empty solver"
    tasks = load_split("training")
    depths = {tid: len(p) for tid, p in progs.items()}

    buckets: dict[str, list[str]] = {"D1": [], "D2": [], "D3": []}
    for tid in sorted(tasks):  # lexicographic — stable
        b = _bucket(depths[tid])
        if b is not None:
            buckets[b].append(tid)

    tags = {tid: tag_task(tasks[tid]) for tid in tasks}
    rng = random.Random(SEED)
    chosen: dict[str, list[str]] = {}

    for b, n in composition.items():
        pool = [t for t in buckets[b]]
        rng.shuffle(pool)
        picked: list[str] = []
        tag_count: Counter = Counter()
        max_per_tag = max(2, int(n * 0.4))
        # greedy: prefer tasks whose tags are underrepresented; enforce gate
        for round_relax in (False, True):
            for tid in pool:
                if len(picked) == n:
                    break
                if tid in picked:
                    continue
                primary = tags[tid][0]
                if not round_relax and tag_count[primary] >= max_per_tag:
                    continue
                if not _passes_gate(tasks[tid], progs[tid]):
                    continue  # Step-D gate: drop, backfill from same bucket
                picked.append(tid)
                tag_count[primary] += 1
        assert len(picked) == n, f"bucket {b}: only {len(picked)}/{n} pass gate"
        chosen[b] = picked

    subset = {
        "seed": SEED,
        "recipe": recipe,
        "composition": composition,
        "tasks": [
            {
                "task_id": tid,
                "depth": depths[tid],
                "bucket": b,
                "tags": tags[tid],
            }
            for b in ("D1", "D2", "D3")
            for tid in sorted(chosen.get(b, []))
        ],
    }
    if write:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(subset, indent=2))
    return subset


def build_frontier(write: bool = True) -> dict:
    return build_subset(
        composition=FRONTIER,
        path=DATA_DIR / "frontier_subset.json",
        recipe="frontier (D2/D3-heavy, roadmap item 1)",
        write=write,
    )


# The ARC-AGI-1 evaluation split (roadmap B1).
#
# Hodel's solvers.py covers the 400 *training* tasks only — upstream
# arc-dsl has not published reference solutions for the evaluation
# split, and the local clone is at the same upstream commit. So the
# solver-derived depth proxy (Step A) and the reproduction gate (Step D)
# do not exist for eval tasks. Rather than invent a proxy that could
# bias the selection, the eval manifest takes the *whole* split: with
# no selection there is no selection bias, and the Step-B tags (grid
# statistics, solver-free) are still recorded for characterisation.
EVAL_SPLIT = "evaluation"
EVAL_SUBSET_PATH = DATA_DIR / "eval_split.json"


def build_eval_subset(write: bool = True) -> dict:
    """Manifest of the full ARC-AGI-1 evaluation split (roadmap B1).

    Deterministic: every task in the split, lexicographically ordered.
    ``depth`` and ``bucket`` are null because the depth proxy requires a
    reference solver, which the evaluation split does not have.
    """
    tasks = load_split(EVAL_SPLIT)
    rows = [
        {
            "task_id": tid,
            "depth": None,
            "bucket": None,
            "tags": tag_task(tasks[tid]),
        }
        for tid in sorted(tasks)
    ]
    subset = {
        "seed": SEED,
        "recipe": "ARC-AGI-1 evaluation split, all tasks (roadmap B1)",
        "split": EVAL_SPLIT,
        "composition": {EVAL_SPLIT: len(rows)},
        "tasks": rows,
    }
    if write:
        EVAL_SUBSET_PATH.parent.mkdir(exist_ok=True)
        EVAL_SUBSET_PATH.write_text(json.dumps(subset, indent=2))
    return subset


def build_eval_subsample(count: int = 100, seed: int = 20260731,
                         write: bool = True) -> dict:
    """A tag-stratified subsample of the ARC-AGI-1 evaluation split.

    The eval split has no depth buckets (no reference solver exists for
    any of its tasks), so the only stratification available is the
    solver-free Step-B tag. Tasks are assigned to a stratum by their
    first tag in sorted order, the strata are filled in proportion to
    the split's own tag distribution (largest-remainder
    apportionment), and within a stratum the tasks are drawn with a
    fixed seed from the lexicographically sorted ids.

    No task is chosen (or dropped) on the basis of how well any arm
    solves it, so there is no selection leak; the subsample is a
    *compute* device, not a difficulty claim. The full split remains the
    headline protocol.

    Smaller subsets exist because of what the pilot measured: the
    phase-1 closure solves ~0.5% of eval tasks (vs ~30% of the training
    subsets), and seeding all 400 costs ~1M evaluations, so a 400-task
    run at a per-task budget where the arms actually separate is out of
    reach.
    """
    full = build_eval_subset(write=False)
    tasks = full["tasks"]
    strata: dict[str, list[dict]] = {}
    for row in tasks:
        strata.setdefault(row["tags"][0], []).append(row)

    total = len(tasks)
    quotas: dict[str, int] = {}
    remainders: list[tuple[float, str]] = []
    for name, rows in strata.items():
        exact = count * len(rows) / total
        quotas[name] = int(exact)
        remainders.append((exact - int(exact), name))
    short = count - sum(quotas.values())
    # Largest remainder first; ties broken by stratum name for determinism.
    remainders.sort(key=lambda item: (-item[0], item[1]))
    for _, name in remainders[:short]:
        quotas[name] += 1

    rng = random.Random(seed)
    chosen: list[dict] = []
    for name in sorted(strata):
        rows = sorted(strata[name], key=lambda r: r["task_id"])
        take = quotas.get(name, 0)
        picked = rng.sample(rows, take) if take else []
        chosen.extend(sorted(picked, key=lambda r: r["task_id"]))

    subset = {
        "seed": seed,
        "recipe": (f"tag-stratified subsample of the ARC-AGI-1 evaluation "
                   f"split, {count} tasks (roadmap B1)"),
        "split": EVAL_SPLIT,
        "composition": {EVAL_SPLIT: len(chosen), "strata": dict(sorted(quotas.items()))},
        "tasks": chosen,
    }
    if write:
        path = DATA_DIR / f"eval_split_{count}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(subset, indent=2))
    return subset


def load_subset_manifest(path: Path | None = None) -> dict:
    """Full manifest of the active subset (tasks + provenance)."""
    return json.loads((path or active_subset_path()).read_text())


def load_subset(path: Path | None = None) -> list[dict]:
    return load_subset_manifest(path)["tasks"]


def active_subset_split() -> str:
    """Which ARC-AGI split the active subset's tasks come from.

    "training" for every subset built by ``build_subset``; "evaluation"
    for the eval-split manifest. The runners need this because the two
    splits are loaded from different directories and only the training
    split has reference solvers.
    """
    return load_subset_manifest().get("split", "training")


if __name__ == "__main__":
    def _main():
        import argparse
        from collections import Counter as C

        ap = argparse.ArgumentParser()
        ap.add_argument("--frontier", action="store_true",
                        help="build the D2/D3-heavy frontier subset instead")
        ap.add_argument("--eval", action="store_true",
                        help="build the ARC-AGI-1 evaluation-split manifest "
                             "(roadmap B1) instead")
        ap.add_argument("--eval-subsample", type=int, default=None,
                        help="build a tag-stratified subsample of the evaluation "
                             "split of this size (e.g. 100)")
        args = ap.parse_args()
        if args.eval_subsample:
            s = build_eval_subsample(args.eval_subsample)
            print(f"wrote {len(s['tasks'])} tasks (split {s['split']}), "
                  f"strata {s['composition']['strata']}")
        elif args.eval:
            s = build_eval_subset()
            print(f"wrote {len(s['tasks'])} tasks (split {s['split']})")
            hist = C(tag for t in s["tasks"] for tag in t["tags"])
            print("tags:", dict(hist))
        else:
            s = build_frontier() if args.frontier else build_subset()
            print(f"wrote {len(s['tasks'])} tasks (composition {s['composition']})")
            for b in ("D1", "D2", "D3"):
                rows = [t for t in s["tasks"] if t["bucket"] == b]
                if not rows:
                    continue
                tag_hist = C(tag for t in rows for tag in t["tags"])
                print(b, len(rows), dict(tag_hist))
    raise SystemExit(run_with_log("subset", _main))
