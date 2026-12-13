"""Backward compatibility for checkpoints pickled before ``world_version``.

The evaluator's fitness cache is keyed on ``world_version``, so that a change
to the world's primitive semantics retires every cached fitness. The attribute
was added with the open-world strand (roadmap Strand E), in December 2026.

Checkpoints written before that date therefore carry no ``world_version`` key,
and unpickling restores ``__dict__`` directly without calling ``__init__``.
Such a checkpoint used to crash on its first cached-fitness lookup with::

    AttributeError: 'Evaluator' object has no attribute 'world_version'

which is what stopped the parked eval-split sweep (checkpoints from
2026-10-31) from resuming on 2026-12-13.

These tests pin the fix: an old-shaped pickle loads, reports ``world_version
0`` (those runs never changed the world), and evaluates. A current pickle
round-trips unchanged, including a bumped version.
"""
from __future__ import annotations

import pickle

import pytest

from clebran.baselines.common import subset_tasks
from clebran.dsl.solver_parse import parse_all_solvers
from clebran.fitness import Evaluator


def _a_deep_program_and_task():
    """A program with at least 4 statements (so the cache key is built) and
    the task it belongs to."""
    tasks = subset_tasks()
    if not tasks:
        pytest.skip("no subset tasks available")
    progs = parse_all_solvers()
    for tid, task in tasks.items():
        prog = progs.get(tid)
        if prog is not None and len(prog) >= 4:
            return prog, task
    pytest.skip("no reference solver with >= 4 statements available")


def _pickle_without_world_version(ev: Evaluator) -> bytes:
    """Serialise an evaluator the way a pre-December build would have: its
    ``__dict__`` with no ``world_version`` key."""
    state = {k: v for k, v in ev.__dict__.items() if k != "world_version"}
    return pickle.dumps(state)  # a plain dict, not an Evaluator


def test_old_checkpoint_pickle_loads_and_evaluates():
    """An Evaluator restored from a checkpoint written before
    ``world_version`` existed must evaluate instead of raising
    AttributeError."""
    prog, task = _a_deep_program_and_task()

    ev = Evaluator()
    old_state = _pickle_without_world_version(ev)

    # Restore it the way pickle restores a real Evaluator: put the state
    # dict back and let __setstate__ run.
    restored = Evaluator.__new__(Evaluator)
    restored.__setstate__(pickle.loads(old_state))

    assert restored.world_version == 0
    fit = restored.evaluate(prog, task)
    assert fit is not None
    # The cache key must now include the world version.
    assert any(k[0] == 0 for k in restored._cache)


def test_old_checkpoint_restores_through_pickle_protocol():
    """The same compatibility holds through pickle's own protocol, which is
    how a real checkpoint is restored."""
    prog, task = _a_deep_program_and_task()

    ev = Evaluator()
    ev.__dict__.pop("world_version", None)
    blob = pickle.dumps(ev)

    restored = pickle.loads(blob)
    assert restored.world_version == 0
    assert restored.evaluate(prog, task) is not None


def test_current_pickle_round_trips_unchanged():
    """A checkpoint written by the current build keeps its world version,
    and ``invalidate_world`` still retires the cache."""
    ev = Evaluator()
    ev.world_version = 3
    ev._cache["k"] = "v"

    restored = pickle.loads(pickle.dumps(ev))
    assert restored.world_version == 3
    assert restored._cache == {"k": "v"}

    restored.invalidate_world()
    assert restored.world_version == 4
    assert restored._cache == {}
