"""Unit tests for parsing run logs and checking their consistency."""

from src.logview import parse_run_log, verification_checks

SAMPLE = (
    "[+   0.0s] # task: Open the demo page\n"
    "[+   0.0s] # model: qwen3:4b base_url: http://localhost:11434 temperature: 0.5 "
    "num_ctx: 8192 headless: False timeout_s: 600 recursion_limit: 60\n"
    "[+   0.0s] # started_at_utc: 20261226T000000Z\n"
    "[+  10.5s] \n"
    '[tool_call] navigate_browser {"url": "https://example.test/"}\n'
    "[+  11.0s] [tool_result] navigate_browser: Navigating to https://example.test/ returned status code 200\n"
    "[+  20.0s] \n"
    "[tool_call] extract_text {}\n"
    "[+  21.0s] [tool_result] extract_text: line one\n"
    "line two\n"
    "[+  30.0s] [assistant] RESULT: PASS\n"
    "[+  30.5s] # duration_s: 30.5\n"
    "[+  30.5s] # tool_calls: 2\n"
    "[+  30.5s] # result: RESULT: PASS\n"
)


def test_parse_steps_and_headers() -> None:
    p = parse_run_log(SAMPLE)
    assert p.task == "Open the demo page"
    assert p.model.startswith("qwen3:4b ")
    assert p.started_at_utc == "20261226T000000Z"
    assert [s.name for s in p.steps] == ["navigate_browser", "extract_text"]
    assert p.steps[0].args == {"url": "https://example.test/"}
    assert "status code 200" in (p.steps[0].result or "")
    assert p.steps[0].duration_s == 0.5
    assert p.steps[1].args == {}
    assert "line two" in (p.steps[1].result or "")
    assert p.steps[1].duration_s == 1.0
    assert p.duration_s == 30.5
    assert p.tool_calls == 2
    assert p.result == "PASS"
    assert p.error is None
    assert p.assistants == [(30.0, "RESULT: PASS")]


def test_verification_checks_all_pass() -> None:
    checks = verification_checks(parse_run_log(SAMPLE))
    assert all(c.passed for c in checks), [c for c in checks if not c.passed]


def test_missing_result_and_error_continuation() -> None:
    text = (
        "[+   0.0s] # task: Demo\n"
        "[+   1.0s] # error: GraphRecursionError: Recursion limit of 25 reached\n"
        "For troubleshooting, visit: the docs\n"
        "[+   1.0s] # tool_calls: 0\n"
        "[+   1.0s] # result: MISSING\n"
    )
    p = parse_run_log(text)
    assert p.result is None
    assert "GraphRecursionError" in (p.error or "")
    assert "For troubleshooting" in (p.error or "")
    checks = {c.name: c.passed for c in verification_checks(p)}
    assert checks["RESULT line present"] is False
    assert checks["No run error recorded"] is False


def test_tool_call_without_result_is_detected() -> None:
    text = (
        "[+   0.0s] # task: Demo\n"
        "[+   5.0s] \n"
        "[tool_call] click_element {\"selector\": \"#x\"}\n"
        "[+   6.0s] # tool_calls: 1\n"
        "[+   6.0s] # result: RESULT: PASS\n"
    )
    p = parse_run_log(text)
    assert len(p.steps) == 1
    assert p.steps[0].result is None
    checks = {c.name: c.passed for c in verification_checks(p)}
    assert checks["Every tool call has a result"] is False


def test_footer_fail_result() -> None:
    text = "[+ 0.0s] # tool_calls: 0\n[+ 1.0s] # result: RESULT: FAIL\n"
    p = parse_run_log(text)
    assert p.result == "FAIL"


LEGACY_SAMPLE = (
    "# task: Legacy run\n"
    "# started_at_utc: 20261226T000000Z\n"
    "\n"
    '[tool_call] navigate_browser {"url": "https://example.test/"}\n'
    "[tool_result] navigate_browser: status 200\n"
    "\n"
    '[tool_call] click_element {"selector": "#go"}\n'
    "[tool_result] click_element: Clicked element '#go'\n"
    "\n"
    "# duration_s: 12.5\n"
    "# tool_calls: 2\n"
    "# result: MISSING\n"
)


def test_legacy_log_without_timestamps() -> None:
    p = parse_run_log(LEGACY_SAMPLE)
    assert p.task == "Legacy run"
    assert [s.name for s in p.steps] == ["navigate_browser", "click_element"]
    assert p.steps[0].result == "status 200"
    assert p.steps[0].started_at is None
    assert p.steps[0].duration_s is None
    assert p.duration_s == 12.5
    assert p.tool_calls == 2
    assert p.result is None
    assert p.has_timestamps is False


def test_trace_and_screenshot_footer_fields() -> None:
    text = (
        "[+ 0.0s] # task: Demo\n"
        "[+ 5.0s] # duration_s: 5.0\n"
        "[+ 5.0s] # tool_calls: 0\n"
        "[+ 5.0s] # trace: runs/20261226T000000Z-trace.zip\n"
        "[+ 5.0s] # screenshot: runs/20261226T000000Z-fail.png\n"
        "[+ 5.0s] # result: RESULT: FAIL\n"
    )
    p = parse_run_log(text)
    assert p.trace_path == "runs/20261226T000000Z-trace.zip"
    assert p.screenshot_path == "runs/20261226T000000Z-fail.png"
    assert p.result == "FAIL"
