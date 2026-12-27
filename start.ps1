<#
.SYNOPSIS
  Start the Tidox companion services:
    * yt_resolver.py   - YouTube resolver HTTP server  (default :8765)
    * stream_sender.py - PC screen -> phone UDP stream (default :5000, spawns ffmpeg)

  Any already-running instances are stopped first, so this is also a
  clean restart. Logs/PIDs land in .\logs\ (resolver.log, sender.log, *.pid).

.EXAMPLE
  .\start.ps1 -PhoneIp 192.168.137.105              # both services, 60 fps native
  .\start.ps1 -PhoneIp 192.168.1.50 -Width 1536 -Height 864 -Fps 60   # scaled 864p60
  .\start.ps1                                       # prompts for the phone IP
  .\start.ps1 -NoStream                             # resolver only
  .\start.ps1 -NoResolver -PhoneIp 192.168.1.50     # screen streaming only
  .\start.bat 192.168.1.50                          # double-clickable equivalent

  Phone side: in Tidox open the URL dialog and enter the stream URL
  printed by this script / sender.log, and set
  Settings -> YouTube resolver URL = http://<this-pc-lan-ip>:8765
#>
[CmdletBinding()]
param(
    [string]$PhoneIp,
    [int]$Fps = 60,
    [int]$Bitrate = 12,                 # Mbps
    [int]$Width = 0,                    # 0 = sender default (native desktop size)
    [int]$Height = 0,
    [ValidateSet('auto', 'nvenc', 'x264')][string]$Encoder = 'auto',
    [int]$Port = 8765,                  # resolver HTTP port
    [int]$StreamPort = 5000,            # sender UDP port
    [string]$Cookies,                   # optional yt-dlp cookies.txt
    [switch]$NoResolver,
    [switch]$NoStream
)

$ErrorActionPreference = 'Stop'
$Root      = $PSScriptRoot
$ServerDir = Join-Path $Root 'companion-server'
$LogsDir   = Join-Path $Root 'logs'
New-Item -ItemType Directory -Force -Path $LogsDir | Out-Null

# --- 0. stop anything already running (clean restart) ---------------------
& (Join-Path $Root 'stop.ps1') -ResolverPort $Port
Start-Sleep -Milliseconds 300

# --- 1. python ------------------------------------------------------------
$python = $null
foreach ($candidate in @('python', 'py')) {
    $cmd = Get-Command $candidate -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $cmd) { continue }
    $ver = & $cmd.Source --version 2>&1
    if ($ver -match '^Python ') { $python = $cmd.Source; break }  # skip WindowsApps stub
}
if (-not $python) { throw 'python not found. Install Python 3.11+ (https://www.python.org) and re-run.' }
Write-Host "python : $python ($(& $python --version 2>&1))"

# --- 2. ffmpeg (only needed for the screen streamer) ----------------------
if (-not $NoStream) {
    if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
        throw 'ffmpeg not found on PATH. Install e.g.: winget install yt-dlp.FFmpeg'
    }
}

# --- 3. yt-dlp (resolver) ---------------------------------------------------
if (-not $NoResolver) {
    & $python -c 'import yt_dlp' 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'yt-dlp missing - installing...'
        & $python -m pip install yt-dlp
        if ($LASTEXITCODE -ne 0) { Write-Warning 'yt-dlp install failed; resolver will start but /resolve will 502 until fixed.' }
    }
}

