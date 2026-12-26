"""Parse run logs written by ``src.agent.run_task`` for UI display and verification."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

_TS_RE = re.compile(r"^\[\+\s*(?P<t>\d+(?:\.\d+)?)s\]\s?(?P<rest>.*)$")
_TOOL_CALL_RE = re.compile(r"^\[tool_call\]\s+(?P<name>\S+)(?:\s+(?P<args>.*))?$")
_EVENT_PREFIXES = ("[tool_call] ", "[tool_result] ", "[assistant] ", "# ")


def _starts_event(line: str) -> bool:
    """True when a line starts a new log event (timestamped or legacy)."""
    return bool(_TS_RE.match(line)) or line.startswith(_EVENT_PREFIXES)


@dataclass
class LogStep:
    """One parsed ``[tool_call]`` with its matching ``[tool_result]``."""

    index: int
    started_at: float | None
    name: str
    args: Any = None
    duration_s: float | None = None
    result: str | None = None


@dataclass
class ParsedLog:
    """Structured view of a run log file."""

    task: str = ""
    model: str = ""
    started_at_utc: str = ""
    steps: list[LogStep] = field(default_factory=list)
    assistants: list[tuple[float | None, str]] = field(default_factory=list)
    duration_s: float | None = None
    tool_calls: int | None = None
    error: str | None = None
    result: str | None = None  # "PASS", "FAIL", or None (missing)
    trace_path: str | None = None
    screenshot_path: str | None = None
    raw: str = ""

    @property
    def has_timestamps(self) -> bool:
        if any(step.started_at is not None for step in self.steps):
            return True
        return bool(self.assistants and self.assistants[0][0] is not None)

    @property
    def final_assistant_text(self) -> str:
        return self.assistants[-1][1] if self.assistants else ""


@dataclass(frozen=True)
class VerificationCheck:
    """One deterministic consistency check over a parsed run log."""

    name: str
    passed: bool
    detail: str


def _parse_args(text: str | None) -> Any:
    text = (text or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def _attach_result(parsed: ParsedLog, name: str, result: str, t: float | None) -> None:
    """Attach a tool result to the most recent step that has no result yet."""
    for step in reversed(parsed.steps):
        if step.result is None and step.name == name:
            step.result = result
            if t is not None and step.started_at is not None:
                step.duration_s = round(t - step.started_at, 3)
            return
    for step in reversed(parsed.steps):
        if step.result is None:
            step.result = result
            if t is not None and step.started_at is not None:
                step.duration_s = round(t - step.started_at, 3)
            return


def _apply_header(parsed: ParsedLog, key: str, value: str) -> None:
    if key == "task":
        parsed.task = value
    elif key == "model":
        parsed.model = value
    elif key == "started_at_utc":
        parsed.started_at_utc = value
    elif key == "duration_s":
        try:
            parsed.duration_s = float(value)
        except ValueError:
            pass
    elif key == "tool_calls":
        try:
            parsed.tool_calls = int(value)
        except ValueError:
            pass
    elif key == "error":
        parsed.error = value
    elif key == "trace":
        parsed.trace_path = value
    elif key == "screenshot":
        parsed.screenshot_path = value
    elif key == "result":
        upper = value.strip().upper()
        if upper in {"RESULT: PASS", "PASS"}:
            parsed.result = "PASS"
        elif upper in {"RESULT: FAIL", "FAIL"}:
            parsed.result = "FAIL"
        else:
            parsed.result = None


def parse_run_log(text: str) -> ParsedLog:
    """Parse the ``runs/*.log`` format (timestamped or legacy unprefixed) into a :class:`ParsedLog`."""
    parsed = ParsedLog(raw=text)
    lines = text.splitlines()
    n = len(lines)
    i = 0
    while i < n:
        line = lines[i]
        m = _TS_RE.match(line)
        if m:
            t: float | None = float(m.group("t"))
            rest = m.group("rest")
        elif line.startswith(_EVENT_PREFIXES):
            t = None
            rest = line
        else:
            i += 1
            continue

        # run_task logs "\n[tool_call] ..." behind a timestamp, so the
        # [tool_call] line can start on the next physical line.
        if rest == "" and t is not None:
            if i + 1 < n and lines[i + 1].startswith("[tool_call] "):
                i += 1
                rest = lines[i]
            else:
                i += 1
                continue

        if rest.startswith("[tool_call] "):
            cm = _TOOL_CALL_RE.match(rest)
            if cm:
                args_text = cm.group("args") or ""
                j = i + 1
                while args_text.count("{") > args_text.count("}") and j < n:
                    args_text += "\n" + lines[j]
                    j += 1
                parsed.steps.append(
                    LogStep(
                        index=len(parsed.steps) + 1,
                        started_at=t,
                        name=cm.group("name"),
                        args=_parse_args(args_text),
                    )
                )
                i = j
                continue

        elif rest.startswith("[tool_result] "):
            body = rest[len("[tool_result] "):]
            name, _, result = body.partition(": ")
            j = i + 1
            while j < n and not _starts_event(lines[j]):
                result += "\n" + lines[j]
                j += 1
            _attach_result(parsed, name, result.strip(), t)
            i = j
            continue

        elif rest.startswith("[assistant] "):
            body = rest[len("[assistant] "):]
            j = i + 1
            while j < n and not _starts_event(lines[j]):
                body += "\n" + lines[j]
                j += 1
            parsed.assistants.append((t, body.strip()))
            i = j
            continue

        elif rest.startswith("# "):
            key, _, value = rest[2:].partition(": ")
            j = i + 1
            if key.strip() == "error":
                while j < n and not _starts_event(lines[j]):
                    value += "\n" + lines[j]
                    j += 1
            _apply_header(parsed, key.strip(), value.strip())
            i = j
            continue

        i += 1

    return parsed


def verification_checks(parsed: ParsedLog) -> list[VerificationCheck]:
    """Consistency checks a reviewer would apply to a run log."""
    missing_results = [step.index for step in parsed.steps if step.result is None]
    count_matches = parsed.tool_calls is None or parsed.tool_calls == len(parsed.steps)
    return [
        VerificationCheck(
            "RESULT line present",
            parsed.result in {"PASS", "FAIL"},
            f"result={parsed.result or 'MISSING'}",
        ),
        VerificationCheck(
            "No run error recorded",
            parsed.error is None,
            (parsed.error or "no error").splitlines()[0],
        ),
        VerificationCheck(
            "Tool calls parsed",
            len(parsed.steps) > 0,
            f"{len(parsed.steps)} step(s)",
        ),
        VerificationCheck(
            "Tool-call count matches footer",
            count_matches,
            f"footer={parsed.tool_calls}, parsed={len(parsed.steps)}",
        ),
        VerificationCheck(
            "Every tool call has a result",
            not missing_results,
            f"missing results for steps {missing_results}"
            if missing_results
            else "all steps have results",
        ),
    ]
