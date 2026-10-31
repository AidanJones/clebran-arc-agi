"""Run status for crash recovery.

After a crash (or a laptop reboot) the question is always the same: what
was running, how far did it get, and what do I re-run to pick it back up?
This module answers that from the artefacts a run leaves behind, without
unpickling anything:

* ``logs/<run>.jsonl``      - the run's event log
* ``logs/<run>.ckpt.pkl``   - its checkpoint, if it got that far
* ``logs/<run>.ckpt.json``  - a small header written next to the
  checkpoint, so status can be read without loading the (potentially
  hundreds of MB) pickle

Four states are distinguished:

``done``        the log has a ``summary`` event - the run finished.
``resumable``   a checkpoint exists - the run continues from it.
``incomplete``  a log exists but no summary and no checkpoint - the run
                never reached its first checkpoint, so it has to start
                over. (This also matches deliberately partial logs.)
``new``         nothing on disk - the run has not started.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import common

SUMMARY_MARKER = '"event": "summary"'


def log_path(run_name: str) -> Path:
    return common.LOG_DIR / f"{run_name}.jsonl"


def checkpoint_path(run_name: str) -> Path:
    return common.LOG_DIR / f"{run_name}.ckpt.pkl"


def header_path(run_name: str) -> Path:
    return common.LOG_DIR / f"{run_name}.ckpt.json"


def has_summary(run_name: str) -> bool:
    """True if the run's log contains a summary event (i.e. it finished)."""
    p = log_path(run_name)
    if not p.exists():
        return False
    with p.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if SUMMARY_MARKER in line:
                return True
    return False


def read_summary(run_name: str) -> dict | None:
    """The run's summary record, if it finished."""
    p = log_path(run_name)
    if not p.exists():
        return None
    last = None
    with p.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if SUMMARY_MARKER in line:
                try:
                    last = json.loads(line)
                except json.JSONDecodeError:
                    pass
    return last


def read_header(run_name: str) -> dict | None:
    """The checkpoint's small header. Never unpickles the checkpoint."""
    p = header_path(run_name)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def classify(run_name: str) -> dict:
    """Classify one run and report how far it got.

    Returns a dict with ``state`` (one of the four states above) plus
    whatever progress the checkpoint header knows.
    """
    header = read_header(run_name) or {}
    log = log_path(run_name)
    if has_summary(run_name):
        state = "done"
    elif checkpoint_path(run_name).exists():
        state = "resumable"
    elif log.exists():
        state = "incomplete"
    else:
        state = "new"
    info = {
        "run_name": run_name,
        "state": state,
        "arm": header.get("arm"),
        "seed": header.get("seed"),
        "budget": header.get("budget"),
        "epoch": header.get("epoch"),
        "evaluations": header.get("evaluations"),
        "saved_at": header.get("saved_at"),
        "log": str(log),
    }
    if info["budget"] and info["evaluations"] is not None:
        info["fraction"] = min(1.0, info["evaluations"] / info["budget"])
    return info
