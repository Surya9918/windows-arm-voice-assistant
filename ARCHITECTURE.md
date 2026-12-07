# Architecture Documentation

## 1. System Architecture Principles

The Local Autonomous Voice Assistant is engineered around five fundamental design tenets:

1. **Separation of Reasoning and Execution**: The Large Language Model (LLM) is an untrusted planner. It emits structured JSON intents, never arbitrary shell scripts or uninspected OS commands.
2. **Local-First & Offline Privacy**: All models (STT, LLM, TTS, Wake Word) execute locally on the device. User audio and desktop data never leave the machine.
3. **Hardware Efficiency on Windows on ARM**:
   - ARM64-native Python 3.10+ wheels.
   - Low idle CPU usage via openWakeWord audio frame evaluation.
   - int8 CPU quantization for faster-whisper.
   - Lazy loading of heavy AI model weights.
4. **Verification-Driven Feedback**: The assistant never claims success based solely on whether an API call returned without throwing an exception. Physical state changes (files on disk, active process handles, accessibility control values, DOM states) must be confirmed.
5. **Security Gateways**: Every tool execution passes through a multi-tier security filter that evaluates risk and demands user confirmation for destructive actions.

---

## 2. Interaction Data Flow

```
[User Speech]
      │
      ▼
┌──────────────┐
│  Microphone  │ (16kHz PCM audio stream)
└──────┬───────┘
       ▼
┌──────────────┐
│ Wake Word    │ (openWakeWord: minimal idle CPU loop)
└──────┬───────┘
       ▼ (Wake word detected)
┌──────────────┐
│ Audio Stream │ (Energy / VAD detects speech boundaries)
└──────┬───────┘
       ▼
┌──────────────┐
│  faster-     │ (Offline STT with int8 quantization)
│   whisper    │
└──────┬───────┘
       ▼ (Natural language text)
┌──────────────┐
│  Autonomous  │ (Adds text to conversation context)
│    Agent     │
└──────┬───────┘
       ▼
┌──────────────┐
│  LLM Client  │ (Communicates with Ollama / Qwen 2.5 7B)
└──────┬───────┘
       ▼ (Strict JSON Schema validation)
┌──────────────┐
│  Structured  │ (ToolCallResponse, PlanResponse, Clarification, Response)
│    Parser    │
└──────┬───────┘
       ▼
┌──────────────┐
│   Security   │ (Inspects target path, command patterns, classifies risk)
│    Policy    │
└──────┬───────┘
       ▼
┌──────────────┐
│ Confirmation │ (Prompts user if Risk == HIGH or CRITICAL)
│   Manager    │
└──────┬───────┘
       ▼ (Authorized)
┌──────────────┐
│ Tool Registry│ (Executes safe tool: filesystem, GUI, cli, browser, app)
└──────┬───────┘
       ▼
┌──────────────┐
│ Execution    │ (Deterministic post-condition checks & semantic LLM verify)
│   Verifier   │
└──────┬───────┘
       ▼
┌──────────────┐
│ Piper Neural │ (Synthesizes spoken audio offline)
│     TTS      │
└──────┬───────┘
       ▼
[Speaker Output]
```

---

## 3. Core Component Breakdown

### 3.1 AI & Model Abstraction (`ai/`)
- `llm_client.py`: The single gateway to the local LLM. Features `BaseLLMBackend` and implementations for Ollama (`/api/generate`), OpenAI-compatible endpoints (`/v1/chat/completions`), and deterministic `MockLLMBackend` for unit testing.
- `prompts.py`: Defines the system prompt that forces the model into structured planning mode, describes tool schemas dynamically, and prohibits invented results.
- `parser.py`: Robust JSON extractor supporting raw JSON, markdown-wrapped JSON, and handles schema validation into Pydantic models.
- `planner.py`: Translates raw requests into executable plans, ensuring all referenced tools exist in `ToolRegistry`.
- `verifier.py`: Coordinates deterministic tool checks (`tool.verify()`) and semantic verifications to prevent false positive reports.

### 3.2 Security & Policy Engine (`security/`)
- `policy.py`: Classifies operations into `LOW`, `MEDIUM`, `HIGH`, and `CRITICAL`. Protects Windows operating system trees (`C:\Windows`, `C:\Program Files`, `/etc`, etc.) against path traversal.
- `command_filter.py`: Performs lexical and semantic pattern matching to detect and block destructive commands (`format`, `diskpart`, `bcdedit`, `mimikatz`, disabling Defender).
- `confirmation.py`: Manages interactive CLI and programmatic confirmation hooks for elevated operations.
- `audit.py`: Logs structured records into `logs/audit.log` with credential redaction.

### 3.3 Tool Subsystem (`tools/`)
- `registry.py`: Central singleton tool repository providing dynamic schema generation for LLM system prompts.
- `filesystem.py`: Normalizes paths, enforces boundary protections, provides create/read/write/search/delete operations with verification.
- `system.py`: Provides storage, RAM, CPU, OS version, and battery metrics.
- `processes.py`: Lists, searches, starts, and terminates processes.
- `applications.py`: Launches, detects, focuses, and closes Windows applications while tracking the most recently opened application in session state.
- `cli.py`: Controlled PowerShell execution with strict safety filtering.
- `gui.py`: Windows UI Automation via Microsoft UI Automation trees (no computer vision needed).
- `browser.py`: DOM-based web navigation and extraction via Playwright / BeautifulSoup.

### 3.4 Audio Subsystem (`audio/`)
- `microphone.py`: Captures 16 kHz 16-bit mono PCM with silence detection (VAD).
- `wakeword.py`: Implements openWakeWord with lazy activation.
- `stt.py`: Encapsulates faster-whisper with lazy weight loading and int8 CPU quantization.
- `tts.py`: Encapsulates Piper offline neural TTS with Windows SAPI fallback.
- `audio_manager.py`: Coordinates the full speech lifecycle.

### 3.5 Agent Loop (`agent/`)
- `agent.py`: Manages the planning, step iteration, retry, replan, and synthesis loop.
- `executor.py`: Executes tools, measures execution time, logs audit events, and runs verification.
- `permissions.py`: Connects policy evaluation with interactive confirmation.
- `context.py`: Tracks conversational turns and recently launched applications.
- `memory.py`: Optional persistent SQLite storage with JSON fallback for user preferences (never storing credentials).
