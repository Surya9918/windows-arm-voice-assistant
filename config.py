"""
Configuration module for the Local Autonomous Voice Assistant for Windows on ARM.
Centralizes environment variables, hardware/platform settings, paths, and timeouts.
Designed for low-resource environments (8-16 GB RAM, ARM64 architecture).
"""

import os
import sys
import platform
from pathlib import Path
from typing import Optional

# Base paths
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = DATA_DIR / "logs"
CACHE_DIR = DATA_DIR / "cache"
MEMORY_DIR = DATA_DIR / "memory"
MODELS_DIR = DATA_DIR / "models"

# Ensure runtime directories exist
for directory in (LOGS_DIR, CACHE_DIR, MEMORY_DIR, MODELS_DIR):
    directory.mkdir(parents=True, exist_ok=True)

# Hardware & Platform Detection
IS_WINDOWS = sys.platform == "win32"
IS_ARM64 = platform.machine().lower() in ("arm64", "aarch64")

# Execution Mode
DRY_RUN = os.getenv("DRY_RUN", "false").lower() in ("true", "1", "yes")
DEBUG = os.getenv("DEBUG", "false").lower() in ("true", "1", "yes")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

# LLM Configuration
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()  # ollama, openai, mock
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:7b")
LLM_HOST = os.getenv("LLM_HOST", "http://localhost:11434")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "60.0"))
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.1"))

# Audio / STT (Speech-to-Text) Configuration
# faster-whisper settings optimized for ARM64 CPU
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")  # tiny, base, small
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")  # int8 is best for ARM64 CPU
WHISPER_DOWNLOAD_ROOT = str(MODELS_DIR / "whisper")

# Audio / TTS (Text-to-Speech) Configuration
TTS_ENGINE = os.getenv("TTS_ENGINE", "piper").lower()  # piper, windows_native, mock
TTS_MODEL_PATH = os.getenv("TTS_MODEL_PATH", str(MODELS_DIR / "piper" / "en_US-lessac-medium.onnx"))
TTS_CONFIG_PATH = os.getenv("TTS_CONFIG_PATH", str(MODELS_DIR / "piper" / "en_US-lessac-medium.onnx.json"))
TTS_VOICE = os.getenv("TTS_VOICE", "en_US-lessac-medium")

# Audio / Wake Word Configuration
WAKEWORD_ENGINE = os.getenv("WAKEWORD_ENGINE", "openwakeword").lower()  # openwakeword, mock
WAKEWORD_MODEL = os.getenv("WAKEWORD_MODEL", "hey_assistant")
WAKEWORD_THRESHOLD = float(os.getenv("WAKEWORD_THRESHOLD", "0.5"))

# Audio Capture Hardware Defaults
AUDIO_SAMPLE_RATE = int(os.getenv("AUDIO_SAMPLE_RATE", "16000"))
AUDIO_CHANNELS = int(os.getenv("AUDIO_CHANNELS", "1"))
AUDIO_CHUNK_SIZE = int(os.getenv("AUDIO_CHUNK_SIZE", "1280"))
AUDIO_VAD_SILENCE_SECONDS = float(os.getenv("AUDIO_VAD_SILENCE_SECONDS", "1.5"))
AUDIO_MAX_RECORD_SECONDS = float(os.getenv("AUDIO_MAX_RECORD_SECONDS", "15.0"))

# Agent Loop & Execution Limits
MAX_AGENT_STEPS = int(os.getenv("MAX_AGENT_STEPS", "10"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
MAX_EXECUTION_TIME = float(os.getenv("MAX_EXECUTION_TIME", "120.0"))
MAX_CONTEXT_TURNS = int(os.getenv("MAX_CONTEXT_TURNS", "5"))

# Security Policy Configuration
AUTO_CONFIRM_HIGH_RISK = os.getenv("AUTO_CONFIRM_HIGH_RISK", "false").lower() in ("true", "1", "yes")
SAFE_DESKTOP_DIR = os.getenv("SAFE_DESKTOP_DIR", str(Path.home() / "Desktop"))
SAFE_DOCUMENTS_DIR = os.getenv("SAFE_DOCUMENTS_DIR", str(Path.home() / "Documents"))

# Database paths
MEMORY_DB_PATH = str(MEMORY_DIR / "assistant_memory.db")
AUDIT_LOG_PATH = str(LOGS_DIR / "audit.log")
APP_LOG_PATH = str(LOGS_DIR / "assistant.log")
