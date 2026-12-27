<#
.SYNOPSIS
  Stop all running Tidox companion instances (yt_resolver.py + stream_sender.py,
  including the ffmpeg child spawned by the sender).

.EXAMPLE
  .\stop.ps1
  .\stop.bat
#>
[CmdletBinding()]
param(
    [int]$ResolverPort = 8765,
    [switch]$Quiet
)

$ErrorActionPreference = 'Continue'
$Root     = $PSScriptRoot
$ServerDir = Join-Path $Root 'companion-server'
$LogsDir   = Join-Path $Root 'logs'

function Write-Note([string]$Msg) {
    if (-not $Quiet) { Write-Host $Msg }
}

$pattern = 'companion-server[\\/]+(stream_sender|yt_resolver)\.py'

# --- collect target PIDs -------------------------------------------------
$targets = @{}   # pid -> name

# 1) pidfiles written by start.ps1
if (Test-Path $LogsDir) {
    Get-ChildItem (Join-Path $LogsDir '*.pid') -ErrorAction SilentlyContinue | ForEach-Object {
        $pidText = (Get-Content $_.FullName -Raw -ErrorAction SilentlyContinue).Trim()
        $n = 0
        if ([int]::TryParse($pidText, [ref]$n) -and $n -gt 0) {
            $p = Get-Process -Id $n -ErrorAction SilentlyContinue
            if ($p) { $targets[$n] = $p.ProcessName }
        }
        Remove-Item $_.FullName -Force -ErrorAction SilentlyContinue
    }
}

# 2) anything whose command line runs our two scripts (python, cmd wrappers, ...)
$all = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue
foreach ($proc in $all) {
    if ($proc.ProcessId -eq $PID) { continue }
    if ($proc.CommandLine -and $proc.CommandLine -match $pattern) {
        $targets[[int]$proc.ProcessId] = $proc.Name
    }
}

# 3) ffmpeg children of a sender python (orphaned if python was hard-killed)
$senderPids = @($all | Where-Object {
    $_.Name -match 'python' -and $_.CommandLine -match 'stream_sender\.py'
} | ForEach-Object { [int]$_.ProcessId })
foreach ($proc in $all) {
    if ($proc.Name -eq 'ffmpeg.exe' -and $senderPids -contains [int]$proc.ParentProcessId) {
        $targets[[int]$proc.ProcessId] = $proc.Name
    }
}

# 4) whatever is still listening on the resolver port
Get-NetTCPConnection -LocalPort $ResolverPort -State Listen -ErrorAction SilentlyContinue |
    ForEach-Object {
        $p = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
        if ($p) { $targets[[int]$_.OwningProcess] = $p.ProcessName }
    }

if ($targets.Count -eq 0) {
    Write-Note 'Nothing running (no yt_resolver / stream_sender instances found).'
    return
}

# --- kill: ffmpeg first, then python, then wrappers ----------------------
$killOrder = @($targets.GetEnumerator() | Sort-Object @{ Expression = {
    switch -Wildcard ($_.Value) {
        'ffmpeg*' { 0 }
        'python*' { 1 }
        default   { 2 }
    }
}})

foreach ($t in $killOrder) {
    Write-Note ("Stopping {0} (PID {1}) ..." -f $t.Value, $t.Key)
    Stop-Process -Id $t.Key -Force -ErrorAction SilentlyContinue
}

# --- confirm dead ---------------------------------------------------------
$deadline = (Get-Date).AddSeconds(5)
do {
    Start-Sleep -Milliseconds 250
    $alive = @($killOrder | Where-Object { Get-Process -Id $_.Key -ErrorAction SilentlyContinue })
} while ($alive.Count -gt 0 -and (Get-Date) -lt $deadline)

if ($alive.Count -gt 0) {
    Write-Warning ("Still alive: " + (($alive | ForEach-Object { "$($_.Value) ($($_.Key))" }) -join ', '))
    exit 1
}
Write-Note 'All Tidox companion instances stopped.'
