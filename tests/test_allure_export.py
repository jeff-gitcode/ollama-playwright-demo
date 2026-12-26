"""Unit tests for exporting run logs as Allure results."""

from pathlib import Path

from src.allure_export import build_result, export_run_logs
from src.logview import parse_run_log

SAMPLE_LOG = (
    "[+   0.0s] # task: Open the demo page\n"
    "[+   0.0s] # model: qwen3:4b dtype test\n"
    "[+   0.0s] # started_at_utc: 20261226T000000Z\n"
    "[+  10.5s] \n"
    '[tool_call] navigate_browser {"url": "https://example.test/"}\n'
    "[+  11.0s] [tool_result] navigate_browser: Navigating to https://example.test/ returned status code 200\n"
    "[+  30.0s] [assistant] RESULT: PASS\n"
    "[+  30.5s] # duration_s: 30.5\n"
    "[+  30.5s] # tool_calls: 1\n"
    "[+  30.5s] # trace: runs/20261226T000000Z-trace.zip\n"
    "[+  30.5s] # screenshot: runs/20261226T000000Z-fail.png\n"
    "[+  30.5s] # result: RESULT: PASS\n"
)


def test_build_result_fields() -> None:
    parsed = parse_run_log(SAMPLE_LOG)
    payload = build_result(parsed, "20261226T000000Z.log", start_ms=1_700_000_000_000)
    assert payload["status"] == "passed"
    assert payload["stage"] == "finished"
    assert payload["start"] == 1_700_000_000_000
    assert payload["stop"] == 1_700_000_030_500
    assert [s["name"] for s in payload["steps"]] == [
        'navigate_browser {"url": "https://example.test/"}'
    ]
    assert payload["steps"][0]["status"] == "passed"
    assert payload["steps"][0]["start"] == 1_700_000_010_500
    labels = {l["name"]: l["value"] for l in payload["labels"]}
    assert labels["suite"] == "user-journey"
    assert labels["result"] == "PASS"
    assert labels["story"] == "custom"


def test_build_result_broken_when_missing() -> None:
    parsed = parse_run_log("[+ 0.0s] # task: X\n[+ 1.0s] # error: timeout after 2s\n[+ 1.0s] # result: MISSING\n")
    payload = build_result(parsed, "x.log", start_ms=0)
    assert payload["status"] == "broken"
    assert "timeout after 2s" in payload["statusDetails"]["message"]


def test_export_run_logs_copies_attachments(tmp_path) -> None:
    runs = tmp_path / "runs"
    runs.mkdir()
    log = runs / "20261226T000000Z.log"
    log.write_text(SAMPLE_LOG, encoding="utf-8")
    (runs / "20261226T000000Z-trace.zip").write_bytes(b"PK\x03\x04fake")
    (runs / "20261226T000000Z-fail.png").write_bytes(b"\x89PNG fake")
    out = tmp_path / "allure-results"
    summary = export_run_logs(runs, out)
    assert summary == {"exported": 1, "attachments": 3, "out_dir": str(out)}
    result_files = list(out.glob("*-result.json"))
    assert len(result_files) == 1
    import json

    payload = json.loads(result_files[0].read_text(encoding="utf-8"))
    assert payload["status"] == "passed"
    names = {a["name"] for a in payload["attachments"]}
    assert names == {"run.log", "playwright-trace.zip", "failure-screenshot.png"}
    for attachment in payload["attachments"]:
        assert (out / attachment["source"]).exists()
