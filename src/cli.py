"""Command-line entry point for the local UI test agent."""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import sys
from pathlib import Path

from src.agent import RunResult, run_task
from src.config import Settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run one natural-language UI test task with a local Ollama agent."
    )
    parser.add_argument("task", nargs="?", help="Task text (omit when using --scenario)")
    parser.add_argument("--scenario", help="Path to a file containing the task goal")
    parser.add_argument("--headless", action="store_true", help="Run Chromium headless")
    parser.add_argument(
        "--timeout", type=float, help="Overall timeout in seconds (default 600)"
    )
    parser.add_argument("--model", help="Ollama model name (default qwen3:4b)")
    parser.add_argument("--no-trace", action="store_true", help="Disable the Playwright trace zip")
    parser.add_argument("--video", action="store_true", help="Record a browser video per run")
    parser.add_argument(
        "--reasoning",
        choices=["default", "on", "off"],
        help="Model thinking mode (default: model default)",
    )
    return parser


def resolve_task(args: argparse.Namespace) -> str:
    if args.scenario:
        text = Path(args.scenario).read_text(encoding="utf-8").strip()
        if not text:
            raise ValueError(f"Scenario file is empty: {args.scenario}")
        return text
    if args.task and args.task.strip():
        return args.task.strip()
    raise ValueError("Provide a task string or --scenario FILE")


def make_settings(args: argparse.Namespace) -> Settings:
    settings = Settings.from_env()
    overrides: dict = {}
    if args.headless:
        overrides["headless"] = True
    if args.timeout is not None:
        overrides["timeout_s"] = args.timeout
    if args.model:
        overrides["model"] = args.model
    if args.reasoning:
        overrides["reasoning"] = args.reasoning
    if args.no_trace:
        overrides["trace"] = False
    if args.video:
        overrides["video"] = True
    return dataclasses.replace(settings, **overrides) if overrides else settings


def exit_code(result: RunResult) -> int:
    """0 = PASS, 1 = FAIL, 2 = timeout/error/missing RESULT."""
    if result.error is not None or result.passed is None:
        return 2
    return 0 if result.passed else 1


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        task = resolve_task(args)
    except ValueError as exc:
        parser.error(str(exc))
        raise  # unreachable; parser.error exits
    settings = make_settings(args)
    result = asyncio.run(run_task(task, settings))
    print("\n=== SUMMARY ===")
    print(f"result: {result.result_line or 'MISSING'}")
    print(f"log: {result.log_path}")
    print(f"duration_s: {result.duration_s:.1f}")
    print(f"tool_calls: {result.tool_calls}")
    if result.error:
        print(f"error: {result.error}")
    return exit_code(result)


if __name__ == "__main__":
    sys.exit(main())
