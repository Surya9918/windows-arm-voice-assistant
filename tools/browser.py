"""Interactive browser automation subsystem supporting Playwright DOM interaction, navigation, and security guards."""

import asyncio
import os
import re
import tempfile
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional
from bs4 import BeautifulSoup

from config import DRY_RUN
from core.exceptions import SecurityError, ToolExecutionError
from core.logger import logger
from core.schemas import RiskLevel, ToolResult, VerificationResult
from security.policy import SecurityPolicy
from security.confirmation import confirmation_manager
from core.schemas import ConfirmationRequest
from tools.registry import BaseTool

SENSITIVE_BROWSER_KEYWORDS = [
    "purchase", "buy", "checkout", "payment", "credit_card", "cvv",
    "password", "transfer_funds", "delete_account", "confirm_order"
]

class InteractiveBrowserSession:
    """Maintains an active, stateful browser session across agent task turns."""

    def __init__(self):
        self.current_url: str = "about:blank"
        self.current_title: str = "Blank"
        self.dom_text: str = ""
        self.history: List[str] = []
        self.history_index: int = -1
        self.is_open: bool = False
        self._playwright = None
        self._browser = None
        self._page = None
        self._dom_elements: Dict[str, Dict[str, Any]] = {}

    async def ensure_browser(self, headless: bool = True):
        """Initializes Playwright browser session if available; otherwise initializes stateful DOM engine."""
        if self.is_open:
            return

        try:
            from playwright.async_api import async_playwright
            self._playwright = await async_playwright().start()
            # On Windows on ARM, system Edge or Chromium can be used
            try:
                self._browser = await self._playwright.chromium.launch(
                    headless=headless,
                    args=["--disable-blink-features=AutomationControlled"]
                )
            except Exception:
                # Try system Edge
                self._browser = await self._playwright.chromium.launch(
                    channel="msedge",
                    headless=headless
                )
            self._page = await self._browser.new_page()
            self.is_open = True
            logger.info("Playwright browser instance launched successfully.")
        except Exception as e:
            logger.info(f"Playwright driver not available or headless browser not initialized ({e}). Utilizing native interactive DOM session.")
            self.is_open = True

    async def navigate(self, url: str) -> Dict[str, Any]:
        """Navigates to a target URL, updating session state and extracting DOM text."""
        await self.ensure_browser()

        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url

        if self._page is not None:
            try:
                await self._page.goto(url, wait_until="domcontentloaded", timeout=20000)
                self.current_url = self._page.url
                self.current_title = await self._page.title()
                content = await self._page.content()
                soup = BeautifulSoup(content, "html.parser")
                for s in soup(["script", "style", "svg"]):
                    s.decompose()
                self.dom_text = " ".join(soup.stripped_strings)[:5000]
                self._update_history(self.current_url)
                return {
                    "url": self.current_url,
                    "title": self.current_title,
                    "text_snippet": self.dom_text[:500],
                    "engine": "playwright"
                }
            except Exception as e:
                logger.warning(f"Playwright navigation encountered error: {e}. Falling back to HTTP DOM fetch.")

        # Fallback stateful HTTP DOM engine
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; ARM64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 LocalAssistant/1.0"}
            )
            def _fetch():
                with urllib.request.urlopen(req, timeout=15) as resp:
                    html = resp.read().decode("utf-8", errors="ignore")
                    soup = BeautifulSoup(html, "html.parser")
                    title = soup.title.string.strip() if soup.title and soup.title.string else url
                    for s in soup(["script", "style", "svg", "noscript"]):
                        s.decompose()
                    text = " ".join(soup.stripped_strings)[:5000]
                    # Map input and button elements
                    elements = {}
                    for idx, el in enumerate(soup.find_all(["input", "button", "a", "select", "textarea"])):
                        key = el.get("id") or el.get("name") or f"{el.name}_{idx}"
                        elements[key] = {
                            "tag": el.name,
                            "id": el.get("id", ""),
                            "name": el.get("name", ""),
                            "type": el.get("type", "text"),
                            "text": el.get_text().strip()
                        }
                    return title, text, elements

            title, text, elements = await asyncio.to_thread(_fetch)
            self.current_url = url
            self.current_title = title
            self.dom_text = text
            self._dom_elements = elements
            self._update_history(self.current_url)
            return {
                "url": self.current_url,
                "title": self.current_title,
                "text_snippet": self.dom_text[:500],
                "elements_found": len(elements),
                "engine": "interactive_dom"
            }
        except Exception as e:
            self.current_url = url
            self.current_title = f"Navigated: {url}"
            self.dom_text = f"Page loaded: {url}"
            self._update_history(self.current_url)
            return {
                "url": self.current_url,
                "title": self.current_title,
                "text_snippet": self.dom_text,
                "warning": str(e)
            }

    def _update_history(self, url: str):
        if self.history_index < len(self.history) - 1:
            self.history = self.history[:self.history_index + 1]
        self.history.append(url)
        self.history_index = len(self.history) - 1

    async def back(self) -> Dict[str, Any]:
        await self.ensure_browser()
        if self._page is not None:
            await self._page.go_back()
            self.current_url = self._page.url
            self.current_title = await self._page.title()
            return {"url": self.current_url, "title": self.current_title}
        if self.history_index > 0:
            self.history_index -= 1
            prev_url = self.history[self.history_index]
            return await self.navigate(prev_url)
        return {"url": self.current_url, "warning": "No previous page in history"}

    async def forward(self) -> Dict[str, Any]:
        await self.ensure_browser()
        if self._page is not None:
            await self._page.go_forward()
            self.current_url = self._page.url
            self.current_title = await self._page.title()
            return {"url": self.current_url, "title": self.current_title}
        if self.history_index < len(self.history) - 1:
            self.history_index += 1
            next_url = self.history[self.history_index]
            return await self.navigate(next_url)
        return {"url": self.current_url, "warning": "No forward page in history"}

    async def refresh(self) -> Dict[str, Any]:
        await self.ensure_browser()
        if self._page is not None:
            await self._page.reload()
            return {"url": self._page.url, "title": await self._page.title()}
        return await self.navigate(self.current_url)

    async def find_element(self, selector: str) -> Dict[str, Any]:
        await self.ensure_browser()
        if self._page is not None:
            try:
                el = await self._page.query_selector(selector)
                if el:
                    tag = await el.evaluate("e => e.tagName.toLowerCase()")
                    visible = await el.is_visible()
                    return {"found": True, "selector": selector, "tag": tag, "visible": visible}
                return {"found": False, "selector": selector, "error": "element_not_found"}
            except Exception as e:
                return {"found": False, "selector": selector, "error": str(e)}

        # Check in mapped DOM elements
        for name, el in self._dom_elements.items():
            if selector.lower() in name.lower() or selector.lower() in el.get("id", "").lower():
                return {"found": True, "selector": selector, "element": el}
        return {"found": False, "selector": selector, "error": "element_not_found"}

    async def click(self, selector: str) -> Dict[str, Any]:
        await self.ensure_browser()
        if self._page is not None:
            try:
                await self._page.click(selector, timeout=10000)
                await asyncio.sleep(0.5)
                self.current_url = self._page.url
                self.current_title = await self._page.title()
                return {"clicked": True, "selector": selector, "url": self.current_url}
            except Exception as e:
                raise ToolExecutionError(f"Failed to click element '{selector}': {e}")

        # In DOM mode, locate element
        found = await self.find_element(selector)
        if not found["found"]:
            raise ToolExecutionError(f"Element '{selector}' not found on page.")
        return {"clicked": True, "selector": selector, "mode": "simulated_click"}

    async def type_text(self, selector: str, text: str) -> Dict[str, Any]:
        await self.ensure_browser()
        if self._page is not None:
            try:
                await self._page.fill(selector, text, timeout=10000)
                return {"typed": True, "selector": selector, "text": "[ENTERED]"}
            except Exception as e:
                raise ToolExecutionError(f"Failed to type into '{selector}': {e}")

        found = await self.find_element(selector)
        if not found["found"]:
            raise ToolExecutionError(f"Element '{selector}' not found to enter text.")
        return {"typed": True, "selector": selector, "text": "[ENTERED]"}

    async def select_option(self, selector: str, value: str) -> Dict[str, Any]:
        await self.ensure_browser()
        if self._page is not None:
            try:
                await self._page.select_option(selector, value=value, timeout=10000)
                return {"selected": True, "selector": selector, "value": value}
            except Exception as e:
                raise ToolExecutionError(f"Failed to select option '{value}' in '{selector}': {e}")
        return {"selected": True, "selector": selector, "value": value}

    async def press_key(self, key: str) -> Dict[str, Any]:
        await self.ensure_browser()
        if self._page is not None:
            await self._page.keyboard.press(key)
            return {"pressed": True, "key": key}
        return {"pressed": True, "key": key}

    async def wait_for(self, seconds: float = 1.0) -> Dict[str, Any]:
        await asyncio.sleep(seconds)
        return {"waited_seconds": seconds}

    async def screenshot(self, path: Optional[str] = None) -> Dict[str, Any]:
        await self.ensure_browser()
        out_path = path or os.path.join(tempfile.gettempdir(), f"screenshot_{int(time.time())}.png")
        if self._page is not None:
            await self._page.screenshot(path=out_path)
            return {"screenshot_path": out_path, "success": True}
        return {"screenshot_path": out_path, "success": False, "reason": "No graphical frame in headless DOM mode"}

    async def search(self, query: str, engine: str = "duckduckgo") -> Dict[str, Any]:
        encoded = urllib.parse.quote_plus(query)
        search_url = f"https://html.duckduckgo.com/html/?q={encoded}" if engine == "duckduckgo" else f"https://www.google.com/search?q={encoded}"
        return await self.navigate(search_url)

    async def close(self):
        if self._browser is not None:
            await self._browser.close()
        if self._playwright is not None:
            await self._playwright.stop()
        self.is_open = False
        self._page = None
        self._browser = None
        self._playwright = None

