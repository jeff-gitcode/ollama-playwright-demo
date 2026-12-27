# Ollama + Playwright Local UI Test Agent

> Training demo | Version: 0.1.0 | Audience: Test engineers and developers learning local LLM-driven UI testing

## What you will learn
- Run and verify a natural-language UI journey with a local Ollama model (`qwen3:4b`) and nine Playwright browser tools.
- Audit journeys with real evidence (run logs, Playwright traces, failure screenshots, Allure 3, Grafana, Phoenix) and run the deterministic scripted E2E suite in CI.

## Demo at a glance
- **Problem:** Selector-bound UI scripts break on every DOM or class change, and small local models can misread a page when they are not guided and verified.
- **Solution:** A local Ollama agent observes the page through Playwright tools one action at a time and ends each run with a strict `RESULT: PASS|FAIL` line; a deterministic `pytest-playwright` suite (UJ-001…UJ-005), traces and CI evidence dashboards back it up.
- **Duration:** 45–60 minutes (scripted E2E smoke ~9–12 s; LLM acceptance S1 ~3–4 min).
- **Success:** `uv run pytest -q` → 53 passed, 16 deselected; `uv run pytest -m "e2e and smoke" -q` → 4 passed; `uv run pytest -m e2e -q` → 13 passed; `uv run python scripts/verify.py --skip-model-probe` → all `[PASS]`; CI `verify` workflow green.

## Quick start
1. Read [Prerequisites](docs/02-prerequisites.md).
2. Follow [Installation](docs/04-installation.md).
3. Run the [Demo scenario](docs/06-demo-scenarios.md).
4. Complete the [Lab](docs/07-hands-on-labs.md).
5. Capture [Verification evidence](docs/08-verification.md).

## Documentation
- [Overview](docs/01-overview.md) | [Architecture](docs/03-architecture.md) | [User guide](docs/05-user-guide.md)
- [Troubleshooting](docs/09-troubleshooting.md) | [FAQ](docs/10-faq.md)
- [Documentation checklist](docs/11-quality-checklist.md)

## Source documents
- [Architecture and design](../system-architecture.md) | [E2E plan](../user-journey-e2e-plan.md) | [Traceability matrix](../test-matrix/traceability.md) | [Lessons learned](../lessons-learned.md)

## Status
Unverified items are labeled **NOT VERIFIED**. No secrets or real personal data are included; the SauceDemo demo accounts are read from the login page.
