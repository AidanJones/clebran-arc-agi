"""A chunked run must be indistinguishable from an uninterrupted one.

A long run grows the machine's memory without bound — ~3-7 GB/hour of
unreturned allocator memory per process, measured on the 400-task eval
split, which reached 22.7 GB RSS and 44k pages/s of swap thrash. So the
sweep driver runs every planned run as a series of bounded chunks, each
in a FRESH process: the chunk stops at an epoch boundary, leaves a
checkpoint, and the next chunk resumes it.

That is only safe if the chunk boundary is invisible to the result. These
tests assert exactly that — a chunked run must produce the SAME summary
as the uninterrupted run, field for field, except the wall-clock ``t``.

They also pin the two properties the recovery tooling depends on:

* a chunk boundary is NOT a finish. The log gets a ``chunk_end`` event,
  never a ``summary`` event, so ``status.classify`` still says
  "resumable" and no analysis script mistakes a paused run for a
  finished one;
* the checkpoint written at a chunk boundary is complete even when the
  normal checkpoint cadence (one write per 20 tasks) would have skipped
  that epoch.

Run with:  uv run python -m pytest tests/test_chunked_runs.py
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from clebran.baselines import common, status
from clebran.baselines.b0 import run_b0
from clebran.baselines.common import (MAX_RSS_ENV, STOP_EVALS_ENV,
                                      STOP_EPOCH_ENV, Checkpoint,
                                      chunk_stop_requested)
from clebran.baselines.sweep import PlannedRun, run_one

LOGS = Path("logs")
SEED = 4242
BUDGET = 120_000
# A chunk size that lands in the MIDDLE of an epoch (one epoch is ~48k
# evaluations on this subset), so the chunk has to checkpoint mid-epoch
# and the next chunk has to continue the same epoch.
CHUNK_EVALS = 20_000


class _FakeEvaluator:
    """A picklable stand-in for the Evaluator.

    The checkpoint only reads ``evaluations`` off it, but it has to be
    picklable, so it cannot be a class defined inside a test function.
    """

    def __init__(self, evaluations: int = 7):
        self.evaluations = evaluations


def _cleanup(name: str) -> None:
    for ext in (".jsonl", ".ckpt.pkl", ".ckpt.json", ".ckpt.pkl.tmp"):
        p = LOGS / f"{name}{ext}"
        if p.exists():
            p.unlink()


def _events(name: str) -> list[dict]:
    path = LOGS / f"{name}.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def _comparable(summary: dict) -> dict:
    """The summary minus the wall-clock field.

    ``t`` is seconds since the log was opened, so a resumed run reports
    less elapsed time than an uninterrupted one even when everything
    else is identical. Every other field has to match exactly.
    """
    return {k: v for k, v in summary.items() if k != "t"}


def _clear_chunk_env() -> None:
    import os
    for name in (STOP_EPOCH_ENV, STOP_EVALS_ENV, MAX_RSS_ENV):
        os.environ.pop(name, None)


# --------------------------------------------------------------------------
# The stop policy
# --------------------------------------------------------------------------

def test_chunk_stop_requested_honours_the_epoch_limit(monkeypatch):
    _clear_chunk_env()
    assert chunk_stop_requested(epoch=10, evaluations=100) == (False, None)

    monkeypatch.setenv(STOP_EPOCH_ENV, "10")
    assert chunk_stop_requested(epoch=9, evaluations=100) == (False, None)
    assert chunk_stop_requested(epoch=10, evaluations=100) == (True, "epoch_limit")


def test_chunk_stop_requested_honours_the_eval_limit(monkeypatch):
    _clear_chunk_env()
    monkeypatch.setenv(STOP_EVALS_ENV, "100")
    assert chunk_stop_requested(epoch=10, evaluations=99) == (False, None)
    assert chunk_stop_requested(epoch=10, evaluations=100) == (True, "eval_limit")


def test_chunk_stop_requested_honours_the_rss_cap(monkeypatch):
    _clear_chunk_env()
    # A cap of 1 MB is certainly exceeded by any Python process; a cap of
    # a terabyte is certainly not.
    monkeypatch.setenv(MAX_RSS_ENV, "1")
    assert chunk_stop_requested(epoch=10, evaluations=100) == (True, "rss_cap")
    monkeypatch.setenv(MAX_RSS_ENV, str(1024 * 1024))
    assert chunk_stop_requested(epoch=10, evaluations=100) == (False, None)


def test_a_malformed_limit_is_ignored(monkeypatch):
    _clear_chunk_env()
    monkeypatch.setenv(STOP_EVALS_ENV, "not-a-number")
    assert chunk_stop_requested(epoch=10, evaluations=100) == (False, None)


# --------------------------------------------------------------------------
# The checkpoint at a chunk boundary
# --------------------------------------------------------------------------

def test_force_save_bypasses_the_checkpoint_cadence(tmp_path, monkeypatch):
    """The state a chunk hands back has to be on disk.

    The normal cadence writes one checkpoint per 20 tasks, so on the
    400-task eval split it writes every 20 epochs. A chunk boundary must
    not depend on that cadence lining up.
    """
    monkeypatch.setattr(common, "LOG_DIR", tmp_path)
    ckpt = Checkpoint("probe", arm="B0", seed=1, budget=100, every_epochs=50)

    ckpt.save(lineage=None, evaluator=_FakeEvaluator(),
              sched_rng=random.Random(1), epoch=1)
    assert not ckpt.path.exists(), "the cadence should have skipped this one"

    ckpt.save(lineage=None, evaluator=_FakeEvaluator(),
              sched_rng=random.Random(1), epoch=1, force=True)
    assert ckpt.path.exists()
    assert ckpt.header_path.exists()
    assert json.loads(ckpt.header_path.read_text(encoding="utf-8"))["epoch"] == 1


# --------------------------------------------------------------------------
# A chunk boundary is not a finish
# --------------------------------------------------------------------------

def test_a_chunk_boundary_leaves_the_run_resumable(monkeypatch):
    run_name = "test_chunk_status"
    _cleanup(run_name)
    monkeypatch.setenv(STOP_EVALS_ENV, "1")
    try:
        summary = run_b0(seed=SEED, budget=BUDGET, run_name=run_name)
        assert summary.get("stopped_early") is True
        assert summary.get("stop_reason") in ("eval_limit", "epoch_limit",
                                              "rss_cap")

        events = _events(run_name)
        assert not [e for e in events if e.get("event") == "summary"], \
            "a chunk boundary must not write a summary event"
        assert [e for e in events if e.get("event") == "chunk_end"], \
            "a chunk boundary must record a chunk_end event"

        # The recovery tooling classifies the run from the log and the
        # checkpoint alone, and it must still say "resumable".
        assert status.classify(run_name)["state"] == "resumable"
        assert (LOGS / f"{run_name}.ckpt.pkl").exists()
    finally:
        _cleanup(run_name)
        _clear_chunk_env()


# --------------------------------------------------------------------------
# Equivalence: chunked == uninterrupted
# --------------------------------------------------------------------------

def test_chunked_run_matches_the_uninterrupted_run(monkeypatch):
    """The same run, split at an epoch boundary, must find the same thing."""
    ref_name = "test_chunk_ref"
    split_name = "test_chunk_split"
    _cleanup(ref_name)
    _cleanup(split_name)
    _clear_chunk_env()
    try:
        ref = run_b0(seed=SEED, budget=BUDGET, run_name=ref_name)

        chunks = 0
        while True:
            header = status.read_header(split_name) or {}
            done = int(header.get("evaluations") or 0)
            monkeypatch.setenv(STOP_EVALS_ENV, str(done + CHUNK_EVALS))
            summary = run_b0(seed=SEED, budget=BUDGET, run_name=split_name)
            chunks += 1
            if not summary.get("stopped_early"):
                break
            assert chunks < 20, "the run should not need this many chunks"

        assert chunks > 1, "the run was not actually split"
        assert _comparable(summary) == _comparable(ref)
    finally:
        _cleanup(ref_name)
        _cleanup(split_name)
        _clear_chunk_env()


def test_a_chunk_can_stop_in_the_middle_of_an_epoch(monkeypatch):
    """The chunk boundary may fall inside an epoch, not just on one.

    The memory ceiling is checked after every task, because the memory
    can spike inside a single epoch (we measured a run going from 1 GB
    to 16 GB inside one epoch). When that happens the checkpoint has to
    carry the epoch's pick list and the index it reached, so the next
    chunk continues the same epoch instead of redoing it.
    """
    run_name = "test_chunk_mid"
    _cleanup(run_name)
    monkeypatch.setenv(STOP_EVALS_ENV, str(CHUNK_EVALS))
    try:
        summary = run_b0(seed=SEED, budget=BUDGET, run_name=run_name)
        assert summary.get("stopped_early") is True
        assert summary.get("stop_reason") == "eval_limit"

        # The checkpoint carries the mid-epoch position.
        import pickle
        state = pickle.loads(
            (LOGS / f"{run_name}.ckpt.pkl").read_bytes())
        assert state.get("epoch_picks"), "the pick list is missing"
        assert 0 < int(state["epoch_pick_index"]) <= len(state["epoch_picks"])

        # And the next chunk continues the same epoch rather than
        # starting a new one.
        header = status.read_header(run_name) or {}
        monkeypatch.setenv(STOP_EVALS_ENV, str(int(header["evaluations"]) + CHUNK_EVALS))
        second = run_b0(seed=SEED, budget=BUDGET, run_name=run_name)
        assert second.get("stopped_early") is True
        events = _events(run_name)
        resumes = [e for e in events if e.get("event") == "resume"]
        assert resumes and resumes[-1].get("resumed_mid_epoch") is True
    finally:
        _cleanup(run_name)
        _clear_chunk_env()


def test_chunked_driver_reports_a_persistent_failure():
    """A child that dies must be retried, and then reported as failed.

    The arm name below does not exist, so the child raises immediately -
    no search runs, but the driver's retry-and-report path is exercised
    exactly as it is for a real crash.
    """
    plan = PlannedRun(arm="NO_SUCH_ARM", seed=SEED, budget=BUDGET,
                      run_name="test_chunk_fail")
    result = run_one(plan, retries=1, delay=0.0, chunk_evals=1000,
                     max_rss_mb=10_000)
    assert result["status"] == "failed"
    assert "child exited" in result["error"]


def test_the_parallel_driver_finishes_every_run(tmp_path, monkeypatch):
    """The parallel driver must dispatch every planned run and finish it.

    The pool dispatches dynamically, so the runs are handed out as
    workers free up rather than in a fixed slice.
    """
    from clebran.baselines import sweep

    budget = 20_000
    plan = sweep.build_plan(["B0"], [1, 2, 3], budget=budget)
    for p in plan:
        _cleanup(p.run_name)
    # Keep the real results file out of it.
    monkeypatch.setattr(sweep, "results_path",
                        lambda: tmp_path / "sweep_results.jsonl")
    try:
        results = sweep.sweep(["B0"], [1, 2, 3], budget=budget, parallel=2,
                              plan_file=str(tmp_path / "plan.json"),
                              chunk_evals=5_000, max_rss_mb=10_000)
        assert len(results) == 3
        assert all(r["status"] in ("ok", "skipped") for r in results), results
        for p in plan:
            assert status.classify(p.run_name)["state"] == "done"
    finally:
        for p in plan:
            _cleanup(p.run_name)


def test_chunked_driver_matches_the_uninterrupted_run():
    """The same, but through the sweep driver (each chunk a fresh process)."""
    ref_name = "test_chunk_drv_ref"
    split_name = "test_chunk_drv_split"
    _cleanup(ref_name)
    _cleanup(split_name)
    _clear_chunk_env()
    try:
        ref = run_b0(seed=SEED, budget=BUDGET, run_name=ref_name)

        plan = PlannedRun(arm="B0", seed=SEED, budget=BUDGET,
                          run_name=split_name)
        result = run_one(plan, retries=0, chunk_evals=CHUNK_EVALS,
                         max_rss_mb=10_000)
        assert result["status"] == "ok", result.get("error")
        assert result["chunks"] > 1, "the run was not actually split"

        summary = status.read_summary(split_name)
        assert summary is not None
        assert _comparable(summary) == _comparable(ref)
    finally:
        _cleanup(ref_name)
        _cleanup(split_name)
        _clear_chunk_env()
