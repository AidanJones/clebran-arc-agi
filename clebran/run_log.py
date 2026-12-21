"""Timestamped log files for every script that runs.

A script that only writes to the console leaves nothing behind once the
terminal is closed, and the console output of a long sweep is the first
thing you want when something goes wrong. So every script in this repo
runs inside a log: its output is written to a timestamped file under
``logs/`` AND still shown on the console.

The rules:

* the file is named ``<name>_YYYYMMDD-HHMMSS.log`` -- the name says what
  ran, the timestamp says when, and two runs of the same script never
  collide (a counter is appended if the name is taken);
* it lives under ``logs/``, which is git-ignored -- a run's log is
  evidence for that run, not part of the repository;
* ``scripts/prune_logs.py`` removes the old ones, and it knows which
  files are evidence and which are clutter.

Two ways to use it::

    from clebran.run_log import run_with_log

    def main():
        ...

    if __name__ == "__main__":
        raise SystemExit(run_with_log("my_script", main))

and, for a script whose body runs at module level::

    from clebran.run_log import start_logging

    start_logging("my_script")
"""
from __future__ import annotations

import argparse
import atexit
import io
import os
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
# CLEBRAN_LOG_DIR points the logs somewhere else - the shell and
# PowerShell helpers honour the same variable, so a sweep can be sent
# to another disk without changing any script.
LOG_DIR = Path(os.environ.get("CLEBRAN_LOG_DIR") or (REPO_ROOT / "logs"))

# A readable, sortable stamp: 20261217-142530.
_STAMP = "%Y%m%d-%H%M%S"

_SLUG_RE = re.compile(r"[^a-z0-9._-]+")


def timestamp(when: float | None = None) -> str:
    """The current time as a sortable stamp (20261217-142530)."""
    return time.strftime(_STAMP, time.localtime(when))


def slug(name: str) -> str:
    """A filesystem-safe name for a log file."""
    out = _SLUG_RE.sub("-", str(name).strip().lower()).strip("-")
    return out or "run"


