"""Prometheus metrics derived from journey run logs (for the Grafana dashboard)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from src.logview import parse_run_log

REPO_ROOT = Path(__file__).resolve().parents[1]


def _esc(value: object) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _scenario_for_task(task: str, scenarios_dir: Path | None = None) -> str:
    scenarios_dir = scenarios_dir or REPO_ROOT / "scenarios"
    goal = task.strip()
    for path in sorted(scenarios_dir.glob("*.md")):
        try:
            if path.read_text(encoding="utf-8").strip() == goal:
                return path.stem
        except OSError:
            continue
    return "custom"


def _verdict(result: str | None) -> str:
    return {"PASS": "pass", "FAIL": "fail"}.get(result or "", "missing")


def _start_epoch(parsed, fallback: float) -> float:
    if parsed.started_at_utc:
        try:
            return datetime.strptime(parsed.started_at_utc, "%Y%m%dT%H%M%SZ").replace(
                tzinfo=timezone.utc
            ).timestamp()
        except ValueError:
            pass
    return fallback


def render_metrics(runs_dir: Path, scenarios_dir: Path | None = None) -> str:
    """Render Prometheus text exposition for every ``runs_dir/*.log``."""
    runs_dir = Path(runs_dir)
    totals: Counter = Counter()
    scenario_totals: Counter = Counter()
    tool_counts: Counter = Counter()
    last_duration: dict[str, tuple[float, float]] = {}
    last_tool_calls: dict[str, tuple[float, int]] = {}
    last_timestamp: dict[str, float] = {}

    for log_path in sorted(runs_dir.glob("*.log")):
        parsed = parse_run_log(log_path.read_text(encoding="utf-8"))
        scenario = _scenario_for_task(parsed.task, scenarios_dir)
        verdict = _verdict(parsed.result)
        totals[verdict] += 1
        scenario_totals[(scenario, verdict)] += 1
        for step in parsed.steps:
            tool_counts[step.name] += 1
        stamp = _start_epoch(parsed, log_path.stat().st_mtime)
        tool_calls = parsed.tool_calls if parsed.tool_calls is not None else len(parsed.steps)
        if scenario not in last_timestamp or stamp >= last_timestamp[scenario]:
            last_timestamp[scenario] = stamp
            last_duration[scenario] = (stamp, parsed.duration_s or 0.0)
            last_tool_calls[scenario] = (stamp, tool_calls)

    lines: list[str] = []

    def emit(name: str, mtype: str, help_text: str, samples: list[tuple[dict, object]]) -> None:
        lines.append(f"# HELP {name} {help_text}")
        lines.append(f"# TYPE {name} {mtype}")
        for labels, value in samples:
            label_str = ",".join(f'{key}="{_esc(val)}"' for key, val in labels.items())
            lines.append(f"{name}{{{label_str}}} {value}")

    emit(
        "journey_runs_total",
        "counter",
        "Total journey runs by verdict",
        [({"result": v}, totals.get(v, 0)) for v in ("pass", "fail", "missing")],
    )
    emit(
        "journey_scenario_runs_total",
        "counter",
        "Journey runs by scenario and verdict",
        [
            ({"scenario": scenario, "result": verdict}, scenario_totals[(scenario, verdict)])
            for scenario, verdict in sorted(scenario_totals)
        ],
    )
    emit(
        "journey_last_duration_seconds",
        "gauge",
        "Duration of the latest run per scenario",
        [({"scenario": s}, last_duration[s][1]) for s in sorted(last_duration)],
    )
    emit(
        "journey_last_tool_calls",
        "gauge",
        "Tool calls in the latest run per scenario",
        [({"scenario": s}, last_tool_calls[s][1]) for s in sorted(last_tool_calls)],
    )
    emit(
        "journey_last_run_timestamp_seconds",
        "gauge",
        "Start time of the latest run per scenario",
        [({"scenario": s}, last_timestamp[s]) for s in sorted(last_timestamp)],
    )
    emit(
        "journey_tool_calls_total",
        "counter",
        "Tool calls by tool across all runs",
        [({"tool": tool}, tool_counts[tool]) for tool in sorted(tool_counts)],
    )
    return "\n".join(lines) + "\n"
