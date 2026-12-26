"""Acceptance tests: run real journey scenarios end-to-end (opt-in).

Excluded from the default unit run by ``-m "not acceptance"``.
Run with:

    uv run pytest -m acceptance --alluredir=allure-results

Requires Ollama (``qwen3:4b`` by default) and Chromium. Journeys run headless by
default; set ``JOURNEY_ACCEPTANCE_HEADED=1`` to watch them in a headed browser.
Optional overrides: ``JOURNEY_ACCEPTANCE_MODEL``, ``JOURNEY_ACCEPTANCE_TIMEOUT``,
``JOURNEY_ACCEPTANCE_RUNS_DIR``.
"""

from __future__ import annotations

import asyncio
import dataclasses
import os
from pathlib import Path

import allure
import pytest

from src.agent import RunResult, run_task
from src.config import Settings
from src.logview import parse_run_log, verification_checks

ROOT = Path(__file__).resolve().parents[2]
SCENARIO_PATHS = [
    path
    for path in sorted((ROOT / "scenarios").glob("*.md"))
    if path.stem != "checkout_total"  # S4 is excluded from the agent suite (step budget)
]


def _acceptance_settings() -> Settings:
    settings = Settings.from_env()
    overrides: dict = {
        "headless": os.environ.get("JOURNEY_ACCEPTANCE_HEADED") != "1",
        "runs_dir": os.environ.get("JOURNEY_ACCEPTANCE_RUNS_DIR", settings.runs_dir),
    }
    if os.environ.get("JOURNEY_ACCEPTANCE_MODEL"):
        overrides["model"] = os.environ["JOURNEY_ACCEPTANCE_MODEL"]
    if os.environ.get("JOURNEY_ACCEPTANCE_TIMEOUT"):
        overrides["timeout_s"] = float(os.environ["JOURNEY_ACCEPTANCE_TIMEOUT"])
    return dataclasses.replace(settings, **overrides)


def _attach_evidence(result: RunResult, log_text: str) -> None:
    if log_text:
        allure.attach(log_text, name="run.log", attachment_type=allure.attachment_type.TEXT)
    if result.trace_path and result.trace_path.exists():
        allure.attach.file(
            str(result.trace_path),
            name="playwright-trace.zip",
            attachment_type=allure.attachment_type.ZIP,
        )
    if result.screenshot_path and result.screenshot_path.exists():
        allure.attach.file(
            str(result.screenshot_path),
            name="failure-screenshot.png",
            attachment_type=allure.attachment_type.PNG,
        )


@pytest.mark.acceptance
@pytest.mark.slow
@pytest.mark.parametrize(
    "scenario",
    SCENARIO_PATHS,
    ids=[path.stem for path in SCENARIO_PATHS] or ["none"],
)
def test_journey_scenario(scenario: Path) -> None:
    goal = scenario.read_text(encoding="utf-8").strip()
    settings = _acceptance_settings()

    allure.dynamic.epic("UI journey")
    allure.dynamic.feature(scenario.stem)
    allure.dynamic.story("Natural-language UI journey")
    allure.dynamic.severity(allure.severity_level.CRITICAL)
    allure.dynamic.parameter("model", settings.model)
    allure.dynamic.parameter("headless", str(settings.headless))

    with allure.step(f"Run journey: {goal[:90]}"):
        result = asyncio.run(run_task(goal, settings))
        allure.attach(
            f"result: {result.result_line or 'MISSING'}\n"
            f"duration_s: {result.duration_s:.1f}\n"
            f"tool_calls: {result.tool_calls}\n"
            f"error: {result.error}",
            name="run-summary",
            attachment_type=allure.attachment_type.TEXT,
        )

    log_text = result.log_path.read_text(encoding="utf-8") if result.log_path.exists() else ""
    parsed = parse_run_log(log_text)
    checks = verification_checks(parsed)

    with allure.step("Attach evidence"):
        _attach_evidence(result, log_text)

    with allure.step("Verify log consistency"):
        failed_checks = [check for check in checks if not check.passed]
        assert not failed_checks, (
            "verification checks failed: "
            + "; ".join(f"{c.name} ({c.detail})" for c in failed_checks)
        )
        assert result.passed is True, (
            f"{scenario.name}: expected PASS, got {result.result_line or 'MISSING'} "
            f"(error={result.error!r}, log={result.log_path})"
        )
