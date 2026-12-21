#!/usr/bin/env bash
# Shared helpers for the shell scripts in this directory.
#
# Every script that sources this file gets its console output written to
# a timestamped file under logs/ as well as to the terminal. The files
# are git-ignored (see .gitignore) and scripts/prune_logs.py removes the
# old ones.
#
# Usage:
#
#     . "$(dirname "$0")/_common.sh"
#     start_log my_script
#
# and, to run something else with its output logged:
#
#     run_logged my_script python scripts/other.py --flag
#
# BASH, NOT POSIX SH
#   start_log uses process substitution (`>(tee ...)`) and run_logged
#   reads PIPESTATUS, both of which are bash features. The scripts that
#   source this file therefore carry a `#!/usr/bin/env bash` shebang.

# The repository root, whatever directory the script was started from.
# BASH_SOURCE[0] is this file's own path, so the root is right even when
# the helper is sourced from somewhere other than a script.
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="${CLEBRAN_LOG_DIR:-$REPO_ROOT/logs}"
RUN_LOG_FILE=""

# A timestamped log path for a run, unique even within the same second.
# The naming matches clebran.run_log.log_path(): <name>_YYYYMMDD-HHMMSS.log
run_log_path() {
    _name="$1"
    _suffix="${2:-log}"
    mkdir -p "$LOG_DIR"
    _stamp="$(date +%Y%m%d-%H%M%S)"
    _base="$(echo "$_name" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9._-' '-' | sed -e 's/-\{2,\}/-/g' -e 's/^-//' -e 's/-$//')"
    [ -n "$_base" ] || _base="run"
    _candidate="$LOG_DIR/${_base}_${_stamp}.${_suffix}"
    _counter=2
    while [ -e "$_candidate" ]; do
        _candidate="$LOG_DIR/${_base}_${_stamp}-${_counter}.${_suffix}"
        _counter=$((_counter + 1))
    done
    echo "$_candidate"
}

# Start logging this script's output to a timestamped file.
start_log() {
    RUN_LOG_FILE="$(run_log_path "$1")"
    echo "[log] $RUN_LOG_FILE" >&2
    # A FIFO rather than `exec > >(tee ...)`: with a process
    # substitution bash forgets about the tee when the script exits,
    # so the last lines of the log can be lost. With a FIFO the tee is
    # a real background job the script can wait for, which makes the
    # log complete before the script returns.
    _fifo="$RUN_LOG_FILE.fifo"
    if ! mkfifo "$_fifo" 2>/dev/null; then
        echo "[log] could not create the log pipe; continuing without a log" >&2
        return 0
    fi
    tee -a "$RUN_LOG_FILE" <"$_fifo" &
    _LOG_TEE_PID=$!
    exec >"$_fifo" 2>&1
    trap '_finish_log' EXIT
}

# Flush the log completely when the script ends.
_finish_log() {
    exec 1>&- 2>&-
    wait "$_LOG_TEE_PID" 2>/dev/null
    rm -f "$_fifo"
}

# Run a command with its output going to a timestamped log file.
# Usage: run_logged <name> <command> [args...]
run_logged() {
    _name="$1"
    shift
    _candidate="$(run_log_path "$_name")"
    echo "[log] $_candidate" >&2
    "$@" 2>&1 | tee -a "$_candidate"
    return "${PIPESTATUS[0]}"
}
