# System Architecture — Ollama + Playwright Local UI Test Agent

- **Date:** 2026-12-26
- **Repository:** `/mnt/d/dev/ollama-playwright-demo`, branch `master`, HEAD `7da352e` (clean tree, pushed to `github.com/jeff-gitcode/ollama-playwright-demo`)
- **Scope:** architecture of the current implementation (source, tests, probes, runtime dependencies, data flow)
- **Method:** `jeff-explore-code-skill` — targeted source reads and symbol scans, execution-flow tracing, git history, tests, and runtime evidence

## 1. Evidence availability

| Evidence source | Status | Notes |
|---|---|---|
| Repository source | Available | `src/` (6 modules, 697 lines), `probes/` (2 files), `tests/` (6 files, 41 tests), `scenarios/` (4 files) |
| Git history | Available | 11 commits on `master`, all dated 2026-12-26; no branches/tags |
| Pull requests | None | No PR workflow used; repository was pushed directly to GitHub |
| CodeGraph MCP / CLI | Unavailable | MCP tool not exposed; CLI under WSL fails with `MODULE_NOT_FOUND` |
| GitNexus | Available, not indexed | `gitnexus status` → “Repository not indexed”; call graph below was derived from direct source reads plus observed runtime stream events |
| Runtime evidence | Available | Probe outputs, gate reports `docs/gate-report-g1-g2.md` … `-g5.md`, 21 run logs in `runs/` (gitignored) |

## 2. Architecture summary

The system is a single-process CLI agent with four layers:

1. **Entry / configuration** — `src/cli.py` parses arguments, reads `Settings` from environment variables, and runs one task asynchronously.
2. **Agent core** — `src/agent.py` builds a LangChain `create_agent` graph over `ChatOllama` (default `qwen3:4b`) with a fixed system prompt (`src/prompts.py`) and a middleware that enforces one tool call per model turn.
3. **Tool layer** — `src/tools.py` exposes exactly 9 Playwright tools: 7 upstream `PlayWrightBrowserToolkit` tools plus custom `fill_element`, `select_option`, and overrides for `click_element`, `get_elements`, and `navigate_browser`.
4. **Browser runtime** — `src/browser.py` starts Playwright directly with the async API and returns a `BrowserSession` that is always closed in `finally`; Chromium runs headed (WSLg) or headless.

A run streams model text (`stream_mode="messages"`) and graph updates (`stream_mode="updates"`), writes a timestamped log, parses the last assistant message for an exact `RESULT: PASS|FAIL` line, and maps that to exit code 0 / 1 / 2.

## 3. Component diagram

```mermaid
flowchart TB
    subgraph ENTRY["Entry points"]
        CLI["src/cli.py::main (L66)"]
        P1["probes/01_model_check.py::main (L36)"]
        P2["probes/02_toolkit_probe.py::main (L114)"]
    end
    SCEN["scenarios/*.md"] --> CLI
    CLI --> CFG["src/config.py::Settings.from_env (L42)"]
    CLI --> RUN["src/agent.py::run_task (L112)"]

    subgraph CORE["Agent core"]
        RUN --> LLM["build_llm (L87)"]
        RUN --> AG["build_agent (L102)"]
        AG --> MID["SingleToolCallMiddleware (L66)"]
        AG --> PROMPT["src/prompts.py::SYSTEM_PROMPT (L3)"]
        RUN --> PARSE["parse_result (L39) / RESULT_RE (L24)"]
        RUN --> RR["RunResult (L28)"]
    end

    subgraph TOOLS["Tool layer — src/tools.py::build_tools (L223)"]
        UP["PlayWrightBrowserToolkit.get_tools()<br/>7 upstream tools"]
        NAV["NavigateTool (L68)<br/>+ is_host_allowed (L53)"]
        GET["GetElementsTool (L163)<br/>default innerText,id,name,type,value,data-test (L50)"]
        CLICK["ClickTool override<br/>visible_only=False, timeout 5000 (L48)"]
        FILL["FillTool / fill_element (L104)"]
        SEL["SelectOptionTool / select_option (L180)"]
    end

    subgraph RUNTIME["Runtime"]
        BR["src/browser.py<br/>open_browser (L27) / close_browser (L38)"]
        CH["Chromium via Playwright 1.66.1<br/>headed WSLg or headless"]
        OL["Ollama :11434<br/>qwen3:4b"]
        LOG["runs/&lt;UTC&gt;.log"]
    end

    RUN --> TOOLS
    TOOLS --> BR
    BR --> CH
    LLM <--> OL
    P1 --> LLM
    P2 --> BR
    P2 --> TOOLS
    RUN --> LOG
```

