"""Probe 1: verify the local Ollama chat model replies, emits a toy tool call, and report latency."""

from __future__ import annotations

import argparse
import json
import sys
import time

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langchain_ollama import ChatOllama

from src.config import Settings


@tool
def get_weather(city: str) -> str:
    """Return the current weather for a city."""
    return f"Sunny, 22C in {city}"


def _preview(message) -> str:
    content = getattr(message, "content", message)
    if isinstance(content, str):
        return content[:300]
    return json.dumps(content, ensure_ascii=False)[:300]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reasoning", choices=["default", "on", "off"], default="default")
    args = parser.parse_args()

    settings = Settings.from_env()
    kwargs = dict(
        base_url=settings.base_url,
        model=settings.model,
        temperature=settings.temperature,
        num_ctx=settings.num_ctx,
    )
    if args.reasoning == "on":
        kwargs["reasoning"] = True
    elif args.reasoning == "off":
        kwargs["reasoning"] = False

    llm = ChatOllama(**kwargs)
    print(
        f"model={settings.model} base_url={settings.base_url} "
        f"temperature={settings.temperature} num_ctx={settings.num_ctx} reasoning={args.reasoning}"
    )

    t0 = time.perf_counter()
    reply = llm.invoke("Say hello in one short sentence.")
    dt = time.perf_counter() - t0
    text = _preview(reply)
    print(f"[chat] {dt:.1f}s content={text!r}")
    ok_chat = bool(text.strip())

    bound = llm.bind_tools([get_weather])
    t0 = time.perf_counter()
    msg = bound.invoke(
        [HumanMessage(content="What is the weather in Sydney? Use the get_weather tool.")]
    )
    dt = time.perf_counter() - t0
    calls = getattr(msg, "tool_calls", []) or []
    print(f"[tool] {dt:.1f}s tool_calls={calls!r}")
    print(f"[tool] content={_preview(msg)!r}")
    ok_tool = any(
        call.get("name") == "get_weather" and (call.get("args") or {}).get("city")
        for call in calls
    )

    print(f"RESULT: chat={'PASS' if ok_chat else 'FAIL'} tool_call={'PASS' if ok_tool else 'FAIL'}")
    return 0 if (ok_chat and ok_tool) else 1


if __name__ == "__main__":
    sys.exit(main())
