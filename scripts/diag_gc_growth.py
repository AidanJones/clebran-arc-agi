"""Diagnostic: does the DSL interpreter leak reference cycles per evaluation?

Run from the repo root:
    .venv/Scripts/python.exe scripts/diag_gc_growth.py
"""
import ctypes
import gc
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clebran.baselines.common import subset_pool, subset_tasks
from clebran.fitness import Evaluator
from clebran.lineage import Lineage


class _ProcMemCounters(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def rss_mb() -> float:
    counters = _ProcMemCounters()
    counters.cb = ctypes.sizeof(_ProcMemCounters)
    get_current = ctypes.windll.kernel32.GetCurrentProcess
    get_current.restype = ctypes.c_void_p
    get_info = ctypes.windll.psapi.GetProcessMemoryInfo
    get_info.argtypes = [ctypes.c_void_p, ctypes.POINTER(_ProcMemCounters),
                         ctypes.c_ulong]
    get_info.restype = ctypes.c_bool
    if not get_info(get_current(), ctypes.byref(counters), counters.cb):
        raise OSError("GetProcessMemoryInfo failed")
    return counters.WorkingSetSize / (1024 * 1024)


def main() -> int:
    os.environ.setdefault("CLEBRAN_SUBSET", "eval_split")
    tasks = subset_tasks()
    pool = subset_pool()
    ev = Evaluator()
    tid = next(iter(tasks))
    task = tasks[tid]
    print(f"pool={len(pool)} primitives, {len(tasks)} eval tasks, task={tid}")

    lin = Lineage(lineage_id="diag", pool=pool, tasks={tid: task}, seed=1)
    prog = lin.ops_by_task[tid].enumerate_depth1()[0]
    print(f"program: {str(prog)[:90]}")

    n = 20000
    base = rss_mb()
    t0 = time.time()
    try:
        for _ in range(n):
            ev.evaluate_for_mode(prog, task)
    except Exception:
        traceback.print_exc()
        return 2
    dt = time.time() - t0
    after = rss_mb()
    freed = gc.collect()
    after_gc = rss_mb()
    print(f"{n} evaluations in {dt:.1f}s ({n / dt:.0f} evals/s)")
    print(f"RSS before     : {base:9.1f} MB")
    print(f"RSS after loop : {after:9.1f} MB   (+{after - base:.1f} MB)")
    print(f"RSS after gc   : {after_gc:9.1f} MB   (+{after_gc - base:.1f} MB)")
    print(f"gc.collect() freed {freed} objects")
    print(f"-> {(after - base) / n * 1000:.2f} KB retained per evaluation "
          f"before GC")
    print(f"-> projected at 13M evals: "
          f"{(after - base) / n * 13_000_000 / 1024:.1f} GB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
