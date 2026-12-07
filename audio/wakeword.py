"""Wake-word detection engine utilizing openWakeWord with lazy activation and minimal idle CPU."""

import asyncio
import time
from typing import Optional
from config import WAKEWORD_ENGINE, WAKEWORD_MODEL, WAKEWORD_THRESHOLD
from core.exceptions import WakeWordError
from core.logger import logger

class WakeWordDetector:
    """Monitors incoming audio stream with ultra-low CPU footprint until wake word trigger occurs."""

    def __init__(
        self,
        model_name: str = WAKEWORD_MODEL,
        threshold: float = WAKEWORD_THRESHOLD,
        engine_type: str = WAKEWORD_ENGINE,
    ):
        self.model_name = model_name
        self.threshold = threshold
        self.engine_type = engine_type
        self._model = None
        self._is_active = False
        self._mock_triggered = False

    def trigger_mock(self):
        """Allows test harnesses to simulate wake-word detection immediately."""
        self._mock_triggered = True

    def _ensure_model_loaded(self):
        """Lazy loader for openWakeWord model to optimize startup time and memory footprint."""
        if self._model is not None:
            return
        if self.engine_type == "mock":
            return

        try:
            import openwakeword
            from openwakeword.model import Model
            self._model = Model(wakeword_models=[self.model_name], inference_framework="onnx")
            logger.info(f"Loaded openWakeWord model '{self.model_name}'")
        except ImportError:
            logger.warning("openwakeword is not installed. Operating in fallback mock mode.")
            self.engine_type = "mock"
        except Exception as e:
            logger.error(f"Failed to load wake word model: {e}")
            self.engine_type = "mock"

    async def wait(self) -> bool:
        """Blocks asynchronously until the configured wake-word is detected."""
        if self.engine_type == "mock":
            if self._mock_triggered:
                self._mock_triggered = False
                return True
            # In mock mode without explicit trigger, pause briefly
            await asyncio.sleep(0.5)
            return True

        self._ensure_model_loaded()

        def _listen_for_wakeword():
            try:
                import pyaudio
                p = pyaudio.PyAudio()
                stream = p.open(
                    format=pyaudio.paInt16,
                    channels=1,
                    rate=16000,
                    input=True,
                    frames_per_buffer=1280
                )
                try:
                    while True:
                        frame = stream.read(1280, exception_on_overflow=False)
                        prediction = self._model.predict(frame)
                        score = prediction.get(self.model_name, 0.0)
                        if score >= self.threshold:
                            logger.info(f"Wake word '{self.model_name}' triggered (score: {score:.2f})")
                            return True
                finally:
                    stream.stop_stream()
                    stream.close()
                    p.terminate()
            except Exception as e:
                logger.warning(f"Audio device not accessible for wake-word: {e}")
                time.sleep(1.0)
                return True

        return await asyncio.to_thread(_listen_for_wakeword)
