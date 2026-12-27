# Verification and evidence

## Test record
| Field | Value |
|---|---|
| Date / time | 2026-12-27 |
| Commit SHA | `e326d25` (see `git log -1` for the current commit) |
| Environment | WSL2, Python 3.14.4, uv 0.11.7, Ollama 0.21.0, qwen3:4b, Playwright 1.66.1, Chromium v1260 |
| Scenario | UJ-001…UJ-005 (scripted E2E) and S1–S3 (LLM acceptance) |
| Tester | Local session (agent-assisted) |
| Status | PASS for verified rows; NOT VERIFIED items listed below |

## Evidence checklist
- [ ] UI screenshot saved under `assets/screenshots/` (placeholder only; no committed capture — NOT VERIFIED visually)
- [x] API request and response captured (redacted) — N/A; no external API
- [x] Relevant logs or traces captured (redacted) — `runs/<ts>.log`, `runs/<ts>-trace.zip` (gitignored)
- [x] Automated test report linked, if applicable — Allure 3; GitHub Pages https://jeff-gitcode.github.io/ollama-playwright-demo/
- [x] Expected result compared with actual result

## Results
| Step | Expected | Actual | Status | Evidence path |
|---|---|---|---|---|
| Unit suite | 53 passed, 15 deselected | 53 passed, 15 deselected (5.4–8.8 s) | PASS | `tests/` |
| Scripted smoke | 4 passed | 4 passed, 64 deselected (11.55 s) | PASS | `tests/e2e/journeys/` |
| Scripted full | 12 passed | 12 passed, 56 deselected (18.7–22.7 s) | PASS | `tests/e2e/`; `tests/e2e/baselines/` |
| Cross-browser smoke | Chromium + Firefox 8 passed | 8 passed, 70 deselected (18.17 s) | PASS | `--browser chromium --browser firefox` |
| WebKit smoke | CI job `e2e-cross-browser` | Not run locally (host libraries unavailable without sudo) | NOT VERIFIED locally | `.github/workflows/verify.yml` |
| LLM acceptance S1 | `RESULT: PASS` | 1 passed (200.79 s); run 194.2 s | PASS | `runs/` (gitignored); `docs/gate-report-g3.md`, `docs/gate-report-g4.md` |
| LLM acceptance S2 | `RESULT: PASS` | 1 passed (241.34 s); run 232.7 s | PASS | `runs/` (gitignored); `docs/gate-report-g5.md` |
| LLM acceptance S3 | `RESULT: PASS` | 1 passed (373.64 s); run 363.6 s (after selector-rule rerun) | PASS | `runs/` (gitignored); `docs/gate-report-g5.md` |
| Offline verifier | All checks PASS | unit 43.4 s with coverage (pytest 17.83 s), markdown 0 problems, Mermaid 21/21, browser probe 14.9 s | PASS | `scripts/verify.py` |
| Coverage | Measured | 62% of `src/` (797 statements, 305 missed) | PASS (measured) | `coverage.xml` (gitignored) |
| CI offline-verification | success | success | PASS | GitHub Actions run 52049459970 |
| CI e2e-scripted | success | success | PASS | GitHub Actions run 52049459970 |
| CI allure-pages | success, page HTTP 200 | success; HTTP 200, `<title>Allure Report</title>` | PASS | https://jeff-gitcode.github.io/ollama-playwright-demo/ |
| Grafana dashboard | Dashboard provisioned with 8 panels; datasource proxy query returns data | Verified via Grafana API; panel pixel rendering | PASS (API); visual panels NOT VERIFIED | `deploy/grafana/dashboards/journeys.json` |
| Phoenix tracing | Server responds; OTLP traces posted | HTTP 200; `POST /v1/traces` → 200; `setup_observability()` True | PASS (API); trace UI visual NOT VERIFIED | `src/telemetry.py` |

## Reproducibility
- Exact commands: `uv run pytest -q`; `uv run pytest -m "e2e and smoke" -q`; `uv run pytest -m e2e -q`; `uv run pytest -m acceptance -k login_demo -q --alluredir=allure-results`; `uv run python scripts/verify.py --skip-model-probe --coverage`; `uv run python -m playwright show-trace runs/<ts>-trace.zip`
- Input fixture: no fixture files; demo credentials are read from the login page text; visual baselines in `tests/e2e/baselines/`
- Cleanup / reset: `rm -rf runs allure-results allure-report coverage.xml`

## Findings
- `qwen3:4b` is slow (200–457 s per journey) and non-deterministic; the deterministic scripted suite is the CI gate.
- S3's first pytest run failed (`RESULT: MISSING` after 473 s) because the model clicked a bare `button`; after the selector-hygiene prompt rule the rerun passed.
- Known NOT VERIFIED items: WebKit locally, Windows-native execution, visual inspection of Grafana/Phoenix screens, a real UI screenshot in this guide, and a fresh-clone install.

**Rule:** Never invent passing results or evidence. Record failures and limitations honestly.
