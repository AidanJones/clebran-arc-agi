"""Import the run-log helper from a script, wherever it is run from.

A script in ``scripts/`` can ``import clebran`` only if the repository
root is on ``sys.path`` -- which is true when the package is installed,
and false when it is not. This shim makes the helper importable either
way, so a script never has to care::

    from _run_log import run_with_log

    if __name__ == "__main__":
        raise SystemExit(run_with_log("my_script", main))
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clebran.run_log import (  # noqa: E402,F401
    LOG_DIR,
    log_path,
    logged_command,
    prune_logs,
    prune_main,
    prune_report,
    run_with_log,
    slug,
    start_logging,
    tee_to,
    timestamp,
)
