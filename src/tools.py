"""Browser tool layer: 7 upstream PlayWrightBrowserToolkit tools plus 2 custom tools.

The installed ``PlayWrightBrowserToolkit`` (langchain-community 0.4.2) exposes
only 7 tools and has no way to type into an input or pick an option in a
``<select>``. ``fill_element`` and ``select_option`` close those gaps for the
login and sort scenarios.
"""

from __future__ import annotations

from typing import Iterable, List, Optional, Type
from urllib.parse import urlparse

from langchain_community.agent_toolkits import PlayWrightBrowserToolkit
from langchain_community.tools.playwright.base import BaseBrowserTool
from langchain_community.tools.playwright.click import ClickTool
from langchain_community.tools.playwright.get_elements import (
    GetElementsTool as UpstreamGetElementsTool,
)
from langchain_community.tools.playwright.navigate import (
    NavigateTool as UpstreamNavigateTool,
)
from langchain_community.tools.playwright.utils import aget_current_page, get_current_page
from langchain_core.callbacks import (
    AsyncCallbackManagerForToolRun,
    CallbackManagerForToolRun,
)
from langchain_core.tools import BaseTool
from playwright.async_api import Browser as AsyncBrowser
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from pydantic import BaseModel, Field

UPSTREAM_TOOL_NAMES = (
    "navigate_browser",
    "get_elements",
    "click_element",
    "extract_text",
    "extract_hyperlinks",
    "previous_webpage",
    "current_webpage",
)
CUSTOM_TOOL_NAMES = ("fill_element", "select_option")
EXPECTED_TOOL_NAMES = UPSTREAM_TOOL_NAMES + CUSTOM_TOOL_NAMES
DEFAULT_ACTION_TIMEOUT_MS = 5_000
# Two ClickTool defaults are unsuitable here (both observed in the toolkit probe):
# - playwright_timeout=1,000 ms is too tight for saucedemo's form submission;
# - visible_only=True appends '>> visible=1', which matches nothing in Playwright 1.66.1.
CLICK_TIMEOUT_MS = 5_000
# Upstream get_elements defaults to ['innerText'], which is empty for form controls.
DEFAULT_ELEMENT_ATTRIBUTES = ("innerText", "id", "name", "type", "value", "data-test")


def is_host_allowed(url: str, allowed_hosts: Iterable[str]) -> bool:
    """Return True when navigation to url is permitted.

    An empty allowlist permits any http/https URL (the demo default). Otherwise a
    host matches when it equals an entry or is a subdomain of it.
    """
    entries = [entry.strip().lower().lstrip(".") for entry in allowed_hosts if entry.strip()]
    if not entries:
        return True
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return False
    return any(host == entry or host.endswith("." + entry) for entry in entries)


