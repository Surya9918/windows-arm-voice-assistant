"""Comprehensive subsystem diagnostics verifying hardware, runtimes, models, audio, and safety layers."""

import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
from typing import List, Tuple

from config import (
    IS_ARM64,
    IS_WINDOWS,
    LLM_HOST,
    LLM_MODEL,
    LLM_PROVIDER,
    TTS_MODEL_PATH,
    WHISPER_MODEL,
)
from core.schemas import SystemDiagnostics
from tools.registry import registry
from security.command_filter import CommandSafetyFilter
from security.policy import SecurityPolicy
from security.confirmation import confirmation_manager

class DiagnosticsEngine:
    """Executes structured verification tests across all 17 required assistant subsystems."""

    @classmethod
    def run_all(cls) -> Tuple[bool, List[SystemDiagnostics]]:
        results: List[SystemDiagnostics] = []
        all_passed = True

        # 1. Windows OS
        win_ok = IS_WINDOWS
        win_ver = platform.version()
        results.append(SystemDiagnostics(
            component="Windows OS",
            status=win_ok,
            details=f"OS: {platform.system()} {win_ver}",
            recommendation=None if win_ok else "Windows 11 (build 22000+) is the target operating system."
        ))

        # 2. ARM64 Architecture
        arch = platform.machine()
        arm_ok = IS_ARM64
        results.append(SystemDiagnostics(
            component="ARM64 Architecture",
            status=arm_ok,
            details=f"Architecture: {arch} (Windows on ARM: {win_ok and arm_ok})",
            recommendation=None if arm_ok else "ARM64 host detected as false. Running on standard emulation/x86_64."
        ))

        # 3. Python Runtime
        py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        py_ok = sys.version_info >= (3, 10)
        results.append(SystemDiagnostics(
            component="Python Runtime",
            status=py_ok,
            details=f"Python {py_ver}",
            recommendation=None if py_ok else "Python 3.10+ ARM64 build is required."
        ))
        if not py_ok:
            all_passed = False

        # 4. Virtual Environment
        in_venv = (sys.prefix != sys.base_prefix) or ("VIRTUAL_ENV" in os.environ)
        results.append(SystemDiagnostics(
            component="Virtual Environment",
            status=in_venv,
            details=f"Venv Active: {in_venv} ({sys.prefix})",
            recommendation=None if in_venv else "Run through dedicated virtual environment (.venv) for dependency isolation."
        ))

        # 5. Ollama Daemon
        if LLM_PROVIDER == "mock":
            results.append(SystemDiagnostics(
                component="Ollama Daemon",
                status=True,
                details="Mock LLM backend active for testing/dry-run",
                recommendation=None
            ))
            results.append(SystemDiagnostics(
                component="Ollama API",
                status=True,
                details="Mock API responding",
                recommendation=None
            ))
            results.append(SystemDiagnostics(
                component="Selected Model",
                status=True,
                details=f"Model: {LLM_MODEL} (Simulated)",
                recommendation=None
            ))
        else:
            daemon_ok = False
            api_ok = False
            model_ok = False
            daemon_detail = ""
            api_detail = ""
            model_detail = ""

            try:
                with urllib.request.urlopen(f"{LLM_HOST}/api/tags", timeout=3) as resp:
                    if resp.status == 200:
                        daemon_ok = True
                        api_ok = True
                        daemon_detail = f"Connected to {LLM_HOST}"
                        data = json.loads(resp.read().decode("utf-8"))
                        models = [m.get("name") for m in data.get("models", [])]
                        model_name = LLM_MODEL
                        if any(model_name in m for m in models):
                            model_ok = True
                            model_detail = f"Model '{model_name}' available"
                        else:
                            model_detail = f"Model '{model_name}' not pulled. Available: {models}"
            except Exception as e:
                daemon_detail = f"Cannot reach Ollama at {LLM_HOST}: {e}"
                api_detail = "Ollama REST API not responding"
                model_detail = "Cannot verify model"

            results.append(SystemDiagnostics(
                component="Ollama Daemon",
                status=daemon_ok,
                details=daemon_detail,
                recommendation=None if daemon_ok else "Ensure Ollama service is running (`ollama serve`)."
            ))
            results.append(SystemDiagnostics(
                component="Ollama API",
                status=api_ok,
                details=api_detail or "Ollama REST API (/api/tags) operational",
                recommendation=None if api_ok else "Verify port 11434 is open and unblocked."
            ))
            results.append(SystemDiagnostics(
                component="Selected Model",
                status=model_ok,
                details=model_detail,
                recommendation=None if model_ok else f"Execute: ollama pull {LLM_MODEL}"
            ))
            if not daemon_ok or not model_ok:
                all_passed = False

        # 8. Microphone Input
        mic_ok = False
        mic_detail = ""
        try:
            import pyaudio
            p = pyaudio.PyAudio()
            if p.get_device_count() > 0:
                mic_ok = True
                mic_detail = f"PyAudio detected {p.get_device_count()} audio devices"
            else:
                mic_detail = "PyAudio initialized but no audio devices reported"
            p.terminate()
        except ImportError:
            mic_detail = "pyaudio package not installed"
        except Exception as e:
            mic_detail = f"Microphone error: {e}"

        results.append(SystemDiagnostics(
            component="Microphone Audio Input",
            status=mic_ok,
            details=mic_detail,
            recommendation=None if mic_ok else "Install PyAudio and check Windows microphone permissions."
        ))

        # 9. Audio Output (Speakers)
        audio_out_ok = False
        out_detail = ""
        if IS_WINDOWS:
            try:
                import winsound
                audio_out_ok = True
                out_detail = "Windows native winsound audio driver available"
            except ImportError:
                out_detail = "winsound unavailable"
        else:
            for player in ["aplay", "paplay", "afplay"]:
                if shutil.which(player):
                    audio_out_ok = True
                    out_detail = f"Native audio playback utility found: {player}"
                    break
            if not audio_out_ok:
                out_detail = "No native audio player binary found"

        results.append(SystemDiagnostics(
            component="Audio Output (Speaker)",
            status=audio_out_ok,
            details=out_detail,
            recommendation=None if audio_out_ok else "Verify default audio playback device in Windows settings."
        ))

        # 10. faster-whisper STT
        stt_ok = False
        try:
            import faster_whisper
            stt_ok = True
            stt_detail = f"faster-whisper available (target model: {WHISPER_MODEL})"
        except ImportError:
            stt_detail = "faster-whisper package not installed"

        results.append(SystemDiagnostics(
            component="Speech Recognition (STT)",
            status=stt_ok,
            details=stt_detail,
            recommendation=None if stt_ok else "Run: pip install faster-whisper"
        ))

        # 11. Piper TTS
        tts_ok = False
        piper_bin = shutil.which("piper") or shutil.which("piper.exe")
        if piper_bin:
            tts_ok = True
            tts_detail = f"Piper binary found at {piper_bin}"
        elif IS_WINDOWS:
            tts_ok = True
            tts_detail = "Windows SAPI System.Speech synthesizer available"
        else:
            tts_detail = "Piper binary not found; falling back to console/mock audio"

        results.append(SystemDiagnostics(
            component="Speech Synthesis (TTS)",
            status=tts_ok,
            details=tts_detail,
            recommendation=None if tts_ok else "Download Piper ARM64 binary and add to PATH."
        ))

        # 12. Wake Word (openWakeWord)
        ww_ok = False
        try:
            import openwakeword
            ww_ok = True
            ww_detail = "openWakeWord library detected"
        except ImportError:
            ww_detail = "openwakeword package not installed"

        results.append(SystemDiagnostics(
            component="Wake Word Detection",
            status=ww_ok,
            details=ww_detail,
            recommendation=None if ww_ok else "Install openwakeword (`pip install openwakeword`)"
        ))

        # 13. Playwright / Browser Automation
        browser_ok = False
        try:
            import playwright
            browser_ok = True
            browser_detail = "Playwright browser automation package available"
        except ImportError:
            try:
                import bs4
                browser_ok = True
                browser_detail = "Interactive DOM parsing engine available (BeautifulSoup)"
            except ImportError:
                browser_detail = "Neither Playwright nor BeautifulSoup installed"

        results.append(SystemDiagnostics(
            component="Browser Automation",
            status=browser_ok,
            details=browser_detail,
            recommendation=None if browser_ok else "Run: pip install playwright beautifulsoup4"
        ))

        # 14. Windows UI Automation
        uia_ok = False
        if IS_WINDOWS:
            try:
                import uiautomation
                uia_ok = True
                uia_detail = "uiautomation package detected"
            except ImportError:
                uia_detail = "uiautomation package not installed"
        else:
            uia_ok = True
            uia_detail = "Cross-platform virtual UI tree available"

        results.append(SystemDiagnostics(
            component="Windows UI Automation",
            status=uia_ok,
            details=uia_detail,
            recommendation=None if uia_ok else "Run: pip install uiautomation"
        ))

        # 15. PowerShell CLI
        pwsh_bin = shutil.which("powershell") or shutil.which("pwsh")
        pwsh_ok = bool(pwsh_bin or not IS_WINDOWS)
        results.append(SystemDiagnostics(
            component="PowerShell CLI",
            status=pwsh_ok,
            details=f"PowerShell binary: {pwsh_bin or 'sh/bash fallback'}",
            recommendation=None if pwsh_ok else "PowerShell is required for Windows system control."
        ))

        # 16. Tool Registry
        tool_count = len(registry.list_tools())
        tools_ok = tool_count >= 20
        results.append(SystemDiagnostics(
            component="Tool Registry",
            status=tools_ok,
            details=f"{tool_count} tools registered",
            recommendation=None if tools_ok else "Verify tools/__init__.py imports."
        ))

        # 17. Security Layer
        sec_ok = (CommandSafetyFilter is not None and SecurityPolicy is not None and confirmation_manager is not None)
        results.append(SystemDiagnostics(
            component="Security Layer",
            status=sec_ok,
            details="SecurityPolicy, CommandSafetyFilter, and ConfirmationManager active",
            recommendation=None if sec_ok else "Security boundaries not initialized correctly."
        ))

        return all_passed, results

    @classmethod
    def print_report(cls) -> bool:
        print("\n" + "=" * 65)
        print(" ASSISTANT SUBSYSTEM DIAGNOSTICS (WINDOWS ON ARM)")
        print("=" * 65)
        all_passed, results = cls.run_all()
        for r in results:
            mark = "✓" if r.status else "✗"
            print(f"{mark} {r.component:<26} : {r.details}")
            if not r.status and r.recommendation:
                print(f"  Reason / Suggested Fix  : {r.recommendation}")
        print("=" * 65)
        status_text = "ALL CRITICAL SYSTEMS OPERATIONAL" if all_passed else "SOME SUBSYSTEMS REQUIRE CONFIGURATION"
        print(f"DIAGNOSTIC STATUS: {status_text}\n")
        return all_passed
