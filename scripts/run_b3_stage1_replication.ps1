# Roadmap B3 - replicate paper 1's eight-arm ranking on the stage-1 subset.
#
# WHY THIS EXISTS
#   Paper 1's headline ranking (B5 2.65 > B0 2.25 > B7 1.85 > B6 1.80 >
#   B9 1.65 > B8 = B2 1.60 > B1 1.45; B5 - B6 = +0.85, ~2.2 se) was measured
#   on the FRONTIER subset (25 D2 + 5 D3, no free closure). Papers 3/4/5 ran
#   on STAGE-1 (10 D1 + 15 D2 + 5 D3, ~30% free closure) while their text
#   says "frontier" (STATUS.md section M). This script re-runs the same eight
#   arms, same budget, same seeds, on stage-1 - closing the provenance gap
#   empirically instead of by relabelling.
#   Design: subset-robustness-spec.md section R1.
#
# WHY A DUPLICATED SUBSET MANIFEST
#   stage-1 is the DEFAULT subset, so run_prefix() returns "" and the logs
#   would be named b5_4m_seed<N>.jsonl - which would OVERWRITE the frozen
#   stage-1 B5-4M baseline (logs/b5_4m_seed1..15.jsonl). Those 15 logs define
#   the hard15 subset and are the matched-compute reference for the #3
#   task-subset specialisation experiment. Overwriting them would destroy
#   frozen evidence.
#   So this uses data/stage1_replication_subset.json - a byte-identical copy
#   of data/stage1_subset.json under a distinct name - which gives the logs
#   their own "stage1_replication_" prefix. Same 30 tasks, same 69-primitive
#   pool, no collision. Verified by scripts/subset_provenance_audit.py.
#
# ARMS   B0 B1 B2 B6 B7 B8 B9 B5  (the full paper-1 table, unchanged)
# BUDGET 4M candidate-evaluations per run, 20 seeds, paired by seed
# COST   ~160 runs x ~25 min = ~66 h sequential, ~2 days with 4 workers
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\run_b3_stage1_replication.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\run_b3_stage1_replication.ps1 -Parallel 2
param(
  # Wait for this process to exit before starting (the eval-split sweep).
  # 0 = start immediately.
  [int]$WaitForPid = 25404,
  [int]$Parallel = 4
)

# Everything this script prints also goes to a timestamped file under
# logs/ (git-ignored; scripts/prune_logs.py removes the old ones).
# It must come straight after the param() block: Start-RunLog re-runs
# the script with its output captured.
. (Join-Path $PSScriptRoot "_common.ps1")
Start-RunLog -Name "run_b3_stage1_replication" -ScriptPath $PSCommandPath -Arguments $PSBoundParameters

$ErrorActionPreference = 'Stop'
Set-Location "C:\Users\aidan\repos\clebran-arc-agi"

$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

function Log([string]$msg) {
  $now = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
  Write-Host "[$now] $msg"
}

Log "=== B3: stage-1 replication of the paper-1 eight-arm ranking ==="

if ($WaitForPid -gt 0) {
  while (Get-Process -Id $WaitForPid -ErrorAction SilentlyContinue) {
    Start-Sleep -Seconds 60
  }
  Log "eval-split sweep (pid $WaitForPid) has exited; recording its final state"
}

# Record the eval-split sweep's final state alongside this experiment.
Log "writing the eval-split sweep's final status to logs\b3_preflight_eval_status.txt"
& $py -m clebran.baselines.recover status --plan logs\plan_b0_b5_13m.json 2>&1 |
  Out-File -FilePath logs\b3_preflight_eval_status.txt -Encoding utf8

# The subset must be set for EVERY process in the sweep, including the chunk
# children the driver spawns. Without it the children inherit the default
# stage-1 subset and write logs under the default (colliding) names.
$env:CLEBRAN_SUBSET = "stage1_replication_subset"
Log "CLEBRAN_SUBSET = $env:CLEBRAN_SUBSET  (30 tasks, 69-primitive pool)"

$seeds = @(1..20 | ForEach-Object { [string]$_ })
$sweepArgs = @(
  "-m", "clebran.baselines.sweep",
  "--arms", "B0", "B1", "B2", "B6", "B7", "B8", "B9", "B5",
  "--seeds") + $seeds + @(
  "--budget", "4000000",
  "--pop", "100",
  "--lineages", "3",
  "--parallel", "$Parallel",
  "--chunk-evals", "1500000",
  "--max-rss-mb", "2500",
  "--plan", "logs\plan_b3_stage1_4m.json"
)

Log "launching: 8 arms x 20 seeds x 4M evals, $Parallel workers"
Log "plan file: logs\plan_b3_stage1_4m.json"

& $py @sweepArgs 2>&1 | Tee-Object -FilePath (Get-RunLogPath -Name "b3_stage1_sweep" -Suffix "out")

Log "=== B3 sweep finished ==="
Log "results: logs\stage1_replication_*_4m_seed*.jsonl"
Log "next: python -m clebran.metrics.cost --subset stage1_replication_subset"
