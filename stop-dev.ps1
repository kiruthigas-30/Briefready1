$ErrorActionPreference = "Stop"

$RootDir = $PSScriptRoot
$PidFile = Join-Path $RootDir ".briefready-dev.pids.json"

function Write-Info {
    param([string]$Message)
    Write-Host "[BriefReady] $Message" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Message)
    Write-Host "[OK] $Message" -ForegroundColor Green
}

function Write-WarnLine {
    param([string]$Message)
    Write-Host "[WARN] $Message" -ForegroundColor Yellow
}

if (-not (Test-Path -LiteralPath $PidFile)) {
    Write-WarnLine "No active BriefReady launcher state found ('.briefready-dev.pids.json' does not exist)."
    Write-WarnLine "Only processes started by start-dev.ps1 are managed by this script."
    exit 0
}

try {
    $state = Get-Content -LiteralPath $PidFile -Raw | ConvertFrom-Json
} catch {
    Write-WarnLine "Could not parse '.briefready-dev.pids.json'; removing corrupted state file."
    Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
    exit 1
}

$targets = @(
    @{ Name = "Frontend (Next.js)"; Pid = $state.frontendPid },
    @{ Name = "Backend (FastAPI)";  Pid = $state.backendPid }
)

foreach ($target in $targets) {
    if (-not $target.Pid) {
        continue
    }

    $targetPid = [int]$target.Pid
    $proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
    if (-not $proc) {
        Write-Info "$($target.Name) PID $targetPid is no longer running."
        continue
    }
    if ($proc.ProcessName -notmatch "^(powershell|pwsh|python|cmd|node)$") {
        Write-WarnLine "Skipping PID $targetPid ($($proc.ProcessName)): not a BriefReady launcher process."
        continue
    }

    Write-Info "Stopping $($target.Name) process tree (PID $targetPid)..."
    & taskkill.exe /PID $targetPid /T /F *> $null
    if ($LASTEXITCODE -eq 0) {
        Write-Ok "Stopped $($target.Name) (PID $targetPid)."
    } else {
        # Retry Stop-Process in case taskkill reported partial tree exit
        Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 300
        if (Get-Process -Id $targetPid -ErrorAction SilentlyContinue) {
            Write-WarnLine "Process PID $targetPid may still be exiting."
        } else {
            Write-Ok "Stopped $($target.Name) (PID $targetPid)."
        }
    }
}

Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
Write-Ok "BriefReady launcher processes stopped and PID state cleared."
