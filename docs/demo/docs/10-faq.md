# FAQ

### What is the purpose of this demo?
Show how a local Ollama model observes a web page through Playwright tools, decides one action at a time, and produces auditable evidence — and how the same journeys are gated by deterministic `pytest-playwright` E2E tests, CI and dashboards.

### Can it run offline?
The model (`qwen3:4b` via local Ollama) and the browser run locally, but the demo scenarios target the public site <https://www.saucedemo.com/>, so network access is required for those journeys. `npx allure@3.34.1` and Docker image pulls also need network. Fully offline operation is NOT VERIFIED.

### How do I reset the environment?
`rm -rf runs allure-results allure-report coverage.xml` (gitignored artefacts only). Stop the Grafana stack with `docker compose -f deploy/grafana/docker-compose.yml down` and stop the Phoenix/exporter processes.

### Where can I see execution evidence?
See [Verification](08-verification.md): run logs (`runs/`), Playwright traces, failure screenshots, Allure 3 reports and the GitHub Pages Allure report (https://jeff-gitcode.github.io/ollama-playwright-demo/), Grafana *UI Journey Evidence*, and Phoenix traces.

### What is intentionally out of scope?
Release gating by the LLM agent, pixel/millisecond assertions, money/permission hard checks, production deployment, native Windows execution, and WebKit local runs.
