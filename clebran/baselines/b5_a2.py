"""B5+A2 — the operator self-modification arm (roadmap §A2, #6).

A2 extends B5's adaptive operator selection (AOS) from the
*operator* level (mutate / crossover / fragment) to the
*within-mutation sub-operator* level (swap_fn / mut_arg /
mut_grow / mut_insert / mut_delete / mut_const). The legacy
``mutate`` method picks the sub-operator with hard-coded
probabilities (0.25, 0.25, 0.20, 0.10, 0.10, 0.10). A2 makes
these adaptive: the lineage observes its own mutation history
and re-weights the sub-operators that are working.

Hypothesis (roadmap §A2):

> "The clebran adaptive operator selection (AOS) does a primitive
> version of this already — fragment injection self-suppresses /
> self-amplifies by recent success. Operator self-modification
> extends AOS from 'weight operator k by recent success' to
> 'rewrite operator k based on the patterns in its recent
> successes'."

In A2 v1, the "rewrite" is a re-weight: each sub-operator's
probability is its exponentially-decayed win rate (fraction
of recent children that matched or improved on their parent),
scaled by the operator's base weight and floored at 2% so no
operator is starved. On a cold start (n < 5 samples), the
base weights are used unchanged.

The credit is *shared across tasks* (``share_sub_op_credit=True``):
a sub-op that fails on task A and succeeds on task B gets the
right combined credit, and the resulting per-sub-op weights
are uniform across the lineage. The sharing is implemented
via a callback from each per-task ``GenomeOps`` to the
``Lineage``-level shared credit dict.

The comparison is against B5 at matched candidate-evaluations
on the 30-task frontier subset: does the adaptive within-
mutation re-weighting expand B5's reach at 1M × 5 seeds?

Usage::

    uv run python -m clebran.baselines.b5_a2 --seed 1 --budget 1000000
"""
from __future__ import annotations

import argparse
import random

from ..fitness import Evaluator
from ..lineage import Lineage
from .common import (Checkpoint, RunLog, chunk_stop_requested, finish_run,
                     run_prefix, subset_pool, subset_tasks)
from ..run_log import run_with_log


