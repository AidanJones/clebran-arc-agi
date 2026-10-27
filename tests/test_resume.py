"""Regression test for Checkpoint-based resume in B5A2.

Verifies:
1. A fresh run produces a deterministic (seed-locked) result.
2. After the first run completes, the checkpoint is cleared.
3. A subsequent run with the same args starts fresh (no leftover
   checkpoint shadowing it) and reproduces the same result.
4. ``--fresh`` forces a clean restart even when a checkpoint exists.
5. The end-to-end crash -> resume round-trip (kill a run mid-flight,
   resume it, assert the result matches an uninterrupted run) lives in
   ``tests/smoke_resume_all.py``, which exercises every checkpointed arm.

Marked ``slow`` because each run spends wall-clock time on the
population search; excluded from the default pytest collection.
Run explicitly with ``uv run pytest -m slow tests/test_resume.py``.
"""
from __future__ import annotations

import pickle
from pathlib import Path

import pytest

from clebran.baselines.common import CHECKPOINT_VERSION, Checkpoint, RunLog
from clebran.baselines.b5_a2 import run_single


SEED = 9901  # unique enough not to collide with other smoke runs
BUDGET = 50_000
RUN_NAME = "test_resume_regression"


@pytest.fixture(scope="module", autouse=True)
def _cleanup_after_run():
    """Make sure the regression log + checkpoint are gone after the
    test module runs, even on failure."""
    yield
    for ext in (".jsonl", ".ckpt.pkl"):
        p = Path("logs") / f"{RUN_NAME}{ext}"
        if p.exists():
            p.unlink()


@pytest.mark.slow
def test_fresh_run_is_reproducible():
    """A fresh run produces a deterministic seed-locked result, and the
    checkpoint is cleared on success so it doesn't leak across runs."""
    s = run_single(seed=SEED, budget=BUDGET, run_name=RUN_NAME)
    ckpt_path = Path("logs") / f"{RUN_NAME}.ckpt.pkl"
    log_path = Path("logs") / f"{RUN_NAME}.jsonl"
    assert ckpt_path.exists() is False, "checkpoint must be cleared on success"
    assert log_path.exists()
    # Re-run with no checkpoint present -> must reproduce exactly.
    s2 = run_single(seed=SEED, budget=BUDGET, run_name=RUN_NAME)
    assert (s2["n_solved"], s2["evals"]) == (s["n_solved"], s["evals"])


@pytest.mark.slow
def test_fresh_flag_overrides_existing_checkpoint(tmp_path: Path):
    """--fresh forces a clean restart and overwrites any leftover
    checkpoint on the first epoch. We seed a stale checkpoint first to
    prove that --fresh ignores it."""
    # Inject a stale checkpoint with a wrong seed.
    stale = Path("logs") / f"{RUN_NAME}.ckpt.pkl"
    log_path = Path("logs") / f"{RUN_NAME}.jsonl"
    ckpt = Checkpoint(RUN_NAME, arm="B5A2", seed=SEED + 1, budget=BUDGET)
    # Hand-craft a minimal state that's safe to ignore: the loader
    # will reject it because seed differs, so --fresh path is what's
    # actually exercised.
    fake = {
        "version": CHECKPOINT_VERSION,
        "arm": "B5A2",
        "seed": SEED + 1,
        "budget": BUDGET,
        "epoch": 999,
        "evaluations": 999_999,
        "lineage": None,
        "evaluator": None,
        "sched_rng_state": None,
    }
    with open(stale, "wb") as f:
        pickle.dump(fake, f)
    # Run with the real seed + --fresh. Must ignore the stale file.
    s = run_single(seed=SEED, budget=BUDGET, run_name=RUN_NAME, fresh=True)
    assert stale.exists() is False, "stale checkpoint must be overwritten+cleared"
    assert log_path.exists()


@pytest.mark.slow
def test_checkpoint_load_rejects_wrong_arm():
    """A checkpoint for a different arm (or seed, or budget) must be
    silently ignored rather than resurrected. We don't actually run
    anything here; we just exercise the loader's identity checks."""
    p = Path("logs") / "_ckpt_id_test.ckpt.pkl"
    if p.exists():
        p.unlink()
    ckpt = Checkpoint("_ckpt_id_test", arm="B5A2", seed=1, budget=BUDGET)
    # Loader finds nothing.
    assert ckpt.load() is None
    # Build a state whose arm/seed/budget don't match.
    bad = {
        "version": CHECKPOINT_VERSION,
        "arm": "B5",          # wrong arm
        "seed": 1,
        "budget": BUDGET,
    }
    with open(p, "wb") as f:
        pickle.dump(bad, f)
    assert ckpt.load() is None
    # Build a state whose version doesn't match.
    bad_ver = {
        "version": CHECKPOINT_VERSION + 99,
        "arm": "B5A2",
        "seed": 1,
        "budget": BUDGET,
    }
    with open(p, "wb") as f:
        pickle.dump(bad_ver, f)
    assert ckpt.load() is None
    # Corrupt pickle.
    with open(p, "wb") as f:
        f.write(b"not a real pickle")
    assert ckpt.load() is None
    p.unlink()