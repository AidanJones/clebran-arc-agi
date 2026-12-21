# B5D-NM aggressive (lower threshold, no hash check) 1M pilot — 5 seeds in series.
# Everything this script prints also goes to a timestamped file under
# logs/ (git-ignored; scripts/prune_logs.py removes the old ones).
. (Join-Path $PSScriptRoot "_common.ps1")
Start-RunLog -Name "run_b5d_nm_aggr_1m" -ScriptPath $PSCommandPath -Arguments $PSBoundParameters

$ErrorActionPreference = 'Stop'
Set-Location "C:\Users\aidan\repos\clebran-arc-agi"

$seeds = @(1, 2, 3, 4, 5)
$budget = 1000000
$results = @()

foreach ($seed in $seeds) {
  $now = Get-Date -Format "HH:mm:ss"
  Write-Host "[$now] === B5D-NM aggressive seed=$seed budget=$budget ==="
  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = "uv"
  $psi.Arguments = "run python -m clebran.baselines.b0 --arm B5D-NM --near-miss-min 0.2 --seed $seed --budget $budget"
  $psi.RedirectStandardError = $true
  $psi.RedirectStandardOutput = $true
  $psi.UseShellExecute = $false
  $psi.CreateNoWindow = $true
  $psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8"
  $p = [System.Diagnostics.Process]::Start($psi)
  $p.WaitForExit()
  $out = $p.StandardOutput.ReadToEnd()
  $err = $p.StandardError.ReadToEnd()
  [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
  Write-Host $out
  if ($err) { Write-Host "STDERR: $err" }
  $results += $out
}

Write-Host ""
Write-Host "=== B5D-NM aggressive 1M pilot summary ==="
foreach ($r in $results) { Write-Host $r }
