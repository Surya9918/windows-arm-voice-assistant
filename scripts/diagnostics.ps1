<#
.SYNOPSIS
    Runs subsystem verification diagnostics for the Local Autonomous Voice Assistant on Windows on ARM.
#>

[CmdletBinding()]
param()

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$projectRoot = Split-Path -Parent $scriptDir
$venvPython = Join-Path $projectRoot "venv\Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
    $venvPython = "python.exe"
}

$mainPy = Join-Path $projectRoot "main.py"
& $venvPython $mainPy --diagnostics
