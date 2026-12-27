# Overview

## Audience
Test engineers, QA automation engineers, and developers who want to learn how a local LLM agent observes a web page, acts through Playwright tools, and produces auditable evidence — and how a deterministic Playwright E2E suite gates the same journeys.

## Learning objectives
By the end, learners can:
1. Run and verify a natural-language UI journey with a local Ollama model (`qwen3:4b`) and nine Playwright browser tools.
2. Audit journeys with real evidence (run log, Playwright trace, failure screenshot, Allure 3, Grafana, Phoenix) and run the deterministic scripted E2E suite in CI.
3. Explain how the result is verified.

## Scope
**Included:** local agent runner CLI, nine-tool Playwright layer, Streamlit and Gradio dashboards, deterministic scripted E2E journeys UJ-001…UJ-005, opt-in LLM acceptance scenarios S1–S3, evidence tooling (Allure 3, Grafana/Prometheus, Arize Phoenix, Playwright traces), GitHub Actions CI, and the requirement→test traceability matrix.

**Excluded:** release gating by the LLM agent, pixel/millisecond assertions, money or permission hard checks, production deployment, and Windows-native execution (NOT VERIFIED; all verified runs used WSL2).

## Project components
| Component | Purpose | Source path |
|---|---|---|
| CLI entry point | Parse arguments, resolve scenario or task, run one journey, map exit codes 0/1/2 | `src/cli.py` |
| Agent runner | Build LLM and agent, stream messages/updates, log evidence, strict RESULT parsing, timeout and cleanup | `src/agent.py` |
| Browser lifecycle | Async Playwright Chromium, optional trace/video, failure screenshot, active page helper | `src/browser.py` |
| Tool layer | 7 upstream Playwright tools + `fill_element` / `select_option` + click/get_elements/navigate overrides | `src/tools.py` |
| Settings | Frozen configuration from environment variables | `src/config.py` |
| Prompt contract | Observation-first, selector hygiene, exact final RESULT line | `src/prompts.py` |
| Log parser and checks | Parse `runs/*.log`, five consistency checks for the Verify tabs | `src/logview.py` |
| Streamlit UI | Primary dashboard: Run journey / Verify a run | `ui/app.py` |
| Gradio dashboard | Second dashboard with the same run/verify capabilities | `ui/gradio_app.py` |
| Allure exporter | Convert run logs into Allure 3 results with attachments | `src/allure_export.py`, `scripts/export_allure.py` |
| Prometheus exporter | Serve journey metrics from run logs | `src/metrics.py`, `scripts/metrics_exporter.py` |
| Grafana stack | Prometheus + Grafana compose, provisioning, 8-panel dashboard | `deploy/grafana/` |
| LLM observability | Optional OpenTelemetry / Arize Phoenix tracing | `src/telemetry.py` |
| Scripted E2E suite | Deterministic pytest-playwright journeys UJ-001…UJ-005 | `tests/e2e/` |
| LLM acceptance suite | Opt-in pytest scenarios S1–S3 with Allure attachments | `tests/acceptance/` |
| One-command verifier | pytest + Markdown + Mermaid + browser/model probes + coverage | `scripts/verify.py` |
| CI workflow | Offline verification, scripted E2E, cross-browser, Allure Pages, gated acceptance | `.github/workflows/verify.yml` |

## Glossary
| Term | Meaning |
|---|---|
| UJ | User journey of the application under test (UJ-001 login, UJ-002 sort, UJ-003 cart, UJ-004 checkout) |
| S1–S3 | Natural-language scenarios executed by the LLM agent (`scenarios/*.md`) |
| REQ / AC | Requirement and Given/When/Then acceptance criterion linked in the traceability matrix |
| RESULT line | Final exact line `RESULT: PASS` or `RESULT: FAIL` parsed by `src/agent.py` |
| Tool call | One Playwright action or query invoked by the model through the 9-tool layer |
| Trace | Playwright trace zip (`runs/<ts>-trace.zip`) with screenshots and DOM snapshots |
| Marker | pytest marker: `e2e`, `smoke`, `regression`, `acceptance`, `slow`, `visual` |
| Verify checks | Five deterministic consistency checks from `src/logview.py::verification_checks` |
| NOT VERIFIED | A claim or step that was not executed in the verified environment |
