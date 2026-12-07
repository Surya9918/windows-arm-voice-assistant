"""Main application entry point supporting Voice loop, CLI text debugging, and Diagnostics."""

import argparse
import asyncio
import os
import sys

# Ensure assistant package is in Python search path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
from core.logger import logger
from core.state import state
from agent.agent import AutonomousAgent
from audio.audio_manager import AudioManager
from diagnostics import DiagnosticsEngine

async def run_voice_loop(agent: AutonomousAgent, audio: AudioManager):
    """Primary asynchronous voice assistant loop."""
    logger.info("Initializing Local Autonomous Voice Assistant for Windows on ARM...")
    logger.info(f"Wake word active: '{config.WAKEWORD_MODEL}'. Listening for invocation...")
    print(f"\n[ASSISTANT READY] Say '{config.WAKEWORD_MODEL}' to activate. (Press Ctrl+C to terminate)\n")

    while True:
        try:
            # 1. Low-power idle state waiting for wake word
            await audio.wait_for_wake_word()

            # 2. Record speech upon wake word trigger
            transcribed_text = await audio.capture_and_transcribe()
            if not transcribed_text or not transcribed_text.strip():
                continue

            print(f"\nUser: {transcribed_text}")

            # 3. Agent planning, execution, and verification loop
            result = await agent.handle(transcribed_text)
            print(f"Assistant: {result.message}\n")

            # 4. Speak natural language response through offline TTS
            await audio.speak(result.message)

        except (KeyboardInterrupt, asyncio.CancelledError):
            logger.info("Assistant shutting down on user interrupt.")
            break
        except Exception as e:
            logger.error(f"Error in main assistant loop: {e}", exc_info=True)
            await asyncio.sleep(1.0)

async def run_text_mode(agent: AutonomousAgent, query: str = None):
    """CLI text debug mode bypassing audio capture and wake word."""
    if query:
        # Single-shot command execution
        logger.info(f"Executing single-shot text command: '{query}'")
        result = await agent.handle(query)
        print(f"\nAssistant: {result.message}\n")
        return

    # Interactive REPL
    print("\n" + "=" * 60)
    print("ASSISTANT INTERACTIVE TEXT DEBUG REPL")
    print("Type your command and press Enter. Type 'exit' or 'quit' to stop.")
    print("=" * 60 + "\n")

    while True:
        try:
            user_input = input("User> ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("exit", "quit", "q"):
                print("Exiting interactive mode.")
                break

            result = await agent.handle(user_input)
            print(f"\nAssistant: {result.message}\n")
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
            break

def main():
    parser = argparse.ArgumentParser(
        description="Local Autonomous Voice Assistant for Windows on ARM",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--text",
        nargs="?",
        const="",
        help="Run in CLI text mode bypassing audio capture. Provide optional query for single-shot execution."
    )
    parser.add_argument(
        "--diagnostics",
        action="store_true",
        help="Run system and subsystem diagnostics report and exit."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Execute in non-destructive mock mode."
    )
    args = parser.parse_args()

    if args.dry_run:
        config.DRY_RUN = True
        os.environ["DRY_RUN"] = "true"
        logger.info("Operating in DRY_RUN mode. Destructive actions will be simulated.")

    if args.diagnostics:
        passed = DiagnosticsEngine.print_report()
        sys.exit(0 if passed else 1)

    agent = AutonomousAgent()
    audio = AudioManager()

    if args.text is not None:
        asyncio.run(run_text_mode(agent, query=args.text if args.text != "" else None))
    else:
        asyncio.run(run_voice_loop(agent, audio))

if __name__ == "__main__":
    main()
