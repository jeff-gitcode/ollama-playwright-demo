# Ollama + Playwright Local UI Test Agent

A local, self-viewing UI test agent: you give it a goal in natural language, a local
Ollama model observes the page through Playwright tools, decides the next action one
step at a time, and ends every run with a machine-checkable `RESULT: PASS` or
`RESULT: FAIL` line.

The approach follows the referenced article *"Ollama + Playwright: Running a Local Test
Agent That Sees the Page for Itself"* and the specifications in [`docs/`](docs/).

```mermaid
flowchart LR
    G["Scenario file or task text"] --> CLI["src/cli.py"]
    CLI --> AG["src/agent.py<br/>create_agent + single-tool middleware"]
    AG <--> LLM["Ollama :11434<br/>default qwen3:4b"]
    AG --> TL["src/tools.py<br/>9 browser tools"]
    TL --> BR["Playwright Chromium<br/>headed (WSLg) or headless"]
    AG --> LOG["runs/&lt;UTC&gt;.log<br/>reasoning + tool calls + RESULT"]
```

## Status

| Gate | Scope | Result |
|---|---|---|
| G-1 | Model replies, toy tool call, GPU-resident | PASS |
| G-2 | 9-tool layer + no-LLM browser probe + cleanup | PASS |
| G-3 | First end-to-end S1 login run (headed) | PASS |
| G-4 | 3 consecutive headed + 1 headless S1 PASS; exit codes 0/1/2; timeout cleanup | PASS |
| G-5 | Relation scenarios S2 `sort_order`, S3 `cart_count` | PASS (1 verified PASS each; S4 excluded) |
| G-6 | Scripted E2E suite + CI + evidence pages | PASS |

## Prerequisites

- WSL2 with WSLg (`DISPLAY=:0`) for headed runs; Linux Chromium v1260 already in
  `~/.cache/ms-playwright` (Playwright 1.66.1). On a fresh machine run
  `uv run playwright install chromium`; use `--headless` when no display is available.