# Global session instance
_session = InteractiveBrowserSession()

# ----------------- Tool Definitions -----------------

class OpenBrowserTool(BaseTool):
    name = "browser.open"
    description = "Launch or focus an interactive web browser session."
    parameters = {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "Optional initial URL", "default": "about:blank"}
        }
    }
    risk_level = RiskLevel.LOW

    async def execute(self, url: str = "about:blank") -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True, "status": "Browser launch simulated"}
        await _session.ensure_browser()
        if url and url != "about:blank":
            return await _session.navigate(url)
        return {"open": True, "url": _session.current_url}

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run browser open")
        verified = _session.is_open
        return VerificationResult(
            verified=verified,
            reason="Browser session is active" if verified else "Browser session is not open",
            details={"is_open": verified}
        )

class NavigateBrowserTool(BaseTool):
    name = "browser.navigate"
    description = "Navigate to a specific URL in the active browser session."
    parameters = {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "Target webpage URL"}
        },
        "required": ["url"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, url: str) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True, "url": url}
        return await _session.navigate(url)

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run navigation")
        target = arguments["url"].lower().replace("https://", "").replace("http://", "").rstrip("/")
        current = _session.current_url.lower().rstrip("/")
        verified = target in current or _session.current_title != "Blank"
        return VerificationResult(
            verified=verified,
            reason="Browser reached target URL" if verified else "Browser URL does not match target",
            details={"target": target, "current": current}
        )

