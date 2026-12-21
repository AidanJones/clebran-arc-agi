"""Shared machinery for baseline runners B0–B5.

Compute unit: candidate-evaluations, metered by Evaluator. Every arm gets
`budget` total evaluations; the §8.1-stage-3 audit checks the arms landed
within ±1% of each other.

Resume support (`Checkpoint`): every runner that wants to be resumable
writes one ``logs/<run_name>.ckpt.pkl`` per epoch with a pickle of the
full mutable state (Lineage, Evaluator, scheduler RNG, epoch counter).
On startup, the runner tries to load a matching checkpoint; if found,
it restores the state and continues from the next epoch. If the
checkpoint is missing, stale (different arm/seed/budget/version), or
corrupt, the runner starts clean. Pass ``--fresh`` to skip the load and
overwrite any existing checkpoint.
"""
from __future__ import annotations

import json
import os
import pickle
import time
from pathlib import Path

from ..data.loader import Task, load_task, REPO_ROOT
from ..dsl.interpreter import guard_stats
from ..dsl.registry import PRIMITIVES
from ..dsl.solver_parse import parse_all_solvers
from ..subset import load_subset, active_subset_path, active_subset_split, SUBSET_PATH

LOG_DIR = REPO_ROOT / "logs"


def guard_refusals() -> dict[str, int]:
    """How many candidates the interpreter's guards have refused, by reason.

    A refused candidate is an ordinary outcome -- it scores zero -- so
    without this counter a run cannot tell a healthy search from one
    that is grinding against a size limit. The counts ride along on
    every log record (see ``RunLog.write``), which makes the audit trail
    show both the total and, by differencing consecutive records, the
    refusals of any single epoch.
    """
    return guard_stats()

# Checkpoint schema version. Bump if Lineage / Evaluator / random.Random
# serialization changes incompatibly. The ``load`` method refuses any
# checkpoint whose version doesn't match, forcing a clean restart.
CHECKPOINT_VERSION = 1


def run_prefix() -> str:
    """Log-name prefix identifying the active subset, so runs on different
    subsets don't overwrite each other's logs. Empty for the default
    stage-1 subset; e.g. 'frontier_' otherwise."""
    p = active_subset_path()
    if p == SUBSET_PATH:
        return ""
    return p.stem.replace("_subset", "") + "_"


def subset_tasks() -> dict[str, Task]:
    """The active subset's tasks, loaded from the split they belong to.

    Training-split subsets are the default; the eval-split manifest
    (roadmap B1) points at ARC-AGI's ``evaluation`` directory.
    """
    split = active_subset_split()
    return {row["task_id"]: load_task(split, row["task_id"])
            for row in load_subset()}


def subset_size() -> int:
    """Number of tasks in the active subset.

    Cheap (reads the manifest only) — used by the CLI drivers to report
    "solved N/<total>" without hard-coding the 30-task stage-1 size.
    """
    return len(load_subset())


def subset_pool() -> list[str]:
    """Primitive pool for the active subset.

    For a training-split subset this is the union of primitives used by
    the subset tasks' reference solvers, which guarantees every subset
    task is solvable within the pool. The evaluation split has no
    reference solvers (Hodel's solvers.py covers the 400 training tasks
    only), so there is no solver-derived pool to build: we use the full
    primitive registry instead. That cannot handicap an unseen task by
    withholding a primitive it needs, at the cost of a larger depth-1/2
    enumeration per task — a documented protocol difference between the
    training-split and eval-split runs.
    """
    if active_subset_split() != "training":
        return sorted(PRIMITIVES)
    progs = parse_all_solvers()
    pool: set[str] = set()
    for row in load_subset():
        pool |= progs[row["task_id"]].primitives_used()
    return sorted(pool)