- Python 3.14 via [`uv`](https://docs.astral.sh/uv/) (`.python-version` pins 3.14).
- Ollama running at `http://localhost:11434` with `qwen3:4b` pulled (2.5 GB).

## Use it on your own web app (general purpose)

The agent is not tied to SauceDemo — the bundled scenarios are just plain-text task
files. Any HTTP(S) web app works: give it a natural-language goal and it drives Chromium
with the 9-tool layer, writes a run log, and ends with `RESULT: PASS` or `RESULT: FAIL`.

![General-purpose run in the Streamlit UI: example_domain.md selected, RESULT: PASS, verification checks and step table](docs/assets/general-purpose-usage.png)

*The Streamlit **Run journey** tab after running `scenarios/example_domain.md` against
<https://example.com/> (qwen3:4b, headless): streamed log, PASS verdict, verification
checks, and step table. Any scenario file or inline CLI task follows the same flow.*

### 1. Give it a task

Pass the goal directly on the command line:

```bash
uv run python -m src.cli --headless \
  "Open https://your-app.example.com/, log in with the test account shown on the login page, open Reports, and confirm the table has 3 rows whose total equals the sum of the row amounts. Report RESULT: PASS or RESULT: FAIL."
```

Or put the goal in a scenario file and pass `--scenario FILE` (the file is plain text;
its whole contents become the task prompt — there is no scenario DSL):

```bash
cat > scenarios/my_app.md <<'EOF'
Open https://your-app.example.com/, log in with the test account shown on the login page,
open Reports, and confirm the table has 3 rows whose total equals the sum of the row amounts.
Report RESULT: PASS or RESULT: FAIL.
EOF
uv run python -m src.cli --scenario scenarios/my_app.md --headless
```

A minimal non-SauceDemo starter is `scenarios/example_domain.md` (shown in the screenshot
above; it opens <https://example.com/> and checks the heading). Scenario files matching
`scenarios/*.md` are auto-discovered by the Streamlit and Gradio UIs.

### 2. Write a goal the agent can verify

- **State the URL, the steps, and the exact check.** Name the page where the check runs
  and what observable values decide PASS/FAIL (counts, sums, ordering, visible labels).
- **Ask for the output contract.** End with "Report RESULT: PASS or RESULT: FAIL." The
  agent may write a one-sentence justification first, but only the last assistant message
  without tool calls is parsed, and the verdict line must be exactly `RESULT: PASS` or
  `RESULT: FAIL` (see [Output contract](#output-contract)).
- **Let it read credentials and values from the page.** The system prompt requires reading
  demo credentials and `<select>` option values from the page instead of guessing; if
  your app has fixed test credentials, put those test values in the task.
- **Never put real secrets in a task or scenario file.** The task text is written to the
  run log as `# task: ...`. `fill_element` does not echo typed text into the log, but use
  dedicated test accounts only.
- **Stay within the tool set.** Available tools (`src/tools.py`):

| Tool | What it does |
|---|---|
| `navigate_browser` | Open a URL (guarded by `AGENT_ALLOWED_HOSTS` when set) |
| `get_elements` | Read matched elements with `innerText,id,name,type,value,data-test` |
| `click_element` | Click an element by CSS selector (prefer text, id, or `data-test` over bare tags) |
| `fill_element` | Replace the text in an input (login fields, forms) |
| `select_option` | Select a `<select>` option by its observed `value` |
| `extract_text` | Read the visible text of the current page |
| `extract_hyperlinks` | List links on the current page |
| `current_webpage` / `previous_webpage` | Read the current URL or go back |

There is no file upload/download, arbitrary JavaScript execution, tab switching, or
CAPTCHA/2FA handling; keep those behaviors in deterministic Playwright tests.

### 3. Configure it for your environment

```bash
# Headless on a server/CI, different model, longer timeout, browser video on
uv run python -m src.cli --scenario scenarios/my_app.md \
  --headless --model qwen3:4b --timeout 900 --video

# Restrict navigation to your app and use a remote Ollama server
AGENT_ALLOWED_HOSTS=app.example.com OLLAMA_BASE_URL=http://gpu-host:11434 \
  uv run python -m src.cli --scenario scenarios/my_app.md --headless
```

| Setting | Effect |
|---|---|
| `--headless` / `AGENT_HEADLESS=true` | No display needed; default is headed (e.g. WSLg on a desktop) |
| `--model NAME` / `OLLAMA_MODEL` | Ollama chat model (default `qwen3:4b`; must support tool calling) |
| `--timeout SECONDS` / `AGENT_TIMEOUT_S` | Hard per-run timeout (default 600) |
| `--reasoning {default,on,off}` / `AGENT_REASONING` | Thinking mode; leave `default` for qwen3 |
| `--no-trace`, `--video` / `AGENT_TRACE`, `AGENT_VIDEO` | Disable the default trace zip, or record a browser video |
| `AGENT_ALLOWED_HOSTS` | Comma-separated hosts/subdomains allowed by `navigate_browser` (empty = any host) |
| `AGENT_RUNS_DIR` | Output directory for logs and evidence (default `runs`) |
| `OLLAMA_BASE_URL` | Ollama API base URL (default `http://localhost:11434`) |

`AGENT_ALLOWED_HOSTS` only filters `navigate_browser` targets; it is not a sandbox or an
authentication boundary. The full list of environment variables is in
[Configuration](#configuration).

### 4. Read the result and evidence

Each run exits with `0` = PASS, `1` = FAIL, `2` = timeout / runtime error / missing
RESULT, and writes a log under `runs/` (task, header, every tool call/result, streamed
assistant text, final `# result:` footer). Evidence in the same directory:

- `<timestamp>-trace.zip` — Playwright trace (always on unless `--no-trace`); open it with
  `uv run python -m playwright show-trace runs/<UTC>-trace.zip`.
- `<timestamp>-fail.png` — full-page screenshot captured on FAIL, timeout, or missing RESULT.
- `<timestamp>-video/` — browser video when `--video` / `AGENT_VIDEO=true` is set.

The Streamlit and Gradio UIs read the same logs in their **Verify a run** tabs, and
`scripts/export_allure.py` exports them to Allure 3 (see [Allure 3 report](#allure-3-report)).

### 5. Use it from Python

```python
import asyncio

from src.agent import run_task
from src.config import Settings

result = asyncio.run(
    run_task(
        "Open https://your-app.example.com/ and confirm the page shows 'Welcome'. "
        "Report RESULT: PASS or RESULT: FAIL.",
        Settings(headless=True, model="qwen3:4b", timeout_s=300),
    )
)
print(result.result_line, result.passed, result.tool_calls, result.log_path)
```

`run_task(task, settings)` returns a `RunResult` (`passed`, `result_line`, `duration_s`,
`log_path`, `tool_calls`, `error`, `trace_path`, `screenshot_path`). Construct
`Settings(...)` directly or start from `Settings.from_env()`.

### 6. Use the web UIs

```bash
uv run streamlit run ui/app.py       # http://localhost:8501
uv run python ui/gradio_app.py       # http://127.0.0.1:7860
```

Drop your scenario file in `scenarios/` (`.md`) to make it appear in the Scenario
dropdown; both UIs let you choose model, headless mode, timeout, and reasoning mode,
stream the live log, and verify an existing run log. See
[Web UI (Streamlit)](#web-ui-streamlit) and
[Gradio dashboard (second UI)](#gradio-dashboard-second-ui).

### 7. Adapt it to your application

- **Scenarios:** add plain-text goal files under `scenarios/` (used by the CLI and both UIs).
- **Agent contract:** edit `src/prompts.py` for domain-specific selector or evidence rules.
- **Tools:** add a browser capability in `src/tools.py` (`build_tools`), keep
  `EXPECTED_TOOL_NAMES` in sync, and add a unit test.
- **Settings:** add a field/env var in `src/config.py` and a CLI override in `src/cli.py`.
- **Reliability:** agent runs are slow and non-deterministic — see
  [Model choice and measured speed](#model-choice-and-measured-speed),
  [When to use it (and when not)](#when-to-use-it-and-when-not), and
  [Known limits and risks](#known-limits-and-risks). Keep deterministic Playwright tests
  for release gates.

## Quick start (SauceDemo demo)

```bash
uv sync
ollama pull qwen3:4b

# Probes (no LLM / simple checks)
uv run python probes/01_model_check.py
uv run python probes/02_toolkit_probe.py

# Scenarios (headed; add --headless for CI-style runs)
uv run python -m src.cli --scenario scenarios/login_demo.md
uv run python -m src.cli --scenario scenarios/sort_order.md
uv run python -m src.cli --scenario scenarios/cart_count.md

# Optional fast model for simple scenarios
uv run python -m src.cli --scenario scenarios/login_demo.md --model qwen2.5:7b

# Tests (offline)
uv run pytest -q
```

Exit codes: `0` = PASS, `1` = FAIL, `2` = timeout / runtime error / missing RESULT line.
Each run writes `runs/<UTC timestamp>.log` with elapsed timestamps `[+SS.Ss]`, every
tool call/result, the streamed assistant text, and the final RESULT.

## Web UI (Streamlit)

A local Streamlit app wraps the CLI for running and verifying journeys:

```bash
uv run streamlit run ui/app.py
```

Open <http://localhost:8501> in a browser.

- **Run journey** — choose a scenario, model, browser mode, timeout, and reasoning mode.
  The CLI runs as a subprocess and its log streams live into the page; the finished run's
  verdict, checks, step table, and raw log are shown below.
- **Verify a run** — pick any `runs/*.log` to see the verdict, consistency checks
  (RESULT line present, no recorded error, tool-call count matches the footer, every
  tool call has a result), a step table (time, tool, arguments, duration, result), and
  the raw log for download.
- **About** — a short description of the UI and its requirements.

![Streamlit Verify a run tab: verdict, checks, step table and raw log](docs/assets/screenshots/streamlit-verify.png)

*Streamlit **Verify a run** tab for the `example_domain.md` run; the **Run journey** tab
is shown in the [general-purpose example](#use-it-on-your-own-web-app-general-purpose).*

The UI needs the same prerequisites as the CLI (Ollama with `qwen3:4b`, Chromium; headed
mode needs a display such as WSLg). Log parsing lives in `src/logview.py` and is
unit-tested by `tests/test_logview.py`.

## Gradio dashboard (second UI)

```bash
uv run python ui/gradio_app.py     # http://127.0.0.1:7860
```

- **Run journey** — scenario, model, headless, timeout, reasoning; the CLI runs as a
  subprocess and streams its output live; the result panel shows exit code, verdict,
  the five verification checks, a step table, and the raw log.
- **Verify a run** — choose any `runs/*.log` and get the same verdict, checks, step
  table, and raw log.
- Shares `src/logview.py` and the `src/cli.py` subprocess path with the Streamlit app.

![Gradio Run journey tab after a PASS run of example_domain.md](docs/assets/screenshots/gradio-run.png)

*Gradio **Run journey** tab after a PASS run of `scenarios/example_domain.md`.*

![Gradio Verify a run tab: verdict, checks, step table and raw log](docs/assets/screenshots/gradio-verify.png)

*Gradio **Verify a run** tab with the same checks and step table.*

## Evidence: Playwright trace, screenshot, video

- Every run records a Playwright trace by default: `runs/<ts>-trace.zip` (screenshots +
  DOM snapshots). Disable with `--no-trace` or `AGENT_TRACE=false`.
- On FAIL, timeout, or missing RESULT a full-page screenshot is saved as
  `runs/<ts>-fail.png`.
- Optional video: `--video` or `AGENT_VIDEO=true` writes `runs/<ts>-video/`.
- Log footers include `# trace: …` and `# screenshot: …`; the Streamlit UI renders the
  screenshot and offers the trace zip for download, and both UIs list the trace path.
- Open a trace: `uv run python -m playwright show-trace runs/<ts>-trace.zip`.

![Playwright Trace Viewer showing actions, snapshots and assertions from the journey trace](docs/assets/screenshots/playwright-trace-viewer.png)

*Playwright Trace Viewer (`uv run python -m playwright show-trace runs/journey-video/journey-trace.zip`)
showing the scripted journey's actions, before/after snapshots, and assertions.*

## Journey evidence video (GIF highlight)

The 10-minute journey evidence video (`runs/journey-video/journey-evidence-video.mp4`, not
tracked) is condensed to a 36-second highlight covering the scripted UJ-001…UJ-004
journey, the live LLM agent run, and the 8-surface evidence tour:

![Journey evidence GIF: scripted journey, live LLM agent run, and 8 evidence surfaces](docs/assets/journey-evidence.gif)

The recording also writes a self-contained overview page (`runs/journey-video/index.html`)
with the video player, chapters, journey steps, live-agent verdict, and surface table:

![Journey evidence overview page with video player and evidence tables](docs/assets/screenshots/journey-evidence-overview.png)

Full recording details: [`docs/user-journey-video-evidence.md`](docs/user-journey-video-evidence.md).

### Regenerating or customizing the GIF

`scripts/journey_evidence_gif.py` builds the asset with ffmpeg (requires `ffmpeg` on PATH
and Pillow, a dev dependency):

```bash
# 10-minute recording -> docs/assets/journey-evidence.gif (16 windows, 800 px, 12 fps)
uv run python scripts/journey_evidence_gif.py

# Custom highlight windows (seconds, repeatable) and a smaller output
uv run python scripts/journey_evidence_gif.py --segment 0-10 --segment 250-260 \
  --width 640 --fps 10 --colors 128 --out /tmp/highlight.gif
```

The script builds one ffmpeg filter graph that trims each window (`trim`/`setpts`),
concatenates them, scales to `--width` (default 800 px, 16:9), builds a shared
`palettegen` palette using diff statistics, and encodes with
`paletteuse=dither=bayer:diff_mode=rectangle` so unchanged screen regions cost nothing.
It then samples each window's midpoint with Pillow to confirm the frames are non-blank
and all distinct, and prints frame/duration/size stats.

Options: `--video` (source MP4, default `runs/journey-video/journey-evidence-video.mp4`),
`--out` (default `docs/assets/journey-evidence.gif`), `--width`, `--fps`, `--colors`, and
repeatable `--segment START-END` (overrides the default 16 windows).

## Allure 3 report

```bash
uv run python scripts/export_allure.py --runs-dir runs --out allure-results --clean
npx --yes allure@3.34.1 generate allure-results -o allure-report --clean
npx --yes allure@3.34.1 open allure-report
```

- Each `runs/*.log` becomes one Allure test result: tool calls as steps, labels
  (`suite=user-journey`, `story=<scenario>`, `result=PASS|FAIL`), and attachments
  (`run.log`, `playwright-trace.zip`, `failure-screenshot.png` when present).
- Uses Allure 3 (`allure@3.34.1`, Node-based, no Java). Generated `allure-results/` and
  `allure-report/` are gitignored.

![Allure 3 report result page: passed journey evidence test with steps, parameters, labels and attachments](docs/assets/screenshots/allure-report.png)

*Allure 3 result detail from the journey evidence report (`runs/journey-video/allure-report/index.html`):
one passed result with the video, trace, screenshots, and manifest attached.*

## Grafana dashboard (Prometheus metrics)

```bash
uv run python scripts/metrics_exporter.py --host 0.0.0.0 --port 8100
docker compose -f deploy/grafana/docker-compose.yml up -d
# Grafana http://localhost:3300 (anonymous admin) · Prometheus http://localhost:9190
docker compose -f deploy/grafana/docker-compose.yml down
```

- The exporter parses `runs/*.log` into Prometheus metrics: `journey_runs_total{result}`,
  `journey_scenario_runs_total{scenario,result}`, `journey_last_duration_seconds`,
  `journey_last_tool_calls`, `journey_last_run_timestamp_seconds`,
  `journey_tool_calls_total{tool}`.
- Grafana auto-provisions datasource + dashboard **UI Journey Evidence** (8 panels).
- Ports 3300/9190/8100 are used because 3000/9090/8000 are already occupied on this
  host; the exporter binds `0.0.0.0` so Prometheus (in Docker) can scrape
  `host.docker.internal:8100`.

![Grafana UI Journey Evidence dashboard fed by the Prometheus exporter](docs/assets/screenshots/grafana-dashboard.png)

*Grafana **UI Journey Evidence** dashboard (`:3300`, kiosk view).*

![Prometheus graph page for journey_runs_total](docs/assets/screenshots/prometheus-query.png)

*Prometheus query for `journey_runs_total` (`:9190`).*

## LLM observability (Arize Phoenix, optional)

```bash
uv sync --extra observability
PHOENIX_WORKING_DIR=/tmp/phoenix-data uv run --extra observability phoenix serve  # :6006
PHOENIX_COLLECTOR_ENDPOINT=http://127.0.0.1:6006/v1/traces \
  uv run --extra observability python -m src.cli --scenario scenarios/login_demo.md
```

- When `PHOENIX_COLLECTOR_ENDPOINT` is set, `src/telemetry.py` registers an
  OpenTelemetry tracer and instruments LangChain with OpenInference; LLM and tool
  calls appear as traces in Phoenix (`PHOENIX_PROJECT_NAME` defaults to
  `ollama-playwright-demo`). Without the variable the agent behaves exactly as before.
- The extra is not installed by default and is heavy; Phoenix startup takes ~100 s on
  this `/mnt/d` mount. Phoenix ships a `pytest11` plugin that hangs pytest startup
  here, so `pyproject.toml` sets `addopts = "-p no:phoenix"`.

![Arize Phoenix Projects page with exported agent traces](docs/assets/screenshots/phoenix-ui.png)

*Arize Phoenix UI (`:6006`) with the project holding the exported OpenInference traces.*

## Tracking and auditing a journey

See `docs/system-architecture.md` §34.1–34.5 for when to use each evidence surface — live UI (Streamlit, Gradio), Verify tabs, Playwright traces/screenshots, Allure 3, Grafana, and Phoenix — plus a per-journey audit checklist.

## Acceptance tests (journey scenarios via pytest)

```bash
uv run pytest -m acceptance --alluredir=allure-results
uv run pytest -m acceptance -k login_demo -q        # single scenario
```

- `tests/acceptance/test_scenarios.py` runs S1–S3 end-to-end through `run_task`
  (headless by default; needs Ollama with `qwen3:4b` and Chromium). S4 is excluded.
- Marked `acceptance` + `slow`; excluded from the default `uv run pytest -q`
  (`addopts = "-p no:phoenix -m 'not acceptance'"`).
- Env overrides: `JOURNEY_ACCEPTANCE_HEADED=1`, `JOURNEY_ACCEPTANCE_MODEL`,
  `JOURNEY_ACCEPTANCE_TIMEOUT`, `JOURNEY_ACCEPTANCE_RUNS_DIR`.
- Each test asserts `RESULT: PASS` plus the five log consistency checks and attaches
  `run.log`, `playwright-trace.zip`, and the failure screenshot (if any) to Allure;
  generate the report with the Allure 3 commands above.
- Verified through pytest on this machine: S1 207.6 s, S2 457.0 s, S3 373.6 s — all `RESULT: PASS` (S3 needed a rerun after a bare-tag selector rule was added to the prompt).

## One-command verification and CI

```bash
uv run python scripts/verify.py
uv run python scripts/verify.py --skip-model-probe \
  --mermaid-cmd /path/to/mmdc --puppeteer-config /path/to/puppeteer.json
```

- Steps: unit tests (`pytest`, acceptance excluded), Markdown checks (balanced code
  fences, no CJK characters, local backticked references exist), optional Mermaid
  rendering, browser probe (`probes/02_toolkit_probe.py --headless`), and model probe
  (`probes/01_model_check.py`) when Ollama is reachable. Flags: `--skip-unit`,
  `--skip-browser-probe`, `--skip-model-probe`.
- GitHub Actions: `.github/workflows/verify.yml` runs the offline job on push/PR
  (unit + docs + browser probe on Ubuntu). A second `acceptance-journeys` job is gated by
  repository variable `ENABLE_ACCEPTANCE=true` and a self-hosted GPU runner (hosted
  runners cannot run `qwen3:4b` in reasonable time); it runs `pytest -m acceptance` and
  uploads `allure-results`.

![GitHub Actions workflow runs for the verify workflow](docs/assets/screenshots/github-actions.png)

*GitHub Actions workflow runs (`.github/workflows/verify.yml`), including the
cross-browser and Allure Pages jobs.*

## Scripted E2E journeys (pytest-playwright)

Deterministic Playwright tests for the application journeys (UJ-001 login, UJ-002 sort
order, UJ-003 cart count) live under `tests/e2e/`. They use `pytest-playwright`,
accessible/visible locators, and read the demo credentials from the login page (no
credentials in code).

```bash
uv run pytest -m "e2e and smoke" -q     # critical happy paths (PR pipeline)
uv run pytest -m e2e -q                 # full scripted regression
uv run pytest -m e2e --alluredir=allure-results -q
```

- Layout: `tests/e2e/conftest.py` (base URL + login/inventory fixtures),
  `tests/e2e/pages/` (LoginPage, InventoryPage, CartPage, CheckoutPage),
  `tests/e2e/journeys/` (`test_uj_001_login.py`, `test_uj_002_sort_order.py`,
  `test_uj_003_cart_count.py`, `test_uj_004_checkout_total.py`,
  `test_uj_005_sort_persists.py`, `test_uj_006_journey_video.py`, `test_visual_baselines.py`),
  `src/journey_video.py`, `scripts/journey_evidence_video.py`, `tests/e2e/visual.py`, `tests/e2e/baselines/`.
- Markers: `e2e`, `smoke`, `regression`; the default `uv run pytest -q` runs unit tests
  only (`addopts = "-p no:phoenix -m 'not acceptance and not e2e'"`).
- Failure evidence: `--tracing=retain-on-failure --screenshot=only-on-failure`,
  artefacts under `runs/e2e/` (gitignored).
- Planning artefacts: `docs/user-journey-e2e-plan.md`,
  `docs/requirements/journey-requirements.md`, `docs/user-journeys/UJ-*.md`,
  `docs/acceptance-criteria/UJ-*.md`, `docs/test-matrix/traceability.md`.
- UJ-004 adds the checkout journey: `Item total == sum(item prices)` and `Total == Item total + Tax`
  (customer info required); UJ-005 checks the chosen sort order persists after adding a product.
- Evidence video: `uv run python scripts/journey_evidence_video.py` records a **≥10-minute**
  connected video — paced UJ-001…UJ-004 journey, a live LLM agent run streamed in the Streamlit
  Run tab (Phoenix-traced), and a dwelled tour of 8 live surfaces (Streamlit, Gradio, Allure,
  Grafana, Prometheus, Phoenix, GitHub Pages, GitHub Actions) — verifies it (duration, frames)
  and generates an Allure 3 report. See [`docs/user-journey-video-evidence.md`](docs/user-journey-video-evidence.md).
- Recorded-video e2e test: `tests/e2e/journeys/test_uj_006_journey_video.py` (UJ-006 evidence check).
- Visual baselines (`tests/e2e/baselines/*.png`, Chromium only) are compared with Pillow;
  `UPDATE_BASELINES=1` re-records; mismatches write `runs/e2e/diff-*.png`.
- Cross-browser smoke: `uv run pytest -m "e2e and smoke" -q --browser chromium --browser firefox`
  (8 passed locally); WebKit + all three browsers run in CI job `e2e-cross-browser` (manual/tag).
- Coverage: `uv run python scripts/verify.py --skip-model-probe --coverage` → `coverage.xml`
  (currently 62% of `src/`).
- CI jobs in `.github/workflows/verify.yml`: `offline-verification` (+ coverage artifact),
  `e2e-scripted` (smoke on PR / full on master), `e2e-cross-browser` (manual/tag),
  `allure-pages` (master → https://jeff-gitcode.github.io/ollama-playwright-demo/),
  `acceptance-journeys` (opt-in GPU runner).

![GitHub Pages Allure report: 13 scripted E2E results, 12 passed and 1 skipped](docs/assets/screenshots/github-pages-allure.png)

*GitHub Pages Allure report published by the `allure-pages` workflow job
(<https://jeff-gitcode.github.io/ollama-playwright-demo/>).*

## Lessons learned

See [`docs/lessons-learned.md`](docs/lessons-learned.md) for the retrospective: environment audits, deterministic gate vs LLM explorer, strict contracts, guardrails, tooling costs, and the checklist for future sessions.

## Training demo documentation

Step-by-step training docs generated from `docs/demo-docs-template/` live in [`docs/demo/README.md`](docs/demo/README.md): overview, prerequisites, architecture, installation, user guide, instructor demo, hands-on lab, verification, troubleshooting, FAQ and quality checklist.

## Configuration

Environment variables (read by `Settings.from_env()`):

| Variable | Default | Meaning |
|---|---|---|
| `OLLAMA_MODEL` | `qwen3:4b` | Ollama chat model |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API base URL |
| `AGENT_TEMPERATURE` | `0.5` | Sampling temperature |
| `AGENT_NUM_CTX` | `8192` | Model context window |
| `AGENT_HEADLESS` | `false` | Run Chromium headless |
| `AGENT_TIMEOUT_S` | `600` | Overall run timeout (seconds) |
| `AGENT_RECURSION_LIMIT` | `60` | Graph step limit (loop bound) |
| `AGENT_REASONING` | `default` | Model thinking mode: `default` / `on` / `off` |
| `AGENT_TRACE` | `true` | Save a Playwright trace zip per run (`runs/<ts>-trace.zip`) |
| `AGENT_VIDEO` | `false` | Record a browser video per run (`runs/<ts>-video/`) |
| `AGENT_ALLOWED_HOSTS` | empty | Comma-separated navigation allowlist (empty = any host) |
| `AGENT_RUNS_DIR` | `runs` | Log output directory |

CLI flags: `--scenario FILE` or a positional task string, `--headless`, `--timeout SECONDS`,
`--model NAME`, `--reasoning {default,on,off}`, `--no-trace`, `--video`.

## How it works

- **Brain:** `ChatOllama` on local Ollama (default `qwen3:4b`, temperature 0.5, `num_ctx` 8192).
- **Hands:** 9 tools from `src/tools.py` — 7 upstream `PlayWrightBrowserToolkit` tools
  plus custom `fill_element` and `select_option`. Overrides applied after evidence:
  `ClickTool(visible_only=False, playwright_timeout=5000)` (`>> visible=1` matches
  nothing in Playwright 1.66.1), `GetElementsTool` defaults to
  `innerText,id,name,type,value,data-test`, and `NavigateTool` supports the optional host allowlist.
- **Persona:** `src/prompts.py` requires observe-before-acting, observing again after
  actions, reading demo credentials from the page (never from memory), selector hygiene,
  reading dropdown option values before selecting, inspecting links to open a requested
  page, judging RESULT only from observed values, exactly one tool call per turn, and a
  final line that is exactly `RESULT: PASS` or `RESULT: FAIL`; and never clicking a bare
  tag selector (selectors are narrowed by text or `data-test`/id).
- **Guardrail:** `SingleToolCallMiddleware` trims any multi-tool AI message to its first
  call, so browser actions always run sequentially (qwen3 sometimes batches calls).
- **Lifecycle:** one async Playwright browser per task, always closed (browser + driver)
  in `finally`; overall timeout via `asyncio.wait_for`.

## Output contract

The system prompt asks for a one-sentence justification followed by a line exactly
`RESULT: PASS` or `RESULT: FAIL`. `src/agent.py` parses **only the last assistant message
without tool calls**, and accepts the RESULT line only when it is that exact line
(optional markdown wrapping allowed). Earlier or conditional `RESULT:` text is ignored.

## Scenarios

| ID | File | Goal | Status |
|---|---|---|---|
| General | `scenarios/example_domain.md` | Open example.com and confirm the heading reads "Example Domain" | PASS — 69–78 s, 2 tool calls (headless qwen3:4b) |
| S1 | `scenarios/login_demo.md` | Open saucedemo, confirm login elements, read the demo account printed on the page, log in with exactly that account | PASS — 3 headed + 1 headless (G-4) · post-change regression PASS 207.4 s |
| S2 | `scenarios/sort_order.md` | Sort products by Name (A to Z) and verify the names are alphabetically ascending | PASS — 477.3 s, 14 calls (read option values, selected `az`, read 6 names) |
| S3 | `scenarios/cart_count.md` | Add the first two products, open the cart page, verify two items whose prices match the added products | PASS — 303.0 s, 11 calls (cart page showed `$29.99` + `$9.99`) |
| S4 | `scenarios/checkout_total.md` | Stretch: verify `Item total == sum(item prices)` on checkout step two | Excluded from agent suite (step budget); file kept for a scripted test |

## Model choice and measured speed

The default is `qwen3:4b` because it is the only tested model that follows the
multi-step rules reliably. Its thinking tokens dominate wall time.

| Model | S1 login | Notes |
|---|---|---|
| `qwen3:4b` (default) | PASS 143–207 s headed | Reliable; S2 477 s; S3 303 s |
| `qwen2.5:7b` | PASS 56 s | Fast opt-in (`--model qwen2.5:7b`); S2 failed (selector guesses, recursion limit) — simple scenarios only |
| `qwen3:4b --reasoning off` | PASS 234 s | Slower and leaks reasoning into content — do not use |
| `qwen2.5:3b` | 9 s but never logged in | Looped `extract_text`, emitted early RESULT — rejected |
| `llama3.2:3b` | Stopped after 1 tool call | No RESULT — rejected |
| `phi4-mini` | 0 tool calls | Wrote tool calls as text — rejected |
| `qwen3:1.7b` | 32 s, malformed selector crash | Rejected |

## When to use it (and when not)

Adopt for a scenario when **at least two of three** hold: the UI changes often, the
scenario is rarely run but must be verified, or it verifies a relationship (sums,
averages, sort order, counts). Do **not** use it for high-frequency regression suites,
pixel/millisecond assertions, money/permission hard checks, or as a release gate — keep
those in deterministic scripted tests.

## Known limits and risks

- **Slow:** qwen3 thinking dominates wall time. S1 takes ~143–207 s headed / 264 s
  headless; S2 477 s; S3 303 s; the hard timeout is 600 s.
- **Non-deterministic:** qwen3:4b can occasionally take a wrong turn; a 3-pass rule
  raises confidence but is not a guarantee. S4 was excluded for this reason.
- **Thin VRAM margin:** `qwen3:4b` uses 4.1 GB with `num_ctx` 8192, leaving ~440–490 MiB
  free on the 6 GB RTX 4050; `qwen2.5:7b` spills ~31% to CPU. Lower `AGENT_NUM_CTX` to
  4096 if another GPU consumer appears.
- **Pinned sunset package:** `langchain-community==0.4.2` is sunset and prints a
  deprecation warning; it is isolated in `src/tools.py` so it can be replaced.
- **Verdict rationale:** the model often emits only `RESULT: PASS` even though the prompt
  asks for a justification sentence first.
- No real credentials are stored or accepted; the saucedemo demo account is read from
  the page (the no-LLM probe in `probes/` uses the public demo account).

## Repository layout

```text
src/        agent.py, browser.py, cli.py, config.py, logview.py, prompts.py, tools.py,
            allure_export.py, metrics.py, telemetry.py
ui/         app.py (Streamlit journey UI), gradio_app.py (Gradio dashboard)
scripts/    export_allure.py, journey_evidence_video.py, journey_evidence_gif.py,
            metrics_exporter.py, verify.py
.github/    workflows/verify.yml (offline CI + opt-in acceptance job)
deploy/     grafana/ (docker-compose.yml, prometheus.yml, provisioning/, dashboards/)
probes/     01_model_check.py, 02_toolkit_probe.py
scenarios/  login_demo.md, sort_order.md, cart_count.md, checkout_total.md
tests/      test_agent.py, test_cli.py, test_config.py, test_prompts.py,
            test_allure_export.py, test_logview.py, test_metrics_exporter.py,
            test_result_parser.py, test_telemetry.py, test_tools.py,
            test_journey_evidence_gif.py,
            acceptance/test_scenarios.py (opt-in S1–S3 journeys),
            e2e/ (conftest.py, pages/, journeys/ — deterministic UJ-001…003)
docs/       current-state-spec.md, target-state-spec.md, implementation-plan.md,
            implementation-prompt.md, gate-report-g1-g2.md, gate-report-g3.md,
            gate-report-g4.md, gate-report-g5.md, system-architecture.md,
            user-journey-plan.md, user-journey-e2e-plan.md, requirements/,
            user-journeys/, acceptance-criteria/, test-matrix/, lessons-learned.md,
            demo/ (README + 01–11 training docs) · demo-docs-template/ (starter kit) ·
            user-journey-video-evidence.md · assets/ (README GIF, screenshot, screenshots/)
runs/       gitignored per-run logs
```

See [`docs/implementation-plan.md`](docs/implementation-plan.md) for phases, gates, and
the full history of evidence-based deltas.
