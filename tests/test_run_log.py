"""Logging: every run leaves a timestamped log behind, and old logs go away.

The rule this repo follows is simple: a script's output goes to a file
whose name says what ran and when, under ``logs/`` (which is
git-ignored), and there is a tool that removes the old ones without
ever touching the evidence.

These tests pin four things:

1. the machinery works -- a timestamped file is created, it holds the
   script's output, and the console still shows it;
2. the cleanup is safe -- by default nothing is deleted, the evidence
   (``.jsonl``) is never deleted, and a checkpoint of a run that has
   NOT finished is never deleted;
3. every script is wired -- a Python script, a shell script, a
   PowerShell script and a package entry point all route their output
   into a log, so a new script cannot quietly opt out;
4. the logs stay out of git.
"""
from __future__ import annotations

import ast
import io
import json
import os
import re
import subprocess
import sys
import time
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from clebran.run_log import (log_path, prune_candidates, prune_logs, run_with_log,
                             slug, tee_to, timestamp)

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "scripts"
PACKAGE = REPO / "clebran"


# ---------------------------------------------------------------- naming


def test_timestamp_is_sortable():
    stamp = timestamp()
    assert re.fullmatch(r"\d{8}-\d{6}", stamp), stamp
    assert timestamp(0).startswith("19") or timestamp(0).startswith("20")


def test_slug_makes_a_filesystem_safe_name():
    assert slug("My Script!") == "my-script"
    assert slug("  spaced  ") == "spaced"
    assert slug("///") == "run"
    assert "/" not in slug("a/b\\c")


def test_log_path_is_timestamped_and_unique(tmp_path):
    path = log_path("my_script", directory=tmp_path)
    assert path.parent == tmp_path
    assert path.name.startswith("my_script_")
    assert path.name.endswith(".log")
    assert re.search(r"_\d{8}-\d{6}\.log$", path.name), path.name

    # Two runs in the same second must not share a file.
    second = log_path("my_script", directory=tmp_path, when=time.time())
    assert second != path
    assert second.name.endswith(".log")


def test_log_path_creates_the_directory(tmp_path):
    target = tmp_path / "deep" / "logs"
    path = log_path("x", directory=target)
    assert target.exists()
    assert path.parent == target


# ---------------------------------------------------------------- capture


def test_tee_to_captures_stdout_and_stderr(tmp_path):
    path = tmp_path / "out.log"
    console = io.StringIO()
    with redirect_stdout(console):
        with redirect_stderr(console):
            with tee_to(path):
                print("to stdout")
                print("to stderr", file=sys.stderr)
    text = path.read_text(encoding="utf-8")
    assert "to stdout" in text
    assert "to stderr" in text
    # The console still shows it: a log must not swallow the output.
    assert "to stdout" in console.getvalue()


def test_run_with_log_writes_the_output_and_keeps_the_console(tmp_path):
    console = io.StringIO()
    with redirect_stdout(console):
        code = run_with_log("demo", lambda: (print("hello"), 3)[1],
                            directory=tmp_path)
    assert code == 3
    assert "hello" in console.getvalue()
    logs = list(tmp_path.glob("demo_*.log"))
    assert len(logs) == 1
    assert "hello" in logs[0].read_text(encoding="utf-8")


def test_run_with_log_returns_zero_for_a_non_int_result(tmp_path):
    assert run_with_log("demo", lambda: {"solved": 3}, directory=tmp_path) == 0
    assert run_with_log("demo", lambda: None, directory=tmp_path) == 0


def test_run_with_log_restores_the_streams_after_a_failure(tmp_path):
    before_out, before_err = sys.stdout, sys.stderr

    def boom():
        raise RuntimeError("kaboom")

    with pytest.raises(RuntimeError):
        run_with_log("demo", boom, directory=tmp_path)
    assert sys.stdout is before_out
    assert sys.stderr is before_err
    logs = list(tmp_path.glob("demo_*.log"))
    assert len(logs) == 1


def test_start_logging_is_a_no_op_outside_main(tmp_path):
    from clebran.run_log import start_logging
    # This module is not __main__, so nothing may be created.
    assert start_logging("demo", directory=tmp_path) is None
    assert list(tmp_path.iterdir()) == []


# ---------------------------------------------------------------- cleanup


def _age(path: Path, days: float) -> None:
    when = time.time() - days * 86400
    import os
    os.utime(path, (when, when))


def test_prune_reports_but_deletes_nothing_by_default(tmp_path):
    old = tmp_path / "old.log"
    old.write_text("x", encoding="utf-8")
    _age(old, 30)
    doomed = prune_candidates(tmp_path, older_than_days=14)
    assert old in doomed
    # prune_logs without apply=True must not delete anything.
    prune_logs(tmp_path, older_than_days=14)
    assert old.exists()


