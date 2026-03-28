param(
    [int]$Port = 8010
)

$ErrorActionPreference = "Stop"

$packageRoot = Split-Path -Parent $PSScriptRoot
$workspaceRoot = Split-Path -Parent $packageRoot
$runtimeDir = Join-Path $packageRoot "runtime"
$pythonExe = "D:\Anaconda3\envs\agent-dev\python.exe"
$stdoutLog = Join-Path $runtimeDir "uvicorn-$Port.stdout.log"
$stderrLog = Join-Path $runtimeDir "uvicorn-$Port.stderr.log"
$pidFile = Join-Path $runtimeDir "uvicorn-$Port.pid"

New-Item -ItemType Directory -Force $runtimeDir | Out-Null

if (Test-Path $pidFile) {
    $existingPid = Get-Content $pidFile -ErrorAction SilentlyContinue
    if ($existingPid) {
        $existingProcess = Get-Process -Id $existingPid -ErrorAction SilentlyContinue
        if ($existingProcess) {
            Write-Output "Server already running on port $Port with PID $existingPid"
            Write-Output "URL: http://127.0.0.1:$Port/"
            exit 0
        }
    }
}

$process = Start-Process `
    -FilePath $pythonExe `
    -ArgumentList @(
        "-m",
        "uvicorn",
        "electricity_cost_audit_v1.app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "$Port"
    ) `
    -WorkingDirectory $workspaceRoot `
    -RedirectStandardOutput $stdoutLog `
    -RedirectStandardError $stderrLog `
    -WindowStyle Hidden `
    -PassThru

Start-Sleep -Seconds 3

if ($process.HasExited) {
    Write-Error "Server exited immediately. Check $stderrLog"
    exit 1
}

$process.Id | Set-Content $pidFile

Write-Output "Server started."
Write-Output "URL: http://127.0.0.1:$Port/"
Write-Output "Docs: http://127.0.0.1:$Port/docs"
Write-Output "PID: $($process.Id)"
Write-Output "Logs: $runtimeDir"
