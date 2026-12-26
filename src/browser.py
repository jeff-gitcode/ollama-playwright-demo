"""Async Playwright browser lifecycle helpers for the UI test agent.

Note: ``langchain_community.tools.playwright.utils.create_async_playwright_browser``
is a *synchronous* function that drives its own event loop via
``asyncio.get_event_loop().run_until_complete(...)``, so it cannot be called from
inside a running coroutine. This module starts Playwright directly with the async
API and keeps the Playwright handle, so the driver can be stopped cleanly at the
end of a task (no orphan browser or driver processes).
"""

from __future__ import annotations

from dataclasses import dataclass

from playwright.async_api import Browser as AsyncBrowser
from playwright.async_api import Playwright, async_playwright


@dataclass
class BrowserSession:
    """An async Chromium browser together with the Playwright driver owning it."""

    playwright: Playwright
    browser: AsyncBrowser


async def open_browser(headless: bool = False) -> BrowserSession:
    """Start the Playwright driver and launch Chromium."""
    playwright = await async_playwright().start()
    try:
        browser = await playwright.chromium.launch(headless=headless)
    except Exception:
        await playwright.stop()
        raise
    return BrowserSession(playwright=playwright, browser=browser)


async def close_browser(session: BrowserSession | None) -> None:
    """Close the browser and stop the Playwright driver; safe on partial state."""
    if session is None:
        return
    try:
        await session.browser.close()
    finally:
        await session.playwright.stop()
