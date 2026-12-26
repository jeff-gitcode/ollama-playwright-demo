"""Export parsed journey run logs as Allure 3 results (``allure-results``)."""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from src.logview import ParsedLog, parse_run_log

REPO_ROOT = Path(__file__).resolve().parents[1]


def _history_id(task: str) -> str:
    return hashlib.md5(task.strip().encode("utf-8")).hexdigest()


def _scenario_name(task: str, scenarios_dir: Path | None = None) -> str:
    scenarios_dir = scenarios_dir or REPO_ROOT / "scenarios"
    goal = task.strip()
    for path in sorted(scenarios_dir.glob("*.md")):
        try:
            if path.read_text(encoding="utf-8").strip() == goal:
                return path.stem
        except OSError:
            continue
    return "custom"


def _start_ms(parsed: ParsedLog, log_path: Path) -> int:
    if parsed.started_at_utc:
        try:
            dt = datetime.strptime(parsed.started_at_utc, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            return int(dt.timestamp() * 1000)
        except ValueError:
            pass
    return int(log_path.stat().st_mtime * 1000) - int((parsed.duration_s or 0.0) * 1000)


def _args_text(args) -> str:
    if args is None:
        return ""
    if isinstance(args, str):
        return args
    return json.dumps(args, ensure_ascii=False)


def build_result(
    parsed: ParsedLog,
    log_name: str,
    start_ms: int,
    result_uuid: str | None = None,
    attachments: list[dict] | None = None,
    scenarios_dir: Path | None = None,
) -> dict:
    """Build one Allure result payload for a parsed run log."""
    status = {"PASS": "passed", "FAIL": "failed", None: "broken"}[parsed.result]
    steps = []
    for step in parsed.steps:
        step_start = start_ms + int((step.started_at or 0.0) * 1000)
        step_stop = step_start + int((step.duration_s or 0.0) * 1000)
        steps.append(
            {
                "name": f"{step.name} {_args_text(step.args)}".strip()[:140],
                "status": "passed" if step.result is not None else "broken",
                "stage": "finished",
                "start": step_start,
                "stop": step_stop,
                "steps": [],
                "attachments": [],
                "parameters": [],
            }
        )
    scenario = _scenario_name(parsed.task, scenarios_dir)
    labels = [
        {"name": "suite", "value": "user-journey"},
        {"name": "framework", "value": "ollama-playwright-demo"},
        {"name": "story", "value": scenario},
    ]
    if parsed.result:
        labels.append({"name": "result", "value": parsed.result})
    tool_calls = parsed.tool_calls if parsed.tool_calls is not None else len(parsed.steps)
    payload: dict = {
        "uuid": result_uuid or str(uuid.uuid4()),
        "historyId": _history_id(parsed.task or log_name),
        "testCaseId": _history_id(parsed.task or log_name),
        "name": f"{Path(log_name).stem} — {(parsed.task or 'journey')[:70]}",
        "fullName": f"journeys.{scenario}.{Path(log_name).stem}",
        "status": status,
        "stage": "finished",
        "start": start_ms,
        "stop": start_ms + int((parsed.duration_s or 0.0) * 1000),
        "description": parsed.task,
        "steps": steps,
        "attachments": attachments or [],
        "labels": labels,
        "parameters": [
            {"name": "tool_calls", "value": str(tool_calls)},
            {
                "name": "duration_s",
                "value": f"{parsed.duration_s:.1f}" if parsed.duration_s is not None else "",
            },
        ],
    }
    if status != "passed":
        message = parsed.error or parsed.final_assistant_text or "No exact RESULT line"
        payload["statusDetails"] = {"message": message[:500]}
    return payload


def export_run_logs(
    runs_dir: Path,
    out_dir: Path,
    scenarios_dir: Path | None = None,
) -> dict:
    """Convert every ``runs_dir/*.log`` into an Allure result under ``out_dir``.

    Attachments (run log, Playwright trace zip, failure screenshot) are copied next
    to the result JSON files.
    """
    runs_dir = Path(runs_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    artifact_base = runs_dir.resolve().parent
    exported = 0
    attachments_copied = 0

    def _resolve_artifact(raw: str | None) -> Path | None:
        if not raw:
            return None
        candidate = Path(raw)
        return candidate if candidate.is_absolute() else artifact_base / candidate
    for log_path in sorted(runs_dir.glob("*.log")):
        parsed = parse_run_log(log_path.read_text(encoding="utf-8"))
        result_uuid = str(uuid.uuid4())
        start_ms = _start_ms(parsed, log_path)
        attachments: list[dict] = []

        def _attach(source: Path | None, name: str, mime: str, suffix: str) -> None:
            nonlocal attachments_copied
            if source is None or not source.exists():
                return
            target = out_dir / f"{result_uuid}-attachment{suffix}"
            shutil.copyfile(source, target)
            attachments.append({"name": name, "source": target.name, "type": mime})
            attachments_copied += 1

        _attach(log_path, "run.log", "text/plain", "-run.log")
        _attach(_resolve_artifact(parsed.trace_path), "playwright-trace.zip", "application/zip", "-trace.zip")
        _attach(_resolve_artifact(parsed.screenshot_path), "failure-screenshot.png", "image/png", "-screenshot.png")
        payload = build_result(
            parsed,
            log_path.name,
            start_ms,
            result_uuid=result_uuid,
            attachments=attachments,
            scenarios_dir=scenarios_dir,
        )
        (out_dir / f"{result_uuid}-result.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        exported += 1
    return {"exported": exported, "attachments": attachments_copied, "out_dir": str(out_dir)}