def test_prune_deletes_only_with_apply(tmp_path):
    old = tmp_path / "old.log"
    old.write_text("x", encoding="utf-8")
    _age(old, 30)
    prune_logs(tmp_path, older_than_days=14, apply=True)
    assert not old.exists()


def test_prune_keeps_recent_logs(tmp_path):
    fresh = tmp_path / "fresh.log"
    fresh.write_text("x", encoding="utf-8")
    doomed = prune_candidates(tmp_path, older_than_days=14)
    assert fresh not in doomed


def test_prune_keeps_the_newest_of_each_name(tmp_path):
    logs = []
    for i in range(5):
        # Same script, five different timestamps: one group.
        path = tmp_path / f"run_2026010{i + 1}-000000.log"
        path.write_text("x", encoding="utf-8")
        _age(path, 1 + i)      # 1 day old, 2 days, ... 5 days
        logs.append(path)
    doomed = prune_candidates(tmp_path, older_than_days=365, keep_per_name=2)
    # The two newest survive; the three oldest go.
    assert logs[0] not in doomed
    assert logs[1] not in doomed
    assert logs[2] in doomed
    assert logs[3] in doomed
    assert logs[4] in doomed


def test_prune_never_touches_the_evidence(tmp_path):
    evidence = tmp_path / "run_1.jsonl"
    evidence.write_text('{"event": "summary"}\n', encoding="utf-8")
    _age(evidence, 365)
    doomed = prune_candidates(tmp_path, older_than_days=14)
    assert evidence not in doomed


def test_prune_touches_evidence_only_when_asked(tmp_path):
    evidence = tmp_path / "run_1.jsonl"
    evidence.write_text('{"event": "summary"}\n', encoding="utf-8")
    _age(evidence, 365)
    doomed = prune_candidates(tmp_path, older_than_days=14,
                              include_evidence=True)
    assert evidence in doomed


def test_prune_removes_the_checkpoint_of_a_finished_run(tmp_path):
    done = tmp_path / "run_1.jsonl"
    done.write_text('{"event": "summary"}\n', encoding="utf-8")
    ckpt = tmp_path / "run_1.ckpt.pkl"
    ckpt.write_bytes(b"big")
    doomed = prune_candidates(tmp_path, older_than_days=14)
    assert ckpt in doomed
    assert done not in doomed


def test_prune_keeps_the_checkpoint_of_an_unfinished_run(tmp_path):
    running = tmp_path / "run_2.jsonl"
    running.write_text('{"event": "epoch"}\n', encoding="utf-8")
    ckpt = tmp_path / "run_2.ckpt.pkl"
    ckpt.write_bytes(b"big")
    doomed = prune_candidates(tmp_path, older_than_days=14)
    assert ckpt not in doomed


def test_prune_removes_the_debris_of_a_killed_checkpoint_write(tmp_path):
    """A leftover ".tmp" is never resumable state - but only when its
    run is finished; a live run may have one in flight."""
    done = tmp_path / "run_3.jsonl"
    done.write_text('{"event": "summary"}\n', encoding="utf-8")
    debris = tmp_path / "run_3.ckpt.pkl.tmp"
    debris.write_bytes(b"half written")
    doomed = prune_candidates(tmp_path, older_than_days=14)
    assert debris in doomed

    running = tmp_path / "run_4.jsonl"
    running.write_text('{"event": "epoch"}\n', encoding="utf-8")
    live = tmp_path / "run_4.ckpt.pkl.tmp"
    live.write_bytes(b"in flight")
    doomed = prune_candidates(tmp_path, older_than_days=14)
    assert live not in doomed


def test_prune_ignores_files_it_does_not_understand(tmp_path):
    other = tmp_path / "notes.txt"
    other.write_text("x", encoding="utf-8")
    _age(other, 365)
    doomed = prune_candidates(tmp_path, older_than_days=14)
    assert other not in doomed


# ---------------------------------------------------------------- wiring


def _main_block(tree: ast.Module):
    for node in tree.body:
        if (isinstance(node, ast.If)
                and isinstance(node.test, ast.Compare)
                and getattr(node.test.left, "id", None) == "__name__"
                and getattr(node.test.comparators[0], "value", None) == "__main__"):
            return node
    return None


def test_every_python_script_routes_its_output_to_a_log():
    """A new script must not be able to opt out of the logging."""
    strays = []
    for path in sorted(SCRIPTS.glob("*.py")):
        if path.name.startswith("_"):
            continue
        source = path.read_text(encoding="utf-8")
        if "run_with_log" not in source and "start_logging" not in source:
            strays.append(str(path.relative_to(REPO)))
    assert not strays, f"scripts without logging: {strays}"


