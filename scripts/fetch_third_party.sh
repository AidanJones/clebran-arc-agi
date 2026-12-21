#!/usr/bin/env bash
# Fetch external dependencies (not committed; vendored DSL lives in clebran/dsl/_vendor)

# Everything this script prints also goes to a timestamped file under
# logs/ (git-ignored; scripts/prune_logs.py removes the old ones).
. "$(dirname "$0")/_common.sh"
start_log "fetch_third_party"

git clone --depth 1 https://github.com/michaelhodel/arc-dsl third_party/arc-dsl
git clone --depth 1 https://github.com/fchollet/ARC-AGI third_party/ARC-AGI