def run_single(
    seed: int,
    budget: int = 1_000_000,
    pop_size: int = 100,
    run_name: str | None = None,
    p_fragment: float = 0.15,
    arm: str = "B5A2",
    self_mine: bool = True,
    mine_every: int = 5,
    adaptive_sub_ops: bool = True,
    share_sub_op_credit: bool = True,
    fresh: bool = False,
) -> dict:
    """Run the B5+A2 arm on the frontier subset for a single seed.

    Differences from ``b0.run_single`` (the B5 control):

    * ``Lineage(adaptive_sub_ops=True)`` — the within-mutation
      sub-operator choice is re-weighted by recent success.
    * ``Lineage(share_sub_op_credit=True)`` — the credit is
      shared across tasks so all tasks converge to the same
      per-sub-op weights (a sub-op that fails on one task and
      succeeds on another gets the right combined credit).

    Resume support: by default the runner looks for
    ``logs/<run_name>.ckpt.pkl`` matching this arm/seed/budget and
    restores the full mutable state if found, continuing from the next
    epoch. Pass ``fresh=True`` to skip the load and start clean (any
    existing checkpoint is overwritten on the first epoch). A successful
    run clears its own checkpoint at the end.
    """
    if run_name is None:
        prefix = run_prefix()
        log_name = f"{prefix}{arm.lower()}_seed{seed}"
    else:
        log_name = run_name

    ckpt = Checkpoint(
        log_name, arm=arm, seed=seed, budget=budget,
        variant=(f"pop={pop_size},pfrag={p_fragment},mine={self_mine}/"
                 f"{mine_every},adaptive={adaptive_sub_ops},"
                 f"share={share_sub_op_credit}"),
    )
    state = None if fresh else ckpt.load()

    tasks = subset_tasks()
    pool = subset_pool()

    if state is not None:
        # --- Resume: restore everything and skip seeding + start event.
        lin = state["lineage"]
        ev = state["evaluator"]
        epoch = state["epoch"]
        sched_rng = random.Random(seed + 777)
        sched_rng.setstate(state["sched_rng_state"])
        log = RunLog(log_name, resume=True)
        log.write({
            "event": "resume",
            "arm": arm, "seed": seed, "budget": budget,
            "from_epoch": epoch,
            "from_evals": state["evaluations"],
        })
        log.write({
            "event": "epoch", "epoch": epoch, "evals": ev.evaluations,
            "solved": len(lin.solved_tasks()),
        })
    else:
        # --- Fresh start.
        ev = Evaluator()
        lin = Lineage(
            lineage_id=f"{arm.lower()}-s{seed}",
            pool=pool,
            tasks=tasks,
            seed=seed,
            pop_size=pop_size,
            evaluator=ev,
            p_fragment=p_fragment,
            adaptive_sub_ops=adaptive_sub_ops,
            share_sub_op_credit=share_sub_op_credit,
        )
        log = RunLog(log_name)
        log.write({"event": "start", "arm": arm, "seed": seed, "budget": budget,
                   "pool_size": len(pool), "pop_size": pop_size,
                   "self_mine": self_mine, "adaptive_sub_ops": adaptive_sub_ops,
                   "share_sub_op_credit": share_sub_op_credit})

        # First seeding — standard phase-1 closure.
        for tid in tasks:
            lin.seed_population(tid)

        sched_rng = random.Random(seed + 777)
        epoch = 0

    stopped_early = False
    stop_reason: str | None = None
    while ev.evaluations < budget:
        unsolved = [t for t in tasks if not lin.pops[t].solved]
        if not unsolved:
            break
        w = lin.task_weights()
        picks = sched_rng.choices(
            unsolved, weights=[w.get(t, 0.15) for t in unsolved],
            k=len(unsolved),
        )
        for tid in picks:
            if ev.evaluations >= budget:
                break
            before = lin.pops[tid].solved
            lin.step_generation(tid)
            if lin.pops[tid].solved and not before:
                sol = lin.pops[tid].solution
                log.write({
                    "event": "solve", "task": tid, "epoch": epoch,
                    "evals": ev.evaluations, "len": sol.fit.length,
                    "phase": lin.pops[tid].solved_phase,
                    "test_exact": ev.test_exact(sol.prog, tasks[tid]),
                    "program": sol.prog.to_json(),
                    "abstractions": {
                        n: lin.abstractions[n].to_dict()
                        for n in list(sol.prog.abstractions_used())
                    },
                })
        epoch += 1
        if self_mine and epoch % mine_every == 0:
            lin.mine_own_abstractions()
        # Periodically snapshot the shared sub-op credit so we
        # can see the A2 re-weighting in the log.
        if epoch % 25 == 0 and lin.shared_sub_op_w is not None:
            log.write({
                "event": "sub_op_credit", "epoch": epoch,
                "w": dict(lin.shared_sub_op_w),
                "n": dict(lin.shared_sub_op_n),
            })
        log.write({
            "event": "epoch", "epoch": epoch, "evals": ev.evaluations,
            "solved": len(lin.solved_tasks()),
        })
        # Persist the full mutable state for resume. Atomic write
        # via Checkpoint.save so a SIGKILL mid-write never leaves a
        # half-written checkpoint that fails to unpickle.
        # Bounded-memory chunking: decide BEFORE saving so the chunk
        # boundary always persists the state it is about to hand back,
        # even when the normal checkpoint cadence would skip this epoch.
        should_stop, stop_reason = chunk_stop_requested(epoch, ev.evaluations)
        ckpt.save(lineage=lin, evaluator=ev, sched_rng=sched_rng, epoch=epoch,
                  force=should_stop)
        if should_stop:
            stopped_early = True
            break

    solved = lin.solved_tasks()
    test_exact = sum(
        1 for tid in solved
        if ev.test_exact(lin.pops[tid].solution.prog, tasks[tid])
    )
    mean_len = (
        sum(lin.pops[t].solution.fit.length for t in solved) / len(solved)
        if solved else 0.0
    )
    by_phase = lin.solved_by_phase()
    n_evo_solved = by_phase.get("evolution", 0)
    summary = {
        "arm": arm,
        "seed": seed,
        "budget": budget,
        "evals": ev.evaluations,
        "guard_refusals": ev.guard_refusals(),
        "n_solved": len(solved),
        "n_test_exact": test_exact,
        "n_evo_solved": len(n_evo_solved) if isinstance(n_evo_solved, set) else n_evo_solved,
        "mean_solution_length": mean_len,
        "solved": sorted(list(solved)),
    }
    record = finish_run(log, summary, ckpt, stopped_early, stop_reason)
    # Also dump final sub_op_credit for the analysis.
    if lin.shared_sub_op_w is not None:
        log.write({
            "event": "final_sub_op_credit",
            "w": dict(lin.shared_sub_op_w),
            "n": dict(lin.shared_sub_op_n),
        })
    log.close()
    return record


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--budget", type=int, default=1_000_000)
    ap.add_argument("--pop-size", type=int, default=100)
    ap.add_argument("--no-self-mine", action="store_true")
    ap.add_argument("--no-adaptive", action="store_true",
                    help="Disable adaptive sub-operator selection "
                         "(B5 baseline behavior)")
    ap.add_argument("--no-share", action="store_true",
                    help="Disable cross-task credit sharing "
                         "(per-task credit only)")
    ap.add_argument("--fresh", action="store_true",
                    help="Ignore any existing checkpoint and start "
                         "a clean run (overwrites the checkpoint).")
    args = ap.parse_args()
    summary = run_single(
        seed=args.seed,
        budget=args.budget,
        pop_size=args.pop_size,
        self_mine=not args.no_self_mine,
        adaptive_sub_ops=not args.no_adaptive,
        share_sub_op_credit=not args.no_share,
        fresh=args.fresh,
    )
    print()
    print(f"B5+A2 (seed={args.seed}, budget={args.budget}):")
    print(f"  solved:       {summary['n_solved']} / {len(subset_tasks())}")
    print(f"  evo-solved:   {summary['n_evo_solved']}")
    print(f"  test-exact:   {summary['n_test_exact']}")
    print(f"  mean length:  {summary['mean_solution_length']:.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_with_log("baselines-b5_a2", main))