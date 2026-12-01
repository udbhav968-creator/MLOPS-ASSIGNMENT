# Runs every check of the G134 / MP290 project, in order, and stops at the first failure.
#
#   .\scripts\run_all.ps1             data checks, tests, self-check, drift check
#   .\scripts\run_all.ps1 -Pipeline   also re-runs the full training pipeline
#                                     (this rewrites mlflow.db, the model, findings and predictions)
#
# If PowerShell blocks scripts, run once:
#   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

param([switch]$Pipeline)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

$py = "python"
if (Test-Path ".venv\Scripts\python.exe") { $py = ".venv\Scripts\python.exe" }

function Invoke-Step([string]$Name, [scriptblock]$Command) {
    Write-Host ""
    Write-Host "=== $Name ===" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Name failed (exit code $LASTEXITCODE)" }
}

Invoke-Step "Install the mp290 package" { & $py -m pip install -q -e . }
Invoke-Step "Seven data checks"         { & $py -m mp290.profiling }
if ($Pipeline) {
    Invoke-Step "Full pipeline"         { & $py -m mp290.pipeline }
}
Invoke-Step "Tests"                     { & $py -m pytest -q }
Invoke-Step "Submission self-check"     { & $py -m mp290.selfcheck }

Write-Host ""
Write-Host "=== Drift check on later.csv (an alert is expected: nearby_offices drifted) ===" -ForegroundColor Cyan
& $py -m mp290.drift_check data/raw/later.csv
if ($LASTEXITCODE -eq 2) { throw "Drift check could not read later.csv" }

Write-Host ""
Write-Host "All checks passed." -ForegroundColor Green
Write-Host "Optional next steps (each keeps running until you press Ctrl+C):"
Write-Host "  $py -m uvicorn app.main:app --port 8000"
Write-Host "  $py -m mlflow ui --backend-store-uri sqlite:///mlflow.db"
