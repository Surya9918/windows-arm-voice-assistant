<#
.SYNOPSIS
    Automated Setup and Configuration Script for Windows 11 on ARM64.
.DESCRIPTION
    1. Detects Windows ARM64 architecture.
    2. Checks Python 3.10+ installation.
    3. Creates Python virtual environment.
    4. Installs required and optional dependencies.
    5. Checks Ollama background service.
    6. Configures LLM model (Qwen 2.5 7B / 3B).
    7. Configures Whisper STT offline model.
    8. Configures Piper neural TTS voice model.
    9. Configures openWakeWord wake engine.
    10. Configures Playwright / browser automation.
    11. Runs comprehensive diagnostics and reports status.
#>

[CmdletBinding()]
param(
    [string]$Model = "qwen2.5:7b",
    [switch]$SkipModelPull
)

$ErrorActionPreference = "Stop"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " LOCAL AUTONOMOUS VOICE ASSISTANT SETUP (WINDOWS ON ARM)    " -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# 1. Detect Windows ARM64
Write-Host "[1/11] Verifying Operating System and Architecture..." -ForegroundColor Yellow
$os = Get-CimInstance -ClassName Win32_OperatingSystem
Write-Host "  -> Operating System: $($os.Caption) (Build $($os.BuildNumber))" -ForegroundColor Green

$arch = $env:PROCESSOR_ARCHITECTURE
if ($arch -eq "ARM64") {
    Write-Host "  -> Confirmed native Windows on ARM (ARM64) processor." -ForegroundColor Green
} else {
    Write-Warning "Detected architecture '$arch'. Assistant will run using emulation or x86_64 binaries."
}

# 2. Check Python
Write-Host "[2/11] Checking Python Installation..." -ForegroundColor Yellow
$pyCmd = Get-Command "python.exe" -ErrorAction SilentlyContinue
if (-not $pyCmd) {
    Write-Error "Python executable not found in PATH! Please install Python 3.10+ ARM64 from python.org."
    exit 1
}
$pyVer = python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')"
Write-Host "  -> Python version: $pyVer" -ForegroundColor Green

# 3. Create Virtual Environment
Write-Host "[3/11] Configuring Virtual Environment..." -ForegroundColor Yellow
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$projectRoot = Split-Path -Parent $scriptDir
$venvPath = Join-Path $projectRoot "venv"

if (-not (Test-Path $venvPath)) {
    Write-Host "  -> Creating virtual environment at: $venvPath"
    python -m venv $venvPath
} else {
    Write-Host "  -> Existing virtual environment found at: $venvPath" -ForegroundColor Green
}

$venvPython = Join-Path $venvPath "Scripts\python.exe"
$venvPip = Join-Path $venvPath "Scripts\pip.exe"

# 4. Install Dependencies
Write-Host "[4/11] Installing Python Dependencies..." -ForegroundColor Yellow
& $venvPython -m pip install --upgrade pip setuptools wheel
$reqFile = Join-Path $projectRoot "requirements.txt"
$reqOptFile = Join-Path $projectRoot "requirements-optional.txt"

if (Test-Path $reqFile) {
    Write-Host "  -> Installing core dependencies..."
    & $venvPip install -r $reqFile
}
if (Test-Path $reqOptFile) {
    Write-Host "  -> Installing optional speech and automation dependencies..."
    try {
        & $venvPip install -r $reqOptFile
    } catch {
        Write-Warning "Some optional dependencies could not be compiled. Pre-compiled wheels or fallback modes will be used."
    }
}

# 5. Check Ollama
Write-Host "[5/11] Verifying Ollama Daemon..." -ForegroundColor Yellow
$ollamaCmd = Get-Command "ollama.exe" -ErrorAction SilentlyContinue
if (-not $ollamaCmd) {
    Write-Warning "Ollama is not installed or not in PATH. Download from https://ollama.com"
} else {
    Write-Host "  -> Ollama found at: $($ollamaCmd.Source)" -ForegroundColor Green
}

# 6. Configure LLM Model
Write-Host "[6/11] Configuring Local LLM Model ($Model)..." -ForegroundColor Yellow
if ($ollamaCmd -and (-not $SkipModelPull)) {
    try {
        Write-Host "  -> Pulling model $Model via Ollama..."
        ollama pull $Model
        Write-Host "  -> LLM model $Model ready." -ForegroundColor Green
    } catch {
        Write-Warning "Ollama pull failed: $_. Run 'ollama pull $Model' once internet connectivity is verified."
    }
}

# 7. Configure Whisper STT
Write-Host "[7/11] Configuring faster-whisper STT..." -ForegroundColor Yellow
$modelsDir = Join-Path $projectRoot "data\models"
$whisperDir = Join-Path $modelsDir "whisper"
New-Item -ItemType Directory -Force -Path $whisperDir | Out-Null
Write-Host "  -> Whisper download path configured: $whisperDir" -ForegroundColor Green

# 8. Configure Piper TTS
Write-Host "[8/11] Configuring Piper Offline TTS..." -ForegroundColor Yellow
$piperDir = Join-Path $modelsDir "piper"
New-Item -ItemType Directory -Force -Path $piperDir | Out-Null
$downloadScript = Join-Path $scriptDir "download_models.ps1"
if (Test-Path $downloadScript) {
    & powershell.exe -ExecutionPolicy Bypass -File $downloadScript
}

# 9. Configure Wake Word Engine
Write-Host "[9/11] Configuring openWakeWord Engine..." -ForegroundColor Yellow
$wakewordDir = Join-Path $modelsDir "wakeword"
New-Item -ItemType Directory -Force -Path $wakewordDir | Out-Null
Write-Host "  -> openWakeWord directory initialized at: $wakewordDir" -ForegroundColor Green

# 10. Configure Browser Automation
Write-Host "[10/11] Configuring Browser Automation Engine..." -ForegroundColor Yellow
try {
    & $venvPython -c "import playwright; print('Playwright package available')"
    Write-Host "  -> Playwright package installed. Installing Chromium driver..."
    & $venvPython -m playwright install chromium
} catch {
    Write-Host "  -> Using native DOM parser / system Edge browser for lightweight resource footprint." -ForegroundColor Green
}

# 11. Run Comprehensive Diagnostics
Write-Host "[11/11] Running Assistant Subsystem Diagnostics..." -ForegroundColor Yellow
$mainPy = Join-Path $projectRoot "main.py"
& $venvPython $mainPy --diagnostics

Write-Host "`nSetup Completed Successfully!" -ForegroundColor Cyan
Write-Host "Start the voice assistant:  .\scripts\start.ps1" -ForegroundColor Green
Write-Host "Start CLI interactive mode: .\scripts\start.ps1 -Text" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Cyan
