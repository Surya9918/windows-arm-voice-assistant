"""Microphone capture subsystem with dynamic VAD, device enumeration, and robust error recovery."""

import asyncio
import math
import time
from typing import Optional

from config import (
    AUDIO_CHANNELS,
    AUDIO_CHUNK_SIZE,
    AUDIO_MAX_RECORD_SECONDS,
    AUDIO_SAMPLE_RATE,
    AUDIO_VAD_SILENCE_SECONDS,
)
from core.exceptions import AudioError
from core.logger import logger

class MicrophoneStream:
    """Records microphone audio, dynamically calibrates ambient noise, and detects end-of-speech silence."""

    def __init__(
        self,
        rate: int = AUDIO_SAMPLE_RATE,
        channels: int = AUDIO_CHANNELS,
        chunk_size: int = AUDIO_CHUNK_SIZE,
        silence_timeout: float = AUDIO_VAD_SILENCE_SECONDS,
        max_duration: float = AUDIO_MAX_RECORD_SECONDS,
    ):
        self.rate = rate
        self.channels = channels
        self.chunk_size = chunk_size
        self.silence_timeout = silence_timeout
        self.max_duration = max_duration
        self._simulated_audio_input: Optional[bytes] = None

    def queue_simulated_audio(self, pcm_bytes: bytes):
        """Allows injecting synthetic audio frames for headless testing and verification."""
        self._simulated_audio_input = pcm_bytes

    def _calculate_rms(self, chunk: bytes) -> float:
        """Calculates Root-Mean-Square energy of 16-bit PCM chunk."""
        if not chunk:
            return 0.0
        count = len(chunk) // 2
        if count == 0:
            return 0.0
        sum_squares = 0.0
        for i in range(count):
            sample = int.from_bytes(chunk[i * 2 : (i + 1) * 2], byteorder="little", signed=True)
            sum_squares += sample * sample
        return math.sqrt(sum_squares / count)

    async def listen(self, initial_threshold: float = 300.0) -> bytes:
        """Captures voice command, dynamically adjusting for ambient room noise."""
        if self._simulated_audio_input is not None:
            data = self._simulated_audio_input
            self._simulated_audio_input = None
            return data

        def _record():
            try:
                import pyaudio
            except ImportError:
                logger.warning("pyaudio driver not available in current environment. Returning empty audio frame.")
                return b""

            p = None
            stream = None
            try:
                p = pyaudio.PyAudio()

                # Verify that an input device exists
                device_count = p.get_device_count()
                has_input = False
                for i in range(device_count):
                    try:
                        dev_info = p.get_device_info_by_index(i)
                        if dev_info.get("maxInputChannels", 0) > 0:
                            has_input = True
                            break
                    except Exception:
                        pass

                if not has_input:
                    logger.warning("No microphone audio input devices found on this system.")
                    return b""

                stream = p.open(
                    format=pyaudio.paInt16,
                    channels=self.channels,
                    rate=self.rate,
                    input=True,
                    frames_per_buffer=self.chunk_size,
                )
            except OSError as e:
                logger.warning(f"Microphone access error or permission denied: {e}")
                if stream:
                    try:
                        stream.close()
                    except Exception:
                        pass
                if p:
                    try:
                        p.terminate()
                    except Exception:
                        pass
                return b""
            except Exception as e:
                logger.error(f"Unexpected error initializing microphone: {e}")
                if p:
                    p.terminate()
                return b""

            frames = []
            speech_started = False
            silence_start = None
            record_start = time.time()
            ambient_energies = []
            energy_threshold = initial_threshold

            try:
                while time.time() - record_start < self.max_duration:
                    try:
                        chunk = stream.read(self.chunk_size, exception_on_overflow=False)
                    except Exception as e:
                        logger.warning(f"Audio read error during recording: {e}")
                        break

                    frames.append(chunk)
                    rms = self._calculate_rms(chunk)

                    # Dynamic ambient calibration over the first 5 frames
                    if len(ambient_energies) < 5:
                        ambient_energies.append(rms)
                        if len(ambient_energies) == 5:
                            avg_ambient = sum(ambient_energies) / 5.0
                            energy_threshold = max(initial_threshold, avg_ambient * 1.5)

                    if rms > energy_threshold:
                        if not speech_started:
                            speech_started = True
                        silence_start = None
                    else:
                        if speech_started:
                            if silence_start is None:
                                silence_start = time.time()
                            elif time.time() - silence_start >= self.silence_timeout:
                                break
            finally:
                try:
                    stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
                try:
                    p.terminate()
                except Exception:
                    pass

            return b"".join(frames)

        return await asyncio.to_thread(_record)
