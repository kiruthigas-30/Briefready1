param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000,
    [int]$BackendTimeoutSeconds = 120,
    [int]$FrontendTimeoutSeconds = 90,
    [string]$LogFile = ""
)

$ErrorActionPreference = "Stop"

$RootDir = $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "Frontend"
$PythonExe = Join-Path $RootDir ".venv\Scripts\python.exe"
$BackendEnvFile = Join-Path $BackendDir ".env"
$FrontendEnvFile = Join-Path $FrontendDir ".env.local"
$FrontendNodeModules = Join-Path $FrontendDir "node_modules"
$PidFile = Join-Path $RootDir ".briefready-dev.pids.json"
$BackendOutLog = Join-Path $RootDir ".briefready-backend.log"
$BackendErrLog = Join-Path $RootDir ".briefready-backend.err.log"
$FrontendOutLog = Join-Path $RootDir ".briefready-frontend.log"
$FrontendErrLog = Join-Path $RootDir ".briefready-frontend.err.log"

$BackendUrl = "http://127.0.0.1:$BackendPort"
$BackendReadyUrl = "$BackendUrl/health/ready"
$FrontendUrl = "http://localhost:$FrontendPort"

function Write-SafeLog {
    param(
        [string]$Path,
        [string]$Text
    )
    if (-not $Path) { return }
    for ($attempt = 0; $attempt -lt 3; $attempt++) {
        try {
            $fs = New-Object System.IO.FileStream(
                $Path,
                [System.IO.FileMode]::Append,
                [System.IO.FileAccess]::Write,
                [System.IO.FileShare]::ReadWrite
            )
            try {
                $sw = New-Object System.IO.StreamWriter($fs, [System.Text.Encoding]::UTF8)
                try {
                    $sw.WriteLine($Text)
                } finally {
                    $sw.Dispose()
                }
            } finally {
                $fs.Dispose()
            }
            return
        } catch {
            Start-Sleep -Milliseconds 60
        }
    }
}

function Rotate-LogIfLarge {
    param([string]$Path)
    if (-not $Path) { return }
    try {
        if ((Test-Path -LiteralPath $Path) -and (Get-Item -LiteralPath $Path).Length -gt 524288) {
            Set-Content -LiteralPath $Path -Value "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] [INFO] Log rotated due to size limit." -Encoding UTF8
        }
    } catch {}
}

if ($LogFile) {
    try {
        $logParent = Split-Path -Parent $LogFile
        if ($logParent -and -not (Test-Path -LiteralPath $logParent)) {
            New-Item -ItemType Directory -Path $logParent -Force | Out-Null
        }
        Rotate-LogIfLarge -Path $LogFile
        Write-SafeLog -Path $LogFile -Text "`n=== BriefReady Launcher Run: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
    } catch {
        $LogFile = ""
    }
}

function Write-LogLine {
    param(
        [string]$Level,
        [string]$Message
    )
    if ($LogFile) {
        Write-SafeLog -Path $LogFile -Text "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] [$Level] $Message"
    }
}

function Write-Step {
    param([string]$Message)
    Write-Host "[BriefReady] $Message" -ForegroundColor Cyan
    Write-LogLine -Level "INFO" -Message $Message
}

function Write-Ok {
    param([string]$Message)
    Write-Host "[OK] $Message" -ForegroundColor Green
    Write-LogLine -Level "OK" -Message $Message
}

function Write-WarnLine {
    param([string]$Message)
    Write-Host "[WARN] $Message" -ForegroundColor Yellow
    Write-LogLine -Level "WARN" -Message $Message
}

function Write-ErrLine {
    param([string]$Message)
    Write-Host "[ERROR] $Message" -ForegroundColor Red
    Write-LogLine -Level "ERROR" -Message $Message
}

function Test-ProcessAlive {
    param([Nullable[int]]$ProcessId)
    if (-not $ProcessId) { return $false }
    $proc = Get-Process -Id ([int]$ProcessId) -ErrorAction SilentlyContinue
    return ($null -ne $proc)
}

function Get-ListeningPortInfo {
    param([int]$Port)

    $listeners = @()
    if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
        $rows = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        foreach ($row in $rows) {
            $proc = Get-Process -Id $row.OwningProcess -ErrorAction SilentlyContinue
            $procName = if ($proc) { $proc.ProcessName } else { "unknown" }
            $listeners += [PSCustomObject]@{
                Port        = $Port
                Pid         = $row.OwningProcess
                ProcessName = $procName
            }
        }
        return $listeners
    }

    $tcp = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $tcp.BeginConnect("127.0.0.1", $Port, $null, $null)
        if ($async.AsyncWaitHandle.WaitOne(300)) {
            $tcp.EndConnect($async)
            $listeners += [PSCustomObject]@{
                Port        = $Port
                Pid         = 0
                ProcessName = "unknown"
            }
        }
    } catch {
        # Port not listening
    } finally {
        $tcp.Dispose()
    }
    return $listeners
}

