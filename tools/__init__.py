"""Tool subsystem initialization and automatic tool registration."""

from .registry import ToolRegistry, registry, BaseTool
from .filesystem import (
    CreateDirectoryTool,
    CreateFileTool,
    WriteFileTool,
    ReadFileTool,
    ListDirectoryTool,
    SearchFilesTool,
    DeletePathTool,
    CopyFileTool,
    MoveFileTool,
    RenameFileTool,
)
from .system import (
    GetStorageInfoTool,
    GetSystemInfoTool,
    GetBatteryStatusTool,
    GetCpuInfoTool,
    GetRamInfoTool,
    GetNetworkStatusTool,
)
from .processes import (
    ListProcessesTool,
    FindProcessTool,
    StartProcessTool,
    TerminateProcessTool,
)
from .applications import (
    LaunchApplicationTool,
    FindApplicationTool,
    DetectApplicationTool,
    IsRunningApplicationTool,
    FocusApplicationTool,
    CloseApplicationTool,
)
from .cli import ExecutePowerShellTool, RunBuildOrTestTool
from .gui import (
    FindWindowTool,
    FindControlTool,
    ClickControlTool,
    DoubleClickControlTool,
    FocusWindowTool,
    TypeTextTool,
    ReadTextTool,
    KeyboardPressTool,
)
from .browser import (
    OpenBrowserTool,
    NavigateBrowserTool,
    BackBrowserTool,
    ForwardBrowserTool,
    RefreshBrowserTool,
    GetPageTitleTool,
    GetCurrentUrlTool,
    GetTextTool,
    FindElementTool,
    ClickElementTool,
    TypeBrowserTool,
    SelectBrowserTool,
    PressKeyTool,
    WaitBrowserTool,
    ScreenshotBrowserTool,
    SearchWebTool,
)

def register_default_tools(reg: ToolRegistry = registry):
    """Instantiate and register complete hardened toolset."""
    tools = [
        # Filesystem
        CreateDirectoryTool(),
        CreateFileTool(),
        WriteFileTool(),
        ReadFileTool(),
        ListDirectoryTool(),
        SearchFilesTool(),
        DeletePathTool(),
        CopyFileTool(),
        MoveFileTool(),
        RenameFileTool(),
        # System info
        GetStorageInfoTool(),
        GetSystemInfoTool(),
        GetBatteryStatusTool(),
        GetCpuInfoTool(),
        GetRamInfoTool(),
        GetNetworkStatusTool(),
        # Processes
        ListProcessesTool(),
        FindProcessTool(),
        StartProcessTool(),
        TerminateProcessTool(),
        # Application control
        LaunchApplicationTool(),
        FindApplicationTool(),
        DetectApplicationTool(),
        IsRunningApplicationTool(),
        FocusApplicationTool(),
        CloseApplicationTool(),
        # PowerShell CLI
        ExecutePowerShellTool(),
        RunBuildOrTestTool(),
        # Windows GUI UI Automation
        FindWindowTool(),
        FindControlTool(),
        ClickControlTool(),
        DoubleClickControlTool(),
        FocusWindowTool(),
        TypeTextTool(),
        ReadTextTool(),
        KeyboardPressTool(),
        # Browser DOM & Playwright automation
        OpenBrowserTool(),
        NavigateBrowserTool(),
        BackBrowserTool(),
        ForwardBrowserTool(),
        RefreshBrowserTool(),
        GetPageTitleTool(),
        GetCurrentUrlTool(),
        GetTextTool(),
        FindElementTool(),
        ClickElementTool(),
        TypeBrowserTool(),
        SelectBrowserTool(),
        PressKeyTool(),
        WaitBrowserTool(),
        ScreenshotBrowserTool(),
        SearchWebTool(),
    ]

    for tool in tools:
        reg.register(tool)

# Automatically register default tools on import
register_default_tools(registry)

__all__ = [
    "ToolRegistry",
    "registry",
    "BaseTool",
    "register_default_tools",
]
