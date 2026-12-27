# Target-State Specification — Local Ollama + Playwright UI Test Agent

- **Date:** 2026-12-26
- **Status:** Proposed — requires human review before implementation
- **Derived from:** `docs/current-state-spec.md`, `PLAN.md`, referenced article
- **Scope of change:** greenfield addition (no existing code to modify)

## 1. Goal and non-goals

**Goal.** A local CLI tool that accepts a natural-language UI testing goal, drives a real browser through an LLM agent that observes the page before acting, and terminates with a machine-checkable `RESULT: PASS|FAIL` line plus an auditable run log. Everything runs on this machine (Ollama + Chromium); no test data leaves the host.

**Non-goals** (article §07, `PLAN.md` §8, kept unchanged):

- Release gating or high-frequency regression suites (too slow, non-deterministic).
- Pixel-level or millisecond-precision assertions.
- Money, permission, or security hard checks.
- Replacing scripted POM tests on stable core paths.

**Success shape.** The article's declarative loop — *see → decide → act → verify* — reproducible from a clean checkout with three commands: install deps, pull model, run a scenario.

## 2. Target architecture

```mermaid
flowchart TB
    subgraph UI["Entry"]
        TASK["Scenario file or CLI task string"]
        CLI["src/cli.py<br/>parse args, run, exit code"]
    end
    subgraph CORE["Agent core"]
        CFG["src/config.py<br/>Settings: model, temp, num_ctx, headless, timeout"]
        AG["src/agent.py<br/>create_agent + astream loop"]
        PR["src/prompts.py<br/>system prompt + RESULT contract"]
    end
    subgraph TOOLS["Tool layer (src/tools.py)"]
        UP["7 upstream tools<br/>navigate_browser, get_elements, click_element,<br/>extract_text, extract_hyperlinks,<br/>previous_webpage, current_webpage"]
        CU["2 custom tools<br/>fill_element, select_option"]
    end
    subgraph RUNTIME["Runtime"]
        BR["src/browser.py<br/>async_playwright().start() + chromium.launch"]
        CH["Chromium 1260<br/>~/.cache/ms-playwright"]
        OL["Ollama :11434<br/>qwen3:4b, temperature 0.5"]
        WEB["https://www.saucedemo.com"]
        LOG["runs/&lt;timestamp&gt;.log<br/>reasoning + tool calls + RESULT"]
    end
    TASK --> CLI
    CLI --> CFG --> AG
    PR --> AG
    AG <--> OL
    AG --> UP
    AG --> CU
    UP --> BR
    CU --> BR
    BR --> CH --> WEB
    AG --> LOG
    LOG --> RES["RESULT: PASS | FAIL"]
```

### 2.1 One-run sequence

```mermaid
sequenceDiagram
    participant U as User
    participant CLI as src/cli.py
    participant AG as src/agent.py
    participant OL as Ollama qwen3:4b
    participant TL as tools (9)
    participant CH as Chromium
    participant LG as runs/<ts>.log

    U->>CLI: task text (or scenario file)
    CLI->>AG: run_task(task, Settings)
    AG->>CH: open async browser (headless per Settings)
    loop until RESULT, timeout (600 s), or error
        AG->>OL: messages + tool schemas
        OL-->>AG: reasoning and/or tool call
        AG->>LG: write reasoning + tool call
        AG->>TL: invoke tool
        TL->>CH: Playwright action / query
        CH-->>TL: text / JSON / status
        TL-->>AG: tool result
        AG->>LG: write tool result
    end
    AG->>CH: close browser (finally)
    AG-->>CLI: RunResult(passed, result_line, duration, log_path)
    CLI-->>U: print RESULT line, exit 0 PASS / 1 FAIL / 2 error
```

### 2.2 Run lifecycle

```mermaid
stateDiagram-v2
    [*] --> Configured: CLI parses task + Settings
    Configured --> BrowserOpen: open async browser
    BrowserOpen --> Running: create agent, start astream
    Running --> Running: tool call → observe → log
    Running --> Passed: agent emits RESULT: PASS
    Running --> Failed: agent emits RESULT: FAIL
    Running --> TimedOut: 600 s wait_for fires
    Running --> Errored: exception or missing RESULT line
    Passed --> Closed: finally close browser
    Failed --> Closed
    TimedOut --> Closed
    Errored --> Closed
    Closed --> [*]: exit 0 / 1 / 2
```

## 3. Components and responsibilities

All files are **new** (current repo has only `PLAN.md` and `docs/`). See `docs/implementation-plan.md` §3 for the full mapping.