function Save-PidState {
    param(
        [Nullable[int]]$BackendPid,
        [Nullable[int]]$FrontendPid
    )
    if (-not $BackendPid -and -not $FrontendPid) {
        if (Test-Path -LiteralPath $PidFile) {
            Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
        }
        return
    }
    $state = [ordered]@{
        backendPid   = $BackendPid
        frontendPid  = $FrontendPid
        backendPort  = $BackendPort
        frontendPort = $FrontendPort
        startedAt    = (Get-Date).ToString("o")
    }
    $state | ConvertTo-Json | Set-Content -LiteralPath $PidFile -Encoding UTF8
}

function Show-LogTail {
    param(
        [string]$Path,
        [string]$Label
    )
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return }
    try {
        $lines = Get-Content -LiteralPath $Path -Tail 10 -ErrorAction SilentlyContinue
        if ($lines -and $lines.Count -gt 0) {
            Write-ErrLine "Recent $Label output ($Path):"
            foreach ($line in $lines) {
                if ($line -and $line -notmatch "(?i)(mongodb\+srv://|secret_key|password=)") {
                    Write-ErrLine "  $line"
                }
            }
        }
    } catch {}
}

function Test-BriefReadyBackendHealth {
    param(
        [string]$BaseUrl,
        [string]$ReadyUrl
    )

    $statusCode = $null
    $json = $null
    $probeError = ""

    try {
        $resp = Invoke-WebRequest -Uri $ReadyUrl -UseBasicParsing -TimeoutSec 5
        $statusCode = [int]$resp.StatusCode
        if ($resp.Content) {
            $json = $resp.Content | ConvertFrom-Json
        }
    } catch {
        if ($_.Exception.Response) {
            try {
                $statusCode = [int]$_.Exception.Response.StatusCode
            } catch {}
            try {
                $stream = $_.Exception.Response.GetResponseStream()
                if ($stream) {
                    if ($stream.CanSeek) { $stream.Position = 0 }
                    $reader = New-Object System.IO.StreamReader($stream)
                    $rawBody = $reader.ReadToEnd()
                    $reader.Close()
                    if ($rawBody) {
                        $json = $rawBody | ConvertFrom-Json
                    }
                }
            } catch {}
        }
        $probeError = $_.Exception.Message
    }

    if ($statusCode -eq 200 -and $json -and $json.status -eq "ok" -and $json.service -eq "BriefReady API" -and $json.database -eq "ok") {
        return [PSCustomObject]@{
            State      = "healthy"
            StatusCode = $statusCode
            Detail     = "status=ok, service=BriefReady API, database=ok"
        }
    }

    if ($json -and $json.service -eq "BriefReady API") {
        return [PSCustomObject]@{
            State      = "unhealthy_briefready"
            StatusCode = $statusCode
            Detail     = "BriefReady API responded HTTP $statusCode (status=$($json.status), database=$($json.database))."
        }
    }

    try {
        $livenessResp = Invoke-WebRequest -Uri "$BaseUrl/health" -UseBasicParsing -TimeoutSec 4
        if ($livenessResp.Content) {
            $liveJson = $livenessResp.Content | ConvertFrom-Json
            if ($liveJson -and $liveJson.service -eq "BriefReady API") {
                return [PSCustomObject]@{
                    State      = "unhealthy_briefready"
                    StatusCode = $statusCode
                    Detail     = "BriefReady API /health is reachable, but /health/ready failed ($probeError)."
                }
            }
        }
    } catch {}

    return [PSCustomObject]@{
        State      = "other"
        StatusCode = $statusCode
        Detail     = if ($probeError) { $probeError } elseif ($statusCode) { "HTTP $statusCode" } else { "Unrecognized service" }
    }
}

function Test-BriefReadyFrontendHealth {
    param([string]$Url)

    $statusCode = $null
    $content = ""
    $probeError = ""

    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
        $statusCode = [int]$resp.StatusCode
        $content = [string]$resp.Content
    } catch {
        if ($_.Exception.Response) {
            try {
                $statusCode = [int]$_.Exception.Response.StatusCode
            } catch {}
        }
        $probeError = $_.Exception.Message
    }

    if ($statusCode -eq 200 -and ($content -match "BriefReady")) {
        return [PSCustomObject]@{
            State      = "healthy"
            StatusCode = $statusCode
            Detail     = "HTTP 200 (BriefReady UI reachable)"
        }
    }

    return [PSCustomObject]@{
        State      = "other"
        StatusCode = $statusCode
        Detail     = if ($probeError) { $probeError } elseif ($statusCode) { "HTTP $statusCode (unexpected content)" } else { "Unrecognized service" }
    }
}

