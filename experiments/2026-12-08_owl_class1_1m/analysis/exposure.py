"""Exposure analysis for the open-world class-1 experiment.

The question this answers: **did the injected world change actually break
the agent's own solutions?** The Stage-0 gate G3 measures non-triviality
against the *reference* solutions of the frontier tasks, which is the right
thing to check before any learning runs — but the agent's own *evolved*
programs are what the world change has to bite for the experiment to have
any power.

For every run it reports:

* how many tasks the lineage had solved before the switch;
* how many of those tasks' stored programs used at least one *changed*
  primitive;
* whether the measured verified solve count actually collapsed at the
  switch.

A run in which the collapse did not happen is a run in which there was
nothing to adapt to: the adapting arms correctly do nothing, and the
"evals-to-recover" of such a run is an artefact of the recovery threshold
being met immediately, not a measurement of adaptation.

Usage::

    uv run python experiments/2026-12-08_owl_class1_1m/analysis/exposure.py \
        --budget 1000000
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

LOGS = Path("logs")
ARMS = ["B5", "B5DET", "B5R", "B5C", "B5NULL"]


def program_primitives(prog: dict | str | list) -> set[str]:
    """Every primitive name that occurs in a stored program.

    ``Program.to_json`` serialises to a list of ``[fn, args]`` pairs, where
    ``fn`` is ``[kind, payload]`` and each argument is the same shape.
    """
    if isinstance(prog, str):
        prog = json.loads(prog)
    out: set[str] = set()
    for st in prog:
        fn, args = st[0], st[1]
        if fn[0] == "prim":
            out.add(fn[1])
        for a in args:
            if a[0] == "prim":
                out.add(a[1])
    return out


def run_report(path: Path) -> dict | None:
    recs = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    switch = next((r for r in recs if r["event"] == "switch"), None)
    summary = next((r for r in recs if r["event"] == "summary"), None)
    if summary is None:
        return None
    if switch is None:
        return {"arm": summary["arm"], "seed": summary["seed"],
                "note": "no switch (run ended before it)"}
    changed = set(switch["changed"])
    exposed: set[str] = set()
    pre_tasks: set[str] = set()
    # The *stored* program at the switch is the last one logged for the
    # task before the switch — a task can be solved more than once, and an
    # earlier program may have been replaced by a later one that happens to
    # avoid the changed primitives.
    latest: dict[str, dict] = {}
    for r in recs:
        if r["event"] != "solve" or r["evals"] >= switch["evals"]:
            continue
        latest[r["task"]] = r
    for task, r in latest.items():
        pre_tasks.add(task)
        if program_primitives(r["program"]) & changed:
            exposed.add(task)
    pre_verified = set(switch["verified_tasks_before"])
    detect = next((r for r in recs if r["event"] == "detect"), None)
    # Which changed primitive each exposed task's stored program used, and
    # whether that task actually broke at the switch.
    detail = {}
    for task, r in latest.items():
        hit = program_primitives(r["program"]) & changed
        if not hit:
            continue
        detail[task] = {
            "changed_used": sorted(hit),
            "broke": task not in set(switch["verified_tasks_after"]) if
                     "verified_tasks_after" in switch else None,
        }
    return {
        "arm": summary["arm"],
        "seed": summary["seed"],
        "pre_solved": switch["verified_before"],
        "pre_verified": len(pre_verified),
        "exposed_tasks": len(exposed),
        "exposed_and_verified": len(exposed & pre_verified),
        "verified_after": switch["verified_after_switch"],
        "collapsed": switch["verified_before"] != switch["verified_after_switch"],
        "detected": detect is not None,
        "evals_to_detect": (
            detect["evals"] - switch["evals"] if detect else None
        ),
        "evals_to_recover": summary["owl"].get("evals_to_recover"),
        "nrp": summary["owl"].get("nrp"),
        "detail": detail,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=1_000_000)
    ap.add_argument("--detail", action="store_true",
                    help="print the changed primitive each exposed task used")
    ap.add_argument("--out", default=None,
                    help="also write the tables to this file")
    args = ap.parse_args()
    rows = []
    for path in sorted(LOGS.glob(f"owl_*_{args.budget}_seed*.jsonl")):
        rep = run_report(path)
        if rep:
            rows.append(rep)
    rows.sort(key=lambda r: (ARMS.index(r["arm"]), r["seed"]))

    out_lines: list[str] = []

    def emit(line: str = "") -> None:
        print(line)
        out_lines.append(line)

    head = (f"{'arm':9}{'seed':>5}{'pre':>6}{'exposed':>9}{'exp&ver':>9}"
            f"{'post':>6}{'broke':>7}{'detected':>10}{'detect_ev':>11}"
            f"{'recover':>9}{'NRP':>7}")
    emit(head)
    emit("-" * len(head))
    for r in rows:
        emit(
            f"{r['arm']:9}{r['seed']:>5}{r.get('pre_solved', 0):>6}"
            f"{r.get('exposed_tasks', 0):>9}{r.get('exposed_and_verified', 0):>9}"
            f"{r.get('verified_after', 0):>6}"
            f"{('YES' if r.get('collapsed') else 'no'):>7}"
            f"{('yes' if r.get('detected') else 'no'):>10}"
            f"{str(r.get('evals_to_detect')):>11}"
            f"{str(r.get('evals_to_recover')):>9}"
            f"{(r.get('nrp') or 0):>7.2f}"
        )

    emit()
    for arm in ARMS:
        arm_rows = [r for r in rows if r["arm"] == arm]
        if not arm_rows:
            continue
        collapsed = sum(1 for r in arm_rows if r.get("collapsed"))
        detected = sum(1 for r in arm_rows if r.get("detected"))
        exposed = sum(r.get("exposed_and_verified", 0) for r in arm_rows)
        pre = sum(r.get("pre_verified", 0) for r in arm_rows)
        emit(f"{arm:9} collapsed {collapsed}/{len(arm_rows)} runs | "
             f"detected {detected}/{len(arm_rows)} | "
             f"pre-switch verified tasks using a changed primitive: "
             f"{exposed}/{pre}")

    if args.detail:
        emit()
        emit("Per-task detail (changed primitive used by the stored program):")
        for r in rows:
            if not r.get("detail"):
                continue
            emit(f"  {r['arm']} seed{r['seed']}:")
            for task, d in sorted(r["detail"].items()):
                emit(f"    {task}: {','.join(d['changed_used'])}")

    if args.out:
        Path(args.out).write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
