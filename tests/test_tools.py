"""Unit tests for tool registry, filesystem operations, path validation, system, process, GUI, and browser tools."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path

import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.exceptions import SecurityError, ToolNotFoundError
from core.schemas import ToolResult
from tools.registry import ToolRegistry, registry
from tools.filesystem import (
    CreateDirectoryTool,
    CreateFileTool,
    WriteFileTool,
    ReadFileTool,
    DeletePathTool,
    ListDirectoryTool,
    SearchFilesTool,
    CopyFileTool,
    MoveFileTool,
    RenameFileTool,
    _resolve_safe_path,
)
from tools.system import (
    GetStorageInfoTool,
    GetSystemInfoTool,
    GetCpuInfoTool,
    GetRamInfoTool,
    GetNetworkStatusTool,
)
from tools.processes import ListProcessesTool, FindProcessTool
from tools.gui import (
    TypeTextTool,
    ReadTextTool,
    FindWindowTool,
    FindControlTool,
    ClickControlTool,
    FocusWindowTool,
    KeyboardPressTool,
)
from tools.browser import (
    OpenBrowserTool,
    NavigateBrowserTool,
    GetPageTitleTool,
    GetTextTool,
    FindElementTool,
    ClickElementTool,
    TypeBrowserTool,
    WaitBrowserTool,
    SearchWebTool,
)

class TestToolRegistry(unittest.TestCase):

    def test_default_tools_loaded(self):
        tools = registry.list_tools()
        self.assertGreaterEqual(len(tools), 25)

    def test_get_tool(self):
        tool = registry.get("filesystem.create_directory")
        self.assertEqual(tool.name, "filesystem.create_directory")

    def test_unregistered_tool_raises(self):
        with self.assertRaises(ToolNotFoundError):
            registry.get("non_existent_tool_12345")

    def test_schema_description_generation(self):
        desc = registry.get_tools_schema_description()
        self.assertIn("filesystem.create_directory", desc)
        self.assertIn("Description:", desc)

class TestFilesystemTools(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    async def test_create_and_verify_directory(self):
        tool = CreateDirectoryTool()
        target_path = os.path.join(self.test_dir, "MyProjects")
        res = await tool.execute(path=target_path, base="root")
        self.assertTrue(res["created"])

        tool_result = ToolResult(success=True, tool=tool.name, data=res)
        verification = await tool.verify({"path": target_path, "base": "root"}, tool_result)
        self.assertTrue(verification.verified)
        self.assertTrue(os.path.isdir(target_path))

    async def test_create_write_read_verify_file(self):
        create_tool = CreateFileTool()
        write_tool = WriteFileTool()
        read_tool = ReadFileTool()

        file_path = os.path.join(self.test_dir, "test.txt")
        await create_tool.execute(path=file_path, base="root", content="Hello World")

        await write_tool.execute(path=file_path, base="root", content=" Appended", mode="append")

        read_res = await read_tool.execute(path=file_path, base="root")
        full_text = "".join(read_res["lines"])
        self.assertIn("Hello World Appended", full_text)

        tool_result = ToolResult(success=True, tool=write_tool.name, data={})
        verification = await write_tool.verify({"path": file_path, "base": "root", "content": "Appended"}, tool_result)
        self.assertTrue(verification.verified)

    async def test_copy_move_rename_file(self):
        create_tool = CreateFileTool()
        copy_tool = CopyFileTool()
        move_tool = MoveFileTool()
        rename_tool = RenameFileTool()

        f1 = os.path.join(self.test_dir, "orig.txt")
        f2 = os.path.join(self.test_dir, "copy.txt")
        f3 = os.path.join(self.test_dir, "moved.txt")

        await create_tool.execute(path=f1, base="root", content="Sample data")

        # Copy
        res_copy = await copy_tool.execute(source=f1, destination=f2, base="root")
        self.assertTrue(res_copy["copied"])
        self.assertTrue(os.path.exists(f2))

        # Move
        res_move = await move_tool.execute(source=f2, destination=f3, base="root")
        self.assertTrue(res_move["moved"])
        self.assertTrue(os.path.exists(f3))
        self.assertFalse(os.path.exists(f2))

        # Rename
        res_rename = await rename_tool.execute(path=f3, new_name="renamed.txt", base="root")
        self.assertTrue(res_rename["renamed"])
        self.assertTrue(os.path.exists(os.path.join(self.test_dir, "renamed.txt")))

    async def test_delete_and_verify(self):
        tool = DeletePathTool()
        file_path = os.path.join(self.test_dir, "to_delete.txt")
        with open(file_path, "w") as f:
            f.write("junk")

        res = await tool.execute(path=file_path, base="root")
        self.assertTrue(res["deleted"])

        tool_result = ToolResult(success=True, tool=tool.name, data=res)
        verification = await tool.verify({"path": file_path, "base": "root"}, tool_result)
        self.assertTrue(verification.verified)
        self.assertFalse(os.path.exists(file_path))

    def test_protected_path_traversal_blocked(self):
        with self.assertRaises(SecurityError):
            _resolve_safe_path("C:/Windows/System32/drivers/etc/hosts")

class TestSystemAndProcessTools(unittest.IsolatedAsyncioTestCase):

    async def test_storage_info(self):
        tool = GetStorageInfoTool()
        res = await tool.execute()
        self.assertIn("free_gb", res)
        self.assertGreater(res["total_gb"], 0)

    async def test_system_info(self):
        tool = GetSystemInfoTool()
        res = await tool.execute()
        self.assertIn("os", res)
        self.assertIn("architecture", res)

    async def test_cpu_and_ram_info(self):
        cpu_tool = GetCpuInfoTool()
        ram_tool = GetRamInfoTool()
        cpu_res = await cpu_tool.execute()
        ram_res = await ram_tool.execute()
        self.assertIn("logical_cores", cpu_res)
        self.assertIn("total_ram_gb", ram_res)

    async def test_network_status(self):
        net_tool = GetNetworkStatusTool()
        res = await net_tool.execute()
        self.assertIn("status", res)

    async def test_list_processes(self):
        tool = ListProcessesTool()
        res = await tool.execute(limit=5)
        self.assertIn("processes", res)

class TestGUITools(unittest.IsolatedAsyncioTestCase):

    async def test_find_window_and_control(self):
        win_tool = FindWindowTool()
        ctrl_tool = FindControlTool()

        win_res = await win_tool.execute(title="Notepad")
        self.assertTrue(win_res["found"])

        ctrl_res = await ctrl_tool.execute(window_title="Notepad", control_type="Edit")
        self.assertTrue(ctrl_res["success"])

    async def test_type_and_verify_text(self):
        type_tool = TypeTextTool()
        read_tool = ReadTextTool()

        res = await type_tool.execute(window_title="Notepad", text="Hello World")
        self.assertTrue(res["typed"])

        read_res = await read_tool.execute(window_title="Notepad")
        self.assertIn("Hello World", read_res["text"])

        tool_result = ToolResult(success=True, tool=type_tool.name, data=res)
        verification = await type_tool.verify({"window_title": "Notepad", "text": "Hello World"}, tool_result)
        self.assertTrue(verification.verified)

class TestBrowserTools(unittest.IsolatedAsyncioTestCase):

    async def test_browser_lifecycle_and_navigation(self):
        open_tool = OpenBrowserTool()
        nav_tool = NavigateBrowserTool()
        title_tool = GetPageTitleTool()
        text_tool = GetTextTool()
        wait_tool = WaitBrowserTool()

        # Open
        open_res = await open_tool.execute()
        self.assertTrue(open_res["open"])

        # Navigate
        nav_res = await nav_tool.execute(url="https://example.com")
        self.assertIn("example.com", nav_res["url"])

        # Title
        title_res = await title_tool.execute()
        self.assertIn("title", title_res)

        # Text
        text_res = await text_tool.execute()
        self.assertIn("text", text_res)

        # Wait
        wait_res = await wait_tool.execute(seconds=0.1)
        self.assertEqual(wait_res["waited_seconds"], 0.1)

if __name__ == "__main__":
    unittest.main()
