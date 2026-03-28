param(
    [int]$Port = 8010
)

$ErrorActionPreference = "Stop"

$packageRoot = Split-Path -Parent $PSScriptRoot
$runtimeDir = Join-Path $packageRoot "runtime"
$pidFile = Join-Path $runtimeDir "uvicorn-$Port.pid"

if (-not (Test-Path $pidFile)) {
    Write-Output "No pid file found for port $Port"
    exit 0
}

$serverPid = Get-Content $pidFile -ErrorAction SilentlyContinue
if (-not $serverPid) {
    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
    Write-Output "Pid file was empty. Cleaned up."
    exit 0
}

$process = Get-Process -Id $serverPid -ErrorAction SilentlyContinue
if ($process) {
    Stop-Process -Id $serverPid -Force
    Write-Output "Stopped PID $serverPid on port $Port"
} else {
    Write-Output "Process $serverPid was not running"
}

Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
