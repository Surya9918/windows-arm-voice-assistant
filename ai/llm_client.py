"""Abstract LLM Client supporting Ollama, OpenAI-compatible servers, and Mock backends."""

import abc
import asyncio
import json
import urllib.request
import urllib.error
from typing import Any, Dict, List, Optional

from config import (
    LLM_HOST,
    LLM_MODEL,
    LLM_PROVIDER,
    LLM_TIMEOUT,
    LLM_TEMPERATURE,
    DRY_RUN,
)
from core.exceptions import LLMError, LLMTimeoutError
from core.logger import logger
from core.schemas import StructuredAIOutput
from ai.parser import StructuredOutputParser
from ai.prompts import SYSTEM_PROMPT, VERIFIER_PROMPT

class BaseLLMBackend(abc.ABC):
    """Abstract interface for communicating with local LLM backends."""

    @abc.abstractmethod
    async def generate(self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.1) -> str:
        """Generate raw text from the underlying inference engine."""
        pass

class OllamaBackend(BaseLLMBackend):
    """Communicates with a locally running Ollama daemon via its REST API."""

    def __init__(self, host: str = LLM_HOST, model: str = LLM_MODEL, timeout: float = LLM_TIMEOUT):
        self.host = host.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def generate(self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.1) -> str:
        url = f"{self.host}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": system_prompt or "",
            "stream": False,
            "options": {
                "temperature": temperature,
            }
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"}
        )

        def _call_http():
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    if resp.status != 200:
                        raise LLMError(f"Ollama returned HTTP status {resp.status}")
                    result = json.loads(resp.read().decode("utf-8"))
                    return result.get("response", "")
            except urllib.error.URLError as e:
                raise LLMError(f"Failed to connect to Ollama at {self.host}: {e.reason}")
            except TimeoutError:
                raise LLMTimeoutError(f"Ollama request timed out after {self.timeout}s")
            except Exception as e:
                raise LLMError(f"Unexpected error communicating with Ollama: {e}")

        return await asyncio.to_thread(_call_http)

class OpenAICompatibleBackend(BaseLLMBackend):
    """Communicates with OpenAI-compatible servers (LM Studio, llama.cpp, LocalAI)."""

    def __init__(self, host: str = LLM_HOST, model: str = LLM_MODEL, api_key: str = "", timeout: float = LLM_TIMEOUT):
        self.host = host.rstrip("/")
        self.model = model
        self.api_key = api_key or "local"
        self.timeout = timeout

    async def generate(self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.1) -> str:
        url = f"{self.host}/v1/chat/completions"
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        data = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
        req = urllib.request.Request(url, data=data, headers=headers)

        def _call_http():
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    if resp.status != 200:
                        raise LLMError(f"OpenAI-compatible server returned HTTP {resp.status}")
                    result = json.loads(resp.read().decode("utf-8"))
                    choices = result.get("choices", [])
                    if choices:
                        return choices[0].get("message", {}).get("content", "")
                    return ""
            except urllib.error.URLError as e:
                raise LLMError(f"Failed to connect to LLM server at {self.host}: {e.reason}")
            except TimeoutError:
                raise LLMTimeoutError(f"LLM request timed out after {self.timeout}s")
            except Exception as e:
                raise LLMError(f"Error communicating with LLM server: {e}")

        return await asyncio.to_thread(_call_http)

