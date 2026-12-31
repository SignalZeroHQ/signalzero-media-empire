# Registers 5 spaced daily PUBLIC Shorts tasks + 1 weekly Sunday long-form roundup task in Windows Task Scheduler.
# Run in PowerShell inside the project root:
#   powershell -ExecutionPolicy Bypass -File .\scripts\register_schedules.ps1

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path "$PSScriptRoot\..").Path
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$RunCycle = Join-Path $Root "scripts\run_cycle.py"
$RunWeekly = Join-Path $Root "scripts\run_weekly_longform.py"

$Slots = @("09:30", "12:30", "15:30", "18:30", "21:00")
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

for ($i = 0; $i -lt $Slots.Count; $i++) {
    $Name = "SignalZero_DailyShort_$($i + 1)"
    $Action = New-ScheduledTaskAction -Execute $Py -Argument "`"$RunCycle`" --privacy public" -WorkingDirectory $Root
    $Trigger = New-ScheduledTaskTrigger -Daily -At $Slots[$i]
    Register-ScheduledTask -TaskName $Name -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
    Write-Output "Registered $Name at $($Slots[$i]) daily (public)"
}

$WeeklyName = "SignalZero_WeeklyLongform"
$WeeklyAction = New-ScheduledTaskAction -Execute $Py -Argument "`"$RunWeekly`" --clips 7 --privacy public" -WorkingDirectory $Root
$WeeklyTrigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At "19:30"
Register-ScheduledTask -TaskName $WeeklyName -Action $WeeklyAction -Trigger $WeeklyTrigger -Settings $Settings -Force | Out-Null
Write-Output "Registered $WeeklyName every Sunday at 19:30 (public)"
