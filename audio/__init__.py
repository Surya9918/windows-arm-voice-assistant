"""Audio subsystem: capture, wake-word detection, speech-to-text, and text-to-speech."""

from .microphone import MicrophoneStream
from .wakeword import WakeWordDetector
from .stt import SpeechToText
from .tts import TextToSpeech
from .audio_manager import AudioManager

__all__ = [
    "MicrophoneStream",
    "WakeWordDetector",
    "SpeechToText",
    "TextToSpeech",
    "AudioManager",
]