## 4. Module inventory

| Module | Lines | Responsibility | Key symbols (file:line) |
|---|---|---|---|
| `src/cli.py` | 87 | CLI parsing, task resolution, settings overrides, exit codes | `build_parser` (15), `resolve_task` (34), `make_settings` (45), `exit_code` (59), `main` (66) |
| `src/agent.py` | 238 | LLM/agent construction, middleware, streaming run loop, logging, RESULT parsing | `RESULT_RE` (24), `RunResult` (28), `parse_result` (39), `_content_text` (48), `SingleToolCallMiddleware` (66), `build_llm` (87), `build_agent` (102), `run_task` (112); nested `consume` (166) |
| `src/tools.py` | 255 | 9-tool Playwright layer, overrides, custom tools, host allowlist | `is_host_allowed` (53), `NavigateTool` (68), `FillToolInput`/`FillTool` (97/104), `GetElementsToolInput`/`GetElementsTool` (147/163), `SelectOptionToolInput`/`SelectOptionTool` (173/180), `build_tools` (223) |
| `src/browser.py` | 45 | Async Playwright lifecycle with driver handle | `BrowserSession` (20), `open_browser` (27), `close_browser` (38) |
| `src/config.py` | 55 | Frozen settings from env | defaults (8–16), `Settings` (27), `Settings.from_env` (42) |
| `src/prompts.py` | 17 | System prompt contract | `SYSTEM_PROMPT` (3) |
| `probes/01_model_check.py` | 85 | Model reply + toy tool call + latency | `get_weather` (24), `main` (36) |
| `probes/02_toolkit_probe.py` | 130 | No-LLM verification of the 9 tools | `_read_product_names` (28), `_wait_for_names` (35), `run` (44) |
| `tests/` (6 files) | 339 | Offline unit tests | 41 tests (see §9) |

## 5. Entry points and call flow

**Primary entry point:** `python -m src.cli` (`src/cli.py:66`), with either a positional task string or `--scenario FILE`, plus `--headless`, `--timeout`, `--model`, `--reasoning {default,on,off}`.

```mermaid
sequenceDiagram
    actor User
    participant CLI as src/cli.py::main
    participant CFG as Settings.from_env
    participant RUN as agent.py::run_task
    participant BR as browser.py
    participant TL as tools.py::build_tools
    participant AG as create_agent + middleware
    participant LLM as ChatOllama (Ollama)
    participant CH as Chromium
    participant LOG as runs/<UTC>.log

    User->>CLI: --scenario FILE | task text + flags
    CLI->>CFG: read OLLAMA_* / AGENT_* env
    CFG-->>CLI: frozen Settings
    CLI->>RUN: asyncio.run(run_task(task, settings))
    RUN->>LOG: header (# task, # model, # started_at_utc)
    RUN->>BR: open_browser(headless)
    BR-->>RUN: BrowserSession(playwright, browser)
    RUN->>TL: build_tools(browser, allowed_hosts)
    TL-->>RUN: 9 BaseTool objects
    RUN->>AG: build_agent(build_llm(settings), tools)
    loop astream(stream_mode=["messages","updates"], recursion_limit)
        AG->>LLM: messages + 9 tool schemas
        LLM-->>AG: streamed chunks / tool calls
        AG->>AG: after_model trims to first tool call
        AG->>TL: execute one tool
        TL->>CH: Playwright action or query
        CH-->>TL: DOM text / JSON / status / failure string
        TL-->>AG: ToolMessage
        AG-->>RUN: message chunks + updates
        RUN->>LOG: [+SS.Ss] [assistant] / [tool_call] / [tool_result]
    end
    RUN->>RUN: wait_for timeout; parse RESULT from last no-tool AIMessage
    RUN->>BR: close_browser() in finally
    RUN-->>CLI: RunResult(passed, result_line, duration_s, log_path, error, tool_calls)
    CLI-->>User: summary + exit 0 PASS / 1 FAIL / 2 error
```

**Secondary entry points:** `probes/01_model_check.py` (direct `ChatOllama` chat + toy tool-call check), `probes/02_toolkit_probe.py` (builds tools and drives saucedemo without an LLM), and `pytest`.

## 6. Run lifecycle and failure handling

