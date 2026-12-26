# Ollama + Playwright Local UI Test Agent

A local, self-viewing UI test agent: you give it a goal in natural language, a local
Ollama model (`qwen3:4b`) observes the page through Playwright tools, decides the next
action one step at a time, and ends every run with a machine-checkable `RESULT: PASS`
or `RESULT: FAIL` line.

The approach follows the referenced article *"Ollama + Playwright: Running a Local Test
Agent That Sees the Page for Itself"* and the specifications in [`docs/`](docs/).

```mermaid
flowchart LR
    G["Scenario file or task text"] --> CLI["src/cli.py"]
    CLI --> AG["src/agent.py<br/>create_agent + single-tool middleware"]
    AG <--> LLM["Ollama :11434<br/>qwen3:4b"]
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
| G-5 | Relation scenarios S2 `sort_order`, S3 `cart_count` | Pending (Phase 5) |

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

# Run the login scenario (headed; add --headless for CI-style runs)
uv run python -m src.cli --scenario scenarios/login_demo.md
uv run python -m src.cli --scenario scenarios/login_demo.md --headless

# Tests (offline)
uv run pytest -q
```

Exit codes: `0` = PASS, `1` = FAIL, `2` = timeout / runtime error / missing RESULT line.
Each run writes `runs/<UTC timestamp>.log` with elapsed timestamps `[+SS.Ss]`, every
tool call/result, the streamed assistant text, and the final RESULT.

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
| `AGENT_RECURSION_LIMIT` | `25` | Graph step limit (loop bound) |
| `AGENT_ALLOWED_HOSTS` | empty | Comma-separated navigation allowlist (empty = any host) |
| `AGENT_RUNS_DIR` | `runs` | Log output directory |

CLI flags: `--scenario FILE` or a positional task string, `--headless`, `--timeout SECONDS`,
`--model NAME`.

## How it works

- **Brain:** `ChatOllama` on local Ollama (`qwen3:4b`, temperature 0.5, `num_ctx` 8192).
- **Hands:** 9 tools from `src/tools.py` — 7 upstream `PlayWrightBrowserToolkit` tools
  plus custom `fill_element` and `select_option`. Overrides applied after evidence:
  `ClickTool(visible_only=False, playwright_timeout=5000)` (`>> visible=1` matches
  nothing in Playwright 1.66.1), `GetElementsTool` defaults to
  `innerText,id,name,type,value`, and `NavigateTool` supports the optional host allowlist.
- **Persona:** `src/prompts.py` requires observe-before-acting, observing again after
  actions, reading demo credentials from the page (never from memory), selector hygiene,
  exactly one tool call per turn, and a final `RESULT: PASS|FAIL` line.
- **Guardrail:** `SingleToolCallMiddleware` trims any multi-tool AI message to its first
  call, so browser actions always run sequentially (qwen3 sometimes batches calls).
- **Lifecycle:** one async Playwright browser per task, always closed (browser + driver)
  in `finally`; overall timeout via `asyncio.wait_for`.

## Output contract

The system prompt asks for a one-sentence justification followed by a line exactly
`RESULT: PASS` or `RESULT: FAIL`. `src/agent.py` parses the last such line (tolerating
markdown/backticks/bullets) and the CLI returns the exit code from it.

## Scenarios

| ID | File | Goal | Status |
|---|---|---|---|
| S1 | `scenarios/login_demo.md` | Open saucedemo, confirm login elements, read the demo account printed on the page, log in with exactly that account | Passed 3 headed + 1 headless (G-4) |
| S2 | `scenarios/sort_order.md` | Switch sort to Name (A to Z) and verify alphabetical order | Planned (Phase 5) |
| S3 | `scenarios/cart_count.md` | Add two products and verify cart item count/prices | Planned (Phase 5) |
| S4 | `scenarios/checkout_total.md` | Stretch: verify `Item total == sum(item prices)` on checkout step two | Optional |

## When to use it (and when not)

Adopt for a scenario when **at least two of three** hold: the UI changes often, the
scenario is rarely run but must be verified, or it verifies a relationship (sums,
averages, sort order, counts). Do **not** use it for high-frequency regression suites,
pixel/millisecond assertions, money/permission hard checks, or as a release gate — keep
those in deterministic scripted tests.

## Known limits and risks

- **Slow:** qwen3 thinking dominates wall time. S1 took ~143–171 s headed and ~264 s
  headless; the hard timeout is 600 s.
- **Non-deterministic:** qwen3:4b can occasionally take a wrong turn (one run typed a
  half-remembered username before credential rules were added). Treat passes as
  evidence of exploration, not a guarantee.
- **Thin VRAM margin:** `qwen3:4b` uses 4.1 GB with `num_ctx` 8192, leaving ~440–490 MiB
  free on the 6 GB RTX 4050; lower `AGENT_NUM_CTX` to 4096 if another GPU consumer appears.
- **Pinned sunset package:** `langchain-community==0.4.2` is sunset and prints a
  deprecation warning; it is isolated in `src/tools.py` so it can be replaced.
- **Verdict rationale:** the model often emits only `RESULT: PASS` even though the prompt
  asks for a justification sentence first.
- No real credentials are stored or accepted; the saucedemo demo account is read from
  the page (the no-LLM probe in `probes/` uses the public demo account).

## Repository layout

```text
src/        agent.py, browser.py, cli.py, config.py, prompts.py, tools.py
probes/     01_model_check.py, 02_toolkit_probe.py
scenarios/  login_demo.md
tests/      test_agent.py, test_cli.py, test_config.py, test_prompts.py,
            test_result_parser.py, test_tools.py
docs/       current-state-spec.md, target-state-spec.md, implementation-plan.md,
            implementation-prompt.md, gate-report-g1-g2.md, gate-report-g3.md,
            gate-report-g4.md
runs/       gitignored per-run logs
```

See [`docs/implementation-plan.md`](docs/implementation-plan.md) for phases, gates, and
the full history of evidence-based deltas.
