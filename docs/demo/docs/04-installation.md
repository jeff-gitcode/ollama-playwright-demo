# Installation

## 1. Obtain source
```bash
git clone https://github.com/jeff-gitcode/ollama-playwright-demo.git
cd ollama-playwright-demo
```
(Fresh-clone steps were not re-executed on a clean machine in this session: NOT VERIFIED. All commands below were executed in the working copy.)

## 2. Configure environment
No `.env` file is needed. Optional environment variables: `OLLAMA_MODEL` (default `qwen3:4b`), `OLLAMA_BASE_URL`, `AGENT_HEADLESS`, `AGENT_TIMEOUT_S`, `AGENT_TRACE`, `AGENT_VIDEO`, `AGENT_ALLOWED_HOSTS`, `AGENT_RUNS_DIR`, `AGENT_RECURSION_LIMIT`, `AGENT_REASONING`. Never commit secrets.
```bash
uv sync
```
Optional extra (large, not installed by default):
```bash
uv sync --extra observability
```

## 3. Start services
```bash
ollama pull qwen3:4b
uv run python -m playwright install chromium
```
(The Chromium v1260 cache already satisfied this in the verified environment — install was a no-op.)

## 4. Verify readiness
```bash
uv run python probes/01_model_check.py
uv run python probes/02_toolkit_probe.py --headless
uv run python scripts/verify.py --skip-model-probe
```
Expected: `RESULT: chat=PASS tool_call=PASS`; `PROBE RESULT: PASS`; the verify summary shows `[PASS]` for every executed step.

## 5. Reset demo
```bash
rm -rf runs allure-results allure-report coverage.xml .coverage htmlcov
```
(Gitignored artefacts only; source files and committed baselines are untouched.)

## Platform notes
- Windows: native Windows execution was NOT VERIFIED; use WSL2.
- WSL2 / Docker: headed runs need WSLg (`DISPLAY=:0`). The Grafana stack uses ports 3300/9190 and the exporter 8100 because 3000/9090/8000 were occupied; the exporter must bind `0.0.0.0` for container scraping.

## Known setup issues
See [Troubleshooting](09-troubleshooting.md).
