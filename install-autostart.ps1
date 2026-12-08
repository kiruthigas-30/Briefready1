param(
    [string]$TaskName = "BriefReady-AutoStart",
    [int]$DelaySeconds = 25,
    [int]$BackendTimeoutSeconds = 120,
    [int]$FrontendTimeoutSeconds = 90
)

$ErrorActionPreference = "Stop"

$RootDir = $PSScriptRoot
$StartScriptPath = Join-Path $RootDir "start-dev.ps1"
$LogFilePath = Join-Path $RootDir ".briefready-autostart.log"

if (-not (Test-Path -LiteralPath $StartScriptPath)) {
    Write-Host "[ERROR] Expected launcher script not found at '$StartScriptPath'." -ForegroundColor Red
    exit 1
}

if ($DelaySeconds -lt 0 -or $DelaySeconds -gt 600) {
    Write-Host "[ERROR] DelaySeconds must be between 0 and 600." -ForegroundColor Red
    exit 1
}

$CurrentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
if (-not $CurrentUser) {
    Write-Host "[ERROR] Could not determine the current Windows user identity." -ForegroundColor Red
    exit 1
}

$PsExe = (Get-Command "powershell.exe" -ErrorAction Stop).Source
$ActionArgs = "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$StartScriptPath`" -BackendTimeoutSeconds $BackendTimeoutSeconds -FrontendTimeoutSeconds $FrontendTimeoutSeconds -LogFile `"$LogFilePath`""

$Action = New-ScheduledTaskAction -Execute $PsExe -Argument $ActionArgs -WorkingDirectory $RootDir
$Trigger = New-ScheduledTaskTrigger -AtLogOn -User $CurrentUser
if ($DelaySeconds -gt 0) {
    $Trigger.Delay = "PT${DelaySeconds}S"
}

$Principal = New-ScheduledTaskPrincipal -UserId $CurrentUser -LogonType Interactive -RunLevel Limited
$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -DontStopOnIdleEnd `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 10)

$Description = "Automatically starts BriefReady FastAPI backend (waiting for /health/ready) and Next.js frontend after Windows user logon."

$Registered = Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Principal $Principal `
    -Settings $Settings `
    -Description $Description `
    -Force

Write-Host ""
Write-Host "[OK] Registered Windows Scheduled Task '$($Registered.TaskName)'." -ForegroundColor Green
Write-Host "  User           : $CurrentUser (Interactive, Limited)" -ForegroundColor White
Write-Host "  Trigger        : AtLogOn (Network warmup delay: PT${DelaySeconds}S)" -ForegroundColor White
Write-Host "  Script Path    : $StartScriptPath" -ForegroundColor White
Write-Host "  Log File       : $LogFilePath" -ForegroundColor White
Write-Host "  Duplicate Guard: MultipleInstances=IgnoreNew" -ForegroundColor White
Write-Host ""
Write-Host "To test now without rebooting : Start-ScheduledTask -TaskName '$TaskName'" -ForegroundColor Yellow
Write-Host "To remove auto-start later     : .\uninstall-autostart.ps1" -ForegroundColor Yellow
Write-Host ""