```mermaid
stateDiagram-v2
    [*] --> Created: run_task opens runs log
    Created --> BrowserOpen: open_browser(headless)
    BrowserOpen --> Running: build_tools + build_llm + build_agent, astream starts
    Running --> Running: model turn -> one tool call -> ToolMessage -> log
    Running --> FinalAnswer: AIMessage with no tool calls
    Running --> TimedOut: asyncio.wait_for fires (timeout_s)
    Running --> Errored: exception (e.g. GraphRecursionError)
    FinalAnswer --> Passed: parse_result -> RESULT: PASS
    FinalAnswer --> Failed: parse_result -> RESULT: FAIL
    FinalAnswer --> Missing: no exact RESULT line
    TimedOut --> Closed
    Errored --> Closed
    Missing --> Closed
    Passed --> Closed
    Failed --> Closed
    Closed --> [*]: close_browser() in finally, log footer
```

- **Timeout:** `asyncio.wait_for(consume(), timeout=settings.timeout_s)` at `src/agent.py:208`; raises `TimeoutError` → `error = "timeout after Ns"` (`agent.py:209-210`).
- **Step bound:** `recursion_limit` (default 60, `src/config.py:15`) is passed to `astream` config (`src/agent.py:171`); LangGraph raises `GraphRecursionError` if exceeded, caught at `agent.py:211-212`.
- **Cleanup:** `close_browser(session)` runs in `finally` (`agent.py:215-217`) and closes both browser and Playwright driver (`src/browser.py:42-45`); a close failure is recorded as the run error if none exists (`agent.py:218-220`).
- **Soft tool failures:** click/fill/select timeouts are returned as strings (for example `Unable to fill '<selector>'`), not exceptions (`src/tools.py:125-128`, `139-144`, `217-220`), so the model can observe and recover.
- **Exit codes:** `exit_code` (`src/cli.py:59-63`) returns 0 for PASS, 1 for FAIL, 2 when `error` is set or `passed is None`.

## 7. Tool layer details

`build_tools` (`src/tools.py:223`) starts from `PlayWrightBrowserToolkit.from_browser(async_browser).get_tools()` and returns exactly `EXPECTED_TOOL_NAMES` (9 names, `src/tools.py:33-43`), raising `RuntimeError` on any mismatch.

| Tool name | Implementation | Notes / evidence-based override |
|---|---|---|
| `navigate_browser` | `NavigateTool` (`src/tools.py:68`) | Optional host allowlist checked by `is_host_allowed` (`src/tools.py:53`): exact host or subdomain; empty allowlist permits any http/https URL. Scheme validation inherited from upstream `NavigateToolInput`. |
| `get_elements` | `GetElementsTool` (`src/tools.py:163`) | Default attributes replaced with `innerText,id,name,type,value,data-test` (`src/tools.py:50`) because upstream defaults to `innerText` only, which returns `[]` for form controls. |
| `click_element` | Upstream `ClickTool`, reconstructed in `build_tools` with `visible_only=False` and `playwright_timeout=5000` (`src/tools.py:48`, `231-238`) | `visible_only=True` appends `>> visible=1`, which matched 0 elements in Playwright 1.66.1; the 1,000 ms default timed out on the login submit. |
| `extract_text` | Upstream, unchanged | Whole-page inner text. |
| `extract_hyperlinks` | Upstream, unchanged | All links on page (JSON). |
| `previous_webpage` | Upstream, unchanged | Browser back. |
| `current_webpage` | Upstream, unchanged | Current URL. |
| `fill_element` | `FillTool` (`src/tools.py:104`), input `FillToolInput` (97) | Calls `page.fill(selector, text, timeout=5000)`; returns `Filled '<selector>'` and never echoes the entered text; returns `Unable to fill '<selector>'` on timeout. Implements both async `_arun` and sync `_run` (BaseTool requires `_run`). |
| `select_option` | `SelectOptionTool` (`src/tools.py:180`), input `SelectOptionToolInput` (173) | Calls `page.select_option(selector, value, timeout=5000)`; description instructs reading option values from the page, never guessing. |

## 8. Data flow and contracts

**Task → agent:** CLI `resolve_task` (`src/cli.py:34`) returns either `--scenario` file contents or the positional task; `run_task` puts it into `HumanMessage(content=task)` (`src/agent.py:169`).

**Configuration:** `Settings` (`src/config.py:27`) is a frozen dataclass; `Settings.from_env()` (`src/config.py:42`) reads:

| Env var | Field | Default |
|---|---|---|
| `OLLAMA_MODEL` | `model` | `qwen3:4b` |
| `OLLAMA_BASE_URL` | `base_url` | `http://localhost:11434` |
| `AGENT_TEMPERATURE` | `temperature` | `0.5` |
| `AGENT_NUM_CTX` | `num_ctx` | `8192` |
| `AGENT_HEADLESS` | `headless` | `false` |
| `AGENT_TIMEOUT_S` | `timeout_s` | `600` |
| `AGENT_ALLOWED_HOSTS` | `allowed_hosts` | `()` |
| `AGENT_RUNS_DIR` | `runs_dir` | `runs` |
| `AGENT_RECURSION_LIMIT` | `recursion_limit` | `60` |
| `AGENT_REASONING` | `reasoning` | `default` (`default`/`on`/`off`) |

