# Shared helpers for the PowerShell scripts in this directory.
#
# Every script that calls Start-RunLog gets its console output written to
# a timestamped file under logs/ as well as to the terminal. The files
# are git-ignored (see .gitignore) and scripts/prune_logs.py removes the
# old ones.
#
# Usage:
#
#     param(...)                        # the script's own parameters
#     . (Join-Path $PSScriptRoot "_common.ps1")
#     Start-RunLog -Name "my_script" -ScriptPath $PSCommandPath `
#         -Arguments $PSBoundParameters
#     ... the body of the script ...
#
# The call must come straight after the param() block: Start-RunLog
# re-runs the whole script with its output piped into the log file, so
# anything before the call would run twice.
#
# WHY A RE-RUN INSTEAD OF Start-Transcript
#   Start-Transcript is the obvious tool and it captures everything
#   PowerShell itself writes (Write-Host, Write-Output). It does NOT
#   capture the output of NATIVE commands in PowerShell 5.1 - and these
#   scripts are mostly a wrapper around `python -m clebran...`, so the
#   native output is exactly the output worth keeping. Re-running the
#   script with `6>&1 2>&1 | Tee-Object` captures both kinds, in order,
#   and still shows everything on the console.
#
# The re-run is guarded by $env:CLEBRAN_LOG_ACTIVE, so it happens once:
# the child sees the flag and simply carries on.

$script:RepoRoot = Split-Path -Parent $PSScriptRoot
$script:LogDir = if ($env:CLEBRAN_LOG_DIR) { $env:CLEBRAN_LOG_DIR } else { Join-Path $script:RepoRoot "logs" }

# A timestamped log path for a run, unique even within the same second.
# The naming matches clebran.run_log.log_path(): <name>_YYYYMMDD-HHMMSS.log
function Get-RunLogPath {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [string]$Suffix = "log"
    )
    New-Item -ItemType Directory -Force -Path $script:LogDir | Out-Null
    $safe = ($Name.Trim().ToLower() -replace '[^a-z0-9._-]+', '-') -replace '^-+', '' -replace '-+$', ''
    if (-not $safe) { $safe = "run" }
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $base = Join-Path $script:LogDir "${safe}_${stamp}"
    $candidate = "$base.$Suffix"
    $counter = 2
    while (Test-Path $candidate) {
        $candidate = "$base-$counter.$Suffix"
        $counter++
    }
    return $candidate
}

# Log this script's output to a timestamped file, then run it.
#
# The parent process re-runs the script with the output captured; the
# child (recognised by $env:CLEBRAN_LOG_ACTIVE) returns immediately and
# does the real work. The script therefore ends with the child's own
# exit code.
function Start-RunLog {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [string]$ScriptPath = $PSCommandPath,
        [hashtable]$Arguments = @{}
    )
    if ($env:CLEBRAN_LOG_ACTIVE -eq "1") { return $null }

    $log = Get-RunLogPath -Name $Name
    Write-Host "[log] $log"
    $header = "# $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $ScriptPath"
    # UTF-8 without a BOM. Tee-Object would write UTF-16 in
    # PowerShell 5.1, which the usual tools cannot grep.
    $writer = New-Object System.IO.StreamWriter(
        $log, $false, (New-Object System.Text.UTF8Encoding($false)))
    # AutoFlush so the log is readable while the run is still going.
    $writer.AutoFlush = $true
    $writer.WriteLine($header)

    $env:CLEBRAN_LOG_ACTIVE = "1"
    $previousPreference = $ErrorActionPreference
    # A failing child must not abort the parent before the log is
    # flushed - the child's error text is already in the log.
    $ErrorActionPreference = 'Continue'
    try {
        # 6>&1 captures Write-Host, 2>&1 captures stderr. Each line is
        # written to the file and passed on, so the console still shows
        # everything as it happens.
        & $ScriptPath @Arguments 6>&1 2>&1 | ForEach-Object {
            $writer.Write(($_ | Out-String -Width 4096))
            $_
        }
    } finally {
        $writer.Close()
        $ErrorActionPreference = $previousPreference
        $env:CLEBRAN_LOG_ACTIVE = $null
    }
    $code = $LASTEXITCODE
    if ($null -eq $code) { $code = 0 }
    Write-Host "[log] $log (exit=$code)"
    exit $code
}

# Run a native command with its output going to a timestamped log file.
# Usage: Invoke-LoggedProcess <name> <exe> [args...]
#
# Note: unlike Start-RunLog this does NOT show the output on the console
# while it runs - it is for commands whose output is read afterwards.
function Invoke-LoggedProcess {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$Executable,
        [string[]]$Arguments = @()
    )
    $log = Get-RunLogPath -Name $Name
    $err = "$log.err"
    Write-Host "[log] $log"
    $proc = Start-Process -FilePath $Executable -ArgumentList $Arguments `
        -RedirectStandardOutput $log -RedirectStandardError $err `
        -NoNewWindow -PassThru
    $proc.WaitForExit()
    if (Test-Path $err) {
        $content = Get-Content $err -Raw
        if ($content) { Add-Content -Path $log -Value $content }
        Remove-Item $err -Force
    }
    return $proc.ExitCode
}
