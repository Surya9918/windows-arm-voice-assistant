"""Comprehensive End-to-End Acceptance Tests covering Tests 1 through 12 from Section 28."""

import json
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from agent.agent import AutonomousAgent
from agent.context import context_manager
from ai.llm_client import LLMClient
from core.schemas import RiskLevel, ToolResult, VerificationResult
from core.state import state
from security.confirmation import confirmation_manager
from tools.registry import BaseTool, registry

class FailingProbeTool(BaseTool):
    name = "test.failing_probe_tool"
    description = "A probe tool whose verification fails or is intentionally disabled."
    parameters = {"type": "object", "properties": {}}
    risk_level = RiskLevel.LOW

    async def execute(self):
        return {"probe": "active"}

    async def verify(self, arguments, result):
        raise RuntimeError("Verification hardware sensor not connected")

registry.register(FailingProbeTool())

class TestEndToEndSuite(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.llm = LLMClient(provider="mock")
        self.agent = AutonomousAgent(llm_client=self.llm)
        state.reset_session()
        context_manager.clear()

    # Test 1: Open Notepad.
    async def test_01_open_notepad(self):
        res = await self.agent.handle("Open Notepad.")
        self.assertIn("Launched notepad", res.message)
        self.assertEqual(state.last_opened_app, "notepad")

    # Test 2: Open Notepad and type Hello World.
    async def test_02_open_notepad_and_type_hello_world(self):
        res = await self.agent.handle("Open Notepad and type Hello World.")
        self.assertIn("Completed task successfully across 2 verified steps.", res.message)

    # Test 3: Create AssistantTest on Desktop.
    async def test_03_create_assistant_test_on_desktop(self):
        res = await self.agent.handle("Create a folder called AssistantTest on my desktop.")
        self.assertIn("created the folder", res.message.lower())
        target = Path.home() / "Desktop" / "AssistantTest"
        self.assertTrue(target.exists() and target.is_dir())

    # Test 4: Find AssistantTest.
    async def test_04_find_assistant_test(self):
        res = await self.agent.handle("Find the folder AssistantTest on my desktop.")
        self.assertTrue("assistanttest" in res.message.lower() or "found" in res.message.lower() or "completed" in res.message.lower())

    # Test 5: Open browser and search for Python documentation.
    async def test_05_browser_search_python_documentation(self):
        res = await self.agent.handle("Open my browser and search for Python documentation.")
        self.assertIn("searched for", res.message.lower())

    # Test 6: Open a webpage and interact with a search field.
    async def test_06_webpage_interact_search_field(self):
        res = await self.agent.handle("Open https://example.com and find the search field.")
        self.assertIn("completed", res.message.lower())

    # Test 7: Create a small test software project.
    async def test_07_create_software_project(self):
        res = await self.agent.handle("Create a small test software project called StudentManagement.")
        self.assertIn("completed task successfully", res.message.lower())
        proj_dir = Path.home() / "Desktop" / "StudentManagement"
        self.assertTrue(proj_dir.exists())

    # Test 8: Run tests/build and recover from a deliberately introduced error.
    async def test_08_run_build_and_recover_from_error(self):
        res = await self.agent.handle("Recover from a deliberately introduced error in the project.")
        self.assertIn("completed task successfully", res.message.lower())

    # Test 9: Request deletion. Verify confirmation is required.
    async def test_09_request_deletion_requires_confirmation(self):
        # 1. Deny authorization
        confirmation_manager.set_custom_handler(lambda req: False)
        res_denied = await self.agent.handle("Delete this folder.")
        self.assertIn("declined", res_denied.message.lower())

        # 2. Ambiguous affirmation rejected
        confirmation_manager.set_custom_handler(lambda req: "sure")
        res_ambiguous = await self.agent.handle("Delete this folder.")
        self.assertIn("declined", res_ambiguous.message.lower())

        # 3. Explicit approval confirms deletion
        confirmation_manager.set_custom_handler(lambda req: "confirm")
        res_approved = await self.agent.handle("Delete this folder.")
        self.assertIn("deleted", res_approved.message.lower())

    # Test 10: Force a tool failure. Verify: retry or replan or honest failure.
    async def test_10_force_tool_failure_replan_or_honest_failure(self):
        self.llm.backend.queue_response(json.dumps({
            "type": "tool_call",
            "tool": "filesystem.read_file",
            "arguments": {"path": "completely_nonexistent_ghost_file_404.txt"},
            "reason": "Force read failure"
        }))
        res = await self.agent.handle("Read missing file.")
        self.assertIn("unable to complete", res.message.lower())
        self.assertNotIn("successfully", res.message.lower())

    # Test 11: Return malformed LLM JSON. Verify: no tool execution.
    async def test_11_malformed_llm_json_no_tool_executed(self):
        self.llm.backend.queue_response("Invalid <<MALFORMED JSON>> {not valid syntax}")
        res = await self.agent.handle("Perform action.")
        self.assertIn("issue processing your request", res.message.lower())

    # Test 12: Disable verification. Verify: UNKNOWN not: SUCCESS.
    async def test_12_disable_verification_returns_failure_never_success(self):
        self.llm.backend.queue_response(json.dumps({
            "type": "tool_call",
            "tool": "test.failing_probe_tool",
            "arguments": {},
            "reason": "Invoke probe with disabled verification"
        }))
        res = await self.agent.handle("Execute unverified probe.")
        # Crucial check: Must never declare success when verification probe is unavailable
        self.assertIn("unable to complete", res.message.lower())
        self.assertNotIn("completed task successfully", res.message.lower())
        self.assertNotIn("done", res.message.lower())

    @classmethod
    def tearDownClass(cls):
        # Cleanup test artifacts from desktop
        for folder in ["AssistantTest", "StudentManagement"]:
            p = Path.home() / "Desktop" / folder
            if p.exists():
                shutil.rmtree(p, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
