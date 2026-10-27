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
from clebran.subset import EVAL_SPLIT, EVAL_SUBSET_PATH, active_subset_split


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