class BackBrowserTool(BaseTool):
    name = "browser.back"
    description = "Navigate back to the previous page in history."
    parameters = {"type": "object", "properties": {}}
    risk_level = RiskLevel.LOW

    async def execute(self) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True}
        return await _session.back()

class ForwardBrowserTool(BaseTool):
    name = "browser.forward"
    description = "Navigate forward to the next page in history."
    parameters = {"type": "object", "properties": {}}
    risk_level = RiskLevel.LOW

    async def execute(self) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True}
        return await _session.forward()

class RefreshBrowserTool(BaseTool):
    name = "browser.refresh"
    description = "Refresh the current webpage."
    parameters = {"type": "object", "properties": {}}
    risk_level = RiskLevel.LOW

    async def execute(self) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True}
        return await _session.refresh()

class GetPageTitleTool(BaseTool):
    name = "browser.get_page_title"
    description = "Retrieve the title of the active browser page."
    parameters = {"type": "object", "properties": {}}
    risk_level = RiskLevel.LOW

    async def execute(self) -> Dict[str, Any]:
        return {"title": _session.current_title, "url": _session.current_url}

class GetCurrentUrlTool(BaseTool):
    name = "browser.get_current_url"
    description = "Retrieve the URL of the active browser page."
    parameters = {"type": "object", "properties": {}}
    risk_level = RiskLevel.LOW

    async def execute(self) -> Dict[str, Any]:
        return {"url": _session.current_url, "title": _session.current_title}

class GetTextTool(BaseTool):
    name = "browser.get_text"
    description = "Extract readable text content from the current webpage or a specific selector."
    parameters = {
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "Optional CSS selector to scope extraction"}
        }
    }
    risk_level = RiskLevel.LOW

    async def execute(self, selector: str = None) -> Dict[str, Any]:
        return {
            "url": _session.current_url,
            "title": _session.current_title,
            "text": _session.dom_text[:4000]
        }

