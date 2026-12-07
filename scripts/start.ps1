<#
.SYNOPSIS
    Starts the Local Autonomous Voice Assistant for Windows on ARM.
.DESCRIPTION
    Activates the virtual environment, verifies critical prerequisites, and launches the assistant.
#>

[CmdletBinding()]
param(
    [switch]$Text,
    [switch]$DryRun,
    [string]$Query
)

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$projectRoot = Split-Path -Parent $scriptDir
$venvPython = Join-Path $projectRoot "venv\Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
    Write-Warning "Virtual environment python not found at $venvPython. Using system python."
    $venvPython = "python.exe"
}

# Ensure .env exists
$envFile = Join-Path $projectRoot ".env"
$envExample = Join-Path $projectRoot ".env.example"
if ((-not (Test-Path $envFile)) -and (Test-Path $envExample)) {
    Copy-Item $envExample $envFile
    Write-Host "Created initial .env configuration from .env.example" -ForegroundColor Yellow
}

$mainPy = Join-Path $projectRoot "main.py"
$params = @()

if ($DryRun) {
    $params += "--dry-run"
}

if ($Text -or $Query) {
    $params += "--text"
    if ($Query) {
        $params += $Query
    }
}

Write-Host "Starting Local Autonomous Voice Assistant for Windows on ARM..." -ForegroundColor Cyan
& $venvPython $mainPy $params
