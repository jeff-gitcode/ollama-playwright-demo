"""Unit tests for the CLI helpers (no model or browser required)."""

from pathlib import Path

from src.agent import RunResult
from src.cli import build_parser, exit_code, make_settings, resolve_task


def _result(passed, error=None) -> RunResult:
    return RunResult(
        passed=passed,
        result_line="" if passed is None else f"RESULT: {'PASS' if passed else 'FAIL'}",
        duration_s=1.0,
        log_path=Path("runs/test.log"),
        error=error,
    )


def test_exit_codes() -> None:
    assert exit_code(_result(True)) == 0
    assert exit_code(_result(False)) == 1
    assert exit_code(_result(None)) == 2
    assert exit_code(_result(True, error="timeout after 5s")) == 2


def test_resolve_task_from_scenario(tmp_path) -> None:
    scenario = tmp_path / "s.md"
    scenario.write_text("Do the thing\n", encoding="utf-8")
    args = build_parser().parse_args(["--scenario", str(scenario)])
    assert resolve_task(args) == "Do the thing"


def test_resolve_task_positional() -> None:
    args = build_parser().parse_args(["Open the page"])
    assert resolve_task(args) == "Open the page"


def test_resolve_task_missing_raises() -> None:
    args = build_parser().parse_args([])
    try:
        resolve_task(args)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError when no task is provided")


def test_make_settings_overrides(monkeypatch) -> None:
    for name in ("AGENT_HEADLESS", "AGENT_TIMEOUT_S", "OLLAMA_MODEL"):
        monkeypatch.delenv(name, raising=False)
    args = build_parser().parse_args(["--headless", "--timeout", "30", "--model", "m"])
    s = make_settings(args)
    assert s.headless is True
    assert s.timeout_s == 30.0
    assert s.model == "m"
