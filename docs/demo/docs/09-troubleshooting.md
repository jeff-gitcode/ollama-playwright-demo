# Troubleshooting

| Symptom | Likely cause (verify) | Diagnostic command / check | Resolution |
|---|---|---|---|
| `[click_element] Unable to click on element '#login-button'` | Upstream `ClickTool` appends `>> visible=1` (0 matches in Playwright 1.66.1) and defaults to a 1,000 ms timeout | `uv run python probes/02_toolkit_probe.py --headless` | `src/tools.py` builds `ClickTool(visible_only=False, playwright_timeout=5000)` |
| Run ends `GraphRecursionError` | Too many graph steps or a model loop (middleware adds steps) | look for `# error: GraphRecursionError` in the log | raise `AGENT_RECURSION_LIMIT` (default 60) or shorten the goal |
| `RESULT: MISSING` with no error | Final message lacked an exact `RESULT:` line (prose or boxed text) | inspect the last `[assistant]` block in the log | use default `qwen3:4b`; the prompt requires the exact final line; rerun |
| Run ends `# error: timeout after Ns` | Overall timeout fired (default 600 s) | log footer `# error` | raise `--timeout`, shorten the goal, check GPU state with `ollama ps` |
| Allure report will not start | Legacy `allure-commandline` needs Java (not installed) | `npx --yes allure@3.34.1 --version` | use the Allure 3 Node CLI: `npx --yes allure@3.34.1 generate ...` |
| pytest hangs before running tests | Phoenix `pytest11` plugin auto-loads and hangs startup | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run pytest -q` | config already sets `addopts = "-p no:phoenix ..."` |
| Grafana/Prometheus port conflict | ports 3000/9090/8000 occupied by other containers | `ss -ltn \| grep -E ':(3000\|9090\|8000)'` | this stack uses 3300/9190/8100 (`deploy/grafana/`) |
| Prometheus target `down` | exporter not running or bound to 127.0.0.1 | `curl 127.0.0.1:8100/metrics`; Prometheus `/api/v1/targets` | start `uv run python scripts/metrics_exporter.py --host 0.0.0.0 --port 8100` |
| Generation slow or CPU spill | VRAM tight (4.1 GB loaded; ~440–490 MiB free) | `ollama ps`; `nvidia-smi` | lower `AGENT_NUM_CTX` to 4096; stop other GPU workloads |
| Firefox/WebKit launch fails | missing host libraries (especially WebKit) | `uv run python -m playwright install --with-deps webkit` (needs sudo) | use the CI ubuntu runner (has sudo) or Chromium/Firefox locally |

## Escalation information
Include: environment, commit SHA, exact reproduction steps, expected vs actual results, sanitized logs (`runs/<ts>.log`).

## Reset and recovery
`rm -rf runs allure-results allure-report coverage.xml`, then re-run `uv run python scripts/verify.py --skip-model-probe`. For dashboards: `docker compose -f deploy/grafana/docker-compose.yml down` and stop the exporter process; stop Phoenix with Ctrl+C.