class RunLog:
    """Append-only JSONL audit log for a runner.

    By default the log is truncated on open (fresh run). When ``resume``
    is True, the log is opened in append mode and the existing events
    are preserved; the caller is expected to follow up with a
    ``{"event": "resume", ...}`` record so the audit trail shows where
    the run was picked up from.
    """

    def __init__(self, run_name: str, *, resume: bool = False):
        LOG_DIR.mkdir(exist_ok=True)
        self.path = LOG_DIR / f"{run_name}.jsonl"
        mode = "a" if resume else "w"
        self._fh = self.path.open(mode)
        self.t0 = time.time()

    def write(self, record: dict) -> None:
        # Every record carries the guard refusal counts, so the log shows
        # not only what the run found but what it had to throw away.
        #
        # The summary and chunk_end records are EXEMPT: they are the
        # run's contract, and a chunked run has to reproduce an
        # uninterrupted run's summary field for field. The per-reason
        # breakdown is per process, so it cannot be the same across a
        # chunk boundary; the run's TOTAL refusal count is carried by the
        # evaluator (and therefore by the checkpoint) and is in the
        # summary instead.
        if record.get("event") not in ("summary", "chunk_end"):
            record["guard_refusals"] = guard_refusals()
        record["t"] = round(time.time() - self.t0, 2)
        self._fh.write(json.dumps(record) + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()


def default_checkpoint_every() -> int:
    """How often (in epochs) the checkpoint should be written.

    The checkpoint pickles the whole lineage, so its size scales with the
    number of tasks in the active subset (~1 MB per task: ~33 MB for a
    30-task subset, ~450 MB for the 400-task eval split). One write per
    20 tasks keeps the I/O volume of a long run roughly constant across
    subset sizes instead of scaling with the square of the task count,
    while a crash still loses only a few percent of the run.
    """
    return max(1, len(load_subset()) // 20)


# ---------------------------------------------------------------------------
# Bounded-memory chunking.
#
# A long run accumulates allocator memory that is never returned to the OS.
# On the 400-task eval split we measured ~3-7 GB/hour of unreturned memory
# per process; left alone, a multi-hour run reached 22.7 GB RSS and pushed
# the machine into 44k pages/s of swap thrash, which stopped the sweep.
#
# The fix is to run each long job as a series of bounded chunks, each in a
# FRESH process: the runner stops at an epoch boundary, leaves a checkpoint,
# and the driver resumes it in a new process. The checkpoint round-trip is
# exact (tests/smoke_resume_all.py asserts a resumed run reproduces the
# uninterrupted summary exactly), so chunking changes how a run is
# scheduled, not what it finds.
#
# Three environment variables control it:
#
#   CLEBRAN_STOP_AFTER_EPOCH  stop at this absolute epoch
#   CLEBRAN_STOP_AFTER_EVALS  stop at the first epoch boundary at/after
#                              this many cumulative evaluations
#   CLEBRAN_MAX_RSS_MB        stop at the first epoch boundary where the
#                              process is using more than this much RAM
#
# The evaluation limit is a guess about how long a chunk can safely run; the
# RSS cap is the guarantee. Whichever fires first ends the chunk.
# ---------------------------------------------------------------------------

STOP_EPOCH_ENV = "CLEBRAN_STOP_AFTER_EPOCH"
STOP_EVALS_ENV = "CLEBRAN_STOP_AFTER_EVALS"
MAX_RSS_ENV = "CLEBRAN_MAX_RSS_MB"
STOPPED_EARLY = "stopped_early"
CHUNK_END = "chunk_end"


def _int_env(name: str) -> int | None:
    """Read a positive integer from the environment, or None."""
    raw = os.environ.get(name)
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError:
        return None
    return value if value > 0 else None


def stop_epoch_limit() -> int | None:
    """Absolute epoch at which the runner should stop and hand back."""
    return _int_env(STOP_EPOCH_ENV)


def stop_eval_limit() -> int | None:
    """Cumulative-evaluation count at which the runner should stop."""
    return _int_env(STOP_EVALS_ENV)


def max_rss_mb() -> int | None:
    """Resident-set ceiling (MB) at which the runner should stop."""
    return _int_env(MAX_RSS_ENV)


def current_rss_mb() -> float | None:
    """This process's resident set size in MB, or None if unavailable."""
    if os.name == "nt":
        return _windows_rss_mb()
    try:
        with open("/proc/self/statm", "r", encoding="ascii") as fh:
            fields = fh.read().split()
        return int(fields[1]) * os.sysconf("SC_PAGE_SIZE") / (1024 * 1024)
    except (OSError, IndexError, ValueError):
        return None


def _windows_rss_mb() -> float | None:
    """Windows resident set size via GetProcessMemoryInfo (psapi/kernel32)."""
    try:
        import ctypes
        from ctypes import wintypes
    except ImportError:  # pragma: no cover - non-Windows path
        return None

    class _Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    counters = _Counters()
    counters.cb = ctypes.sizeof(counters)
    handle = ctypes.windll.kernel32.GetCurrentProcess()
    for dll in ("kernel32", "psapi"):
        try:
            get_info = getattr(ctypes.windll, dll).GetProcessMemoryInfo
        except AttributeError:
            continue
        get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Counters),
                             wintypes.DWORD]
        get_info.restype = wintypes.BOOL
        if get_info(handle, ctypes.byref(counters), counters.cb):
            return counters.WorkingSetSize / (1024 * 1024)
    return None


