<#
.SYNOPSIS
    Pick a clebran sweep back up after a crash or a reboot.

.DESCRIPTION
    The sweep driver is idempotent: it skips runs that finished and
    resumes the ones that left a checkpoint, so recovery is just
    "run the same command again". This script wraps that and can also
    register a Scheduled Task so the sweep picks itself up at every
    logon - handy on a laptop that reboots unexpectedly.

    Nothing is registered unless you pass -Register.

.PARAMETER Arms
    Arms to run, e.g. -Arms B0,B5,B5P.

.PARAMETER Seeds
    Seeds to run, e.g. -Seeds 1,2,3,4,5.

.PARAMETER Budget
    Candidate-evaluations per run.

.PARAMETER Parallel
    Number of seed workers to run concurrently.

.PARAMETER ChunkEvals
    Evaluations per bounded chunk (0 = no chunking). Each chunk runs in a
    fresh process so a long run cannot grow the machine's memory without
    bound. Default 1500000.

.PARAMETER MaxRssMb
    Stop a chunk whose process exceeds this resident size in MB (0 = no
    cap). This is the safety net on a small machine. Default 4096.

.PARAMETER Register
    Register (or update) a Scheduled Task that runs the sweep at logon.
    Without this flag the script just runs the sweep once, now.

.PARAMETER TaskName
    Name of the Scheduled Task (default clebran-sweep).

.EXAMPLE
    .\scripts\resume_sweep.ps1 -Arms B0,B5 -Seeds 1,2,3 -Budget 13000000

.EXAMPLE
    # pick the sweep up automatically at every logon
    .\scripts\resume_sweep.ps1 -Arms B0,B5 -Seeds 1,2,3 -Budget 13000000 -Register

.EXAMPLE
    # remove the logon task again
    Unregister-ScheduledTask -TaskName clebran-sweep -Confirm:$false
#>
param(
    [string[]]$Arms = @("B0", "B5"),
    [int[]]$Seeds = @(1, 2, 3),
    [int]$Budget = 13000000,
    [int]$Parallel = 1,
    [int]$ChunkEvals = 1500000,
    [int]$MaxRssMb = 4096,
    [switch]$Register,
    [string]$TaskName = "clebran-sweep"
)

# Everything this script prints also goes to a timestamped file under
# logs/ (git-ignored; scripts/prune_logs.py removes the old ones).
# It must come straight after the param() block: Start-RunLog re-runs
# the script with its output captured.
. (Join-Path $PSScriptRoot "_common.ps1")
Start-RunLog -Name "resume_sweep" -ScriptPath $PSCommandPath -Arguments $PSBoundParameters

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

$py = Join-Path $repo ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    throw "venv python not found at $py (run 'uv sync' first)"
}

$argList = @("-m", "clebran.baselines.sweep", "--arms") + $Arms `
    + @("--seeds") + ($Seeds | ForEach-Object { "$_" }) `
    + @("--budget", "$Budget", "--parallel", "$Parallel") `
    + @("--chunk-evals", "$ChunkEvals", "--max-rss-mb", "$MaxRssMb")

if ($Register) {
    $action = New-ScheduledTaskAction -Execute $py `
        -Argument ($argList -join " ") -WorkingDirectory $repo
    $trigger = New-ScheduledTaskTrigger -AtLogOn
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
        -Description "Resume the clebran sweep after a reboot" -Force | Out-Null
    Write-Host "registered scheduled task '$TaskName' (runs at every logon)"
    Write-Host "  command : $py $($argList -join ' ')"
    Write-Host "  remove  : Unregister-ScheduledTask -TaskName '$TaskName' -Confirm:`$false"
    Write-Host ""
    Write-Host "run it now with: .\scripts\resume_sweep.ps1 -Arms $($Arms -join ',') -Seeds $($Seeds -join ',') -Budget $Budget"
    return
}

$out = Get-RunLogPath -Name "sweep_resume" -Suffix "out"
Write-Host "[$(Get-Date -Format HH:mm:ss)] resuming sweep ($($Arms -join ',') seeds $($Seeds -join ',') @ $Budget)"
& $py @argList 2>&1 | Tee-Object -FilePath $out
$code = $LASTEXITCODE
Write-Host "[$(Get-Date -Format HH:mm:ss)] exit=$code -> $out"
exit $code