Write-Step "Checking prerequisites and workspace configuration..."

if (-not (Test-Path -LiteralPath $BackendDir)) {
    Write-ErrLine "Backend directory not found at '$BackendDir'."
    exit 1
}

if (-not (Test-Path -LiteralPath $FrontendDir)) {
    Write-ErrLine "Frontend directory not found at '$FrontendDir'."
    exit 1
}

if (-not (Test-Path -LiteralPath $PythonExe)) {
    Write-ErrLine "Python virtual environment executable not found at '$PythonExe'."
    Write-ErrLine "Create the virtual environment and install dependencies from backend/requirements.txt first."
    exit 1
}

try {
    & $PythonExe -m uvicorn --version *> $null
    if ($LASTEXITCODE -ne 0) {
        throw "uvicorn check exited with code $LASTEXITCODE"
    }
} catch {
    Write-ErrLine "Python/Uvicorn is not working in '$PythonExe'. Verify backend dependencies are installed."
    exit 1
}

$NpmCmd = Get-Command "npm.cmd" -ErrorAction SilentlyContinue
if (-not $NpmCmd) {
    $NpmCmd = Get-Command "npm" -ErrorAction SilentlyContinue
}
if (-not $NpmCmd) {
    Write-ErrLine "npm was not found on PATH. Install Node.js (v20+) and ensure npm is available."
    exit 1
}

if (-not (Test-Path -LiteralPath $FrontendNodeModules)) {
    Write-ErrLine "Frontend dependencies are not installed ('Frontend/node_modules' missing)."
    Write-ErrLine "Run 'npm install' inside Frontend/ and try again."
    exit 1
}

if (-not (Test-Path -LiteralPath $BackendEnvFile)) {
    Write-ErrLine "Missing 'backend/.env'. Copy 'backend/.env.example' to 'backend/.env' and set required variables."
    exit 1
}

if (-not (Test-Path -LiteralPath $FrontendEnvFile)) {
    Write-WarnLine "Missing 'Frontend/.env.local'. Next.js proxy defaults to http://127.0.0.1:8000/api."
}

# Load tracked PID state cleanly so repeated runs preserve launcher ownership
$TrackedBackendPid = $null
$TrackedFrontendPid = $null
if (Test-Path -LiteralPath $PidFile) {
    try {
        $existing = Get-Content -LiteralPath $PidFile -Raw | ConvertFrom-Json
        if (Test-ProcessAlive -ProcessId $existing.backendPid) {
            $TrackedBackendPid = [int]$existing.backendPid
        }
        if (Test-ProcessAlive -ProcessId $existing.frontendPid) {
            $TrackedFrontendPid = [int]$existing.frontendPid
        }
    } catch {
        Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
    }
}

Write-Step "Checking ports $BackendPort and $FrontendPort..."
$backendListeners = @(Get-ListeningPortInfo -Port $BackendPort)
$frontendListeners = @(Get-ListeningPortInfo -Port $FrontendPort)

$ReuseBackend = $false
if ($backendListeners.Count -gt 0) {
    $holderDesc = ($backendListeners | ForEach-Object { "PID $($_.Pid) ($($_.ProcessName))" }) -join ", "
    Write-Step "Port $BackendPort is in use by $holderDesc. Verifying $BackendReadyUrl..."
    $probe = Test-BriefReadyBackendHealth -BaseUrl $BackendUrl -ReadyUrl $BackendReadyUrl
    if ($probe.State -eq "healthy") {
        $ReuseBackend = $true
        Write-Ok "Reusing existing healthy BriefReady backend on $BackendUrl ($($probe.Detail))."
    } elseif ($probe.State -eq "unhealthy_briefready") {
        Write-ErrLine "Port $BackendPort is running BriefReady API ($holderDesc), but it is unhealthy."
        Write-ErrLine "Diagnostic: $($probe.Detail)"
        Write-ErrLine "Possible causes:"
        Write-ErrLine "  1. MongoDB Atlas Network Access may need your current public IPv4 (<ip>/32) after restart."
        Write-ErrLine "  2. Internet connectivity or MongoDB TLS handshake is degraded."
        Write-ErrLine "  3. backend/.env database settings may need verification."
        Write-ErrLine "The existing process was NOT terminated. Inspect its logs and retry."
        exit 1
    } else {
        Write-ErrLine "Port $BackendPort is already in use by another application: $holderDesc."
        Write-ErrLine "Probe detail: $($probe.Detail)"
        Write-ErrLine "Stop that application or run with another -BackendPort before retrying."
        exit 1
    }
} else {
    $TrackedBackendPid = $null
}

