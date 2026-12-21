"""Does gc.collect() reclaim the memory a run accumulates?

The sweep's memory growth is ~86 MB/s during an epoch on the 400-task
eval split (measured: 1.08 GB -> 16.4 GB over ~3 epochs), while the
live state stays bounded (~1 GB: the fitness cache is capped at 300k
entries, the populations at 40k individuals, the swept sets at a few
thousand). That signature is either uncollected reference cycles (the
collector would reclaim them) or allocator fragmentation (it would not).

This script resumes a copy of a real run's checkpoint and, at every
epoch boundary, reports the RSS before and after an explicit collect.
It never touches the real run's checkpoint or log.

Usage:
    uv run python scripts/diag_gc_reclaim.py <run_name> <seed> <stop_epoch>
"""
from __future__ import annotations

import gc
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from clebran.baselines import b0, common  # noqa: E402
from _run_log import run_with_log

LOG_DIR = Path("logs")


def _copy_checkpoint(src_run: str, dst_run: str) -> None:
    src = LOG_DIR / f"{src_run}.ckpt.pkl"
    dst = LOG_DIR / f"{dst_run}.ckpt.pkl"
    if not src.exists():
        raise SystemExit(f"no checkpoint at {src}")
    shutil.copyfile(src, dst)
    side = LOG_DIR / f"{src_run}.ckpt.json"
    if side.exists():
        shutil.copyfile(side, LOG_DIR / f"{dst_run}.ckpt.json")
    print(f"copied {src} -> {dst} ({dst.stat().st_size / 1e6:.1f} MB)")


def main() -> int:
    src_run = sys.argv[1] if len(sys.argv) > 1 else "eval_split_b0_13m_seed3"
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    stop_epoch = int(sys.argv[3]) if len(sys.argv) > 3 else 63
    use_gc = "nogc" not in sys.argv[4:]
    dst_run = f"diag_gc_{src_run}"
    _copy_checkpoint(src_run, dst_run)

    os.environ["CLEBRAN_STOP_AFTER_EPOCH"] = str(stop_epoch)
    os.environ.pop("CLEBRAN_STOP_AFTER_EVALS", None)
    os.environ.pop("CLEBRAN_MAX_RSS_MB", None)

    original = common.chunk_stop_requested

    def probe(epoch: int, evaluations: int):
        rss_before = common.current_rss_mb() or 0.0
        freed = gc.collect() if use_gc else 0
        rss_after = common.current_rss_mb() or 0.0
        print(f"epoch {epoch:>4d} evals={evaluations:>10d}  "
              f"RSS {rss_before:8.0f} MB -> {rss_after:8.0f} MB "
              f"({'after gc' if use_gc else 'no gc'}; collect freed "
              f"{freed} objects)",
              flush=True)
        return original(epoch, evaluations)

    # b0 imported the helper by name, so patch it there.
    b0.chunk_stop_requested = probe

    summary = b0.run_b0(seed=seed, budget=13_000_000, run_name=dst_run)
    print(f"stopped_early={summary.get('stopped_early')} "
          f"evals={summary.get('evals')}")
    return 0


if __name__ == "__main__":
    def _main():
        raise SystemExit(main())
    raise SystemExit(run_with_log("diag_gc_reclaim", _main))
