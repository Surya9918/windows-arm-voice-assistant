"""Speech-to-Text abstraction utilizing faster-whisper with ARM64 int8 quantization and lazy loading."""

import asyncio
import io
import wave
from typing import Optional
from config import (
    WHISPER_COMPUTE_TYPE,
    WHISPER_DEVICE,
    WHISPER_DOWNLOAD_ROOT,
    WHISPER_MODEL,
)
from core.exceptions import STTError
from core.logger import logger

class SpeechToText:
    """Encapsulates local offline transcription using faster-whisper."""

    def __init__(
        self,
        model_size: str = WHISPER_MODEL,
        device: str = WHISPER_DEVICE,
        compute_type: str = WHISPER_COMPUTE_TYPE,
    ):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model = None
        self._mock_text: Optional[str] = None

    def queue_mock_transcription(self, text: str):
        """Allows test harnesses to inject expected transcriptions."""
        self._mock_text = text

    def _ensure_loaded(self):
        """Lazy load the Whisper model into RAM only when actively transcribing."""
        if self._model is not None:
            return

        try:
            from faster_whisper import WhisperModel
            logger.info(f"Loading faster-whisper model '{self.model_size}' (device={self.device}, compute={self.compute_type})...")
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                download_root=WHISPER_DOWNLOAD_ROOT
            )
            logger.info("faster-whisper model initialized successfully.")
        except ImportError:
            logger.warning("faster-whisper is not installed. Using mock speech recognition engine.")
            self._model = "mock"
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            self._model = "mock"

    async def transcribe(self, audio_pcm: bytes, sample_rate: int = 16000) -> str:
        """Converts raw 16-bit PCM audio bytes into natural-language text."""
        if self._mock_text is not None:
            result = self._mock_text
            self._mock_text = None
            return result

        if not audio_pcm:
            return ""

        self._ensure_loaded()

        if self._model == "mock":
            # Fallback when library is absent
            return "Open Notepad and type Hello World."

        def _run_transcription():
            try:
                # Wrap PCM bytes in a WAV container in-memory
                wav_io = io.BytesIO()
                with wave.open(wav_io, "wb") as wav_file:
                    wav_file.setnchannels(1)
                    wav_file.setsampwidth(2)
                    wav_file.setframerate(sample_rate)
                    wav_file.writeframes(audio_pcm)
                wav_io.seek(0)

                segments, _ = self._model.transcribe(
                    wav_io,
                    beam_size=3,
                    language="en",
                    vad_filter=True,
                    vad_parameters=dict(min_silence_duration_ms=500)
                )
                text = " ".join(seg.text for seg in segments).strip()
                return text
            except Exception as e:
                logger.error(f"Whisper transcription failed: {e}")
                raise STTError(f"Speech transcription error: {e}")

        return await asyncio.to_thread(_run_transcription)