# --- helper: launch a script detached, log to .\logs\ ----------------------
function Start-Companion([string]$ScriptName, [string[]]$ExtraArgs, [string]$LogBase) {
    $scriptPath = Join-Path $ServerDir $ScriptName
    $argList = @('-u', "`"$scriptPath`"") + $ExtraArgs
    $proc = Start-Process -FilePath $python -ArgumentList $argList `
        -WorkingDirectory $ServerDir `
        -RedirectStandardOutput (Join-Path $LogsDir "$LogBase.log") `
        -RedirectStandardError  (Join-Path $LogsDir "$LogBase.err.log") `
        -WindowStyle Hidden -PassThru
    "$($proc.Id)" | Set-Content -NoNewline (Join-Path $LogsDir "$LogBase.pid")
    return $proc
}

# this PC's LAN IP (for the phone's resolver URL setting)
$lanIp = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.)' -and $_.PrefixOrigin -ne 'WellKnown' } |
    Select-Object -First 1 -ExpandProperty IPAddress

# --- 4. YouTube resolver ----------------------------------------------------
if (-not $NoResolver) {
    $rArgs = @('--port', "$Port")
    if ($Cookies) {
        if (-not [System.IO.Path]::IsPathRooted($Cookies)) { $Cookies = Join-Path $Root $Cookies }
        $rArgs += @('--cookies', "`"$Cookies`"")
    }
    $resolver = Start-Companion 'yt_resolver.py' $rArgs 'resolver'
    Start-Sleep -Seconds 1
    if ($resolver.HasExited) {
        throw "yt_resolver.py exited immediately. See logs\resolver.err.log:`n$((Get-Content (Join-Path $LogsDir 'resolver.err.log') -Raw -ErrorAction SilentlyContinue))"
    }
    $health = $null
    try { $health = Invoke-RestMethod "http://127.0.0.1:$Port/health" -TimeoutSec 3 }
    catch { Write-Warning "resolver PID $($resolver.Id) started but /health did not answer: $($_.Exception.Message)" }
    if ($health) { Write-Host "resolver : http://$lanIp`:$Port  (PID $($resolver.Id), /health OK)" }
    else         { Write-Host "resolver : PID $($resolver.Id) on :$Port (health check pending)" }
    Write-Host "  phone: Settings -> YouTube resolver URL = http://$lanIp`:$Port"
}

# --- 5. screen streamer -----------------------------------------------------
if (-not $NoStream) {
    if (-not $PhoneIp) {
        if ([Environment]::UserInteractive) {
            $PhoneIp = Read-Host 'Phone LAN IP (Wi-Fi settings on the phone)'
        }
    }
    if ($PhoneIp -notmatch '^\d{1,3}(\.\d{1,3}){3}$') {
        throw "phone IP required, e.g.: .\start.ps1 -PhoneIp 192.168.1.50   (got: '$PhoneIp')"
    }

    $sArgs = @('--ip', $PhoneIp, '--port', "$StreamPort", '--fps', "$Fps",
               '--bitrate', "$Bitrate", '--encoder', $Encoder)
    if ($Width  -gt 0) { $sArgs += @('--width',  "$Width") }
    if ($Height -gt 0) { $sArgs += @('--height', "$Height") }

    $senderLog = Join-Path $LogsDir 'sender.log'
    if (Test-Path $senderLog) { Remove-Item $senderLog -Force }   # fresh log per launch
    $sender = Start-Companion 'stream_sender.py' $sArgs 'sender'
    Start-Sleep -Seconds 2
    if ($sender.HasExited) {
        throw "stream_sender.py exited immediately (exit $($sender.ExitCode)). See logs\sender.err.log and logs\sender.log:`n$((Get-Content (Join-Path $LogsDir 'sender.err.log') -Raw -ErrorAction SilentlyContinue))"
    }
    Write-Host "sender   : PID $($sender.Id) -> ${PhoneIp}:${StreamPort} @ ${Fps}fps, ${Bitrate}Mbps ($Encoder)"
    Write-Host '  phone: open URL dialog in Tidox and enter the exact URL printed in logs\sender.log'
    $tail = Get-Content $senderLog -Tail 3 -ErrorAction SilentlyContinue
    if ($tail) { $tail | ForEach-Object { Write-Host "  | $_" } }
}

Write-Host ''
Write-Host 'Started. Stop with .\stop.ps1 (or stop.bat). Logs in .\logs\'
