"""Replay every frozen solved program against the interpreter's guards.

Run with::

    python scripts/verify_guards_against_frozen.py

The interpreter's pre-call guards (size projection, quadratic work bound,
cartesian bound) must not change what a frozen run would have found. The
strongest available check is to replay the programs the frozen runs actually
solved and confirm that each one evaluates to exactly the same result with
the guards on and with them off.

Every ``solve`` event in ``logs/*.jsonl`` carries the solved program, and the
log's name identifies the subset it ran on, so the task's own input grid can
be reproduced. The script walks all of them and reports any program whose
outcome differs.

It also prints the primitive-usage census the argument leans on: the frozen
logs record the primitives in the programs that were SOLVED, not in every
candidate that was evaluated, so a census is evidence about solved programs
rather than a proof about all candidates. For ``product`` the guard is
algebraically exact -- the number of distinct pairs is distinct(a) x
distinct(b) -- so no candidate anywhere can change its accept/reject
decision. For ``prapply`` the bound is on the work, and the census shows
whether any frozen run's solved program used it at all.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from clebran.baselines import common  # noqa: E402
from clebran.dsl import interpreter as I  # noqa: E402
from clebran.dsl.program import Program  # noqa: E402
from _run_log import run_with_log

DATA = REPO / "data"
LOGS = REPO / "logs"


def _subsets() -> list[tuple[str, Path]]:
    """(run prefix, subset manifest) for every subset the rig ships."""
    out = []
    for p in sorted(DATA.glob("*.json")):
        stem = p.stem
        prefix = stem.replace("_subset", "") + "_"
        out.append((prefix, p))
    return out


def _subset_for(log_name: str, subsets) -> Path | None:
    for prefix, manifest in subsets:
        if log_name.startswith(prefix):
            return manifest
    return None


def _outcome(prog: Program, grid) -> tuple:
    try:
        return ("ok", I.run(prog, grid))
    except I.ExecutionError as exc:
        return ("err", str(exc))


def _with_guards(guards: bool, prog: Program, grid) -> tuple:
    if guards:
        return _outcome(prog, grid)
    saved = (I._check_projected, I._check_quadratic, I._check_cartesian)
    I._check_projected = lambda *a, **k: None
    I._check_quadratic = lambda *a, **k: None
    I._check_cartesian = lambda *a, **k: None
    try:
        return _outcome(prog, grid)
    finally:
        I._check_projected, I._check_quadratic, I._check_cartesian = saved


def main() -> int:
    subsets = _subsets()
    prev_subset = os.environ.get("CLEBRAN_SUBSET")
    total = 0
    compared = 0
    differ: list[tuple[str, str]] = []
    census: dict[str, int] = {}

    for log_path in sorted(LOGS.glob("*.jsonl")):
        manifest = _subset_for(log_path.name, subsets)
        if manifest is None:
            continue
        os.environ["CLEBRAN_SUBSET"] = str(manifest)
        try:
            tasks = common.subset_tasks()
        except Exception:
            continue
        finally:
            if prev_subset is None:
                os.environ.pop("CLEBRAN_SUBSET", None)
            else:
                os.environ["CLEBRAN_SUBSET"] = prev_subset

        with log_path.open(encoding="utf-8") as fh:
            for line in fh:
                if '"solve"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if rec.get("event") != "solve":
                    continue
                prog_json = rec.get("program")
                task_id = rec.get("task")
                if not prog_json or task_id not in tasks:
                    continue
                total += 1

                if isinstance(prog_json, str):
                    try:
                        prog_json = json.loads(prog_json)
                    except Exception:
                        continue
                if not isinstance(prog_json, list):
                    continue
                for st in prog_json:
                    if isinstance(st, list) and st and isinstance(st[0], list):
                        name = st[0][1] if len(st[0]) > 1 else None
                        if isinstance(name, str):
                            census[name] = census.get(name, 0) + 1

                try:
                    prog = Program.from_json(json.dumps(prog_json))
                except Exception:
                    continue
                task = tasks[task_id]
                for inp, _out in task.train:
                    on = _with_guards(True, prog, inp)
                    off = _with_guards(False, prog, inp)
                    compared += 1
                    if on != off:
                        differ.append((log_path.name, f"{task_id}:{on[0]}/{off[0]}"))
                        break

    print(f"solve events found in frozen logs : {total}")
    print(f"program x grid comparisons run    : {compared}")
    print(f"outcomes that differ              : {len(differ)}")
    for name, detail in differ[:20]:
        print(f"    {name}  {detail}")

    print()
    print("primitive census over the replayed solved programs:")
    for name in ("product", "prapply", "manhattan", "adjacent", "gravitate"):
        print(f"    {name:12} {census.get(name, 0)}")
    if census:
        print(f"    (distinct primitives used: {len(census)})")

    return 1 if differ else 0


if __name__ == "__main__":
    def _main():
        raise SystemExit(main())
    raise SystemExit(run_with_log("verify_guards_against_frozen", _main))
