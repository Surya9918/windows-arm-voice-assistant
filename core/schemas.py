"""Data schemas for structured communication across assistant subsystems."""

from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field

class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

class ActionType(str, Enum):
    TOOL_CALL = "tool_call"
    PLAN = "plan"
    RESPONSE = "response"
    CLARIFICATION = "clarification"

class ToolStep(BaseModel):
    tool: str = Field(..., description="Registered tool identifier (e.g., 'filesystem.create_directory')")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="Key-value arguments for tool execution")
    reason: Optional[str] = Field(None, description="Step rationale or intention")

class ToolCallResponse(BaseModel):
    type: str = Field("tool_call", regex="^tool_call$")
    tool: str = Field(..., description="Target tool name")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="Arguments for the tool")
    reason: Optional[str] = Field(None, description="Explanation for this action")

class PlanResponse(BaseModel):
    type: str = Field("plan", regex="^plan$")
    steps: List[ToolStep] = Field(..., description="Sequential list of executable steps")
    reasoning: Optional[str] = Field(None, description="Overall task decomposition strategy")

class ConversationalResponse(BaseModel):
    type: str = Field("response", regex="^response$")
    message: str = Field(..., description="Natural language response to speak/display to the user")

class ClarificationResponse(BaseModel):
    type: str = Field("clarification", regex="^clarification$")
    message: str = Field(..., description="Question or clarification required from user")

# Union type for parsing arbitrary structured model outputs
StructuredAIOutput = Union[ToolCallResponse, PlanResponse, ConversationalResponse, ClarificationResponse]

class ToolParameter(BaseModel):
    name: str
    type: str
    description: str
    required: bool = True
    default: Optional[Any] = None

class ToolDefinition(BaseModel):
    name: str
    description: str
    parameters: Dict[str, Any]
    risk_level: RiskLevel = RiskLevel.LOW

class VerificationResult(BaseModel):
    verified: bool
    reason: str
    details: Dict[str, Any] = Field(default_factory=dict)

class ToolResult(BaseModel):
    success: bool
    tool: str
    data: Any = None
    error: Optional[str] = None
    verification: Optional[VerificationResult] = None
    execution_time_ms: float = 0.0

class ConfirmationRequest(BaseModel):
    action_id: str
    tool_name: str
    arguments: Dict[str, Any]
    risk_level: RiskLevel
    description: str
    warning: Optional[str] = None

class ConfirmationResponse(BaseModel):
    action_id: str
    confirmed: bool
    reason: Optional[str] = None

class SystemDiagnostics(BaseModel):
    component: str
    status: bool
    details: str
    recommendation: Optional[str] = None
