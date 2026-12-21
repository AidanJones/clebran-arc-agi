"""Get rid of the logs that are not needed any more.

``logs/`` holds three kinds of file, and they are not equally precious:

* **console logs** (``.log``, ``.out``, ``.err``) -- the output of a
  run. Once a newer run of the same thing has superseded them they are
  clutter. They are pruned by age, keeping the newest few of each name;
* **checkpoints** (``.ckpt.pkl``, ``.ckpt.json``) -- the resumable state
  of a run. A run that has already finished will never resume, so its
  checkpoint is dead weight -- and it is the largest file in the
  directory by far (450 MB for one eval-split run);
* **evidence** (``.jsonl``, ``plan_*.json``) -- what a run actually
  found. These are the frozen artefacts of the project. They are never
  pruned unless ``--include-evidence`` is passed, and even then only for
  runs whose log already carries a summary.

Nothing is deleted unless ``--apply`` is given: the default is to report
what would go, so a cleanup is never a surprise.

The implementation lives in ``clebran.run_log`` so that the package
side (``python -m clebran.run_log``) and this script cannot drift
apart. Run it with::

    python scripts/prune_logs.py                 # report
    python scripts/prune_logs.py --apply         # report and delete
    python scripts/prune_logs.py --older-than-days 30 --apply
    python scripts/prune_logs.py --include-evidence --apply
"""
from __future__ import annotations

from _run_log import prune_main, run_with_log

if __name__ == "__main__":
    raise SystemExit(run_with_log("prune_logs", prune_main))