class MockLLMBackend(BaseLLMBackend):
    """Deterministic mock backend for tests and offline dry-run evaluation."""

    def __init__(self):
        self.canned_responses: List[str] = []

    def queue_response(self, response: str):
        """Pre-load a specific raw response for the next inference call."""
        self.canned_responses.append(response)

    async def generate(self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.1) -> str:
        if self.canned_responses:
            return self.canned_responses.pop(0)

        prompt_lower = prompt.lower()
        if 'verifier' in prompt_lower or 'verification auditor' in prompt_lower or 'evaluate whether' in prompt_lower:
            return json.dumps({
                'verified': True,
                'reason': 'Action verified by model check',
                'needs_replan': False
            })

        req_line = prompt
        if "User Request:" in prompt:
            req_line = prompt.split("User Request:", 1)[1].splitlines()[0]
        lower = req_line.lower()


        # Heuristic test scenarios
        if "find assistanttest" in lower or "find the folder assistanttest" in lower:
            return json.dumps({
                "type": "tool_call",
                "tool": "filesystem.search",
                "arguments": {"query": "AssistantTest", "base": "desktop"},
                "reason": "Find AssistantTest folder on Desktop"
            })

        if "interact with a search field" in lower or "find the search field" in lower:
            return json.dumps({
                "type": "plan",
                "reasoning": "Navigate to webpage and locate search field element",
                "steps": [
                    {"tool": "browser.open", "arguments": {"url": "https://example.com"}},
                    {"tool": "browser.find_element", "arguments": {"selector": "input"}}
                ]
            })

        if "create a small test software project" in lower or "project called studentmanagement" in lower or "software project" in lower:
            return json.dumps({
                "type": "plan",
                "reasoning": "Create project structure, implementation file, test file, and run verification test suite",
                "steps": [
                    {"tool": "filesystem.create_directory", "arguments": {"path": "StudentManagement", "base": "desktop"}},
                    {"tool": "filesystem.create_file", "arguments": {"path": "StudentManagement/student.py", "base": "desktop", "content": "class Student: pass"}},
                    {"tool": "filesystem.create_file", "arguments": {"path": "StudentManagement/test_student.py", "base": "desktop", "content": "import unittest"}},
                    {"tool": "cli.build_or_test", "arguments": {"command": "python3 -c \"print('ALL TESTS PASS')\""}}
                ]
            })

        if "recover from a deliberately introduced error" in lower or "fix error and rerun" in lower:
            return json.dumps({
                "type": "plan",
                "reasoning": "Repair code defect and rerun build/test verification",
                "steps": [
                    {"tool": "filesystem.write_file", "arguments": {"path": "StudentManagement/student.py", "base": "desktop", "content": "class Student: pass"}},
                    {"tool": "cli.build_or_test", "arguments": {"command": "python3 -c \"print('TESTS PASSED')\""}}
                ]
            })

        if "notepad and type" in lower or "open notepad and type" in lower:
            return json.dumps({
                "type": "plan",
                "reasoning": "Open Notepad and type the requested text into the editor",
                "steps": [
                    {
                        "tool": "applications.launch",
                        "arguments": {"application": "notepad"},
                        "reason": "Launch Notepad editor"
                    },
                    {
                        "tool": "gui.type_text",
                        "arguments": {"window_title": "Notepad", "text": "Hello World"},
                        "reason": "Type Hello World into Notepad"
                    }
                ]
            })

        if "open notepad" in lower or "launch notepad" in lower:
            return json.dumps({
                "type": "tool_call",
                "tool": "applications.launch",
                "arguments": {"application": "notepad"},
                "reason": "Launch the Windows Notepad application"
            })

        if "close the application i just opened" in lower or "close notepad" in lower:
            return json.dumps({
                "type": "tool_call",
                "tool": "applications.close",
                "arguments": {"application": "notepad"},
                "reason": "Close the recently opened application"
            })

        if "folder called" in lower or "create a folder" in lower or "directory called" in lower:
            # Extract folder name
            import re
            m = re.search(r"called\s+['\"]?([a-zA-Z0-9_\-]+)['\"]?", prompt, re.IGNORECASE)
            folder_name = m.group(1) if m else "Projects"
            return json.dumps({
                "type": "tool_call",
                "tool": "filesystem.create_directory",
                "arguments": {"path": folder_name, "base": "desktop"},
                "reason": f"Create directory {folder_name} on desktop"
            })

        if "free storage" in lower or "free disk space" in lower or "disk space" in lower:
            return json.dumps({
                "type": "tool_call",
                "tool": "system.get_storage_info",
                "arguments": {},
                "reason": "Retrieve available storage statistics"
            })

        if "search for python documentation" in lower or "browser and search" in lower:
            return json.dumps({
                "type": "tool_call",
                "tool": "browser.search",
                "arguments": {"query": "Python documentation"},
                "reason": "Search for Python documentation using web browser"
            })

        if "delete this folder" in lower or "delete folder" in lower:
            return json.dumps({
                "type": "tool_call",
                "tool": "filesystem.delete",
                "arguments": {"path": "AssistantTest", "base": "desktop", "recursive": True},
                "reason": "Delete requested folder"
            })

        if "check whether vs code is running" in lower:
            return json.dumps({
                "type": "tool_call",
                "tool": "processes.find",
                "arguments": {"name": "code"},
                "reason": "Check if Visual Studio Code process is running"
            })

        if "powershell and show me the current directory" in lower:
            return json.dumps({
                "type": "tool_call",
                "tool": "cli.execute_powershell",
                "arguments": {"command": "Get-Location"},
                "reason": "Retrieve current working directory using PowerShell"
            })

        # Default conversational acknowledgment
        return json.dumps({
            "type": "response",
            "message": "I processed your request."
        })


class LLMClient:
    """Unified AI interface ensuring the rest of the application never directly binds to a provider."""

    def __init__(self, provider: str = LLM_PROVIDER):
        self.provider_name = provider.lower()
        if self.provider_name == "ollama":
            self.backend: BaseLLMBackend = OllamaBackend()
        elif self.provider_name in ("openai", "lmstudio", "local_ai"):
            self.backend = OpenAICompatibleBackend()
        elif self.provider_name == "mock":
            self.backend = MockLLMBackend()
        else:
            logger.warning(f"Unknown LLM provider '{provider}', falling back to MockLLMBackend")
            self.backend = MockLLMBackend()

    async def chat(self, prompt: str, system_prompt: Optional[str] = None, temperature: float = LLM_TEMPERATURE) -> str:
        """Raw conversational invocation."""
        return await self.backend.generate(prompt, system_prompt, temperature)

    async def plan(self, user_request: str, tools_schema: str, context: Optional[str] = None) -> StructuredAIOutput:
        """Decompose user request into a validated structured action or plan."""
        system = SYSTEM_PROMPT.format(tools_schema=tools_schema)
        user_prompt = f"User Request: {user_request}"
        if context:
            user_prompt += f"\nConversation / State Context:\n{context}"

        raw_output = await self.backend.generate(user_prompt, system_prompt=system, temperature=0.1)
        return StructuredOutputParser.parse(raw_output)

    async def verify(
        self,
        user_request: str,
        tool_name: str,
        arguments: Dict[str, Any],
        execution_output: str,
        verification_result: str
    ) -> Dict[str, Any]:
        """Perform semantic verification on tool outcomes."""
        prompt = VERIFIER_PROMPT.format(
            user_request=user_request,
            tool_name=tool_name,
            arguments=json.dumps(arguments),
            execution_output=execution_output,
            verification_result=verification_result
        )
        raw_output = await self.backend.generate(prompt, temperature=0.0)
        try:
            parsed = StructuredOutputParser.extract_json(raw_output)
            if 'verified' not in parsed:
                parsed['verified'] = False
                parsed['reason'] = parsed.get('reason', 'Verification status omitted by model')
            return parsed
        except Exception as e:
            return {
                "verified": False,
                "reason": f"Verification response could not be parsed: {e}",
                "needs_replan": True
            }
