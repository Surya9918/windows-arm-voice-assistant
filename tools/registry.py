"""Central registry for discovering, inspecting, executing, and verifying tools."""

import inspect
import time
from typing import Any, Callable, Dict, List, Optional
from core.exceptions import ToolNotFoundError
from core.logger import logger
from core.schemas import RiskLevel, ToolDefinition, ToolResult, VerificationResult

class BaseTool:
    """Base class for all assistant tools."""
    name: str = ""
    description: str = ""
    parameters: Dict[str, Any] = {}
    risk_level: RiskLevel = RiskLevel.LOW

    async def execute(self, **kwargs) -> Any:
        """Executes the tool's core logic."""
        raise NotImplementedError

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        """Verifies that the physical execution produced the intended state change."""
        return VerificationResult(
            verified=result.success,
            reason="Tool reported success",
            details={}
        )

    def to_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name,
            description=self.description,
            parameters=self.parameters,
            risk_level=self.risk_level
        )

class ToolRegistry:
    """Dynamic tool repository supporting lazy loading and schema generation."""
    _instance = None

    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}

    @classmethod
    def get_instance(cls) -> "ToolRegistry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, tool: BaseTool):
        """Register an instantiated tool."""
        self._tools[tool.name] = tool
        logger.debug(f"Registered tool: {tool.name} (Risk: {tool.risk_level.value})")

    def unregister(self, tool_name: str):
        if tool_name in self._tools:
            del self._tools[tool_name]

    def get(self, tool_name: str) -> BaseTool:
        if tool_name not in self._tools:
            raise ToolNotFoundError(f"Tool '{tool_name}' not found in registry")
        return self._tools[tool_name]

    def has_tool(self, tool_name: str) -> bool:
        return tool_name in self._tools

    def list_tools(self) -> List[ToolDefinition]:
        return [tool.to_definition() for tool in self._tools.values()]

    def get_tools_schema_description(self) -> str:
        """Generates a clean, structured documentation block of available tools for LLM prompts."""
        lines = []
        for name, tool in self._tools.items():
            lines.append(f"- Tool: {name} [{tool.risk_level.value}]")
            lines.append(f"  Description: {tool.description}")
            lines.append(f"  Parameters: {tool.parameters}")
        return "\n".join(lines)

registry = ToolRegistry.get_instance()
