# Troubleshooting Guide & Operational FAQ

This guide resolves common setup, runtime, and model errors on Windows on ARM.

---

## 1. Quick Diagnostic Check

Before troubleshooting individual modules, run the built-in diagnostics suite:

```powershell
.\scripts\diagnostics.ps1
# or
python main.py --diagnostics
```

The report will display green checkmarks (`✓`) for healthy components and red marks (`✗`) with explicit remediation steps for misconfigured subsystems.

---

## 2. Common Issues & Solutions

### Issue A: "Cannot reach Ollama at http://localhost:11434"
- **Cause**: The Ollama background service is not running or is blocked by local firewall.
- **Remedy**:
  1. Open a new PowerShell terminal.
  2. Start the daemon:
     ```powershell
     ollama serve
     ```
  3. Verify Ollama is responsive:
     ```powershell
     curl http://localhost:11434/api/tags
     ```
  4. Ensure your model is downloaded:
     ```powershell
     ollama pull qwen2.5:7b
     ```

### Issue B: "PyAudio is not installed / Could not open microphone device"
- **Cause**: PortAudio C-bindings are missing or microphone privacy permissions are disabled in Windows.
- **Remedy**:
  1. Ensure microphone access is permitted:
     - Navigate to **Windows Settings → Privacy & Security → Microphone**.
     - Enable **"Let desktop apps access your microphone"**.
  2. Install pre-compiled PyAudio wheels:
     ```powershell
     pip install pyaudio
     ```
     *(If building from source fails, use pre-built wheels from Gohlke or conda-forge for ARM64).*

### Issue C: "Piper binary not found in PATH / TTS fallback active"
- **Cause**: Piper neural executable or model files were not downloaded.
- **Remedy**:
  1. Run the model download script:
     ```powershell
     powershell -ExecutionPolicy Bypass -File .\scripts\download_models.ps1
     ```
  2. Alternatively, rely on the automatic fallback to Windows native SAPI speech synthesis (`System.Speech`), which works out-of-the-box on Windows 11 with zero additional downloads.

### Issue D: "High CPU usage while idle"
- **Cause**: Microphone audio is being continuously transcribed rather than waiting for wake-word trigger.
- **Remedy**:
  1. Ensure `WAKEWORD_ENGINE=openwakeword` is set in `.env`.
  2. Verify that openWakeWord is monitoring small audio frames (1280 samples) and that `SpeechToText.transcribe()` is only invoked after wake-word detection returns true.

### Issue E: "Action blocked by security policy" / "User declined authorization"
- **Cause**: The assistant attempted a `HIGH` risk action (e.g. deleting a folder or killing a process) and either user confirmation was denied or standard input was unavailable.
- **Remedy**:
  - When prompted on the terminal:
    ```text
    Do you confirm this action? [yes/NO]:
    ```
    Enter `yes` or `y`.
  - For automated test suites or non-interactive execution, run with `AUTO_CONFIRM_HIGH_RISK=true` or use `--dry-run`.

### Issue F: "faster-whisper crashes or runs slowly"
- **Cause**: Incompatible compute type or lack of int8 quantization on ARM64 CPU.
- **Remedy**:
  - In `config.py` or `.env`, ensure:
    ```env
    WHISPER_DEVICE=cpu
    WHISPER_COMPUTE_TYPE=int8
    ```
  - `int8` quantization uses ARM NEON vector instructions efficiently and consumes roughly one-third the memory of FP32.

---

## 3. Logs & Observability

- **Application Logs**: Located at `data/logs/assistant.log` (rotating, 10 MB chunks). Contains informational traces, timestamps, and stack traces.
- **Security Audit Logs**: Located at `data/logs/audit.log`. Contains tamper-evident records of all tool calls, risk levels, authorization decisions, and verification outcomes.
- Passwords, API tokens, and credentials are automatically redacted by `SensitiveDataFilter`.
