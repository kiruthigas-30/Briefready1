param(
    [string]$TaskName = "BriefReady-AutoStart",
    [switch]$KeepLog
)

$ErrorActionPreference = "Stop"

$RootDir = $PSScriptRoot
$LogFiles = @(
    (Join-Path $RootDir ".briefready-autostart.log"),
    (Join-Path $RootDir ".briefready-backend.log"),
    (Join-Path $RootDir ".briefready-backend.err.log"),
    (Join-Path $RootDir ".briefready-frontend.log"),
    (Join-Path $RootDir ".briefready-frontend.err.log")
)

$Existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if (-not $Existing) {
    Write-Host "[WARN] Scheduled task '$TaskName' is not registered. Nothing to remove." -ForegroundColor Yellow
} else {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "[OK] Unregistered Windows Scheduled Task '$TaskName'." -ForegroundColor Green
}

if (-not $KeepLog) {
    foreach ($logFile in $LogFiles) {
        if (Test-Path -LiteralPath $logFile) {
            Remove-Item -LiteralPath $logFile -Force -ErrorAction SilentlyContinue
            Write-Host "[OK] Removed log '$logFile'." -ForegroundColor Green
        }
    }
}
