# Architecture

## High-level flow
```mermaid
flowchart LR
  User["Engineer or tester"] --> UI["CLI src/cli.py or dashboards ui/app.py, ui/gradio_app.py"]
  UI --> Agent["src/agent.py: create_agent + single-tool middleware"]
  Agent --> Model["Ollama qwen3:4b"]
  Agent --> Tools["src/tools.py: 9 Playwright tools"]
  Tools --> Browser["Chromium via Playwright"]
  Agent --> Logs["runs/UTC.log, trace zip, failure screenshot"]
  Logs --> Verify["Verify tabs and scripts/verify.py"]
  Logs --> Reports["Allure 3, Grafana/Prometheus, Phoenix"]
```

## Component responsibilities
| Component | Responsibility | Configuration |
|---|---|---|
| CLI entry point | Resolve task/scenario, build Settings, run one journey, print summary, exit 0/1/2 | `src/cli.py`; env vars in `src/config.py` |
| Agent runner | Build Ollama LLM + agent, stream messages/updates, log evidence, strict RESULT parsing, timeout, cleanup | `src/agent.py` |
| Browser lifecycle | One async Chromium context per task; tracing on by default; video optional; failure screenshot | `src/browser.py` |
| Tool layer | 7 upstream toolkit tools + `fill_element` + `select_option`; requires click/get_elements/navigate overrides | `src/tools.py` |
| Prompt contract | Observation-first, selector hygiene, credentials from page, exact final RESULT line | `src/prompts.py` |
| Evidence tooling | Log parser and 5 checks; Allure export; Prometheus exporter; Grafana stack; optional Phoenix OTel | `src/logview.py`, `src/allure_export.py`, `src/metrics.py`, `deploy/grafana/`, `src/telemetry.py` |
| Scripted E2E | Deterministic pytest-playwright journeys with page objects and baselines | `tests/e2e/`; `pyproject.toml` |
| LLM acceptance | Opt-in pytest runs of `scenarios/` S1–S3 with Allure attachments | `tests/acceptance/test_scenarios.py` |

## Request lifecycle
1. `src/cli.py` resolves the goal and builds `Settings` from environment variables and CLI flags, then calls `run_task`.
2. `src/agent.py` opens an instrumented Chromium context, builds the 9-tool layer, and creates a `create_agent` graph with `SingleToolCallMiddleware`.
3. The loop streams model text and graph updates; each tool call executes one at a time against Chromium and is logged with `[+SS.Ss]` timestamps.
4. The final assistant message is parsed for an exact `RESULT:` line; the trace zip and (on failure) screenshot are saved; the CLI exits 0 (PASS), 1 (FAIL) or 2 (timeout/error/missing RESULT).

## Boundaries and assumptions
- The LLM agent is exploratory; the deterministic `tests/e2e` journeys gate CI. (verified)
- Chromium is exercised by scripted E2E locally; Firefox smoke verified (8 passed with Chromium+Firefox); WebKit runs in CI only (NOT VERIFIED locally).
- Windows-native execution is NOT VERIFIED; all results were produced under WSL2 with WSLg.
- Grafana/Phoenix dashboards were verified through their HTTP APIs; their rendered panels were not visually inspected (NOT VERIFIED).