CLI overrides use `dataclasses.replace` in `make_settings` (`src/cli.py:45-56`).

**Result extraction:** only an `AIMessage` **without** tool calls updates `final_text`; a tool-calling `AIMessage` resets it to empty (`src/agent.py:185-194`). `RESULT_RE` (`src/agent.py:24`) is anchored to a whole line:

```
^[ \t>*`_\-]*RESULT:[ \t]*(PASS|FAIL)[ \t\r*`_.!]*$
```

`parse_result` (`src/agent.py:39`) takes the last match and returns `(True/False, "RESULT: PASS|FAIL")`, or `(None, "")`. Conditional sentences and inline mentions are not accepted.

**Run log format (`runs/<UTC timestamp>.log`):** lines are prefixed `[+SS.Ss]` elapsed seconds (`src/agent.py:129-130`); events include `# task`, `# model: …`, `# started_at_utc`, `[tool_call] <name> {json args}`, `[tool_result] <name>: <text>`, `[assistant] <streamed text>`, `# duration_s`, `# tool_calls`, optional `# error`, and `# result`. `runs/` is gitignored.

**Middleware:** `SingleToolCallMiddleware.after_model` (`src/agent.py:66-84`) trims an `AIMessage` carrying more than one tool call to `tool_calls[:1]` via `model_copy`, returning `{"messages": [trimmed]}`. This prevents LangGraph from executing batched browser actions concurrently.

**Host allowlist flow:** `Settings.allowed_hosts` → `run_task` (`src/agent.py:163`) → `build_tools(..., allowed_hosts=...)` (`src/tools.py:223-224`) → `NavigateTool(allowed_hosts=...)` → `is_host_allowed` (`src/tools.py:53`).

## 9. Dependencies and runtime topology

**Declared dependencies** (`pyproject.toml`):

| Package | Version | Role in code |
|---|---|---|
| `langchain` | 1.7.1 | `create_agent`, `AgentMiddleware` (`src/agent.py:14-15`) |
| `langchain-ollama` | 1.2.0 | `ChatOllama` (`src/agent.py:15, 87-99`) |
| `langchain-community` | 0.4.2 (pinned, sunset warning) | `PlayWrightBrowserToolkit`, upstream tools and helpers (`src/tools.py:14-23`) |
| `playwright` | 1.66.1 | Async browser API (`src/browser.py:15-16`), Chromium v1260 cached |
| `beautifulsoup4`, `lxml` | >=4.15.0, >=6.2.1 | Used by upstream `extract_hyperlinks` |
| dev: `pytest` 9.2.0, `pytest-asyncio` 1.5.0, `nest-asyncio` 1.6.0 | | Offline tests / notebook convenience |

**External runtime:** Ollama 0.21.0 on `http://localhost:11434` serving `qwen3:4b` (4.1 GB loaded, 100% GPU, `num_ctx` 8192, ~443–492 MiB VRAM free on the 6 GB RTX 4050); Python 3.14.4 (`.python-version`); WSL2 with WSLg (`DISPLAY=:0`) for headed Chromium; saucedemo.com as the test target.

```mermaid
flowchart LR
    CLI["src/cli.py"] --> AGENT["src/agent.py"]
    AGENT --> CONFIG["src/config.py"]
    AGENT --> BROWSER["src/browser.py"]
    AGENT --> TOOLS["src/tools.py"]
    AGENT --> PROMPTS["src/prompts.py"]
    AGENT --> LCA["langchain 1.7.1"]
    AGENT --> LCO["langchain-ollama 1.2.0"]
    TOOLS --> LCC["langchain-community 0.4.2"]
    BROWSER --> PW["playwright 1.66.1"]
    LCO --> OLLAMA["Ollama :11434 / qwen3:4b"]
    PW --> CHROME["Chromium v1260"]
```

## 10. Tests, probes, and acceptance evidence

| Layer | Files | Count / scope |
|---|---|---|
| Unit — prompts | `tests/test_prompts.py` | 10 tests: required prompt sentences and rules |
| Unit — agent | `tests/test_agent.py` | 5 tests: middleware trimming, final-message rule |
| Unit — config | `tests/test_config.py` | 4 tests: defaults, env overrides, immutability |
| Unit — CLI | `tests/test_cli.py` | 5 tests: exit codes, task resolution, overrides |
| Unit — parser | `tests/test_result_parser.py` | 9 tests: PASS/FAIL/missing, markdown wrapping, CRLF, conditional lines |
| Unit — tools | `tests/test_tools.py` | 8 tests: schemas, names, defaults, allowlist |
| Probe — model | `probes/01_model_check.py` | chat + toy tool call; GPU residency checked manually |
| Probe — browser | `probes/02_toolkit_probe.py` | 9 tools, navigate 200, fill, login, sort `za`→`az`, cleanup |
| Scenario runs | `docs/gate-report-g3.md`, `-g4.md`, `-g5.md` | S1 login, S2 sort_order, S3 cart_count PASS |

## 11. Git history context

11 commits (`git log`, 2026-12-26):

| Commit | Summary |
|---|---|
| `ea8fbfd` | docs: specs, implementation plan, handoff prompt |
| `970a7f0` | Phase 0: scaffold, settings, tests |
| `8cea045` | Phase 1: pin Python 3.14, model probe |
| `dd22e17` | Phase 2: browser lifecycle, 9-tool layer, toolkit probe, gate report G-1/G-2 |
| `ef253fc` | Phase 3: agent runner, CLI, single-tool middleware, S1 PASS (G-3) |
| `b16f716` | Phase 4: allowlist, prompt hardening, README, G-4 stability PASS |
| `16614e0` | Phase 5: scenarios, prompt hardening, strict RESULT parsing, reasoning flag |
| `787de21` | Phase 5: S2/S3 verified PASS (G-5), model speed study, docs and README |
| `6d4fa99` | chore: keep local skill symlinks out of the repository |
| `7da352e` | docs: remove external article URL |

Architecture-relevant evolution: the 9-tool layer and custom tools arrived in `dd22e17`; the middleware, runner, and CLI in `ef253fc`; the click timeout override, allowlist, README in `b16f716`; the final-answer parsing rewrite, `reasoning` setting, and recursion-limit change in `16614e0`. Detailed evidence-based deltas are recorded in `docs/implementation-plan.md` §9 (D-2 … D-21) and the gate reports.

## 12. Technical debt, risks, and unknowns

- **Model latency:** default `qwen3:4b` thinking dominates runtime (S1 143–207 s, S2 477 s, S3 303 s; 600 s timeout). `qwen2.5:7b` is a fast opt-in (S1 56 s) but failed S2; other candidates were rejected (see `docs/gate-report-g5.md` §3).
- **Sunset dependency:** `langchain-community==0.4.2` is pinned and isolated in `src/tools.py`; replacing the toolkit only requires changing that module.
- **Thin VRAM margin:** ~443–492 MiB free with `qwen3:4b` loaded; `qwen2.5:7b` spills ~31% to CPU.
- **Non-determinism:** the 4B model occasionally takes wrong turns; prompt rules and gates mitigate but do not eliminate this. S2/S3 each have one grounded PASS.
- **No pytest-level integration tests:** probes and gate runs are standalone scripts; they are not wired into `pytest`.
- **Logs grow by design:** `runs/` has no rotation policy and is gitignored.
- **No CI, no license file** in the repository.
- **Article URL removed from files** but still present in older commits (for example `ea8fbfd`).
- **CodeGraph/GitNexus not used:** no generated call graph; relationships above come from direct source reads and observed stream metadata (`langgraph_node` values `model`/`tools`).

## 13. Required-evidence checklist (jeff-explore-code-skill)

- [x] Located an entry point — `src/cli.py::main` (L66), probes
- [x] Built the relevant call chain — §5 sequence diagram with line references
- [x] Examined dependencies — §9 (pyproject + imports)
- [x] Checked relevant source and tests — all six `src` modules read, 41 tests inventoried
- [x] Checked git history — §11 (11 commits)
- [x] Checked blame/introducing changes where relevant — commit-level attribution in §11
- [x] Checked related pull requests — none exist (noted)
- [x] Compared recent changes for regressions — gate reports G-3/G-4/G-5 and S1 regression run `runs/20261226T101308Z.log`
- [x] Verified ownership where useful — single author `jeff-gitcode`
- [x] Distinguished evidence from inference — CodeGraph/GitNexus limits stated in §1, §12
- [x] Identified affected components — §4 module inventory, §3 component diagram
- [x] Generated/reviewed specification before implementation planning — `docs/current-state-spec.md`, `docs/target-state-spec.md`, `docs/implementation-plan.md`
- [x] Marked target-state assumptions and open decisions — target spec §8, implementation plan §8
