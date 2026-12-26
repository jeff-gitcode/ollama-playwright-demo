"""Gradio dashboard for running and verifying UI test journeys (second UI)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import gradio as gr

from src.config import Settings
from src.logview import ParsedLog, parse_run_log, verification_checks

SCENARIOS_DIR = ROOT / "scenarios"
RUNS_DIR = ROOT / "runs"
REASONING_CHOICES = ["default", "on", "off"]
STEP_HEADERS = ["#", "t (s)", "Tool", "Arguments", "Duration (s)", "Result"]


def scenario_paths() -> list[Path]:
    return sorted(SCENARIOS_DIR.glob("*.md"))


def recent_logs() -> list[Path]:
    return sorted(RUNS_DIR.glob("*.log"), reverse=True)


def _fmt_args(args) -> str:
    if args is None:
        return ""
    if isinstance(args, str):
        return args
    return json.dumps(args, ensure_ascii=False)


def _summary_value(lines: list[str], key: str) -> str | None:
    prefix = f"{key}: "
    for line in reversed(lines):
        if line.startswith(prefix):
            return line[len(prefix):].strip()
    return None


def _step_rows(parsed: ParsedLog) -> list[list]:
    rows = []
    for step in parsed.steps:
        result = (step.result or "").replace("\n", " ")
        rows.append(
            [
                step.index,
                "—" if step.started_at is None else round(step.started_at, 1),
                step.name,
                _fmt_args(step.args)[:160],
                "—" if step.duration_s is None else step.duration_s,
                result[:240] or "(no result)",
            ]
        )
    return rows


def _status_markdown(parsed: ParsedLog, exit_code: int | None) -> str:
    lines: list[str] = []
    if exit_code is None:
        if parsed.result == "PASS":
            lines.append("## ✅ RESULT: PASS")
        elif parsed.result == "FAIL":
            lines.append("## ❌ RESULT: FAIL")
        else:
            lines.append("## ⚠️ No exact RESULT line")
    else:
        lines.append(f"## Exit code {exit_code} — RESULT: {parsed.result or 'MISSING'}")
    duration = "—" if parsed.duration_s is None else f"{parsed.duration_s:.1f}"
    tool_calls = parsed.tool_calls if parsed.tool_calls is not None else len(parsed.steps)
    lines.append(
        f"**Result:** {parsed.result or 'MISSING'}  \n"
        f"**Duration (s):** {duration}  \n"
        f"**Tool calls:** {tool_calls}"
    )
    if parsed.task:
        lines.append(f"**Goal:** {parsed.task}")
    if parsed.error:
        lines.append(f"**Error:** `{parsed.error.splitlines()[0]}`")
    checks = "\n".join(
        f"- {'✅' if c.passed else '❌'} **{c.name}** — {c.detail}"
        for c in verification_checks(parsed)
    )
    lines.append("### Verification checks\n" + checks)
    if parsed.trace_path:
        lines.append(
            f"**Playwright trace:** `{parsed.trace_path}` — open with "
            f"`uv run python -m playwright show-trace {parsed.trace_path}`"
        )
    if parsed.screenshot_path:
        lines.append(f"**Failure screenshot:** `{parsed.screenshot_path}`")
    return "\n\n".join(lines)


def run_journey(scenario_name, model, headless, timeout, reasoning):
    """Stream CLI output into the UI, then yield the parsed verdict and steps."""
    scenario = SCENARIOS_DIR / scenario_name
    cmd = [
        sys.executable,
        "-m",
        "src.cli",
        "--scenario",
        str(scenario),
        "--model",
        (model or "").strip() or Settings.from_env().model,
        "--timeout",
        str(int(timeout)),
        "--reasoning",
        reasoning,
    ]
    if headless:
        cmd.append("--headless")
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    proc = subprocess.Popen(
        cmd,
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=env,
    )
    lines: list[str] = []
    last_yield = 0.0
    assert proc.stdout is not None
    for raw_line in proc.stdout:
        lines.append(raw_line.rstrip("\n"))
        now = time.monotonic()
        if now - last_yield >= 0.3:
            last_yield = now
            partial_text = "\n".join(lines)
            parsed = parse_run_log(partial_text)
            yield (
                f"## Running…\n{len(lines)} output lines so far. This can take several minutes on `qwen3:4b`.",
                "\n".join(lines[-80:]),
                _step_rows(parsed),
                partial_text,
            )
    code = proc.wait()
    text = "\n".join(lines)
    log_value = _summary_value(lines, "log")
    log_path = None
    if log_value:
        candidate = Path(log_value)
        log_path = candidate if candidate.is_absolute() else ROOT / candidate
    if log_path is None or not log_path.exists():
        logs = recent_logs()
        log_path = logs[0] if logs else None
    log_text = log_path.read_text(encoding="utf-8") if log_path and log_path.exists() else text
    parsed = parse_run_log(log_text)
    yield (_status_markdown(parsed, code), "\n".join(lines[-120:]), _step_rows(parsed), log_text)


def verify_log(log_name):
    """Parse an existing run log for the Verify tab."""
    if not log_name:
        return "No log selected.", [], ""
    path = RUNS_DIR / log_name
    if not path.exists():
        return f"Log not found: {log_name}", [], ""
    text = path.read_text(encoding="utf-8")
    parsed = parse_run_log(text)
    return _status_markdown(parsed, None), _step_rows(parsed), text


def build_demo() -> gr.Blocks:
    settings = Settings.from_env()
    scenarios = [p.name for p in scenario_paths()]
    logs = [p.name for p in recent_logs()]
    reasoning_default = (
        settings.reasoning if settings.reasoning in REASONING_CHOICES else "default"
    )
    with gr.Blocks(title="UI Journey Tester (Gradio)") as demo:
        gr.Markdown(
            "# UI Journey Tester — Gradio dashboard\n"
            "Run a natural-language UI journey and inspect its real evidence "
            "(log, steps, verdict, trace)."
        )
        with gr.Tab("Run journey"):
            with gr.Row():
                scenario = gr.Dropdown(
                    choices=scenarios,
                    value=scenarios[0] if scenarios else None,
                    label="Scenario",
                )
                model = gr.Textbox(value=settings.model, label="Model")
                headless = gr.Checkbox(value=settings.headless, label="Headless browser")
                timeout = gr.Number(value=float(settings.timeout_s), label="Timeout (seconds)")
                reasoning = gr.Dropdown(
                    choices=REASONING_CHOICES, value=reasoning_default, label="Reasoning mode"
                )
            run_btn = gr.Button("Run journey", variant="primary")
            status = gr.Markdown("Ready.")
            live = gr.Textbox(label="Live log", lines=12, max_lines=20)
            steps = gr.Dataframe(
                headers=STEP_HEADERS, label="Journey steps", interactive=False, wrap=True
            )
            raw = gr.Textbox(label="Raw log", lines=12, max_lines=24)
            run_btn.click(
                fn=run_journey,
                inputs=[scenario, model, headless, timeout, reasoning],
                outputs=[status, live, steps, raw],
            )
        with gr.Tab("Verify a run"):
            log_select = gr.Dropdown(
                choices=logs, value=logs[0] if logs else None, label="Run log"
            )
            verify_btn = gr.Button("Verify")
            v_status = gr.Markdown("Pick a run log and click Verify.")
            v_steps = gr.Dataframe(
                headers=STEP_HEADERS, label="Journey steps", interactive=False, wrap=True
            )
            v_raw = gr.Textbox(label="Raw log", lines=12, max_lines=24)
            verify_btn.click(
                fn=verify_log,
                inputs=[log_select],
                outputs=[v_status, v_steps, v_raw],
            )
    return demo


if __name__ == "__main__":
    build_demo().launch(server_name="127.0.0.1", server_port=7860, share=False)
