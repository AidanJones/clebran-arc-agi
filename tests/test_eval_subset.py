"""Tests for the eval-split manifest and the split-aware loaders (roadmap B1).

The ARC-AGI-1 evaluation split has no reference solvers — Hodel's
solvers.py covers the 400 training tasks only — so the eval manifest
takes the whole split and the runtime falls back to the full primitive
registry instead of a solver-derived pool. These tests pin both facts,
so a future change that quietly reintroduces a training-split assumption
fails here rather than half-way through an eval sweep.
"""
from __future__ import annotations

import json

import pytest

from clebran.baselines.common import subset_pool, subset_size, subset_tasks
from clebran.dsl.registry import PRIMITIVES
from clebran.subset import (EVAL_SPLIT, EVAL_SUBSET_PATH, active_subset_split,
                             build_eval_subset)


@pytest.fixture()
def eval_subset(monkeypatch):
    monkeypatch.setenv("CLEBRAN_SUBSET", "eval_split")
    return EVAL_SUBSET_PATH


def test_eval_manifest_covers_the_whole_split(eval_subset):
    manifest = json.loads(eval_subset.read_text())
    assert manifest["split"] == EVAL_SPLIT
    assert len(manifest["tasks"]) == 400
    ids = [row["task_id"] for row in manifest["tasks"]]
    assert len(set(ids)) == 400
    assert ids == sorted(ids), "manifest must be lexicographically ordered"
    # No reference solver exists for these tasks, so the depth proxy and
    # the bucket are unavailable - and must not be faked.
    assert all(row["depth"] is None for row in manifest["tasks"])
    assert all(row["bucket"] is None for row in manifest["tasks"])
    # The solver-free Step-B tags are still recorded.
    assert all(row["tags"] for row in manifest["tasks"])


def test_eval_subset_loads_from_the_evaluation_directory(eval_subset):
    assert active_subset_split() == EVAL_SPLIT
    tasks = subset_tasks()
    assert len(tasks) == 400
    assert subset_size() == 400
    # The tasks must come from ARC-AGI's evaluation directory, not the
    # training one (the task-id namespaces are disjoint).
    sample = next(iter(tasks.values()))
    assert sample.task_id in {row["task_id"] for row in
                              json.loads(eval_subset.read_text())["tasks"]}


def test_eval_subset_uses_the_full_primitive_registry(eval_subset):
    """No reference solvers -> no solver-derived pool. The full registry
    is used instead, so no eval task is handicapped by a missing
    primitive."""
    pool = subset_pool()
    assert pool == sorted(PRIMITIVES)
    assert len(pool) > 69, "the training-subset pool is smaller"


def test_eval_subsample_is_stratified_and_deterministic():
    """A tag-stratified draw from the eval split: proportional quotas,
    deterministic, no duplicates, and solver-free (no depth involved)."""
    from collections import Counter

    from clebran.subset import build_eval_subsample

    sub = build_eval_subsample(100, write=False)
    ids = [r["task_id"] for r in sub["tasks"]]
    assert len(ids) == 100
    assert len(set(ids)) == 100
    assert sub["split"] == EVAL_SPLIT
    assert all(r["depth"] is None and r["bucket"] is None for r in sub["tasks"])

    again = build_eval_subsample(100, write=False)
    assert [r["task_id"] for r in again["tasks"]] == ids, "must be deterministic"

    full = build_eval_subset(write=False)
    full_counts = Counter(r["tags"][0] for r in full["tasks"])
    sub_counts = Counter(r["tags"][0] for r in sub["tasks"])
    assert set(sub_counts) == set(full_counts)
    for name, n in sub_counts.items():
        expected = 100 * full_counts[name] / len(full["tasks"])
        assert abs(n - expected) < 1.0, f"{name}: {n} vs proportional {expected}"


def test_training_path_is_unchanged(monkeypatch):
    """The default (training) subset must keep its 30 tasks and its
    solver-derived primitive pool - the headline numbers depend on it."""
    monkeypatch.delenv("CLEBRAN_SUBSET", raising=False)
    assert active_subset_split() == "training"
    assert subset_size() == 30
    assert len(subset_tasks()) == 30
    pool = subset_pool()
    assert pool != sorted(PRIMITIVES), "training pool is solver-derived"
    assert len(pool) == 69


def test_checkpoint_cadence_scales_with_subset_size(monkeypatch):
    """The checkpoint pickles the whole lineage, so its size scales with
    the subset (~1 MB per task). The write cadence has to scale too, or a
    400-task eval run would write terabytes."""
    from clebran.baselines.common import default_checkpoint_every

    monkeypatch.delenv("CLEBRAN_SUBSET", raising=False)
    assert default_checkpoint_every() == 1, "30-task subset: every epoch"

    monkeypatch.setenv("CLEBRAN_SUBSET", "eval_split")
    assert default_checkpoint_every() == 20, "400-task eval split"


class _FakeEvaluator:
    evaluations = 42


def test_checkpoint_only_writes_on_due_epochs():
    """With a throttled cadence, off-epoch saves must not touch disk and
    the previous checkpoint must stay loadable."""
    import random

    from clebran.baselines.common import Checkpoint

    ck = Checkpoint("_ckpt_cadence_test", arm="B5", seed=1, budget=1000,
                    every_epochs=3)
    assert ck.every_epochs == 3
    ck.path.unlink(missing_ok=True)

    def save(epoch: int) -> None:
        ck.save(lineage={"pop": 1}, evaluator=_FakeEvaluator(),
                sched_rng=random.Random(0), epoch=epoch)

    save(1)
    assert not ck.path.exists(), "epoch 1 is not due"
    save(2)
    assert not ck.path.exists(), "epoch 2 is not due"

    save(3)
    assert ck.path.exists(), "epoch 3 is due"
    state = ck.load()
    assert state is not None and state["epoch"] == 3

    save(4)
    assert ck.load()["epoch"] == 3, "epoch 4 is not due; checkpoint unchanged"
    ck.clear()
    assert not ck.path.exists()