$ReuseFrontend = $false
if ($frontendListeners.Count -gt 0) {
    $feHolderDesc = ($frontendListeners | ForEach-Object { "PID $($_.Pid) ($($_.ProcessName))" }) -join ", "
    Write-Step "Port $FrontendPort is in use by $feHolderDesc. Verifying $FrontendUrl..."
    $feProbe = Test-BriefReadyFrontendHealth -Url $FrontendUrl
    if ($feProbe.State -eq "healthy") {
        $ReuseFrontend = $true
        Write-Ok "Reusing existing healthy BriefReady frontend on $FrontendUrl ($($feProbe.Detail))."
    } else {
        Write-ErrLine "Port $FrontendPort is already in use by another application: $feHolderDesc."
        Write-ErrLine "Probe detail: $($feProbe.Detail)"
        Write-ErrLine "Free port $FrontendPort or run with another -FrontendPort before retrying."
        exit 1
    }
} else {
    $TrackedFrontendPid = $null
}

$BackendProc = $null

if (-not $ReuseBackend) {
    Rotate-LogIfLarge -Path $BackendOutLog
    Rotate-LogIfLarge -Path $BackendErrLog

    $prevPyUnbuf = $env:PYTHONUNBUFFERED
    $env:PYTHONUNBUFFERED = "1"
    try {
        Write-Step "Launching FastAPI backend process in '$BackendDir' (logs: .briefready-backend.log / .briefready-backend.err.log)..."
        $BackendProc = Start-Process `
            -FilePath $PythonExe `
            -ArgumentList @("-m", "uvicorn", "app.main:app", "--reload", "--port", "$BackendPort") `
            -WorkingDirectory $BackendDir `
            -WindowStyle Hidden `
            -RedirectStandardOutput $BackendOutLog `
            -RedirectStandardError $BackendErrLog `
            -PassThru
    } finally {
        if ($null -eq $prevPyUnbuf) {
            Remove-Item Env:PYTHONUNBUFFERED -ErrorAction SilentlyContinue
        } else {
            $env:PYTHONUNBUFFERED = $prevPyUnbuf
        }
    }

    $TrackedBackendPid = $BackendProc.Id
    Save-PidState -BackendPid $TrackedBackendPid -FrontendPid $TrackedFrontendPid

    Write-Step "Waiting for FastAPI + MongoDB readiness ($BackendReadyUrl, timeout ${BackendTimeoutSeconds}s)..."
    $BackendDeadline = (Get-Date).AddSeconds($BackendTimeoutSeconds)
    $BackendReady = $false
    $SawMongoUnavailable = $false
    $LastProbeError = ""

    while ((Get-Date) -lt $BackendDeadline) {
        if ($BackendProc.HasExited) {
            Write-ErrLine "Backend process exited prematurely (exit code: $($BackendProc.ExitCode))."
            Show-LogTail -Path $BackendErrLog -Label "backend stderr"
            Show-LogTail -Path $BackendOutLog -Label "backend stdout"
            Save-PidState -BackendPid $null -FrontendPid $TrackedFrontendPid
            exit 1
        }

        $probe = Test-BriefReadyBackendHealth -BaseUrl $BackendUrl -ReadyUrl $BackendReadyUrl
        if ($probe.State -eq "healthy") {
            $BackendReady = $true
            break
        } elseif ($probe.State -eq "unhealthy_briefready") {
            $SawMongoUnavailable = $true
            $LastProbeError = $probe.Detail
        } else {
            $LastProbeError = $probe.Detail
        }

        Start-Sleep -Seconds 2
    }

    if (-not $BackendReady) {
        if ($SawMongoUnavailable) {
            Write-ErrLine "FastAPI started on $BackendUrl, but MongoDB readiness check (/health/ready) kept returning unavailable."
            Write-ErrLine "Possible causes:"
            Write-ErrLine "  1. Your public IPv4 address changed after restart and needs to be added to MongoDB Atlas Network Access (<ip>/32)."
            Write-ErrLine "  2. Internet connectivity or DNS/TLS handshake to MongoDB Atlas is unavailable or slow."
            Write-ErrLine "  3. MongoDB cluster is unreachable or database configuration in backend/.env is incorrect."
        } else {
            Write-ErrLine "Timed out waiting for FastAPI readiness at $BackendReadyUrl after ${BackendTimeoutSeconds}s."
            if ($LastProbeError) {
                Write-ErrLine "Last probe detail: $LastProbeError"
            }
        }
        Show-LogTail -Path $BackendErrLog -Label "backend stderr"
        Write-ErrLine "Run '.\stop-dev.ps1' to clean up launcher-started processes."
        exit 1
    }

    Write-Ok "Backend and MongoDB are ready ($BackendReadyUrl -> database: ok)."
}

$FrontendProc = $null

if (-not $ReuseFrontend) {
    Rotate-LogIfLarge -Path $FrontendOutLog
    Rotate-LogIfLarge -Path $FrontendErrLog

    $npmExeQuoted = '"' + $NpmCmd.Source + '"'
    $npmDevArgs = if ($FrontendPort -eq 3000) {
        "/c $npmExeQuoted run dev"
    } else {
        "/c $npmExeQuoted run dev -- -p $FrontendPort"
    }

    $prevProxyTarget = $env:API_PROXY_TARGET
    if ($BackendPort -ne 8000) {
        $env:API_PROXY_TARGET = "http://127.0.0.1:$BackendPort/api"
    }

    try {
        Write-Step "Launching Next.js frontend process in '$FrontendDir' (logs: .briefready-frontend.log / .briefready-frontend.err.log)..."
        $FrontendProc = Start-Process `
            -FilePath "cmd.exe" `
            -ArgumentList @($npmDevArgs) `
            -WorkingDirectory $FrontendDir `
            -WindowStyle Hidden `
            -RedirectStandardOutput $FrontendOutLog `
            -RedirectStandardError $FrontendErrLog `
            -PassThru
    } finally {
        if ($BackendPort -ne 8000) {
            if ($null -eq $prevProxyTarget) {
                Remove-Item Env:API_PROXY_TARGET -ErrorAction SilentlyContinue
            } else {
                $env:API_PROXY_TARGET = $prevProxyTarget
            }
        }
    }

    $TrackedFrontendPid = $FrontendProc.Id
    Save-PidState -BackendPid $TrackedBackendPid -FrontendPid $TrackedFrontendPid

    Write-Step "Waiting for Next.js frontend at $FrontendUrl (timeout ${FrontendTimeoutSeconds}s)..."
    $FrontendDeadline = (Get-Date).AddSeconds($FrontendTimeoutSeconds)
    $FrontendReady = $false

    while ((Get-Date) -lt $FrontendDeadline) {
        if ($FrontendProc.HasExited) {
            Write-ErrLine "Frontend process exited prematurely (exit code: $($FrontendProc.ExitCode))."
            Show-LogTail -Path $FrontendErrLog -Label "frontend stderr"
            Show-LogTail -Path $FrontendOutLog -Label "frontend stdout"
            Save-PidState -BackendPid $TrackedBackendPid -FrontendPid $null
            exit 1
        }

        $feProbe = Test-BriefReadyFrontendHealth -Url $FrontendUrl
        if ($feProbe.State -eq "healthy") {
            $FrontendReady = $true
            break
        }

        Start-Sleep -Seconds 2
    }

    if (-not $FrontendReady) {
        Write-ErrLine "Timed out waiting for Next.js frontend at $FrontendUrl after ${FrontendTimeoutSeconds}s."
        Show-LogTail -Path $FrontendErrLog -Label "frontend stderr"
        Write-ErrLine "Run '.\stop-dev.ps1' to clean up launcher-started processes."
        exit 1
    }
} else {
    Save-PidState -BackendPid $TrackedBackendPid -FrontendPid $TrackedFrontendPid
}

Write-Host ""
Write-Ok "BriefReady development environment is up and running!"
Write-Host ("  Backend API : $BackendUrl (" + $(if ($ReuseBackend) { "Reused existing healthy server" } else { "Running; Health: $BackendReadyUrl" }) + ")") -ForegroundColor White
Write-Host ("  Frontend UI : $FrontendUrl (" + $(if ($ReuseFrontend) { "Reused existing healthy server" } else { "Running" }) + ")") -ForegroundColor White
if ($TrackedBackendPid -or $TrackedFrontendPid) {
    Write-Host "  Stop servers: .\stop-dev.ps1 (stops only launcher-started processes)" -ForegroundColor Yellow
} else {
    Write-Host "  Note        : Both servers were already running externally; no duplicate processes spawned." -ForegroundColor Yellow
}
Write-Host ""
