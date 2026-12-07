"""Unit tests for audio capture, wake-word detection, STT transcription, and TTS speech synthesis."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from audio.audio_manager import AudioManager
from audio.microphone import MicrophoneStream
from audio.stt import SpeechToText
from audio.tts import TextToSpeech
from audio.wakeword import WakeWordDetector

class TestAudioSubsystem(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.mic = MicrophoneStream()
        self.wakeword = WakeWordDetector(engine_type="mock")
        self.stt = SpeechToText()
        self.tts = TextToSpeech(engine="mock")
        self.audio_manager = AudioManager(
            mic=self.mic,
            wakeword=self.wakeword,
            stt=self.stt,
            tts=self.tts
        )

    async def test_microphone_simulated_audio(self):
        dummy_pcm = b"\x00\x01" * 100
        self.mic.queue_simulated_audio(dummy_pcm)
        recorded = await self.mic.listen()
        self.assertEqual(recorded, dummy_pcm)

    async def test_wakeword_trigger(self):
        self.wakeword.trigger_mock()
        detected = await self.wakeword.wait()
        self.assertTrue(detected)

    async def test_stt_transcription(self):
        self.stt.queue_mock_transcription("Open Notepad")
        text = await self.stt.transcribe(b"dummy")
        self.assertEqual(text, "Open Notepad")

    async def test_tts_speak(self):
        success = await self.tts.speak("Task complete.")
        self.assertTrue(success)
        self.assertEqual(self.tts.last_spoken, "Task complete.")

    async def test_audio_manager_pipeline(self):
        self.wakeword.trigger_mock()
        self.mic.queue_simulated_audio(b"\x00\x01" * 200)
        self.stt.queue_mock_transcription("Open my browser")

        detected = await self.audio_manager.wait_for_wake_word()
        self.assertTrue(detected)

        text = await self.audio_manager.capture_and_transcribe()
        self.assertEqual(text, "Open my browser")

        spoken = await self.audio_manager.speak("Browser opened.")
        self.assertTrue(spoken)

if __name__ == "__main__":
    unittest.main()
