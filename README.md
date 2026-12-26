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
| G-6 | Optional scripted baseline / CI | Not started (optional) |

## Prerequisites

- WSL2 with WSLg (`DISPLAY=:0`) for headed runs; Linux Chromium v1260 already in
  `~/.cache/ms-playwright` (Playwright 1.66.1).
- Python 3.14 via [`uv`](https://docs.astral.sh/uv/) (`.python-version` pins 3.14).
- Ollama running at `http://localhost:11434` with `qwen3:4b` pulled (2.5 GB).

## Quick start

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

The UI needs the same prerequisites as the CLI (Ollama with `qwen3:4b`, Chromium; headed
mode needs a display such as WSLg). Log parsing lives in `src/logview.py` and is
unit-tested by `tests/test_logview.py`.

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
| `AGENT_ALLOWED_HOSTS` | empty | Comma-separated navigation allowlist (empty = any host) |
| `AGENT_RUNS_DIR` | `runs` | Log output directory |

CLI flags: `--scenario FILE` or a positional task string, `--headless`, `--timeout SECONDS`,
`--model NAME`, `--reasoning {default,on,off}`.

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
  final line that is exactly `RESULT: PASS` or `RESULT: FAIL`.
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
src/        agent.py, browser.py, cli.py, config.py, logview.py, prompts.py, tools.py
ui/         app.py (Streamlit journey UI)
probes/     01_model_check.py, 02_toolkit_probe.py
scenarios/  login_demo.md, sort_order.md, cart_count.md, checkout_total.md
tests/      test_agent.py, test_cli.py, test_config.py, test_prompts.py,
            test_logview.py, test_result_parser.py, test_tools.py
docs/       current-state-spec.md, target-state-spec.md, implementation-plan.md,
            implementation-prompt.md, gate-report-g1-g2.md, gate-report-g3.md,
            gate-report-g4.md, gate-report-g5.md, system-architecture.md
runs/       gitignored per-run logs
```

See [`docs/implementation-plan.md`](docs/implementation-plan.md) for phases, gates, and
the full history of evidence-based deltas.