def chunk_stop_requested(epoch: int, evaluations: int) -> tuple[bool, str | None]:
    """Should the runner stop at this epoch boundary?

    Returns ``(stop, reason)``. The reason is recorded in the run log so a
    chunked sweep can be audited after the fact.
    """
    limit = stop_epoch_limit()
    if limit is not None and epoch >= limit:
        return True, "epoch_limit"
    eval_limit = stop_eval_limit()
    if eval_limit is not None and evaluations >= eval_limit:
        return True, "eval_limit"
    cap = max_rss_mb()
    if cap is not None:
        rss = current_rss_mb()
        if rss is not None and rss > cap:
            return True, "rss_cap"
    return False, None


def finish_run(log, summary: dict, ckpt, stopped_early: bool,
               stop_reason: str | None = None) -> dict:
    """Write the end-of-run record and decide what happens to the checkpoint.

    A finished run writes a ``summary`` event and clears its checkpoint.
    A chunk boundary writes a ``chunk_end`` event instead and KEEPS the
    checkpoint, so the log keeps its invariant - a ``summary`` event means
    the run finished - and the recovery tooling classifies the run as
    resumable without needing to know that chunking exists.

    The caller closes the log afterwards (one runner writes one more event
    after this point).
    """
    record = dict(summary)
    if stopped_early:
        record["event"] = CHUNK_END
        record[STOPPED_EARLY] = True
        if stop_reason:
            record["stop_reason"] = stop_reason
        log.write(record)
        return record
    record["event"] = "summary"
    log.write(record)
    ckpt.clear()
    return record


