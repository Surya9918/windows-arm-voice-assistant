# Local Autonomous Voice Assistant for Windows on ARM

A production-quality, locally hosted autonomous voice assistant engineered specifically for **Windows 11 on ARM64** architectures (Snapdragon X Elite / X Plus, SQ series, Ampere, and compatible platforms). 

The assistant provides an end-to-end local voice interaction pipeline that captures voice commands, extracts intent via structured local LLM reasoning, executes tasks through secure, verified tool interfaces, and delivers spoken responses completely offline.

---

## 1. Table of Contents
- [Architecture Overview](#2-architecture-overview)
- [Target Environment & Resource Budget](#3-target-environment--resource-budget)
- [Hardware & ARM64 Compatibility](#4-hardware--arm64-compatibility)
- [Installation & Quick Start](#5-installation--quick-start)
- [Subsystem Setup](#6-subsystem-setup)
  - [Ollama & Local LLM](#ollama--local-llm-setup)
  - [faster-whisper (STT)](#speech-to-text-stt-setup)
  - [Piper Neural TTS](#text-to-speech-tts-setup)
  - [openWakeWord](#wake-word-engine-setup)
  - [Windows UI Automation](#windows-ui-automation-setup)
  - [Browser Automation](#browser-automation-setup)
- [Configuration Reference](#7-configuration-reference)
- [Execution Modes](#8-execution-modes)
  - [Voice Loop](#voice-mode)
  - [CLI Text Debug REPL](#cli-text-debug-mode)
  - [Dry-Run Mode](#dry-run-mode)
  - [Self-Diagnostics](#self-diagnostics)
- [Security Model & Verification Protocol](#9-security-model--verification-protocol)
- [Extending with New Tools](#10-extending-with-new-tools)
- [Performance Tuning for 8–16 GB ARM Laptops](#11-performance-tuning-for-816-gb-arm-laptops)
- [Troubleshooting & Diagnostics](#12-troubleshooting--diagnostics)

---

## 2. Architecture Overview

The system strictly adheres to the principle:
```
HEAR → UNDERSTAND → PLAN → ASK IF NECESSARY → AUTHORIZE → EXECUTE → OBSERVE → VERIFY → RETRY/REPLAN → SPEAK RESULT
```

```
                     ┌──────────────────────────────┐
                     │          Microphone          │
                     └──────────────┬───────────────┘
                                    │
                     ┌──────────────▼───────────────┐
                     │   openWakeWord (Idle Loop)   │
                     └──────────────┬───────────────┘
                                    │ Wake word detected
                     ┌──────────────▼───────────────┐
                     │ faster-whisper (int8 on CPU) │
                     └──────────────┬───────────────┘
                                    │ Transcribed command
                     ┌──────────────▼───────────────┐
                     │      Autonomous Agent        │
                     └──────────────┬───────────────┘
                                    │
         ┌──────────────────────────┴──────────────────────────┐
         │                                                     │
┌────────▼────────┐                                   ┌────────▼────────┐
│   LLM Client    │                                   │ Security Policy │
│  (Ollama/Qwen)  │                                   │ & Authorization │
└────────┬────────┘                                   └────────┬────────┘
         │ Validated JSON Plan                                 │ Risk Gate
         └──────────────────────────┬──────────────────────────┘
                                    │
                     ┌──────────────▼───────────────┐
                     │        Tool Executor         │
                     └──────────────┬───────────────┘
                                    │
    ┌───────────────────────────────┼───────────────────────────────┐
    │                               │                               │
┌───▼────────────┐          ┌───────▼───────┐              ┌────────▼───────┐
│ Filesystem API │          │ Windows UI    │              │ Browser DOM /  │
│ & Storage Tool │          │ Automation    │              │ PowerShell CLI │
└───┬────────────┘          └───────┬───────┘              └────────┬───────┘
    │                               │                               │
    └───────────────────────────────┼───────────────────────────────┘
                                    │
                     ┌──────────────▼───────────────┐
                     │     Execution Verifier       │
                     │  (Deterministic & Semantic)  │
                     └──────────────┬───────────────┘
                                    │ Verified Results
                     ┌──────────────▼───────────────┐
                     │  Piper Neural Offline TTS    │
                     └──────────────┬───────────────┘
                                    │
                     ┌──────────────▼───────────────┐
                     │            Speaker           │
                     └──────────────────────────────┘
```

The application separates reasoning from operating system primitives. The LLM has zero direct shell access; all capabilities are exposed via strongly-typed, schema-validated tools.

---

## 3. Target Environment & Resource Budget

- **Target OS**: Windows 11 Version 24H2 / 23H2 (ARM64)
- **Target Hardware**: Snapdragon X Elite / Plus, Surface Laptop 7th Edition, Surface Pro 11, ThinkPad T14s ARM
- **RAM**: 8 GB to 16 GB unified LPDDR5x
- **Idle CPU Footprint**: `< 0.5%` CPU utilization during wake-word listening
- **Memory Optimization Strategy**:
  - LLM weights remain in Ollama service memory space.
  - Whisper models are loaded lazily upon speech trigger with int8 quantization.
  - Piper synthesis streams audio directly to the speaker without large buffer allocations.
  - No background computer vision pipelines; native UI Automation trees are used instead.

---

## 4. Hardware & ARM64 Compatibility

| Subsystem | Preferred ARM64 Technology | Fallback Strategy |
| :--- | :--- | :--- |
| **LLM Inference** | Ollama ARM64 Windows Native / Qwen 2.5 7B | OpenAI-compatible server / Mock engine |
| **STT Engine** | `faster-whisper` (CTranslate2 ARM64 int8) | Whisper.cpp or local wav buffer |
| **Wake Word** | `openwakeword` via ONNX Runtime ARM64 | Energy VAD / Mock trigger |
| **TTS Engine** | Piper ONNX ARM64 binary | Windows Native SAPI (`System.Speech`) |
| **GUI Control** | `uiautomation` (Python accessibility tree) | Cross-platform virtual UI tree |
| **CLI Control** | PowerShell 7 / Windows PowerShell ARM64 | Native Windows cmd / sh fallback |
| **Browser** | Playwright Chromium (ARM64) | BeautifulSoup lightweight DOM parser |

---

## 5. Installation & Quick Start

### Automatic Installation (PowerShell)

Open an elevated PowerShell terminal on Windows 11 ARM64 and run:

```powershell
# Clone the repository
git clone https://github.com/example/assistant.git
cd assistant

# Run the automated ARM64 setup script
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

The script verifies Windows version, ARM64 architecture, Python 3.10+, creates a virtual environment, installs packages, tests Ollama connectivity, downloads Piper voice models, and executes subsystem diagnostics.

### Starting the Assistant

```powershell
# Start in voice listening mode
.\scripts\start.ps1

# Start in interactive text mode (no microphone needed)
.\scripts\start.ps1 -Text

# Start in dry-run mode (safe testing)
.\scripts\start.ps1 -Text -DryRun
```

---

## 6. Subsystem Setup

### Ollama & Local LLM Setup

1. Download and install Ollama for Windows from [ollama.com](https://ollama.com).
2. Start the daemon in PowerShell:
   ```powershell
   ollama serve
   ```
3. Pull the default production model:
   ```powershell
   ollama pull qwen2.5:7b
   ```
   *(For 8 GB RAM machines, use `ollama pull qwen2.5:3b` or `ollama pull qwen2.5:1.5b`).*

### Speech-to-Text (STT) Setup

1. Install `faster-whisper`:
   ```powershell
   pip install faster-whisper
   ```
2. The model (`base` or `small`) is downloaded automatically on first transcription into `data/models/whisper/`.

### Text-to-Speech (TTS) Setup

1. Piper is a fast, offline neural TTS engine. Download the Windows ARM64 or x64 binary from [Piper Releases](https://github.com/rhasspy/piper/releases).
2. Place `piper.exe` into your system `PATH` or `data/models/piper/`.
3. Download voice model files (`en_US-lessac-medium.onnx` and `en_US-lessac-medium.onnx.json`) using `download_models.ps1`.
4. *Fallback*: If Piper is not detected, the assistant automatically uses native Windows SAPI (`System.Speech.Synthesis.SpeechSynthesizer`).

### Wake Word Engine Setup

1. Install `openwakeword`:
   ```powershell
   pip install openwakeword onnxruntime
   ```
2. The default model is `hey_assistant` or `alexa`.

### Windows UI Automation Setup

Install the native accessibility tree library:
```powershell
pip install uiautomation
```

---

## 7. Configuration Reference

Configuration is managed via `.env` or system environment variables:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `LLM_PROVIDER` | `ollama` | Provider backend (`ollama`, `openai`, `mock`) |
| `LLM_MODEL` | `qwen2.5:7b` | Model name in local server |
| `LLM_HOST` | `http://localhost:11434` | Ollama or server HTTP endpoint |
| `WHISPER_MODEL` | `base` | Model size (`tiny`, `base`, `small`) |
| `WHISPER_COMPUTE_TYPE` | `int8` | Precision for CPU (`int8`, `float32`) |
| `TTS_ENGINE` | `piper` | TTS engine (`piper`, `windows_native`, `mock`) |
| `WAKEWORD_MODEL` | `hey_assistant` | Wake word identifier |
| `MAX_AGENT_STEPS` | `10` | Max steps allowed per task |
| `MAX_RETRIES` | `3` | Max retries upon tool/verification failure |
| `MAX_EXECUTION_TIME`| `120.0` | Maximum execution timeout in seconds |
| `DRY_RUN` | `false` | When true, simulates actions without modifying disk |

---

## 8. Execution Modes

### Voice Mode
```powershell
python main.py
```
Listens in idle state. Say *"hey assistant"* to wake. Speak your command (e.g. *"Open Notepad and type Hello World"*). The assistant executes, verifies, and speaks the result.

### CLI Text Debug Mode
```powershell
# Single-shot command
python main.py --text "Tell me how much free storage I have."

# Interactive REPL
python main.py --text
```

### Dry-Run Mode
```powershell
python main.py --text "Delete this folder." --dry-run
```
Simulates operations, displays risk ratings and verification plans without modifying disk or state.

### Self-Diagnostics
```powershell
python main.py --diagnostics
```

---

## 9. Security Model & Verification Protocol

The assistant treats the LLM as an untrusted reasoning engine.

1. **Risk Classification**:
   - `LOW`: Read-only queries (system stats, list files, search). Auto-approved.
   - `MEDIUM`: Non-destructive writes (create directory, launch app, web search).
   - `HIGH`: File deletion, task termination, PowerShell execution. **Requires explicit user authorization.**
   - `CRITICAL`: Partition formatting, registry deletion, security modifications. **Strictly blocked.**
2. **Command Safety Filtering**:
   - Blocks catastrophic patterns (`format c:`, `diskpart`, `bcdedit`, `mimikatz`, disabling Defender).
3. **Target Inspection**:
   - Protects Windows and System32 trees from path traversal and unauthorized mutation.
4. **Physical Verification**:
   - Actions are validated against operating system realities (file exists, process running, text present). Tasks are never marked successful without evidence.

---

## 10. Extending with New Tools

Create a new tool subclassing `BaseTool`:

```python
from tools.registry import BaseTool, registry
from core.schemas import RiskLevel, ToolResult, VerificationResult

class MyCustomTool(BaseTool):
    name = "custom.my_action"
    description = "Perform a custom administrative action."
    parameters = {
        "type": "object",
        "properties": {
            "param": {"type": "string"}
        },
        "required": ["param"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, param: str):
        # Implementation logic
        return {"result": f"Executed with {param}"}

    async def verify(self, arguments: dict, result: ToolResult) -> VerificationResult:
        # Check actual system state
        return VerificationResult(verified=True, reason="State confirmed")

registry.register(MyCustomTool())
```

---

## 11. Performance Tuning for 8–16 GB ARM Laptops

1. **Select Qwen 2.5 3B or 7B Q4_K_M**: Consumes only 2.2–4.5 GB RAM.
2. **Whisper int8 Quantization**: Reduces RAM footprint to ~200 MB for `base` and ~500 MB for `small`.
3. **Lazy Subsystem Loading**: Models remain unloaded until active wake-word detection triggers.

---

## 12. Troubleshooting & Diagnostics

Run:
```powershell
python main.py --diagnostics
```
Refer to `TROUBLESHOOTING.md` for common error codes and resolution steps.