def test_every_package_entry_point_routes_its_output_to_a_log():
    strays = []
    for path in sorted(PACKAGE.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        if _main_block(tree) is None:
            continue
        if path.name == "run_log.py":
            continue                      # the logging tool itself
        if "run_with_log" not in source:
            strays.append(str(path.relative_to(REPO)))
    assert not strays, f"entry points without logging: {strays}"


def test_every_shell_script_sources_the_logging_helper():
    strays = []
    for path in sorted(SCRIPTS.glob("*.sh")):
        if path.name.startswith("_"):
            continue
        source = path.read_text(encoding="utf-8")
        if "_common.sh" not in source:
            strays.append(str(path.relative_to(REPO)))
    assert not strays, f"shell scripts without logging: {strays}"


def test_every_powershell_script_calls_start_run_log():
    strays = []
    for path in sorted(SCRIPTS.glob("*.ps1")):
        if path.name.startswith("_"):
            continue
        source = path.read_text(encoding="utf-8")
        if "Start-RunLog" not in source:
            strays.append(str(path.relative_to(REPO)))
    assert not strays, f"PowerShell scripts without logging: {strays}"


def test_the_shell_helper_is_bash():
    """_common.sh uses process substitution and PIPESTATUS: bash only."""
    source = (SCRIPTS / "_common.sh").read_text(encoding="utf-8")
    assert source.startswith("#!/usr/bin/env bash")
    for path in sorted(SCRIPTS.glob("*.sh")):
        if path.name.startswith("_"):
            continue
        text = path.read_text(encoding="utf-8")
        assert text.startswith("#!/usr/bin/env bash"), path.name


def test_the_logs_directory_is_git_ignored():
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", "logs/example.log"],
        cwd=str(REPO), capture_output=True)
    assert ignored.returncode == 0, "logs/ is not git-ignored"


# ---------------------------------------------------------------- the tool


def test_the_log_is_readable_before_the_run_ends(tmp_path):
    """A long run must not leave its log empty until it finishes.

    The whole point of the log is to be read WHILE the run is going
    on, so the file has to be flushed as it is written rather than at
    the end.
    """
    script = (
        "import sys, time\n"
        f"sys.path.insert(0, {str(REPO)!r})\n"
        "from clebran.run_log import run_with_log\n"
        "def slow():\n"
        "    print('first line', flush=True)\n"
        "    time.sleep(4)\n"
        f"run_with_log('slow', slow, directory={str(tmp_path)!r})\n"
    )
    proc = subprocess.Popen([sys.executable, "-c", script], cwd=str(REPO))
    try:
        seen = None
        for _ in range(40):
            logs = list(tmp_path.glob("slow_*.log"))
            if logs and logs[0].stat().st_size > 0:
                seen = logs[0]
                break
            time.sleep(0.2)
    finally:
        proc.wait(timeout=30)
    assert seen is not None, "the log stayed empty while the run was going"


def test_the_prune_tool_reports_without_deleting(tmp_path):
    old = tmp_path / "old.log"
    old.write_text("x", encoding="utf-8")
    _age(old, 365)
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "prune_logs.py"),
         "--directory", str(tmp_path), "--older-than-days", "1"],
        cwd=str(REPO), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert old.exists(), "the tool deleted a file without --apply"
    assert "old.log" in result.stdout


def test_the_prune_tool_deletes_with_apply(tmp_path):
    old = tmp_path / "old.log"
    old.write_text("x", encoding="utf-8")
    _age(old, 365)
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "prune_logs.py"),
         "--directory", str(tmp_path), "--older-than-days", "1", "--apply"],
        cwd=str(REPO), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert not old.exists()


def test_the_prune_tool_never_deletes_the_evidence(tmp_path):
    evidence = tmp_path / "run_1.jsonl"
    evidence.write_text('{"event": "summary"}\n', encoding="utf-8")
    _age(evidence, 365)
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "prune_logs.py"),
         "--directory", str(tmp_path), "--older-than-days", "1", "--apply"],
        cwd=str(REPO), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert evidence.exists()


def test_the_run_log_tool_prunes_from_the_package_side(tmp_path):
    old = tmp_path / "old.log"
    old.write_text("x", encoding="utf-8")
    _age(old, 365)
    env = dict(os.environ, CLEBRAN_LOG_DIR=str(tmp_path))
    result = subprocess.run(
        [sys.executable, "-m", "clebran.run_log", "--apply"],
        cwd=str(REPO), capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stderr
    assert not old.exists(), "the tool did not prune the old console log"
