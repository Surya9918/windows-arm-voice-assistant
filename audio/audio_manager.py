"""Audio manager coordinating microphone, wake word, speech recognition, and text-to-speech."""

from typing import Optional
from core.events import EventBus
from core.logger import logger
from core.state import state
from audio.microphone import MicrophoneStream
from audio.stt import SpeechToText
from audio.tts import TextToSpeech
from audio.wakeword import WakeWordDetector

class AudioManager:
    """Orchestrates audio input/output lifecycles while preserving low system resource consumption."""

    def __init__(
        self,
        mic: MicrophoneStream = None,
        wakeword: WakeWordDetector = None,
        stt: SpeechToText = None,
        tts: TextToSpeech = None,
    ):
        self.mic = mic or MicrophoneStream()
        self.wakeword = wakeword or WakeWordDetector()
        self.stt = stt or SpeechToText()
        self.tts = tts or TextToSpeech()
        self.events = EventBus.get_instance()

    async def wait_for_wake_word(self) -> bool:
        """Blocks in low-power idle mode until wake-word is recognized."""
        state.is_listening = False
        self.events.emit("STATE_IDLE")
        detected = await self.wakeword.wait()
        if detected:
            state.is_listening = True
            self.events.emit("WAKE_WORD_DETECTED")
        return detected

    async def capture_and_transcribe(self) -> str:
        """Records voice command upon wake word and transcribes it offline."""
        logger.info("Listening for user voice command...")
        self.events.emit("RECORDING_START")
        audio_data = await self.mic.listen()
        self.events.emit("RECORDING_END")

        if not audio_data:
            logger.info("No audio captured or audio was below threshold.")
            return ""

        logger.info("Transcribing captured speech...")
        text = await self.stt.transcribe(audio_data)
        logger.info(f"Transcribed Text: '{text}'")
        return text

    async def speak(self, text: str) -> bool:
        """Outputs verbal response via offline TTS."""
        state.is_speaking = True
        try:
            self.events.emit("TTS_START", {"text": text})
            return await self.tts.speak(text)
        finally:
            state.is_speaking = False
            self.events.emit("TTS_END")
