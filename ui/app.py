"""Streamlit UI to run and verify UI test journeys for this repository."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from src.config import Settings
from src.logview import ParsedLog, parse_run_log, verification_checks

SCENARIOS_DIR = ROOT / "scenarios"
RUNS_DIR = ROOT / "runs"
REASONING_CHOICES = ["default", "on", "off"]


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


def run_journey(
    scenario: Path, model: str, headless: bool, timeout: int, reasoning: str
) -> tuple[int, str, str | None]:
    """Run the CLI as a subprocess and stream combined output into the UI."""
    cmd = [
        sys.executable,
        "-m",
        "src.cli",
        "--scenario",
        str(scenario),
        "--model",
        model,
        "--timeout",
        str(timeout),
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
    box = st.empty()
    assert proc.stdout is not None
    line_queue: "queue.Queue[str | None]" = queue.Queue()

    def _reader() -> None:
        assert proc.stdout is not None
        for raw_line in proc.stdout:
            line_queue.put(raw_line.rstrip("\n"))
        line_queue.put(None)  # end-of-stream marker

    threading.Thread(target=_reader, name="journey-log-reader", daemon=True).start()
    started_at = time.monotonic()
    last_ui = 0.0
    while True:
        try:
            item = line_queue.get(timeout=0.5)
            if item is None:
                break
            lines.append(item)
        except queue.Empty:
            pass
        now = time.monotonic()
        if now - last_ui >= 1.0:
            elapsed = now - started_at
            heartbeat = (
                f"[{elapsed:5.0f}s] waiting for the model… "
                f"{len(lines)} log line(s) received"
            )
            box.code("\n".join(lines[-120:] + [heartbeat]), language="text")
            last_ui = now
    code = proc.wait()
    box.code("\n".join(lines[-200:]), language="text")

    log_value = _summary_value(lines, "log")
    log_path: Path | None = None
    if log_value:
        candidate = Path(log_value)
        log_path = candidate if candidate.is_absolute() else ROOT / candidate
    return code, "\n".join(lines), (str(log_path) if log_path else None)


def render_parsed(parsed: ParsedLog, exit_code: int | None, source_name: str) -> None:
    """Render verdict, verification checks, step table and raw log."""
    if parsed.result == "PASS":
        st.success("RESULT: PASS")
    elif parsed.result == "FAIL":
        st.error("RESULT: FAIL")
    else:
        st.warning("No exact RESULT line in the final assistant message")

    cols = st.columns(4)
    cols[0].metric("Result", parsed.result or "MISSING")
    cols[1].metric("Duration (s)", "—" if parsed.duration_s is None else f"{parsed.duration_s:.1f}")
    cols[2].metric(
        "Tool calls",
        parsed.tool_calls if parsed.tool_calls is not None else len(parsed.steps),
    )
    cols[3].metric("Exit code", "—" if exit_code is None else str(exit_code))

    if parsed.task:
        st.markdown(f"**Goal:** {parsed.task}")
    if parsed.model:
        st.caption(parsed.model)
    if not parsed.has_timestamps:
        st.info("This log predates the timestamped format; step timings are unavailable.")

    st.markdown("#### Verification checks")
    for check in verification_checks(parsed):
        mark = "✅" if check.passed else "❌"
        st.write(f"{mark} **{check.name}** — {check.detail}")

    if parsed.error:
        st.error(f"Recorded error: {parsed.error}")

    st.markdown("#### Journey steps")
    rows = []
    for step in parsed.steps:
        result = (step.result or "").replace("\n", " ")
        rows.append(
            {
                "#": step.index,
                "t (s)": "—" if step.started_at is None else round(step.started_at, 1),
                "Tool": step.name,
                "Arguments": _fmt_args(step.args)[:160],
                "Duration (s)": "—" if step.duration_s is None else step.duration_s,
                "Result": result[:240] or "(no result)",
            }
        )
    if rows:
        st.dataframe(rows, hide_index=True)
    else:
        st.info("No tool calls found in this log.")

    if parsed.screenshot_path:
        shot = Path(parsed.screenshot_path)
        if not shot.is_absolute():
            shot = ROOT / shot
        if shot.exists():
            st.markdown("#### Failure screenshot")
            st.image(str(shot), caption=shot.name)

    if parsed.trace_path:
        st.markdown("#### Playwright trace")
        st.info(
            f"Open with: `uv run python -m playwright show-trace {parsed.trace_path}`"
        )
        trace_file = Path(parsed.trace_path)
        if not trace_file.is_absolute():
            trace_file = ROOT / trace_file
        if trace_file.exists():
            st.download_button(
                "Download Playwright trace (zip)",
                data=trace_file.read_bytes(),
                file_name=trace_file.name,
                mime="application/zip",
            )

    if parsed.final_assistant_text:
        with st.expander("Final assistant message"):
            st.code(parsed.final_assistant_text, language="text")

    with st.expander("Raw log"):
        st.code(parsed.raw, language="text")

    st.download_button(
        "Download log",
        data=parsed.raw,
        file_name=Path(source_name).name,
        mime="text/plain",
    )


def main() -> None:
    st.set_page_config(page_title="UI Journey Tester", layout="wide")
    settings = Settings.from_env()
    st.title("UI Journey Tester")
    st.caption(
        "Run a natural-language UI journey with a local Ollama model, then verify the evidence and verdict."
    )

    run_tab, verify_tab, about_tab = st.tabs(["Run journey", "Verify a run", "About"])

    with run_tab:
        scenarios = scenario_paths()
        if not scenarios:
            st.error(f"No scenario files found in {SCENARIOS_DIR}")
        else:
            names = [p.name for p in scenarios]
            scenario_name = st.selectbox("Scenario", names, key="scenario_name")
            scenario = SCENARIOS_DIR / scenario_name
            st.info(scenario.read_text(encoding="utf-8").strip())

            c1, c2, c3, c4 = st.columns(4)
            model = c1.text_input("Model", value=settings.model, key="model")
            headless = c2.checkbox("Headless browser", value=settings.headless, key="headless")
            timeout = int(
                c3.number_input(
                    "Timeout (seconds)",
                    min_value=10,
                    max_value=3600,
                    value=int(settings.timeout_s),
                    step=10,
                    key="timeout",
                )
            )
            reasoning_default = (
                settings.reasoning if settings.reasoning in REASONING_CHOICES else "default"
            )
            reasoning = c4.selectbox(
                "Reasoning mode",
                REASONING_CHOICES,
                index=REASONING_CHOICES.index(reasoning_default),
                key="reasoning",
            )

            if st.button("Run journey", type="primary", key="run_button"):
                with st.status(
                    "Running journey — this can take several minutes on qwen3:4b",
                    expanded=True,
                ) as status:
                    code, output, log_path_str = run_journey(
                        scenario, model.strip() or settings.model, headless, timeout, reasoning
                    )
                    status.update(
                        label=f"Journey finished (exit code {code})",
                        state="complete" if code == 0 else "error",
                    )
                log_text = ""
                source = "stdout.txt"
                if log_path_str and Path(log_path_str).exists():
                    log_text = Path(log_path_str).read_text(encoding="utf-8")
                    source = log_path_str
                else:
                    logs = recent_logs()
                    if logs:
                        log_text = logs[0].read_text(encoding="utf-8")
                        source = str(logs[0])
                    else:
                        log_text = output
                st.session_state["last_run"] = {
                    "log_text": log_text,
                    "exit_code": code,
                    "source": source,
                }

            last = st.session_state.get("last_run")
            if last:
                st.divider()
                st.subheader("Latest run")
                render_parsed(parse_run_log(last["log_text"]), last["exit_code"], last["source"])

    with verify_tab:
        logs = recent_logs()
        if not logs:
            st.info("No run logs yet. Run a journey first.")
        else:
            selected = st.selectbox("Run log", [p.name for p in logs], key="verify_log")
            path = RUNS_DIR / selected
            render_parsed(parse_run_log(path.read_text(encoding="utf-8")), None, selected)

    with about_tab:
        st.markdown(
            """
This local UI wraps the CLI in `src/cli.py` and the log parser in `src/logview.py`.

- **Run journey** runs `python -m src.cli --scenario ...` as a subprocess with the
  selected model, browser mode, timeout, and reasoning mode; the run log streams live.
- **Verify a run** parses an existing `runs/*.log`: verdict, consistency checks, a
  step table with durations and results, and the raw log for download.
- **Verification checks**: RESULT line present, no run error recorded, tool calls
  parsed, tool-call count matches the footer, and every tool call has a result.

The CLI, `uv run pytest -q`, and `probes/` remain the automated paths. This UI needs
Ollama (`qwen3:4b`) and Chromium; headed mode needs a display (WSLg).
"""
        )


if __name__ == "__main__":
    main()
