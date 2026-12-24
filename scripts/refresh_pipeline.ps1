<#
.SYNOPSIS
  Retrain the models and redeploy the API with the new artifacts.
.DESCRIPTION
  Run manually or from Task Scheduler. Needs the Python environment from ML/requirements.txt in
  .venv and the DB_* variables in .env. Stops at the first failure, before anything is deployed.
.EXAMPLE
  powershell -File scripts\refresh_pipeline.ps1 -SkipRetrain
#>
param([switch]$SkipRetrain)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)

function Invoke-Step([string]$Name, [scriptblock]$Command) {
    Write-Host "== $Name"
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Name failed with exit code $LASTEXITCODE" }
}

$python = '.venv\Scripts\python.exe'
if (-not $SkipRetrain) { Invoke-Step 'Retrain models' { & $python -m ML.retrain } }
Invoke-Step 'Test' { & $python -m pytest -q }
Invoke-Step 'Deploy API' { docker compose up -d --build --wait backend }
