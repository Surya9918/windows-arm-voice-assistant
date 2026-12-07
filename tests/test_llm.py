"""Unit tests for LLM client, prompt templates, JSON extraction, and schema parsing."""

import json
import unittest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ai.llm_client import LLMClient, MockLLMBackend
from ai.parser import StructuredOutputParser
from core.exceptions import LLMParseError
from core.schemas import (
    ClarificationResponse,
    ConversationalResponse,
    PlanResponse,
    ToolCallResponse,
)

class TestLLMParser(unittest.TestCase):

    def test_parse_tool_call_json(self):
        raw = '{"type": "tool_call", "tool": "filesystem.create_directory", "arguments": {"path": "Projects"}}'
        result = StructuredOutputParser.parse(raw)
        self.assertIsInstance(result, ToolCallResponse)
        self.assertEqual(result.tool, "filesystem.create_directory")
        self.assertEqual(result.arguments.get("path"), "Projects")

    def test_parse_markdown_wrapped_json(self):
        raw = """Here is the tool call:
```json
{
  "type": "tool_call",
  "tool": "applications.launch",
  "arguments": {"application": "notepad"}
}
```
Hope this helps!"""
        result = StructuredOutputParser.parse(raw)
        self.assertIsInstance(result, ToolCallResponse)
        self.assertEqual(result.tool, "applications.launch")

    def test_parse_plan_json(self):
        raw = json.dumps({
            "type": "plan",
            "reasoning": "Open app and type text",
            "steps": [
                {"tool": "applications.launch", "arguments": {"application": "notepad"}},
                {"tool": "gui.type_text", "arguments": {"window_title": "Notepad", "text": "Hi"}}
            ]
        })
        result = StructuredOutputParser.parse(raw)
        self.assertIsInstance(result, PlanResponse)
        self.assertEqual(len(result.steps), 2)
        self.assertEqual(result.steps[0].tool, "applications.launch")
        self.assertEqual(result.steps[1].tool, "gui.type_text")

    def test_parse_conversational_response(self):
        raw = '{"type": "response", "message": "The directory has been created."}'
        result = StructuredOutputParser.parse(raw)
        self.assertIsInstance(result, ConversationalResponse)
        self.assertEqual(result.message, "The directory has been created.")

    def test_parse_clarification_response(self):
        raw = '{"type": "clarification", "message": "Which drive should I inspect?"}'
        result = StructuredOutputParser.parse(raw)
        self.assertIsInstance(result, ClarificationResponse)
        self.assertEqual(result.message, "Which drive should I inspect?")

    def test_malformed_json_raises_parse_error(self):
        raw = "This is not json {invalid: syntax}"
        with self.assertRaises(LLMParseError):
            StructuredOutputParser.parse(raw)

    def test_missing_type_raises_parse_error(self):
        raw = '{"tool": "notepad", "arguments": {}}'
        with self.assertRaises(LLMParseError):
            StructuredOutputParser.parse(raw)

    def test_unknown_type_raises_parse_error(self):
        raw = '{"type": "unsupported_action", "data": 123}'
        with self.assertRaises(LLMParseError):
            StructuredOutputParser.parse(raw)

class TestLLMClient(unittest.IsolatedAsyncioTestCase):

    async def test_mock_backend_planning(self):
        client = LLMClient(provider="mock")
        plan = await client.plan("Open Notepad and type Hello World", tools_schema="")
        self.assertIsInstance(plan, PlanResponse)
        self.assertEqual(len(plan.steps), 2)

    async def test_mock_backend_verification(self):
        client = LLMClient(provider="mock")
        res = await client.verify(
            user_request="Open notepad",
            tool_name="applications.launch",
            arguments={"application": "notepad"},
            execution_output='{"launched": true}',
            verification_result="Process is running"
        )
        self.assertTrue(res.get("verified"))

if __name__ == "__main__":
    unittest.main()