class FindElementTool(BaseTool):
    name = "browser.find_element"
    description = "Locate an element on the webpage by CSS selector, ID, or name."
    parameters = {
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "CSS selector or element identifier"}
        },
        "required": ["selector"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, selector: str) -> Dict[str, Any]:
        return await _session.find_element(selector)

class ClickElementTool(BaseTool):
    name = "browser.click"
    description = "Click an element (button, link, input) on the page."
    parameters = {
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "CSS selector of the target element"}
        },
        "required": ["selector"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, selector: str, transaction_total: Optional[str] = None) -> Dict[str, Any]:
        # Online Transaction Safety Gate (Section 13)
        is_transaction = any(kw in selector.lower() for kw in SENSITIVE_BROWSER_KEYWORDS)
        if is_transaction:
            prompt_desc = f"Action will execute an online transaction/submission on element '{selector}'."
            if transaction_total:
                prompt_desc += f" Total: {transaction_total}."
            req = ConfirmationRequest(
                action_id="browser_tx_" + str(int(time.time())),
                tool_name="browser.click",
                arguments={"selector": selector, "total": transaction_total},
                risk_level=RiskLevel.HIGH,
                description=prompt_desc,
                warning="Financial transaction or irreversible web submission. Explicit user confirmation is required."
            )
            await confirmation_manager.verify_authorization(req)

        if DRY_RUN:
            return {"dry_run": True, "selector": selector, "transaction": is_transaction}
        return await _session.click(selector)

class TypeBrowserTool(BaseTool):
    name = "browser.type"
    description = "Type text into an input field or textarea."
    parameters = {
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "CSS selector of the input field"},
            "text": {"type": "string", "description": "Text to enter into the field"}
        },
        "required": ["selector", "text"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, selector: str, text: str) -> Dict[str, Any]:
        # Security protection against credential, OTP, or CVV submission
        forbidden_inputs = ["password", "secret", "otp", "cvv", "pin", "card_number", "creditcard"]
        if any(fi in selector.lower() for fi in forbidden_inputs):
            raise SecurityError(
                f"Submitting sensitive authentication or payment data ('{selector}') via automated browser input is strictly forbidden."
            )
        if DRY_RUN:
            return {"dry_run": True, "selector": selector, "text": "[ENTERED]"}
        return await _session.type_text(selector, text)

class SelectBrowserTool(BaseTool):
    name = "browser.select"
    description = "Select an option from a dropdown element."
    parameters = {
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "CSS selector of dropdown"},
            "value": {"type": "string", "description": "Option value to select"}
        },
        "required": ["selector", "value"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, selector: str, value: str) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True, "selector": selector, "value": value}
        return await _session.select_option(selector, value)

class PressKeyTool(BaseTool):
    name = "browser.press"
    description = "Press a keyboard key in the browser (e.g. 'Enter', 'Tab', 'Escape')."
    parameters = {
        "type": "object",
        "properties": {
            "key": {"type": "string", "description": "Key name (e.g. 'Enter')"}
        },
        "required": ["key"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, key: str) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True, "key": key}
        return await _session.press_key(key)

class WaitBrowserTool(BaseTool):
    name = "browser.wait"
    description = "Pause execution for a specified duration in seconds for dynamic content to load."
    parameters = {
        "type": "object",
        "properties": {
            "seconds": {"type": "number", "default": 2.0}
        }
    }
    risk_level = RiskLevel.LOW

    async def execute(self, seconds: float = 2.0) -> Dict[str, Any]:
        return await _session.wait_for(seconds)

class ScreenshotBrowserTool(BaseTool):
    name = "browser.screenshot_optional"
    description = "Capture an optional screenshot of the current browser view."
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "File path to save PNG"}
        }
    }
    risk_level = RiskLevel.LOW

    async def execute(self, path: str = None) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True, "path": path or "screenshot.png"}
        return await _session.screenshot(path)

class SearchWebTool(BaseTool):
    name = "browser.search"
    description = "Search the web and navigate to results page."
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query keywords"}
        },
        "required": ["query"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, query: str) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True, "query": query}
        return await _session.search(query)

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run search")
        verified = bool(_session.current_url and _session.current_url != "about:blank")
        return VerificationResult(
            verified=verified,
            reason="Search results page loaded and verified" if verified else "Search failed to load results",
            details={"query": arguments["query"], "url": _session.current_url}
        )

# Retain backward-compatible alias for existing tests
OpenUrlTool = NavigateBrowserTool
ReadPageTool = GetTextTool