def log_path(name: str, *, directory: Path | None = None,
             suffix: str = "log", when: float | None = None) -> Path:
    """The path of a timestamped log file for ``name``.

    The file is CREATED (empty) to reserve the name. A plain "does it
    exist?" check is a race: the scripts in this repo start several
    seeds at once, and two of them starting in the same second would
    otherwise pick the same name and interleave their output into one
    file. Creating the file exclusively makes the name unique by
    construction.
    """
    directory = Path(directory) if directory is not None else LOG_DIR
    directory.mkdir(parents=True, exist_ok=True)
    stamp = timestamp(when)
    base = f"{slug(name)}_{stamp}"
    candidate = directory / f"{base}.{suffix}"
    counter = 2
    while True:
        try:
            handle = os.open(candidate, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            candidate = directory / f"{base}-{counter}.{suffix}"
            counter += 1
            continue
        os.close(handle)
        return candidate


class _Tee(io.TextIOBase):
    """Write to two streams at once (the console and the log file)."""

    def __init__(self, primary, secondary):
        self.primary = primary
        self.secondary = secondary

    def write(self, text):
        self.primary.write(text)
        self.secondary.write(text)
        return len(text)

    def flush(self):
        for stream in (self.primary, self.secondary):
            try:
                stream.flush()
            except Exception:  # noqa: BLE001 — a closed stream must not break the run
                pass

    def isatty(self):
        return getattr(self.primary, "isatty", lambda: False)()

    def fileno(self):
        return self.primary.fileno()

    @property
    def encoding(self):
        return getattr(self.primary, "encoding", "utf-8")

    @property
    def errors(self):
        return getattr(self.primary, "errors", None)


@contextmanager
def tee_to(path: Path):
    """Send everything written to stdout and stderr to ``path`` as well.

    The console keeps showing everything, so a run started from a
    terminal still looks the same; the file gets a copy.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # buffering=1 is LINE buffering: the log is readable while the run
    # is still going. The default block buffering would leave the file
    # empty for the whole run and only fill it at the end - which is
    # exactly when you do not want to be reading it.
    handle = open(path, "a", encoding="utf-8", errors="replace", buffering=1)
    saved_out, saved_err = sys.stdout, sys.stderr
    sys.stdout = _Tee(saved_out, handle)
    sys.stderr = _Tee(saved_err, handle)
    try:
        yield path
    finally:
        sys.stdout, sys.stderr = saved_out, saved_err
        handle.close()


def start_logging(name: str, *, directory: Path | None = None,
                  suffix: str = "log") -> Path | None:
    """Start logging this process's output to a timestamped file.

    Returns the path of the log file, or None when the process is not
    running as a script (so importing a module does not create stray
    files). The file is closed when the process exits.
    """
    frame = sys._getframe(1)
    if frame.f_globals.get("__name__") != "__main__":
        return None
    path = log_path(name, directory=directory, suffix=suffix)
    handle = open(path, "a", encoding="utf-8", errors="replace", buffering=1)
    saved_out, saved_err = sys.stdout, sys.stderr
    sys.stdout = _Tee(saved_out, handle)
    sys.stderr = _Tee(saved_err, handle)

    def _close():
        sys.stdout, sys.stderr = saved_out, saved_err
        try:
            handle.close()
        except Exception:  # noqa: BLE001
            pass

    atexit.register(_close)
    print(f"[log] {path}", file=sys.stderr)
    return path


def run_with_log(name: str, fn, *args, directory: Path | None = None,
                 suffix: str = "log", **kwargs) -> int:
    """Run ``fn`` with its output going to a timestamped log file.

    ``fn``'s return value is used as the exit code when it is an
    integer, and zero otherwise -- so a script that ends with
    ``raise SystemExit(run_with_log("name", main))`` behaves exactly as
    it did before, except that its output is now also on disk.
    """
    path = log_path(name, directory=directory, suffix=suffix)
    with tee_to(path):
        print(f"[log] {path}", file=sys.stderr)
        result = fn(*args, **kwargs)
    if isinstance(result, int):
        return result
    return 0


def logged_command(name: str, argv: list[str], *, directory: Path | None = None,
                   cwd: Path | None = None, env: dict | None = None,
                   suffix: str = "log") -> int:
    """Run a command with its output going to a timestamped log file.

    Used by the shell and PowerShell launchers so that a sweep's console
    output lands in a file with a timestamp in its name.
    """
    import subprocess

    path = log_path(name, directory=directory, suffix=suffix)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", errors="replace", buffering=1) as handle:
        handle.write(f"# {timestamp()}  {' '.join(argv)}\n")
        handle.flush()
        proc = subprocess.run(argv, cwd=cwd, env=env, stdout=handle,
                              stderr=subprocess.STDOUT)
    return proc.returncode


def prune_candidates(directory: Path | None = None, *, older_than_days: int = 14,
                      keep_per_name: int = 3, include_evidence: bool = False,
                      now: float | None = None) -> list[Path]:
    """The log files that are safe to delete.

    Three kinds of file live under ``logs/``:

    * **console logs** (``.log``, ``.out``, ``.err``) -- the output of a
      run. Cheap to lose once another run has superseded them, so they
      are pruned by age, keeping the newest few of each name;
    * **checkpoints** (``.ckpt.pkl``, ``.ckpt.json``) -- the resumable
      state of a run. A run that has already finished does not need
      them, and they are by far the largest files in the directory
      (450 MB for one eval-split run);
    * **evidence** (``.jsonl``, ``plan_*.json``) -- the record of what a
      run found. These are the frozen artefacts of the project and are
      never pruned unless asked for explicitly.
    """
    directory = Path(directory) if directory is not None else LOG_DIR
    if not directory.exists():
        return []
    now = time.time() if now is None else now
    cutoff = now - older_than_days * 86400

    # Evidence first: the run logs tell us which runs are finished.
    finished: set[str] = set()
    for path in directory.glob("*.jsonl"):
        try:
            with path.open(encoding="utf-8", errors="replace") as handle:
                tail = handle.read()[-200_000:]
        except OSError:
            continue
        if '"event": "summary"' in tail:
            finished.add(path.stem)

    doomed: list[Path] = []
    kept: dict[str, list[Path]] = {}
    for path in sorted(directory.iterdir()):
        if not path.is_file():
            continue
        name = path.name
        if name.endswith((".ckpt.pkl", ".ckpt.json",
                           ".ckpt.pkl.tmp", ".ckpt.json.tmp")):
            # A checkpoint belongs to a run; it is dead weight once that
            # run has finished and can never resume. The ".tmp" is the
            # debris of a process killed mid-write (the checkpoint is
            # written atomically, so a leftover ".tmp" is never a
            # resumable state) - it is only safe to remove when the run
            # it belongs to is finished, because a live run may have one
            # in flight.
            run_name = name.split(".ckpt")[0]
            if run_name in finished:
                doomed.append(path)
            continue
        if name.endswith((".jsonl", ".json")):
            if include_evidence and name.endswith(".jsonl"):
                run_name = name[:-len(".jsonl")]
                if run_name in finished:
                    doomed.append(path)
            continue
        if not name.endswith((".log", ".out", ".err", ".fifo")):
            continue
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if mtime >= cutoff:
            kept.setdefault(_name_stem(name), []).append(path)
        else:
            doomed.append(path)

    # Keep the newest few of each name even inside the window.
    for stem, paths in kept.items():
        if len(paths) <= keep_per_name:
            continue
        paths.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        doomed.extend(paths[keep_per_name:])
    return doomed


def _name_stem(filename: str) -> str:
    """The name of a log file without its timestamp (for grouping)."""
    stem = filename.rsplit(".", 1)[0]
    stem = re.sub(r"[-_]\d{8}-\d{6}(-\d+)?$", "", stem)
    return stem


def prune_logs(directory: Path | None = None, *, older_than_days: int = 14,
               keep_per_name: int = 3, include_evidence: bool = False,
               apply: bool = False) -> list[Path]:
    """Delete the log files that are safe to delete.

    Nothing is deleted unless ``apply`` is true: the default is to
    report what WOULD go, so the decision is never made by accident.
    """
    doomed = prune_candidates(directory, older_than_days=older_than_days,
                              keep_per_name=keep_per_name,
                              include_evidence=include_evidence)
    if apply:
        for path in doomed:
            try:
                path.unlink()
            except OSError:
                pass
    return doomed


def prune_report(directory: Path | None = None, *, older_than_days: int = 14,
                 keep_per_name: int = 3, include_evidence: bool = False,
                 apply: bool = False) -> list[Path]:
    """Report (and optionally delete) the log files that are safe to delete.

    Prints what would go and how much space that is. Nothing is deleted
    unless ``apply`` is true.
    """
    directory = Path(directory) if directory is not None else LOG_DIR
    directory.mkdir(parents=True, exist_ok=True)
    before = sum(p.stat().st_size for p in directory.glob("*")
                 if p.is_file())
    doomed = prune_logs(directory, older_than_days=older_than_days,
                        keep_per_name=keep_per_name,
                        include_evidence=include_evidence, apply=apply)
    after = sum(p.stat().st_size for p in directory.glob("*")
                if p.is_file())
    freed = (before - after) / (1024 * 1024)

    print(f"log directory     : {directory}")
    print(f"files to delete   : {len(doomed)}")
    for path in doomed[:40]:
        try:
            size = path.stat().st_size / (1024 * 1024)
        except OSError:
            size = 0.0
        print(f"    {path.name:60} {size:8.1f} MB")
    if len(doomed) > 40:
        print(f"    ... and {len(doomed) - 40} more")
    print(f"space freed       : {freed:.1f} MB")
    if not apply:
        print("(nothing was deleted -- pass --apply to do it)")
    return doomed


def prune_main(argv: list[str] | None = None) -> int:
    """The command line of the cleanup tool."""
    ap = argparse.ArgumentParser(
        description="Get rid of the logs that are not needed any more.")
    ap.add_argument("--directory", default=str(LOG_DIR),
                    help="the log directory (default: logs/)")
    ap.add_argument("--older-than-days", type=int, default=14,
                    help="delete console logs older than this (default: 14)")
    ap.add_argument("--keep-per-name", type=int, default=3,
                    help="keep this many console logs per script name "
                         "(default: 3)")
    ap.add_argument("--include-evidence", action="store_true",
                    help="also delete the run logs of FINISHED runs "
                         "(off by default: they are the project's evidence)")
    ap.add_argument("--apply", action="store_true",
                    help="actually delete (without it, nothing is deleted)")
    args = ap.parse_args(argv)
    prune_report(args.directory, older_than_days=args.older_than_days,
                 keep_per_name=args.keep_per_name,
                 include_evidence=args.include_evidence, apply=args.apply)
    return 0


if __name__ == "__main__":
    # `python -m clebran.run_log` prunes the logs; it is the same tool
    # as scripts/prune_logs.py, reachable from either side.
    raise SystemExit(run_with_log("prune_logs", prune_main))
