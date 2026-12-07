"""Unit tests for agent planning, execution loop, step retry, and verification recovery."""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from agent.agent import AutonomousAgent
from ai.llm_client import LLMClient
from core.schemas import ConversationalResponse, PlanResponse, ToolCallResponse

class TestAgentLoop(unittest.IsolatedAsyncioTestCase):

    async def test_agent_handles_conversational_response(self):
        llm = LLMClient(provider="mock")
        agent = AutonomousAgent(llm_client=llm)

        # Queue pure response
        llm.backend.queue_response(json.dumps({
            "type": "response",
            "message": "Hello, how can I assist you today?"
        }))

        res = await agent.handle("Hello")
        self.assertIsInstance(res, ConversationalResponse)
        self.assertEqual(res.message, "Hello, how can I assist you today?")

    async def test_agent_handles_clarification(self):
        llm = LLMClient(provider="mock")
        agent = AutonomousAgent(llm_client=llm)

        llm.backend.queue_response(json.dumps({
            "type": "clarification",
            "message": "Did you mean drive C or D?"
        }))

        res = await agent.handle("Check my drive")
        self.assertIn("Did you mean drive C or D?", res.message)

    async def test_agent_executes_single_tool(self):
        llm = LLMClient(provider="mock")
        agent = AutonomousAgent(llm_client=llm)

        llm.backend.queue_response(json.dumps({
            "type": "tool_call",
            "tool": "system.get_system_info",
            "arguments": {},
            "reason": "Get OS info"
        }))

        res = await agent.handle("What OS am I running?")
        self.assertIn("Running", res.message)

    async def test_agent_multi_step_execution(self):
        llm = LLMClient(provider="mock")
        agent = AutonomousAgent(llm_client=llm)

        # Heuristic for "Open Notepad and type Hello World" returns a 2-step plan
        res = await agent.handle("Open Notepad and type Hello World")
        self.assertIn("Completed task successfully across 2 verified steps.", res.message)

    async def test_agent_handles_tool_failure_honestly(self):
        llm = LLMClient(provider="mock")
        agent = AutonomousAgent(llm_client=llm)

        # Call a tool that fails (reading a non-existent file)
        llm.backend.queue_response(json.dumps({
            "type": "tool_call",
            "tool": "filesystem.read_file",
            "arguments": {"path": "completely_imaginary_file_987654.txt"},
            "reason": "Read non-existent file"
        }))

        res = await agent.handle("Read imaginary file")
        self.assertIn("I was unable to complete the action", res.message)
        self.assertIn("File not found", res.message)

if __name__ == "__main__":
    unittest.main()
