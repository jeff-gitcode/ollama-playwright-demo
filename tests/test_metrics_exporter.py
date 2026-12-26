"""Unit tests for Prometheus metrics rendered from run logs."""

from src.logview import parse_run_log  # noqa: F401  (ensures module import path)
from src.metrics import render_metrics

LOG_PASS = (
    "[+ 0.0s] # task: Do login\n"
    "[+ 0.0s] # started_at_utc: 20261226T000001Z\n"
    "[+ 5.0s] \n"
    '[tool_call] navigate_browser {"url": "https://example.test/"}\n'
    "[+ 6.0s] [tool_result] navigate_browser: 200\n"
    "[+ 10.0s] # duration_s: 10.0\n"
    "[+ 10.0s] # tool_calls: 1\n"
    "[+ 10.0s] # result: RESULT: PASS\n"
)
LOG_FAIL = (
    "[+ 0.0s] # task: Other goal\n"
    "[+ 0.0s] # started_at_utc: 20261226T000002Z\n"
    "[+ 5.0s] \n"
    '[tool_call] click_element {"selector": "#x"}\n'
    "[+ 5.5s] [tool_result] click_element: Unable to click on element '#x'\n"
    "[+ 6.0s] # duration_s: 5.0\n"
    "[+ 6.0s] # tool_calls: 1\n"
    "[+ 6.0s] # result: RESULT: FAIL\n"
)


def test_render_metrics_aggregates(tmp_path) -> None:
    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "20261226T000001Z.log").write_text(LOG_PASS, encoding="utf-8")
    (runs / "20261226T000002Z.log").write_text(LOG_FAIL, encoding="utf-8")
    scenarios = tmp_path / "scenarios"
    scenarios.mkdir()
    (scenarios / "login_demo.md").write_text("Do login\n", encoding="utf-8")

    text = render_metrics(runs, scenarios)
    assert 'journey_runs_total{result="pass"} 1' in text
    assert 'journey_runs_total{result="fail"} 1' in text
    assert 'journey_runs_total{result="missing"} 0' in text
    assert 'journey_scenario_runs_total{scenario="login_demo",result="pass"} 1' in text
    assert 'journey_scenario_runs_total{scenario="custom",result="fail"} 1' in text
    assert 'journey_last_duration_seconds{scenario="login_demo"} 10.0' in text
    assert 'journey_last_tool_calls{scenario="login_demo"} 1' in text
    assert 'journey_tool_calls_total{tool="navigate_browser"} 1' in text
    assert 'journey_tool_calls_total{tool="click_element"} 1' in text
    assert "# TYPE journey_runs_total counter" in text
    assert text.endswith("\n")