| Component | File | Responsibility | Key interface |
|---|---|---|---|
| Settings | `src/config.py` | Model, Ollama URL, temperature 0.5, `num_ctx` 8192, headless flag, timeout 600 s, runs dir, allowed hosts | `Settings` dataclass; env overrides |
| Browser lifecycle | `src/browser.py` | Start Playwright via `async_playwright().start()` + `chromium.launch()` (helper is sync-only, see implementation-plan D-2); keep the Playwright handle; guarantee close; one context per task | `open_browser(headless) -> BrowserSession`, `async close_browser(session)` |
| Tool layer | `src/tools.py` | 7 upstream toolkit tools + `fill_element` + `select_option`; isolates toolkit construction | `build_tools(async_browser) -> list[BaseTool]` |
| Prompt contract | `src/prompts.py` | System prompt: observe first, explain steps, read creds from page, no secrets, final `RESULT:` line | `SYSTEM_PROMPT: str` |
| Agent runner | `src/agent.py` | `create_agent(model, tools, system_prompt)`; stream messages; write log; parse RESULT line; return `RunResult` | `async def run_task(task: str, settings: Settings) -> RunResult` |
| CLI | `src/cli.py` | Argparse: task string or `--scenario`; print summary; set exit code | `python -m src.cli "..."` |
| Model probe | `probes/01_model_check.py` | Verify `ChatOllama` chat + trivial tool call on qwen3:4b; print timings | standalone script |
| Toolkit probe | `probes/02_toolkit_probe.py` | No-LLM check: 9 tools; navigate saucedemo → 200; get_elements; fill + select smoke; close cleanly | standalone script |
| Scenarios | `scenarios/*.md` | Natural-language goals (no credentials) | see §5 |
| Tests | `tests/test_*.py` | Offline unit tests: RESULT parser, prompt contract, tool schemas, Settings | `uv run pytest -q` |

## 4. Requirements

### 4.1 Functional

