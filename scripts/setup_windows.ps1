# Autonomous AI Media Empire — One-Click Windows Setup (₹0 Open-Source Stack)
# Run in PowerShell (outside restricted app aliases):
#   powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1

$ErrorActionPreference = "Stop"
Write-Host "=== Installing Free Local Dependencies via winget ===" -ForegroundColor Cyan

winget install --id Python.Python.3.12 -e --source winget --accept-source-agreements --accept-package-agreements
winget install --id Gyan.FFmpeg -e --source winget --accept-source-agreements --accept-package-agreements
winget install --id Git.Git -e --source winget --accept-source-agreements --accept-package-agreements

Write-Host "=== Refreshing PATH and creating virtual environment ===" -ForegroundColor Cyan
$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt

Write-Host "=== Creating Windows Task Scheduler job (runs daily at 09:00 while PC is ON) ===" -ForegroundColor Cyan
$Action = New-ScheduledTaskAction -Execute "$PWD\.venv\Scripts\python.exe" -Argument "$PWD\scripts\run_cycle.py" -WorkingDirectory "$PWD"
$Trigger = New-ScheduledTaskTrigger -Daily -At 9:00AM
Register-ScheduledTask -TaskName "AutonomousAIMediaEmpire_Daily" -Action $Action -Trigger $Trigger -Description "Zero-cost daily AI media production cycle (runs only when PC is powered on)." -Force

Write-Host "Setup complete! Copy .env.example to .env and add OAuth tokens only when ready." -ForegroundColor Green
Write-Host "Start dashboard API: .\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000" -ForegroundColor Green