class Checkpoint:
    """Per-epoch checkpoint for resumable long-running arms.

    Lifecycle:

    * Instantiate at the top of ``run_single`` with the run's identity
      (arm, seed, budget) and ``run_name``.
    * Call ``load()`` to attempt restore. Returns the loaded state dict
      on success or ``None`` if there is no usable checkpoint.
    * After each epoch's JSONL ``epoch`` event, call ``save()`` with
      the current mutable state. The write is atomic (temp file +
      rename) so a SIGKILL mid-write can never produce a half-written
      checkpoint that loads as garbage.
    * After the final ``summary`` event, call ``clear()`` to remove the
      checkpoint (a successful run should not leave a stale checkpoint
      that the next run accidentally loads).

    The state dict has the shape::

        {
            "version": 1,
            "arm": "B5A2",
            "seed": 4,
            "budget": 1000000,
            "variant": "",
            "epoch": 57,
            "evaluations": 371776,
            "lineage": <Lineage instance>,
            "evaluator": <Evaluator instance>,
            "sched_rng_state": random.Random.getstate() tuple,
            ... <arm-specific extras, if any>
        }

    Stale-checkpoint rules: ``load`` refuses if ``version`` doesn't
    match, or if ``arm``/``seed``/``budget``/``variant`` don't match
    the caller's identity, or if the file is corrupt (pickle.load
    raises). In every refusal case the runner falls back to a clean
    restart and silently overwrites the stale checkpoint on the next
    ``save``.

    ``variant`` exists because several arms share one ``arm`` name
    across different configurations (e.g. ``b0.run_single`` serves
    B0 / B5 / B5N / B5D / B5D-NM, and B5D-NM alone has two variants
    that differ only by ``dream_near_miss_aggressive``). Without it, a
    checkpoint from one configuration could be silently loaded by
    another and the run would no longer be reproducible. The caller
    is responsible for putting every config knob that changes the
    trajectory into the variant string.

    ``every_epochs`` throttles how often the checkpoint is written. The
    pickle holds every task's population, so its size scales with the
    subset: ~1 MB per task, i.e. ~450 MB for the 400-task eval split.
    Writing that every epoch would mean tens of TB of I/O over a
    long run. The default scales the interval with the subset size
    (one write per 20 tasks, so one per epoch for the usual 30-task
    subsets and every 20 epochs on the eval split), which keeps a
    crash's loss window at a few percent of the run.
    """

    def __init__(self, run_name: str, arm: str, seed: int, budget: int,
                 variant: str = "", every_epochs: int | None = None):
        self.run_name = run_name
        self.path = LOG_DIR / f"{run_name}.ckpt.pkl"
        self.header_path = LOG_DIR / f"{run_name}.ckpt.json"
        self.arm = arm
        self.seed = seed
        self.budget = budget
        self.variant = variant
        self.every_epochs = (every_epochs if every_epochs is not None
                             else default_checkpoint_every())

    def load(self) -> dict | None:
        if not self.path.exists():
            return None
        try:
            with open(self.path, "rb") as f:
                state = pickle.load(f)
        except Exception:
            # Corrupt or class-schema-incompatible pickle. Drop it
            # silently — the runner is about to overwrite it anyway.
            return None
        if not isinstance(state, dict):
            return None
        if state.get("version") != CHECKPOINT_VERSION:
            return None
        if state.get("arm") != self.arm:
            return None
        if state.get("seed") != self.seed:
            return None
        if state.get("budget") != self.budget:
            return None
        if state.get("variant", "") != self.variant:
            return None
        return state

    def save(
        self,
        *,
        lineage,
        evaluator,
        sched_rng,
        epoch: int,
        extra: dict | None = None,
        force: bool = False,
    ) -> None:
        # Throttled cadence: only write on the due epochs. The previous
        # checkpoint stays valid, so a crash loses at most
        # ``every_epochs`` epochs of work.
        #
        # ``force`` bypasses the throttle. The chunked runner uses it at a
        # chunk boundary: the state it hands back has to be on disk, even
        # when the cadence would have skipped this epoch.
        if (not force and self.every_epochs > 1
                and epoch % self.every_epochs != 0):
            return
        state = {
            "version": CHECKPOINT_VERSION,
            "arm": self.arm,
            "seed": self.seed,
            "budget": self.budget,
            "variant": self.variant,
            "epoch": epoch,
            "evaluations": evaluator.evaluations,
            "lineage": lineage,
            "evaluator": evaluator,
            "sched_rng_state": sched_rng.getstate(),
        }
        if extra:
            state.update(extra)
        # Atomic write: write to temp file, then rename. SIGKILL
        # mid-write leaves the previous (or no) checkpoint intact
        # rather than a half-written file that fails to unpickle.
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        try:
            with open(tmp, "wb") as f:
                pickle.dump(state, f, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(tmp, self.path)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
        # Tiny sidecar next to the checkpoint. It lets the recovery
        # tooling list what was in flight after a crash without
        # unpickling every checkpoint (which can be hundreds of MB).
        try:
            self.header_path.write_text(json.dumps({
                "run_name": self.run_name,
                "arm": self.arm,
                "seed": self.seed,
                "budget": self.budget,
                "variant": self.variant,
                "epoch": epoch,
                "evaluations": state["evaluations"],
                "every_epochs": self.every_epochs,
                "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }), encoding="utf-8")
        except OSError:
            pass

    def clear(self) -> None:
        """Remove the checkpoint after a successful run."""
        for p in (self.path, self.header_path):
            try:
                p.unlink()
            except FileNotFoundError:
                pass