| ID | Requirement |
|---|---|
| FR-1 | `uv run python -m src.cli "<task>"` runs one task end-to-end and prints the final `RESULT:` line. Exit codes: 0 PASS, 1 FAIL, 2 timeout/runtime error/missing RESULT. |
| FR-2 | Tool layer exposes **9 tools**: the 7 verified upstream tools unchanged, plus `fill_element(selector, text)` and `select_option(selector, value)`. |
| FR-3 | `fill_element` uses the active page from `aget_current_page`, calls Playwright `fill` (auto-waiting, clears first), returns `Filled '<selector>'` **without echoing the typed text**, and returns `Unable to fill '<selector>'` on timeout. |
| FR-4 | `select_option` calls Playwright `select_option(selector, value)`, returns `Selected '<value>' in '<selector>'`, and returns a readable failure string on timeout. |
| FR-5 | System prompt contains: observe page structure before acting; explain each step; read demo accounts from the page; never ask for real credentials; final line exactly `RESULT: PASS` or `RESULT: FAIL` plus rationale. |
| FR-6 | Every run writes `runs/<UTC timestamp>.log` (or `.jsonl`) containing: task, settings (no secrets), each reasoning block, each tool call + args, each tool result, final RESULT, duration. |
| FR-7 | One browser instance/context per task; browser is always closed in `finally`, including on timeout/exception. |
| FR-8 | Overall run timeout (default 600 s) via `asyncio.wait_for`; on timeout log `RESULT: FAIL` reason `timeout`, exit 2. |
| FR-9 | `Settings.headless` defaults to `False` (WSLg); a CLI flag `--headless` switches to `True`. |
| FR-10 | No credentials embedded in source, prompts, or scenario files; demo accounts are read from the page (verified present in saucedemo login text). |
| FR-11 | Scenario set: S1 `login_demo` (smoke), S2 `sort_order`, S3 `cart_count`; S4 `checkout_total` is an optional stretch scenario. Each is a Markdown file with goal text and explicit pass criteria. |
| FR-12 | Optional navigation allowlist: when `ALLOWED_HOSTS` is set, page navigation is restricted to those hosts (mitigates the toolkit's own security note). |

### 4.2 Non-functional

| ID | Requirement |
|---|---|
| NFR-1 | **Determinism boundary:** this tool is exploratory/smoke, not a gate. A scenario is "trusted" only after 3 consecutive headed PASS runs and 1 headless PASS. |
| NFR-2 | **Performance budget:** login (S1) ≤ 180 s target on this GPU; hard cap 600 s per run. VRAM during run ≤ ~3.5 GiB, keeping ≥ ~300 MiB free (measured free baseline 4,090 MiB). |
| NFR-3 | **Observability:** run log sufficient to reconstruct every decision and tool result; timing per phase; `ollama ps` check documented to confirm GPU residency. |
| NFR-4 | **Maintainability:** dependencies pinned via `uv.lock` (verified set: langchain 1.7.1, langchain-community 0.4.2, langchain-ollama 1.2.0, playwright 1.66.1); toolkit access isolated in `src/tools.py` so the sunset `langchain-community` can be replaced without touching agent/CLI. |
| NFR-5 | **Security:** local-only inference; no secrets in prompts/logs from user; `.gitignore` excludes `.venv/`, `runs/`, traces/screenshots; optional host allowlist. |
| NFR-6 | **Portability:** primary runtime WSL2 + Python 3.14; venv location can move to WSL filesystem if DrvFs is slow (`UV_PROJECT_ENVIRONMENT`). |

## 5. Scenarios (target)

| ID | File | Goal text | Relation verified | Tools needed | Expected steps |
|---|---|---|---|---|---|
| S1 | `scenarios/login_demo.md` | Open https://www.saucedemo.com/, confirm the login-related elements are present, read the demo account printed on the page, then log in using exactly that account. | post-login page shows `Products` list | navigate, extract_text, get_elements, fill, click, extract_text | ~5–6 |
| S2 | `scenarios/sort_order.md` | Open https://www.saucedemo.com/, log in using the demo account printed on the page, then switch the product sort order to Name (A to Z). Read the product names from the page and confirm they are in alphabetical ascending order. Report RESULT: PASS or RESULT: FAIL. | list is sorted ascending (names) | S1 tools + select_option, get_elements | ~5–6 |
| S3 | `scenarios/cart_count.md` | Open https://www.saucedemo.com/, log in using the demo account printed on the page, then add the first two products to the cart. Open the cart page by clicking the shopping-cart link in the page header (the link has data-test "shopping-cart-link"), read the items and their prices on the cart page, and confirm that the cart contains exactly two items whose prices match the two products you added. Report RESULT: PASS or RESULT: FAIL. | cart has 2 items; prices equal the two added | S1 tools | ~6–7 |
| S4 | `scenarios/checkout_total.md` (stretch) | Open https://www.saucedemo.com/, log in using the demo account printed on the page, add any two products to the cart, and continue through checkout to the order summary step using test values Test / User / 10001 for the customer information form. Confirm that the 'Item total' shown equals the sum of the prices of the two items in the cart. Report RESULT: PASS or RESULT: FAIL. | `Item total == sum(item prices)` (verified `$39.98`) | S1 tools + fill_element ×3 | ~9–10 (may exceed 4B budget) |

Evidence for scenario feasibility is in `docs/current-state-spec.md` §5. S3 replaces the original `cart_total` in `PLAN.md` because the cart page has no subtotal label; the arithmetic relation only exists on checkout step two (S4).

## 6. Prompt contract (target)

```
You are a professional software test engineer. Use the browser toolkit (Playwright Toolkit) to verify web page functionality.
Before performing any action, carefully observe the page structure first, and explain your test steps one at a time.
After each action, if the page changes, read the page again to confirm the result; do not assume the action succeeded.
Use fill_element to type into text inputs and select_option to choose a value in a dropdown.
Do not guess page content; accounts and passwords may only be read from the page or use test accounts.
Selector rules:
- Never assume an element's HTML tag. Build selectors from observed ids, names, or text (use '#login-button', not 'button#login-button').
- To inspect elements, call get_elements with selectors such as 'input', 'option', or 'button, a' and attributes ['id','name','type','value','innerText','data-test'].
- If click_element reports it cannot click an element, do not retry the same selector: inspect candidate elements first, then choose a selector that matches the observed markup.
- Never pass a bare tag selector such as 'button' or 'a' to click_element. Narrow the selector by visible text (for example button:has-text('Add to cart')) or by an observed data-test/id attribute.
- Before typing any username or password, call extract_text to read the demo credentials exactly as printed on the page, and copy them character for character. Never type a credential from memory.
- For a <select> dropdown, call get_elements with selector 'option' and attributes ['value','innerText'] to read the exact option values before calling select_option. Never guess an option value.
- When the task asks you to open another page (for example the cart), inspect links with get_elements(selector='a', attributes=['innerText','data-test','href']), click the link that leads there, and confirm the new URL or page content.
- Judge RESULT only from values you actually observed for the required check on the required page. Never infer success from a count badge, a previous page, or memory.
Call exactly one tool per turn and wait for its result before choosing the next tool. Never batch multiple tool calls in one message, and do not repeat an action that already succeeded.
Finally, write one short sentence giving the basis for your judgment, then output a line exactly: RESULT: PASS or RESULT: FAIL. That final line must contain no other text, bullets, or boxed formatting.
```

`src/prompts.py` holds this text; a unit test asserts the two article-mandated sentences and the `RESULT:` line requirement are present.

## 7. Acceptance criteria

- **AC-1** Fresh shell: `uv sync` then `uv run python -m src.cli --scenario scenarios/login_demo.md` exits 0 and the last non-empty line starts with `RESULT: PASS`; log file exists in `runs/`.
- **AC-2** `probes/02_toolkit_probe.py` prints exactly 9 tools, navigates to status 200, returns `user-name, password, login-button`, successfully fills and selects a value, and leaves no Chromium process (`pgrep -f chrome-linux64` equals the pre-run count).
- **AC-3** S1: 3/3 consecutive headed PASS, then 1/1 `--headless` PASS; each log shows observation steps before the first click (article's "look before act" ratio).
- **AC-4** S2 PASS with log showing the `az` selection and the extracted ascending name list.
- **AC-5** S3 PASS with log showing 2 cart items whose prices equal the two added items.
- **AC-6** `ollama ps` during a run shows processor 100% GPU; free VRAM stays ≥ 300 MiB.
- **AC-7** `uv run pytest -q` passes offline tests: RESULT parser (PASS/FAIL/missing/malformed), prompt contract, `fill_element`/`select_option` schemas, Settings defaults.
- **AC-8** `rg -n "secret_sauce|standard_user" src/ scenarios/` finds no credentials; `git status` excludes `.venv/`, `runs/`.
- **AC-9** README states the go/no-go gate and that this tool is not a release gate.

## 8. Assumptions and open decisions

| ID | Decision | Options | Recommended default | Needed by |
|---|---|---|---|---|
| D1 | Primary model | `qwen3:4b` (2.5 GB, fits 4,090 MiB free) · `qwen3:8b` (5.2 GB, partial CPU offload) · existing `openbmb/minicpm5-2b` (zero download, unknown tool calling) | Pull `qwen3:4b`; use minicpm5-2b only for a wiring smoke test | Phase 1 |
| D2 | Tool layer strategy | (A) 7 upstream + 2 custom tools · (B) all custom tools, drop sunset package · (C) Playwright MCP via adapter | (A) — smallest delta; `src/tools.py` isolates future swap to (B)/(C) | Phase 2 |
| D3 | Scenario scope | S1–S3 · S1–S4 · S1 only | S1–S3; S4 only if S1–S3 pass within step budget | Phase 5 |
| D4 | Navigation allowlist | None (demo only) · `ALLOWED_HOSTS=saucedemo.com` | Implement optional allowlist, default empty for demo; enable for any reuse | Phase 4 |
| D5 | Qwen3 thinking mode | Default thinking · disable thinking / `/no_think` if tool-call loop stalls | Start default; switch off if Phase 3 logs show looping or malformed tool calls | Phase 1/3 |
| D6 | Python venv location | `.venv` in repo (DrvFs) · `~/.venvs/ollama-playwright-demo` (WSL fs) | In-repo unless import/install is visibly slow | Phase 0 |
| D7 | Should `select_option` live in upstream-tools wrapper or custom | custom `BaseBrowserTool` | custom, same pattern as `fill_element` | Phase 2 |
| D8 | Dev tooling | pytest only · pytest + pytest-asyncio | pytest + pytest-asyncio (async tool/unit tests) | Phase 0 |

**Assumptions (not yet proven, must be validated in the named phase):**

- A1 — qwen3:4b can reliably produce multi-step tool calls on 3.14 / langchain 1.7.1 (Phase 1/3).
- A2 — qwen3:4b + 8k context fits in 4,090 MiB free VRAM without spilling (Phase 1).
- A3 — Adding 2 custom tools keeps the agent's tool choice reliable (Phase 3).
- A4 — RESOLVED in Phase 2: the default click timeout and `visible_only=True` selector both failed on login; `ClickTool(visible_only=False, playwright_timeout=5_000)` clicks successfully. SPA render-after-click lag still needs re-observation in Phase 3.
- A5 — Headed WSLg sessions remain stable across ≥3 runs (Phase 4).
