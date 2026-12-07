"""Unit tests for security policy, dangerous command detection, and confirmation enforcement."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.exceptions import ConfirmationDeniedError, DangerousCommandError
from core.schemas import ConfirmationRequest, RiskLevel
from security.command_filter import CommandSafetyFilter
from security.confirmation import ConfirmationManager
from security.policy import SecurityPolicy

class TestSecurityPolicy(unittest.TestCase):

    def test_classify_low_risk(self):
        risk = SecurityPolicy.classify_tool_risk("system.get_storage_info", {})
        self.assertEqual(risk, RiskLevel.LOW)

        risk_ls = SecurityPolicy.classify_tool_risk("filesystem.list_directory", {})
        self.assertEqual(risk_ls, RiskLevel.LOW)

    def test_classify_medium_risk(self):
        risk = SecurityPolicy.classify_tool_risk("filesystem.create_directory", {"path": "Projects"})
        self.assertEqual(risk, RiskLevel.MEDIUM)

    def test_classify_high_risk(self):
        risk = SecurityPolicy.classify_tool_risk("filesystem.delete", {"path": "OldFolder", "recursive": True})
        self.assertEqual(risk, RiskLevel.HIGH)

    def test_classify_critical_path(self):
        risk = SecurityPolicy.classify_tool_risk("filesystem.delete", {"path": "C:/Windows/System32"})
        self.assertEqual(risk, RiskLevel.CRITICAL)

class TestCommandSafetyFilter(unittest.TestCase):

    def test_prohibited_format_command(self):
        allowed, reason, risk = CommandSafetyFilter.inspect("format C: /fs:NTFS")
        self.assertFalse(allowed)
        self.assertEqual(risk, RiskLevel.CRITICAL)
        self.assertIn("forbidden", reason.lower())

    def test_prohibited_diskpart_command(self):
        allowed, reason, risk = CommandSafetyFilter.inspect("diskpart /s script.txt")
        self.assertFalse(allowed)
        self.assertEqual(risk, RiskLevel.CRITICAL)

    def test_high_risk_recursive_deletion(self):
        allowed, reason, risk = CommandSafetyFilter.inspect("Remove-Item -Path C:\\Temp -Recurse -Force")
        self.assertTrue(allowed)
        self.assertEqual(risk, RiskLevel.HIGH)

    def test_low_risk_get_location(self):
        allowed, reason, risk = CommandSafetyFilter.inspect("Get-Location")
        self.assertTrue(allowed)
        self.assertEqual(risk, RiskLevel.LOW)

class TestConfirmationManager(unittest.IsolatedAsyncioTestCase):

    async def test_low_risk_does_not_prompt(self):
        cm = ConfirmationManager()
        req = ConfirmationRequest(
            action_id="1",
            tool_name="system.get_system_info",
            arguments={},
            risk_level=RiskLevel.LOW,
            description="Inspect system"
        )
        authorized = await cm.verify_authorization(req)
        self.assertTrue(authorized)

    async def test_high_risk_denial_raises_exception(self):
        cm = ConfirmationManager()
        # Mock handler denying approval
        cm.set_custom_handler(lambda req: False)

        req = ConfirmationRequest(
            action_id="2",
            tool_name="filesystem.delete",
            arguments={"path": "TempDir"},
            risk_level=RiskLevel.HIGH,
            description="Delete TempDir"
        )
        with self.assertRaises(ConfirmationDeniedError):
            await cm.verify_authorization(req)

    async def test_high_risk_approved_succeeds(self):
        cm = ConfirmationManager()
        cm.set_custom_handler(lambda req: True)

        req = ConfirmationRequest(
            action_id="3",
            tool_name="filesystem.delete",
            arguments={"path": "TempDir"},
            risk_level=RiskLevel.HIGH,
            description="Delete TempDir"
        )
        authorized = await cm.verify_authorization(req)
        self.assertTrue(authorized)

if __name__ == "__main__":
    unittest.main()
