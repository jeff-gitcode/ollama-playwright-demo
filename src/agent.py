"""Agent assembly and task runner for the local UI test agent."""

from __future__ import annotations

import asyncio
import json
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_ollama import ChatOllama

from src.browser import BrowserSession, active_page, close_browser, open_browser
from src.config import Settings
from src.prompts import SYSTEM_PROMPT
from src.telemetry import setup_observability
from src.tools import build_tools

RESULT_RE = re.compile(r"^[ \t>*`_\-]*RESULT:[ \t]*(PASS|FAIL)[ \t\r*`_.!]*$", re.MULTILINE | re.IGNORECASE)


@dataclass
class RunResult:
    """Outcome of a single agent run."""

    passed: bool | None
    result_line: str
    duration_s: float
    log_path: Path
    error: str | None = None
    tool_calls: int = 0
    trace_path: Path | None = None
    screenshot_path: Path | None = None


def parse_result(text: str) -> tuple[bool | None, str]:
    """Return (passed, normalised RESULT line) from the last match, else (None, '')."""
    matches = list(RESULT_RE.finditer(text))
    if not matches:
        return None, ""
    verdict = matches[-1].group(1).upper()
    return verdict == "PASS", f"RESULT: {verdict}"


def _content_text(content: Any) -> str:
    """Flatten LangChain message content into plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if item.get("type") == "text" and isinstance(item.get("text"), str):
                    parts.append(item["text"])
                elif isinstance(item.get("content"), str):
                    parts.append(item["content"])
        return "".join(parts)
    return ""


class SingleToolCallMiddleware(AgentMiddleware):
    """Trim parallel tool calls so browser actions execute strictly one at a time.

    qwen3 sometimes batches several tool calls (navigate, fill, click) into one AI
    message. LangGraph would run them in parallel, so fill/click race the page load.
    Keeping only the first tool call forces the model to observe each result before
    choosing its next action.
    """

    def after_model(self, state, runtime):
        messages = state.get("messages") or []
        if not messages:
            return None
        last = messages[-1]
        calls = getattr(last, "tool_calls", None) or []
        if len(calls) <= 1:
            return None
        trimmed = last.model_copy(update={"tool_calls": calls[:1]})
        return {"messages": [trimmed]}


def build_llm(settings: Settings) -> ChatOllama:
    """Create the local Ollama chat model used by the agent."""
    kwargs: dict = dict(
        base_url=settings.base_url,
        model=settings.model,
        temperature=settings.temperature,
        num_ctx=settings.num_ctx,
    )
    if settings.reasoning == "on":
        kwargs["reasoning"] = True
    elif settings.reasoning == "off":
        kwargs["reasoning"] = False
    return ChatOllama(**kwargs)


def build_agent(llm: ChatOllama, tools: list):
    """Assemble the tool-calling agent with the fixed system prompt contract."""
    return create_agent(
        model=llm,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        middleware=[SingleToolCallMiddleware()],
    )


async def run_task(task: str, settings: Settings | None = None) -> RunResult:
    """Run one natural-language UI task and return its parsed RESULT."""
    settings = settings or Settings.from_env()
    runs_dir = Path(settings.runs_dir)
    runs_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_path = runs_dir / f"{stamp}.log"
    trace_path = log_path.with_name(f"{stamp}-trace.zip") if settings.trace else None
    video_dir = log_path.with_name(f"{stamp}-video") if settings.video else None
    log_file = log_path.open("w", encoding="utf-8")
    start = time.perf_counter()

    session: BrowserSession | None = None
    error: str | None = None
    final_text = ""
    tool_call_count = 0

    streaming = False

    def _ts() -> str:
        return f"[+{time.perf_counter() - start:6.1f}s]"

    def log(line: str = "") -> None:
        nonlocal streaming
        streaming = False
        text = f"{_ts()} {line}" if line else ""
        print(text, flush=True)
        log_file.write(text + "\n")
        log_file.flush()

    def stream_piece(piece: str) -> None:
        nonlocal streaming
        if not streaming:
            streaming = True
            prefix = f"\n{_ts()} [assistant] "
            print(prefix, end="", flush=True)
            log_file.write(prefix)
            log_file.flush()
        print(piece, end="", flush=True)
        log_file.write(piece)
        log_file.flush()

    log("# task: " + task)
    log(
        f"# model: {settings.model} base_url: {settings.base_url} "
        f"temperature: {settings.temperature} num_ctx: {settings.num_ctx} "
        f"headless: {settings.headless} timeout_s: {settings.timeout_s:g} "
        f"recursion_limit: {settings.recursion_limit}"
    )
    log(f"# started_at_utc: {stamp}")
    # Enable optional observability after the header so slow imports (Phoenix) never
    # delay the first visible log lines.
    observability = setup_observability()
    if observability:
        log("# observability: phoenix")

    try:
        session = await open_browser(
            headless=settings.headless, trace_path=trace_path, video_dir=video_dir
        )
        tools = build_tools(session.browser, allowed_hosts=settings.allowed_hosts)
        agent = build_agent(build_llm(settings), tools)

        async def consume() -> None:
            nonlocal final_text, tool_call_count
            async for mode, payload in agent.astream(
                {"messages": [HumanMessage(content=task)]},
                stream_mode=["messages", "updates"],
                config={"recursion_limit": settings.recursion_limit},
            ):
                if mode == "messages":
                    chunk, metadata = payload
                    if (metadata or {}).get("langgraph_node") != "model":
                        continue
                    text = _content_text(getattr(chunk, "content", None))
                    if text:
                        stream_piece(text)
                elif mode == "updates":
                    for _node, update in (payload or {}).items():
                        if not isinstance(update, dict):
                            continue
                        for message in update.get("messages", []) or []:
                            if isinstance(message, AIMessage):
                                calls = getattr(message, "tool_calls", None) or []
                                # Only the last assistant message without tool calls can
                                # carry the final verdict; never parse an earlier turn.
                                if calls:
                                    final_text = ""
                                else:
                                    text = _content_text(getattr(message, "content", ""))
                                    if text.strip():
                                        final_text = text
                                for call in calls:
                                    tool_call_count += 1
                                    log(
                                        "\n[tool_call] "
                                        + str(call.get("name"))
                                        + " "
                                        + json.dumps(call.get("args"), ensure_ascii=False)
                                    )
                            elif isinstance(message, ToolMessage):
                                text = _content_text(getattr(message, "content", ""))
                                log(f"[tool_result] {message.name}: {text}")

        try:
            await asyncio.wait_for(consume(), timeout=settings.timeout_s)
        except TimeoutError:
            error = f"timeout after {settings.timeout_s:g}s"
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"
    except Exception as exc:  # noqa: BLE001 - browser or agent setup failure
        error = f"{type(exc).__name__}: {exc}"
    finally:
        screenshot_path: Path | None = None
        # Capture a screenshot before closing when the run is failing or has no verdict.
        preliminary_passed = None if error else parse_result(final_text)[0]
        if preliminary_passed is not True and session is not None:
            try:
                page = await active_page(session)
                screenshot_path = log_path.with_name(f"{stamp}-fail.png")
                await page.screenshot(path=str(screenshot_path), full_page=True)
            except Exception as exc:  # noqa: BLE001
                print(f"[agent] screenshot failed: {exc}")
                screenshot_path = None
        try:
            await close_browser(session)
        except Exception as exc:  # noqa: BLE001
            if error is None:
                error = f"close failed: {type(exc).__name__}: {exc}"
        duration_s = time.perf_counter() - start
        passed, result_line = (None, "") if error else parse_result(final_text)
        log("")
        log(f"# duration_s: {duration_s:.1f}")
        log(f"# tool_calls: {tool_call_count}")
        if trace_path is not None and trace_path.exists():
            log(f"# trace: {trace_path}")
        if screenshot_path is not None and screenshot_path.exists():
            log(f"# screenshot: {screenshot_path}")
        if error:
            log(f"# error: {error}")
        log(f"# result: {result_line or 'MISSING'}")
        log_file.close()

    return RunResult(
        passed=passed,
        result_line=result_line,
        duration_s=duration_s,
        log_path=log_path,
        error=error,
        tool_calls=tool_call_count,
        trace_path=trace_path if trace_path is not None and trace_path.exists() else None,
        screenshot_path=screenshot_path if screenshot_path is not None and screenshot_path.exists() else None,
    )
