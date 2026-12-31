# Disables the 6 local Windows Task Scheduler jobs so your PC and GitHub Actions don't double-post.
# Run ONLY after verifying cloud_publish.yml succeeds on GitHub Actions:
#   powershell -ExecutionPolicy Bypass -File .\scripts\disable_local_schedules.ps1

$Names = @(
    "SignalZero_DailyShort_1",
    "SignalZero_DailyShort_2",
    "SignalZero_DailyShort_3",
    "SignalZero_DailyShort_4",
    "SignalZero_DailyShort_5",
    "SignalZero_WeeklyLongform",
    "AutonomousAIMediaEmpire_Daily"
)

foreach ($n in $Names) {
    try {
        Disable-ScheduledTask -TaskName $n -ErrorAction Stop | Out-Null
        Write-Output "Disabled: $n"
    } catch {
        Write-Output "Skipped (not found): $n"
    }
}
