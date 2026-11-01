"""Tests for the crash-recovery tooling.

The point of the tooling is that recovery is mechanical: a finished run
is skipped, an interrupted run is resumed from its checkpoint, and a
failed run is retried. These tests pin those three behaviours plus the
status classification, without running a real search.
"""
from __future__ import annotations

import json
import random
from types import SimpleNamespace

import pytest

from clebran.baselines import common, recover, status, sweep


@pytest.fixture()
def log_dir(tmp_path, monkeypatch):
    """Point the tooling at a scratch log directory."""
    d = tmp_path / "logs"
    d.mkdir()
    monkeypatch.setattr(common, "LOG_DIR", d)
    return d


def _write_log(log_dir, run_name: str, records: list[dict]) -> None:
    (log_dir / f"{run_name}.jsonl").write_text(
        "\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")


def _write_header(log_dir, run_name: str, **fields) -> None:
    (log_dir / f"{run_name}.ckpt.pkl").write_bytes(b"placeholder")
    header = {"run_name": run_name, "arm": "B5", "seed": 1, "budget": 1000,
              "epoch": 4, "evaluations": 250, "saved_at": "2026-01-01T00:00:00"}
    header.update(fields)
    (log_dir / f"{run_name}.ckpt.json").write_text(json.dumps(header),
                                                   encoding="utf-8")


def test_classify_distinguishes_the_four_states(log_dir):
    assert status.classify("nothing")["state"] == "new"

    _write_log(log_dir, "partial", [{"event": "start"}])
    assert status.classify("partial")["state"] == "incomplete"

    _write_log(log_dir, "finished",
               [{"event": "start"}, {"event": "summary", "solved": 3}])
    assert status.classify("finished")["state"] == "done"

    _write_header(log_dir, "inflight")
    info = status.classify("inflight")
    assert info["state"] == "resumable"
    assert info["evaluations"] == 250
    assert info["fraction"] == 0.25


def test_checkpoint_writes_a_sidecar_and_clear_removes_both(log_dir):
    """The sidecar lets status be read without unpickling the (possibly
    huge) checkpoint."""
    ck = common.Checkpoint("sidecar_test", arm="B5", seed=1, budget=1000)

    # SimpleNamespace is picklable (a locally-defined class would not be).
    ev = SimpleNamespace(evaluations=7)
    ck.save(lineage={"x": 1}, evaluator=ev, sched_rng=random.Random(0),
            epoch=1)
    header = json.loads((log_dir / "sidecar_test.ckpt.json").read_text())
    assert header["arm"] == "B5"
    assert header["evaluations"] == 7
    assert (log_dir / "sidecar_test.ckpt.pkl").exists()

    ck.clear()
    assert not (log_dir / "sidecar_test.ckpt.pkl").exists()
    assert not (log_dir / "sidecar_test.ckpt.json").exists()


def test_build_plan_is_deterministic_and_budget_tagged(log_dir, monkeypatch):
    monkeypatch.delenv("CLEBRAN_SUBSET", raising=False)
    plan = sweep.build_plan(["B0", "B5"], [1, 2], budget=1_000_000)
    assert [p.run_name for p in plan] == [
        "b0_1m_seed1", "b0_1m_seed2", "b5_1m_seed1", "b5_1m_seed2"]


def test_run_one_skips_a_finished_run(log_dir, monkeypatch):
    _write_log(log_dir, "done_run", [{"event": "summary", "solved": 2}])
    called = []
    monkeypatch.setattr(sweep, "run_arm", lambda *a, **k: called.append(1))
    p = sweep.PlannedRun(arm="B5", seed=1, budget=1000, run_name="done_run")
    assert sweep.run_one(p)["status"] == "skipped"
    assert not called


def test_run_one_retries_a_failed_run(log_dir, monkeypatch):
    attempts = []

    def flaky(*a, **k):
        attempts.append(1)
        if len(attempts) < 3:
            raise RuntimeError("boom")
        return {"solved": 1, "evals": 1000}

    monkeypatch.setattr(sweep, "run_arm", flaky)
    p = sweep.PlannedRun(arm="B5", seed=1, budget=1000, run_name="flaky_run")
    # chunk_evals=0 runs the arm in this process, where the mock applies;
    # the chunked path runs it in a child process instead.
    res = sweep.run_one(p, retries=2, delay=0.0, chunk_evals=0, max_rss_mb=0)
    assert res["status"] == "ok"
    assert len(attempts) == 3


def test_run_one_reports_a_persistent_failure(log_dir, monkeypatch):
    def always_fail(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(sweep, "run_arm", always_fail)
    p = sweep.PlannedRun(arm="B5", seed=1, budget=1000, run_name="dead_run")
    res = sweep.run_one(p, retries=1, delay=0.0, chunk_evals=0, max_rss_mb=0)
    assert res["status"] == "failed"
    assert "boom" in res["error"]


def test_recover_status_reports_what_to_resume(log_dir, capsys):
    _write_log(log_dir, "finished", [{"event": "summary", "solved": 1}])
    _write_header(log_dir, "pending", evaluations=500)
    plan_file = log_dir / "plan.json"
    plan_file.write_text(json.dumps({"runs": [
        sweep.PlannedRun(arm="B5", seed=1, budget=1000,
                         run_name="finished").as_dict(),
        sweep.PlannedRun(arm="B5", seed=2, budget=1000,
                         run_name="pending").as_dict(),
    ]}), encoding="utf-8")

    code = recover.status_for_plan(plan_file)
    out = capsys.readouterr().out
    assert code == 1, "unfinished runs should be reported as such"
    assert "resumable" in out
    assert "done" in out
    assert "resume with:" in out


def test_recover_resume_runs_only_the_unfinished(log_dir, monkeypatch):
    _write_log(log_dir, "finished", [{"event": "summary", "solved": 1}])
    ran = []
    monkeypatch.setattr(sweep, "run_arm",
                        lambda *a, **k: ran.append(k.get("run_name"))
                        or {"solved": 0, "evals": 10})
    plan_file = log_dir / "plan.json"
    plan_file.write_text(json.dumps({"runs": [
        sweep.PlannedRun(arm="B5", seed=1, budget=1000,
                         run_name="finished").as_dict(),
        sweep.PlannedRun(arm="B5", seed=2, budget=1000,
                         run_name="pending").as_dict(),
    ]}), encoding="utf-8")

    code = recover.resume_plan(plan_file, retries=0, delay=0.0,
                               chunk_evals=0, max_rss_mb=0)
    assert code == 0
    assert ran == ["pending"]
