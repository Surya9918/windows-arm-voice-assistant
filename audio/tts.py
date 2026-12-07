"""Offline Text-to-Speech synthesis utilizing Piper neural models with native Windows audio playback."""

import asyncio
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Optional

from config import (
    IS_WINDOWS,
    TTS_CONFIG_PATH,
    TTS_ENGINE,
    TTS_MODEL_PATH,
    TTS_VOICE,
)
from core.exceptions import TTSError
from core.logger import logger

class TextToSpeech:
    """Offline neural TTS engine wrapper generating WAV audio and routing to system speakers."""

    def __init__(
        self,
        engine: str = TTS_ENGINE,
        model_path: str = TTS_MODEL_PATH,
        config_path: str = TTS_CONFIG_PATH,
        voice_name: str = TTS_VOICE,
    ):
        self.engine = engine
        self.model_path = Path(model_path)
        self.config_path = Path(config_path)
        self.voice_name = voice_name
        self.last_spoken: Optional[str] = None

    async def speak(self, text: str) -> bool:
        """Synthesizes speech to WAV audio and plays it through native Windows audio output."""
        if not text or not text.strip():
            return True

        self.last_spoken = text
        logger.info(f"TTS Synthesizing: '{text}'")

        # 1. Real Piper Neural TTS execution
        piper_exe = shutil.which("piper") or shutil.which("piper.exe")
        if piper_exe and self.model_path.exists():
            success = await self._speak_piper(piper_exe, text)
            if success:
                return True

        # 2. Windows Native SAPI Speech Synthesizer fallback
        if IS_WINDOWS:
            return await self._speak_windows_sapi(text)

        # 3. Cross-platform / Headless fallback
        logger.info(f"[SPEECH SYNTHESIS (FALLBACK)]: {text}")
        return True

    async def _speak_piper(self, piper_binary: str, text: str) -> bool:
        """Generates WAV file via Piper and routes to real audio device without Console.Beep()."""
        temp_wav = None
        try:
            fd, temp_wav = tempfile.mkstemp(suffix=".wav")
            os.close(fd)

            def _synthesize_and_play():
                try:
                    # Synthesize text directly to output WAV file
                    piper_cmd = [
                        piper_binary,
                        "--model", str(self.model_path),
                        "--output_file", temp_wav
                    ]
                    if self.config_path.exists():
                        piper_cmd.extend(["--config", str(self.config_path)])

                    proc = subprocess.Popen(
                        piper_cmd,
                        stdin=subprocess.PIPE,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                    proc.communicate(input=text.encode("utf-8"), timeout=15)
                    if proc.returncode != 0 or not os.path.exists(temp_wav) or os.path.getsize(temp_wav) == 0:
                        logger.warning("Piper failed to generate valid WAV audio.")
                        return False

                    # Playback audio through real audio hardware
                    return self._play_wav_file(temp_wav)
                except Exception as e:
                    logger.error(f"Error during Piper synthesis/playback: {e}")
                    return False

            return await asyncio.to_thread(_synthesize_and_play)
        finally:
            if temp_wav and os.path.exists(temp_wav):
                try:
                    os.remove(temp_wav)
                except Exception:
                    pass

    def _play_wav_file(self, wav_path: str) -> bool:
        """Plays a WAV file through the operating system audio stack."""
        if IS_WINDOWS:
            # 1. Native Python winsound (instant zero-dependency C-API playback)
            try:
                import winsound
                winsound.PlaySound(wav_path, winsound.SND_FILENAME)
                return True
            except Exception:
                pass

            # 2. Windows PowerShell SoundPlayer
            try:
                escaped_path = wav_path.replace("'", "''")
                cmd = [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    f"(New-Object System.Media.SoundPlayer '{escaped_path}').PlaySync()"
                ]
                subprocess.run(cmd, check=True, timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
            except Exception as e:
                logger.warning(f"Windows SoundPlayer playback error: {e}")
                return False
        else:
            # Linux / macOS native player (aplay / paplay / afplay)
            for player in ["aplay", "paplay", "afplay"]:
                player_bin = shutil.which(player)
                if player_bin:
                    try:
                        subprocess.run([player_bin, wav_path], check=True, timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return True
                    except Exception:
                        pass
            return True

    async def _speak_windows_sapi(self, text: str) -> bool:
        """Uses Microsoft Windows SAPI SpeechSynthesizer for offline voice output."""
        def _run_sapi():
            try:
                escaped = text.replace("'", "''").replace('"', '`"')
                cmd = [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    f"Add-Type -AssemblyName System.Speech; $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; $synth.Speak('{escaped}')"
                ]
                res = subprocess.run(cmd, capture_output=True, timeout=20)
                return res.returncode == 0
            except Exception as e:
                logger.error(f"Windows SAPI speech error: {e}")
                return False

        return await asyncio.to_thread(_run_sapi)

# Compatibility alias
TTS = TextToSpeech
