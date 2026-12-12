"""Injection class 2 — the task-stream regime switch (spec §4.3, §14).

Class 1 changes what the primitives *mean*. Class 2 changes nothing about
the primitives: it changes **which situations arrive**. At the switch point
a set of tasks the agent has never worked on is added to its pool; nothing
is removed and the primitive pool is unchanged.

Three properties make this the right shape of shift on this rig, and all
three are measured rather than assumed (spec §14.1):

* **The regime is reachable.** Only depth-D2 tasks are eligible — the
  bucket evolution is known to reach — and every candidate must pass the
  Step-D reproduction gate.
* **The regime needs no new primitives.** The lineage is built with a fixed
  primitive pool (the solver-derived union of the active subset). A task
  whose reference solver needs a primitive outside that pool would be
  unsolvable *and* would require extending the pool at the switch, which
  would be a second, unannounced world change confounding the shift. So
  pool-compatibility is a gate, not a convenience — and it is what halves
  the candidate set.
* **The regime is absent beforehand.** Every added task is outside the
  active subset, so the agent has never worked on it.

What this class is *not*: it is a **transfer** measurement, not an
adaptation test. The frontier subset contains no ``geometry`` task and the
whole training split contains ``geometry`` only at D1 (7 tasks; 0 at D2, 0
at D3), which the deterministic phase-1 closure already closes — so "a
family that was absent appears" is unavailable at any reachable depth, and
the shift is a frequency change among families the agent has already seen
(spec §14.1).
"""
from __future__ import annotations

import random
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Iterator, Sequence

from ..data.loader import Task, load_split, load_task
from ..dsl.solver_parse import parse_all_solvers
from ..subset import _bucket, _passes_gate, tag_task

# The regime is frozen, not resampled per run: every seed faces the same ten
# added tasks, so seed-to-seed variation measures search noise rather than
# regime sampling. (With 16 candidates there is little to sample anyway —
# see ``addable_tasks``.)
REGIME_SEED = 20261209
DEFAULT_K = 10


def addable_tasks(
    subset_tasks: dict[str, Task],
    pool: Sequence[str],
    split_tasks: dict[str, Task] | None = None,
    progs: dict | None = None,
) -> dict[str, str]:
    """``task_id -> primary tag`` for every task a regime switch may add.

    A task is addable when it is outside ``subset_tasks``, sits in the D2
    depth bucket, passes the Step-D reproduction gate, and its reference
    solver uses only primitives already in ``pool``.
    """
    progs = progs if progs is not None else parse_all_solvers()
    split_tasks = split_tasks if split_tasks is not None else load_split("training")
    pool_set = set(pool)
    out: dict[str, str] = {}
    for tid in sorted(split_tasks):
        if tid in subset_tasks:
            continue
        if _bucket(len(progs[tid])) != "D2":
            continue
        if not _passes_gate(split_tasks[tid], progs[tid]):
            continue
        if not set(progs[tid].primitives_used()) <= pool_set:
            continue
        out[tid] = tag_task(split_tasks[tid])[0]
    return out


def choose_regime(
    subset_tasks: dict[str, Task],
    pool: Sequence[str],
    k: int = DEFAULT_K,
    seed: int = REGIME_SEED,
    split_tasks: dict[str, Task] | None = None,
    progs: dict | None = None,
) -> list[str]:
    """Draw the regime: ``k`` addable tasks, proportional to family.

    Quotas are apportioned by largest remainder over the family sizes of
    the addable set, ties broken by family name; within a family the tasks
    are sampled from the lexicographically sorted ids with a fixed seed.
    Deterministic: the same inputs always give the same regime.
    """
    addable = addable_tasks(subset_tasks, pool, split_tasks=split_tasks, progs=progs)
    if len(addable) < k:
        raise ValueError(
            f"only {len(addable)} addable tasks for a regime of {k}; "
            "the pool-compatibility gate leaves too little room"
        )

    families: dict[str, list[str]] = {}
    for tid, tag in addable.items():
        families.setdefault(tag, []).append(tid)

    total = len(addable)
    quotas: dict[str, int] = {}
    remainders: list[tuple[float, str]] = []
    for name, ids in families.items():
        exact = k * len(ids) / total
        quotas[name] = int(exact)
        remainders.append((exact - int(exact), name))
    short = k - sum(quotas.values())
    remainders.sort(key=lambda item: (-item[0], item[1]))
    for _, name in remainders[:short]:
        quotas[name] += 1

    rng = random.Random(seed)
    chosen: list[str] = []
    for name in sorted(families):
        take = quotas.get(name, 0)
        if not take:
            continue
        ids = sorted(families[name])
        chosen.extend(rng.sample(ids, take))
    return sorted(chosen)


@dataclass
class RegimeInjection:
    """A change to the task stream: ``task_ids`` arrive at the switch.

    Unlike :class:`~clebran.open_world.injection.PermutationInjection`
    this installs no module-level state, so it cannot leak into the next
    run in the same process: the task set belongs to one lineage, and every
    run builds a fresh one. ``uninstall`` is therefore a no-op, and it is
    the *lineage* — not the interpreter — that must be discarded between
    runs.
    """

    task_ids: list[str]
    lineage: object | None = None
    split: str = "training"
    label: str = "regime"
    added: list[str] = field(default_factory=list)

    def changed_names(self) -> list[str]:
        """No primitive changes meaning, so nothing is invalidated."""
        return []

    def install(self) -> None:
        if self.lineage is None:
            raise RuntimeError(
                "RegimeInjection needs a lineage: the regime is a change to "
                "the agent's own task set, not to global state"
            )
        for tid in self.task_ids:
            if tid in self.lineage.pops:
                continue
            self.lineage.add_task(load_task(self.split, tid), auxiliary=False)
            self.added.append(tid)

    def uninstall(self) -> None:
        """Nothing to undo — see the class docstring."""

    @contextmanager
    def active(self) -> Iterator[None]:
        self.install()
        try:
            yield
        finally:
            self.uninstall()

    def describe(self) -> dict:
        return {
            "kind": self.label,
            "n_changed": 0,
            "changed": [],
            "perm": {},
            "n_added": len(self.task_ids),
            "added": sorted(self.task_ids),
        }
