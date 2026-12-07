<#
.SYNOPSIS
    Downloads offline speech models for Piper TTS, faster-whisper, and openWakeWord.
#>

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$projectRoot = Split-Path -Parent $scriptDir
$modelsDir = Join-Path $projectRoot "data\models"
$piperDir = Join-Path $modelsDir "piper"

New-Item -ItemType Directory -Force -Path $piperDir | Out-Null

Write-Host "Setting up offline model directory at: $modelsDir" -ForegroundColor Cyan

# Piper Voice URL (en_US-lessac-medium)
$onnxUrl = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx"
$jsonUrl = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json"

$onnxFile = Join-Path $piperDir "en_US-lessac-medium.onnx"
$jsonFile = Join-Path $piperDir "en_US-lessac-medium.onnx.json"

Write-Host "Checking Piper offline voice model..."
if (-not (Test-Path $onnxFile)) {
    Write-Host "  -> Model missing. Downloading $onnxUrl ..."
    try {
        Invoke-WebRequest -Uri $onnxUrl -OutFile $onnxFile -TimeoutSec 60
        Invoke-WebRequest -Uri $jsonUrl -OutFile $jsonFile -TimeoutSec 60
        Write-Host "  -> Piper voice model downloaded." -ForegroundColor Green
    } catch {
        Write-Warning "Could not automatically download Piper voice model: $_. Assistant will fall back to Windows SAPI."
    }
} else {
    Write-Host "  -> Piper voice model already present." -ForegroundColor Green
}
