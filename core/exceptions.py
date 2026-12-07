"""Custom exception hierarchy for the local autonomous assistant."""

class AssistantError(Exception):
    """Base exception for all assistant errors."""
    def __init__(self, message: str, details: dict = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}

class ConfigurationError(AssistantError):
    """Raised when configuration parameters or environments are invalid."""

class LLMError(AssistantError):
    """Base exception for LLM provider errors."""

class LLMParseError(LLMError):
    """Raised when the LLM output violates the structured JSON schema."""

class LLMTimeoutError(LLMError):
    """Raised when LLM invocation times out."""

class ToolError(AssistantError):
    """Base exception for tool lifecycle and execution failures."""

class ToolNotFoundError(ToolError):
    """Raised when an agent attempts to invoke an unregistered tool."""

class ToolExecutionError(ToolError):
    """Raised when tool execution fails unexpectedly."""

class ToolVerificationError(ToolError):
    """Raised when execution verification does not satisfy expected post-conditions."""

class SecurityError(AssistantError):
    """Base exception for security and policy violations."""

class DangerousCommandError(SecurityError):
    """Raised when an operation is classified as destructive or dangerous."""

class ConfirmationDeniedError(SecurityError):
    """Raised when user denies explicit confirmation for HIGH or CRITICAL actions."""

class AudioError(AssistantError):
    """Base exception for audio subsystem failures."""

class STTError(AudioError):
    """Raised when speech recognition fails."""

class TTSError(AudioError):
    """Raised when text-to-speech synthesis fails."""

class WakeWordError(AudioError):
    """Raised when wake-word detection engine encounters a fault."""

class AgentLoopError(AssistantError):
    """Base exception for agent planning and execution loops."""

class MaxStepsExceededError(AgentLoopError):
    """Raised when an agent task exceeds the configured MAX_AGENT_STEPS."""
