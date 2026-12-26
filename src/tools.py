"""Browser tool layer: 7 upstream PlayWrightBrowserToolkit tools plus 2 custom tools.

The installed ``PlayWrightBrowserToolkit`` (langchain-community 0.4.2) exposes
only 7 tools and has no way to type into an input or pick an option in a
``<select>``. ``fill_element`` and ``select_option`` close those gaps for the
login and sort scenarios.
"""

from __future__ import annotations

from typing import Optional, Type

from langchain_community.agent_toolkits import PlayWrightBrowserToolkit
from langchain_community.tools.playwright.base import BaseBrowserTool
from langchain_community.tools.playwright.click import ClickTool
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


class SelectOptionToolInput(BaseModel):
    """Input for SelectOptionTool."""

    selector: str = Field(..., description="CSS selector for the <select> element")
    value: str = Field(..., description="The option value attribute to select")


class SelectOptionTool(BaseBrowserTool):
    """Select an option in a <select> element by option value."""

    name: str = "select_option"
    description: str = (
        "Select an option in a <select> dropdown identified by a CSS selector. "
        "Provide the option's value attribute (for example 'az' or 'lohi')."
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


def build_tools(async_browser: AsyncBrowser) -> list[BaseTool]:
    """Return the 9-tool layer: 7 upstream toolkit tools + 2 custom tools."""
    toolkit = PlayWrightBrowserToolkit.from_browser(async_browser=async_browser)
    tools: list[BaseTool] = [
        ClickTool(
            async_browser=async_browser,
            visible_only=False,
            playwright_timeout=CLICK_TIMEOUT_MS,
        )
        if tool.name == "click_element"
        else tool
        for tool in toolkit.get_tools()
    ]
    tools.append(FillTool(async_browser=async_browser))
    tools.append(SelectOptionTool(async_browser=async_browser))

    names = [tool.name for tool in tools]
    if len(names) != len(EXPECTED_TOOL_NAMES) or set(names) != set(EXPECTED_TOOL_NAMES):
        raise RuntimeError(
            f"Unexpected tool set: {sorted(names)}; expected {sorted(EXPECTED_TOOL_NAMES)}"
        )
    return tools