class NavigateTool(UpstreamNavigateTool):
    """navigate_browser with an optional host allowlist."""

    allowed_hosts: tuple[str, ...] = ()

    def _blocked(self, url: str) -> str:
        host = urlparse(url).hostname or url
        allowed = ", ".join(self.allowed_hosts)
        return f"Navigation to '{host}' is not allowed (allowed hosts: {allowed or 'none'})"

    def _run(
        self,
        url: str,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        if not is_host_allowed(url, self.allowed_hosts):
            return self._blocked(url)
        return super()._run(url=url, run_manager=run_manager)

    async def _arun(
        self,
        url: str,
        run_manager: Optional[AsyncCallbackManagerForToolRun] = None,
    ) -> str:
        if not is_host_allowed(url, self.allowed_hosts):
            return self._blocked(url)
        return await super()._arun(url=url, run_manager=run_manager)


class FillToolInput(BaseModel):
    """Input for FillTool."""

    selector: str = Field(..., description="CSS selector for the input element to fill")
    text: str = Field(..., description="Text to enter into the input element")


class FillTool(BaseBrowserTool):
    """Fill a text input identified by a CSS selector (replaces existing text)."""

    name: str = "fill_element"
    description: str = (
        "Fill a text input identified by a CSS selector. Replaces any existing "
        "value. Use this to enter usernames, passwords, or form fields."
    )
    args_schema: Type[BaseModel] = FillToolInput
    playwright_timeout: float = DEFAULT_ACTION_TIMEOUT_MS

    def _run(
        self,
        selector: str,
        text: str,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        if self.sync_browser is None:
            raise ValueError(f"Synchronous browser not provided to {self.name}")
        page = get_current_page(self.sync_browser)
        try:
            page.fill(selector, text, timeout=self.playwright_timeout)
        except PlaywrightTimeoutError:
            return f"Unable to fill '{selector}'"
        return f"Filled '{selector}'"

    async def _arun(
        self,
        selector: str,
        text: str,
        run_manager: Optional[AsyncCallbackManagerForToolRun] = None,
    ) -> str:
        if self.async_browser is None:
            raise ValueError(f"Asynchronous browser not provided to {self.name}")
        page = await aget_current_page(self.async_browser)
        try:
            await page.fill(selector, text, timeout=self.playwright_timeout)
        except PlaywrightTimeoutError:
            return f"Unable to fill '{selector}'"
        # Never echo the entered text: it may be a credential.
        return f"Filled '{selector}'"


class GetElementsToolInput(BaseModel):
    """Input for GetElementsTool with useful defaults for form controls."""

    selector: str = Field(
        ...,
        description="CSS selector, such as '*', 'div', 'p', 'a', #id, .classname",
    )
    attributes: List[str] = Field(
        default_factory=lambda: list(DEFAULT_ELEMENT_ATTRIBUTES),
        description=(
            "Attributes to retrieve for each element. Use 'innerText' for visible text. "
            "Defaults to innerText, id, name, type, value."
        ),
    )


class GetElementsTool(UpstreamGetElementsTool):
    """get_elements with innerText/id/name/type/value defaults."""

    description: str = (
        "Retrieve elements in the current web page matching the given CSS selector. "
        "Returns JSON objects with innerText, id, name, type and value by default."
    )
    args_schema: Type[BaseModel] = GetElementsToolInput


class SelectOptionToolInput(BaseModel):
    """Input for SelectOptionTool."""

    selector: str = Field(..., description="CSS selector for the <select> element")
    value: str = Field(..., description="The option value attribute to select")


class SelectOptionTool(BaseBrowserTool):
    """Select an option in a <select> element by option value."""

    name: str = "select_option"
    description: str = (
        "Select an option in a <select> dropdown identified by a CSS selector. "
        "The value must be an option's value attribute read from the page via "
        "get_elements(selector='option'); never guess it."
    )
    args_schema: Type[BaseModel] = SelectOptionToolInput
    playwright_timeout: float = DEFAULT_ACTION_TIMEOUT_MS

    def _run(
        self,
        selector: str,
        value: str,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        if self.sync_browser is None:
            raise ValueError(f"Synchronous browser not provided to {self.name}")
        page = get_current_page(self.sync_browser)
        try:
            page.select_option(selector, value, timeout=self.playwright_timeout)
        except PlaywrightTimeoutError:
            return f"Unable to select '{value}' in '{selector}'"
        return f"Selected '{value}' in '{selector}'"

    async def _arun(
        self,
        selector: str,
        value: str,
        run_manager: Optional[AsyncCallbackManagerForToolRun] = None,
    ) -> str:
        if self.async_browser is None:
            raise ValueError(f"Asynchronous browser not provided to {self.name}")
        page = await aget_current_page(self.async_browser)
        try:
            await page.select_option(selector, value, timeout=self.playwright_timeout)
        except PlaywrightTimeoutError:
            return f"Unable to select '{value}' in '{selector}'"
        return f"Selected '{value}' in '{selector}'"


def build_tools(
    async_browser: AsyncBrowser, allowed_hosts: Iterable[str] = ()
) -> list[BaseTool]:
    """Return the 9-tool layer: 7 upstream toolkit tools + 2 custom tools."""
    allowed_hosts = tuple(allowed_hosts)
    toolkit = PlayWrightBrowserToolkit.from_browser(async_browser=async_browser)
    tools: list[BaseTool] = []
    for tool in toolkit.get_tools():
        if tool.name == "click_element":
            tools.append(
                ClickTool(
                    async_browser=async_browser,
                    visible_only=False,
                    playwright_timeout=CLICK_TIMEOUT_MS,
                )
            )
        elif tool.name == "get_elements":
            tools.append(GetElementsTool(async_browser=async_browser))
        elif tool.name == "navigate_browser":
            tools.append(
                NavigateTool(async_browser=async_browser, allowed_hosts=allowed_hosts)
            )
        else:
            tools.append(tool)
    tools.append(FillTool(async_browser=async_browser))
    tools.append(SelectOptionTool(async_browser=async_browser))

    names = [tool.name for tool in tools]
    if len(names) != len(EXPECTED_TOOL_NAMES) or set(names) != set(EXPECTED_TOOL_NAMES):
        raise RuntimeError(
            f"Unexpected tool set: {sorted(names)}; expected {sorted(EXPECTED_TOOL_NAMES)}"
        )
    return tools
