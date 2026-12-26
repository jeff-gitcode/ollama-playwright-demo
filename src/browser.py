"""Async Playwright browser lifecycle helpers for the UI test agent.

Note: ``langchain_community.tools.playwright.utils.create_async_playwright_browser``
is a *synchronous* function that drives its own event loop via
``asyncio.get_event_loop().run_until_complete(...)``, so it cannot be called from
inside a running coroutine. This module starts Playwright directly with the async
API, keeps the Playwright handle, and owns one instrumented browser context
(tracing / video optional) so the driver can be stopped cleanly.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from playwright.async_api import Browser as AsyncBrowser
from playwright.async_api import BrowserContext, Page, Playwright, async_playwright


@dataclass
class BrowserSession:
    """An async Chromium browser, its context, and the owning Playwright driver."""

    playwright: Playwright
    browser: AsyncBrowser
    context: BrowserContext | None = None
    trace_path: Path | None = None
    video_dir: Path | None = None


async def open_browser(
    headless: bool = False,
    trace_path: Path | None = None,
    video_dir: Path | None = None,
) -> BrowserSession:
    """Start Playwright, launch Chromium, and prepare an instrumented context.

    ``trace_path`` enables Playwright tracing (screenshots + DOM snapshots) saved
    as a zip when the browser closes. ``video_dir`` records a video per page.
    """
    playwright = await async_playwright().start()
    browser: AsyncBrowser | None = None
    try:
        browser = await playwright.chromium.launch(headless=headless)
        context_kwargs: dict = {}
        if video_dir is not None:
            video_dir.mkdir(parents=True, exist_ok=True)
            context_kwargs["record_video_dir"] = str(video_dir)
        context = await browser.new_context(**context_kwargs)
        if trace_path is not None:
            trace_path.parent.mkdir(parents=True, exist_ok=True)
            await context.tracing.start(screenshots=True, snapshots=True, sources=False)
    except Exception:
        if browser is not None:
            try:
                await browser.close()
            except Exception:
                pass
        await playwright.stop()
        raise
    return BrowserSession(
        playwright=playwright,
        browser=browser,
        context=context,
        trace_path=trace_path,
        video_dir=video_dir,
    )


async def active_page(session: BrowserSession) -> Page:
    """Return the active page in the session context (creating one if needed)."""
    context = session.context
    if context is None:
        context = session.browser.contexts[0] if session.browser.contexts else await session.browser.new_context()
    if context.pages:
        return context.pages[-1]
    return await context.new_page()


async def close_browser(session: BrowserSession | None) -> None:
    """Save the trace (if enabled), close the context/browser, and stop the driver."""
    if session is None:
        return
    try:
        if session.context is not None:
            if session.trace_path is not None:
                try:
                    await session.context.tracing.stop(path=str(session.trace_path))
                except Exception as exc:  # pragma: no cover - best effort evidence
                    print(f"[browser] trace save failed: {exc}")
            try:
                await session.context.close()
            except Exception as exc:  # pragma: no cover
                print(f"[browser] context close failed: {exc}")
    finally:
        try:
            await session.browser.close()
        finally:
            await session.playwright.stop()
