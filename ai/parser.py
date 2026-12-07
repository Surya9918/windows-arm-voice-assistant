"""Structured JSON output parser and schema validator for LLM responses."""

import json
import re
from typing import Any, Dict
from pydantic import ValidationError

from core.exceptions import LLMParseError
from core.schemas import (
    ClarificationResponse,
    ConversationalResponse,
    PlanResponse,
    StructuredAIOutput,
    ToolCallResponse,
)

class StructuredOutputParser:
    """Extracts, cleans, and validates structured JSON payloads emitted by language models."""

    @staticmethod
    def extract_json(raw_text: str) -> Dict[str, Any]:
        """Extracts a valid JSON dict from raw LLM output even if surrounded by markdown or commentary."""
        if not raw_text or not raw_text.strip():
            raise LLMParseError("LLM returned an empty response")

        text = raw_text.strip()

        # Check for standard markdown code blocks ```json ... ``` or ``` ... ```
        code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if code_block_match:
            candidate = code_block_match.group(1).strip()
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass

        # Check for outermost matching curly braces
        first_brace = text.find("{")
        last_brace = text.rfind("}")
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            candidate = text[first_brace : last_brace + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError as err:
                raise LLMParseError(f"Found JSON-like block but failed to parse: {err}")

        # Attempt raw parse
        try:
            return json.loads(text)
        except json.JSONDecodeError as err:
            raise LLMParseError(f"LLM output could not be parsed as JSON: {err}. Raw: {text[:200]}")

    @classmethod
    def parse(cls, raw_text: str) -> StructuredAIOutput:
        """Parses raw text and validates against one of the four supported schemas."""
        data = cls.extract_json(raw_text)

        action_type = data.get("type")
        if not action_type:
            raise LLMParseError(
                f"Missing required 'type' discriminator in JSON output. Found keys: {list(data.keys())}"
            )

        try:
            if action_type == "tool_call":
                return ToolCallResponse(**data)
            elif action_type == "plan":
                return PlanResponse(**data)
            elif action_type == "response":
                return ConversationalResponse(**data)
            elif action_type == "clarification":
                return ClarificationResponse(**data)
            else:
                raise LLMParseError(f"Unrecognized output type: '{action_type}'. Expected tool_call, plan, response, or clarification.")
        except ValidationError as e:
            raise LLMParseError(f"Schema validation error for type '{action_type}': {e}")
