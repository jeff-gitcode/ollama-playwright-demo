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
    participant LOG as runs/UTC-timestamp.log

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
    RUN->>RUN: wait_for timeout, then parse RESULT from last no-tool AIMessage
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

---

# Part II — System Detailed Design (deep dive)

- **Date:** 2026-12-26 (same revision, HEAD `7da352e` at analysis time)
- **Method:** `jeff-explore-code-skill` — complete line-level reads of all `src/*.py` modules (697 lines), probes (215 lines), and the 41 unit tests; cross-checked against run logs and gate reports
- **Evidence limits:** CodeGraph/GitNexus unavailable (see §1); every statement below cites `file:line`. Items labelled *inference* follow from reading the code path but were not exercised at runtime.

## 14. Detailed class and data model

```mermaid
classDiagram
    class Settings {
        +str model
        +str base_url
        +float temperature
        +int num_ctx
        +bool headless
        +float timeout_s
        +tuple allowed_hosts
        +str runs_dir
        +int recursion_limit
        +str reasoning
        +from_env() Settings
    }
    class RunResult {
        +passed
        +str result_line
        +float duration_s
        +Path log_path
        +error
        +int tool_calls
    }
    class BrowserSession {
        +Playwright playwright
        +AsyncBrowser browser
    }
    class FillToolInput {
        +str selector
        +str text
    }
    class FillTool {
        +str name
        +float playwright_timeout
        +_run()
        +_arun()
    }
    class GetElementsToolInput {
        +str selector
        +list attributes
    }
    class GetElementsTool {
        +str name
    }
    class SelectOptionToolInput {
        +str selector
        +str value
    }
    class SelectOptionTool {
        +str name
        +float playwright_timeout
        +_run()
        +_arun()
    }
    class NavigateTool {
        +tuple allowed_hosts
    }
    class SingleToolCallMiddleware {
        +after_model(state, runtime)
    }
    class AgentMiddleware
    AgentMiddleware <|-- SingleToolCallMiddleware
    BrowserSession o-- Playwright
    BrowserSession o-- AsyncBrowser
    FillTool ..> FillToolInput : args_schema
    GetElementsTool ..> GetElementsToolInput : args_schema
    SelectOptionTool ..> SelectOptionToolInput : args_schema
```

### 14.1 Data structures

| Structure | Definition | Fields / invariants |
|---|---|---|
| `Settings` (frozen dataclass) | `src/config.py:26-39` | `model="qwen3:4b"`, `base_url="http://localhost:11434"`, `temperature=0.5`, `num_ctx=8192`, `headless=False`, `timeout_s=600.0`, `allowed_hosts=()`, `runs_dir="runs"`, `recursion_limit=60`, `reasoning="default"` (defaults at `src/config.py:8-16`). Immutable: assignment raises `FrozenInstanceError` (test `test_settings_is_frozen`). |
| `RunResult` (dataclass) | `src/agent.py:27-36` | `passed: bool \| None` (`None` = no verdict or error), `result_line: str` (`"RESULT: PASS"`/`"RESULT: FAIL"`/`""`), `duration_s: float`, `log_path: Path`, `error: str \| None`, `tool_calls: int`. |
| `BrowserSession` (dataclass) | `src/browser.py:19-24` | Holds both the `Playwright` driver and the launched `AsyncBrowser` so both can be closed (browser first, then driver). |
| `FillToolInput` (pydantic) | `src/tools.py:97-101` | `selector: str` (required), `text: str` (required). |
| `GetElementsToolInput` (pydantic) | `src/tools.py:147-160` | `selector: str` (required); `attributes: List[str]` default factory returns `["innerText","id","name","type","value","data-test"]` (`DEFAULT_ELEMENT_ATTRIBUTES`, `src/tools.py:50`). |
| `SelectOptionToolInput` (pydantic) | `src/tools.py:173-177` | `selector: str`, `value: str` (both required). |
| `SingleToolCallMiddleware` | `src/agent.py:66-84` | Subclass of `AgentMiddleware`; implements `after_model(state, runtime)` only. |

### 14.2 Configuration parsing (algorithm)

`Settings.from_env()` (`src/config.py:42-55`):

1. `model` ← `OLLAMA_MODEL` (default `qwen3:4b`).
2. `base_url` ← `OLLAMA_BASE_URL`; `temperature` ← `float(AGENT_TEMPERATURE)`; `num_ctx` ← `int(AGENT_NUM_CTX)`.
3. `headless` ← `_env_bool("AGENT_HEADLESS", False)`: true only for stripped lower values in `{"1","true","yes","on"}` (`src/config.py:19-23`).
4. `timeout_s` ← `float(AGENT_TIMEOUT_S)`; `runs_dir` ← `AGENT_RUNS_DIR`.
5. `allowed_hosts` ← `AGENT_ALLOWED_HOSTS` split on `,`, each stripped, empty parts dropped (`src/config.py:43,51`).
6. `recursion_limit` ← `int(AGENT_RECURSION_LIMIT)`; `reasoning` ← `AGENT_REASONING` (no validation; `build_llm` only recognises `"on"` and `"off"`, anything else behaves as default — `src/agent.py:95-98`).
7. *Inference:* malformed numeric env values raise `ValueError` inside `make_settings` (`src/cli.py:45-56`), which is outside `main`'s only `try` block (`src/cli.py:69-73`), so they surface as an uncaught traceback. No test or run log exercises this path.

## 15. CLI detailed control flow

`build_parser` (`src/cli.py:15-31`) declares:

| Argument | Type / behaviour | Default |
|---|---|---|
| `task` (positional, optional) | Task text | — |
| `--scenario PATH` | File read as UTF-8 and stripped | — |
| `--headless` | `store_true`; sets `headless=True` | false |
| `--timeout SECONDS` | `float`; overrides `timeout_s` | settings default |
| `--model NAME` | overrides `model` | settings default |
| `--reasoning {default,on,off}` | overrides `reasoning` | settings default |

`resolve_task` (`src/cli.py:34-42`) precedence:

1. If `--scenario` is given: read file, strip; empty file → `ValueError("Scenario file is empty: …")`.
2. Else if positional task is non-blank after strip → return it.
3. Else `ValueError("Provide a task string or --scenario FILE")`.

`main` (`src/cli.py:66-83`): parse args → `resolve_task` (a `ValueError` is converted with `parser.error`, which prints usage and exits 2) → `make_settings` (`Settings.from_env()` + `dataclasses.replace` for only the flags supplied, `src/cli.py:45-56`) → `asyncio.run(run_task(task, settings))` (`src/cli.py:75`) → print `=== SUMMARY ===` block (`result`, `log`, `duration_s`, `tool_calls`, optional `error`) → return `exit_code(result)`.

`exit_code` (`src/cli.py:59-63`): `error is not None or passed is None` → **2**; `passed is True` → **0**; `passed is False` → **1**.

## 16. Browser lifecycle detailed design

1. `open_browser(headless)` (`src/browser.py:27-35`): `playwright = await async_playwright().start()` → `browser = await playwright.chromium.launch(headless=headless)`; if launch raises, `await playwright.stop()` and re-raise (`src/browser.py:30-34`); otherwise return `BrowserSession(playwright, browser)`.
2. *Why not the toolkit helper:* `langchain_community.tools.playwright.utils.create_async_playwright_browser` is a synchronous function that calls `run_until_complete` on a fresh loop (`src/browser.py:3-8` docstring; verified package source). It cannot run inside the agent's async loop and exposes no handle to stop the driver.
3. **Lazy context/page:** no page is created in `open_browser`. Upstream `aget_current_page(browser)` creates a context + page when `browser.contexts` is empty and otherwise returns `context.pages[-1]`; all 9 tools share that single active page.
4. `close_browser(session)` (`src/browser.py:38-45`): `None` → no-op; else `try: await session.browser.close() finally: await session.playwright.stop()`.
5. No explicit viewport, tracing, video, or screenshots are configured anywhere in `src/` — the only evidence artifact is the text log.

## 17. Tool layer detailed design

### 17.1 `build_tools` algorithm (`src/tools.py:223-255`)

1. Normalise `allowed_hosts = tuple(allowed_hosts)`.
2. `toolkit = PlayWrightBrowserToolkit.from_browser(async_browser=async_browser)` → `toolkit.get_tools()` yields the 7 upstream tools.
3. Per tool: `click_element` → new `ClickTool(async_browser=..., visible_only=False, playwright_timeout=CLICK_TIMEOUT_MS)` (`src/tools.py:231-238`; constant 5000 at L48); `get_elements` → `GetElementsTool(async_browser=...)` (L239-240); `navigate_browser` → `NavigateTool(async_browser=..., allowed_hosts=allowed_hosts)` (L241-244); everything else appended unchanged (L245-246).
4. Append `FillTool(async_browser=...)` and `SelectOptionTool(async_browser=...)` (L247-248).
5. Name check: `len(names) != len(EXPECTED_TOOL_NAMES)` or `set(names) != set(EXPECTED_TOOL_NAMES)` → `RuntimeError` (L250-254). `EXPECTED_TOOL_NAMES` = 7 upstream + `fill_element`, `select_option` (L33-43).
6. Return the list (L255).

### 17.2 Per-tool behavioural contract

| Tool | Input schema | Execution | Success string | Failure string (no exception) |
|---|---|---|---|---|
| `navigate_browser` | upstream `url` (http/https scheme validated by upstream `NavigateToolInput`) | `is_host_allowed` gate → upstream `page.goto(url)` | `Navigating to <url> returned status code <status>` (`status` = `"unknown"` if no response) | `Navigation to '<host>' is not allowed (allowed hosts: …)` (`src/tools.py:73-76`) |
| `get_elements` | `selector: str`; `attributes` (default six names, `src/tools.py:50,154-160`) | upstream `page.query_selector_all(selector)`; `innerText` → `element.inner_text()`, other names → `element.get_attribute(name)`; JSON list, `ensure_ascii=False` | JSON array (empty attributes/blank values omitted by upstream) | `[]` when nothing matches |
| `click_element` | upstream `selector: str` | `page.click(selector, strict=False, timeout=5000)`; `visible_only=False` means no `>> visible=1` suffix | `Clicked element '<selector>'` | `Unable to click on element '<selector>'` (only `PlaywrightTimeoutError` is caught) |
| `fill_element` | `selector`, `text` | `page.fill(selector, text, timeout=5000)` via `aget_current_page` (`src/tools.py:130-144`) | `Filled '<selector>'` (never echoes `text`, comment L143) | `Unable to fill '<selector>'` |
| `select_option` | `selector`, `value` | `page.select_option(selector, value, timeout=5000)` (`src/tools.py:207-220`) | `Selected '<value>' in '<selector>'` | `Unable to select '<value>' in '<selector>'` |
| `extract_text` | none | upstream page inner text | page text | — |
| `extract_hyperlinks` | `absolute_urls` (upstream) | upstream link extraction | JSON list | — |
| `previous_webpage` | none | upstream `page.go_back()` | upstream message | — |
| `current_webpage` | none | upstream `page.url` | URL string | — |

All three custom tools and the `NavigateTool` subclass implement **both** sync `_run` and async `_arun` (e.g. `src/tools.py:78-94, 115-144, 192-220`), because `BaseTool._run` is abstract. Sync paths are unused by the agent (it always calls `arun` through the async graph).

### 17.3 Host allowlist algorithm (`is_host_allowed`, `src/tools.py:53-65`)

```
entries = [e.strip().lower().lstrip(".") for e in allowed_hosts if e.strip()]
if not entries: return True                      # demo default: any http/https host
host = urlparse(url).hostname.lower()
if not host: return False
return any(host == entry or host.endswith("." + entry) for entry in entries)
```

- Exact match and subdomain match are accepted (`saucedemo.com` allows `www.saucedemo.com`).
- Unparseable URLs and disallowed hosts produce a tool **string** (`_blocked`) rather than an exception, so the model can adapt.
- Scheme restriction (`http`/`https`) comes from the upstream `NavigateToolInput` model validator.

## 18. Agent assembly, middleware, and stream processing

### 18.1 `build_llm` and `build_agent`

- `build_llm(settings)` (`src/agent.py:87-99`): passes `base_url`, `model`, `temperature`, `num_ctx` to `ChatOllama`; adds `reasoning=True` for `"on"` and `reasoning=False` for `"off"`; omits it for `"default"` (Ollama default thinking behaviour).
- `build_agent(llm, tools)` (`src/agent.py:102-109`): `create_agent(model=llm, tools=tools, system_prompt=SYSTEM_PROMPT, middleware=[SingleToolCallMiddleware()])`. No checkpointer, response format, or memory is configured.

### 18.2 `SingleToolCallMiddleware.after_model` (`src/agent.py:75-84`)

1. `messages = state.get("messages") or []`; empty → return `None` (no update).
2. `last = messages[-1]`; `calls = last.tool_calls or []`.
3. If `len(calls) <= 1` → return `None`.
4. Else `trimmed = last.model_copy(update={"tool_calls": calls[:1]})` (same message id) and return `{"messages": [trimmed]}`, which replaces the message in the `add_messages` reducer and leaves only the first tool call to execute.

Unit tests: trims multiple calls to first, leaves single call untouched, leaves final answer untouched, empty state (`tests/test_agent.py`).

### 18.3 Stream event routing (`consume`, `src/agent.py:166-205`)

```mermaid
flowchart TD
    A["agent.astream(input, stream_mode=['messages','updates'], config={'recursion_limit': N})"]
    A -->|messages| M1{"metadata.langgraph_node == 'model'?"}
    M1 -->|no, e.g. 'tools'| M2["ignore"]
    M1 -->|yes| M3["_content_text(chunk.content)<br/>if non-empty: stream_piece() to stdout + log"]
    A -->|updates| U1["for each node update: for message in update['messages']"]
    U1 --> U2{"message type"}
    U2 -->|AIMessage| U3{"tool_calls non-empty?"}
    U3 -->|yes| U4["final_text = ''<br/>tool_call_count += len(calls)<br/>log each [tool_call] name + json(args)"]
    U3 -->|no| U5["if content.strip(): final_text = content"]
    U2 -->|ToolMessage| U6["log [tool_result] name: content"]
```

Key properties:

- `final_text` is **only** set by an `AIMessage` without tool calls; a tool-calling turn resets it to `""` (`src/agent.py:185-194`). Text from earlier turns or conditional sentences therefore cannot become the verdict.
- Toggle variables `streaming` (log writer) and counters are closed over by `log`, `stream_piece`, and `consume` (`src/agent.py:124-150, 167`).
- `_content_text` (`src/agent.py:48-63`) accepts `str` or a list of `str`/dict blocks: only `{"type": "text", "text": …}` and `{"content": str}` blocks are kept; anything else yields `""`. qwen3 thinking chunks observed as empty-content chunks are ignored.
- Nodes other than `model` (notably `tools`) are ignored in `messages` mode; tool outputs are logged from `updates` mode instead (avoiding duplication).

## 19. `run_task` algorithm (line-by-line contract)

1. **Setup** (`src/agent.py:114-119`): `settings = settings or Settings.from_env()`; `mkdir -p runs_dir`; `stamp = UTC "%Y%m%dT%H%M%SZ"`; `log_path = runs_dir/<stamp>.log`; open UTF-8 handle.
2. **State** (`src/agent.py:120-127`): `start = perf_counter()`; `session=None`, `error=None`, `final_text=""`, `tool_call_count=0`, `streaming=False`.
3. **Log helpers** (`src/agent.py:129-150`): `_ts()` → `[+%6.1fs]`; `log(line)` resets `streaming`, prints and writes `f"{_ts()} {line}"` (empty line stays empty); `stream_piece(text)` writes `\n{_ts()} [assistant] ` once per assistant block, then raw tokens to stdout + file with flush.
4. **Header** (`src/agent.py:152-159`): `# task`, `# model: …` (settings snapshot), `# started_at_utc`.
5. **Resource setup** (`src/agent.py:161-164`): `session = await open_browser(headless)`; `tools = build_tools(session.browser, allowed_hosts=settings.allowed_hosts)`; `agent = build_agent(build_llm(settings), tools)`. Any exception → outer `except` (`L213-214`) sets `error = "<Type>: <message>"`.
6. **Run loop** (`src/agent.py:166-212`): `await asyncio.wait_for(consume(), timeout=settings.timeout_s)`. `TimeoutError` → `error = "timeout after {timeout_s:g}s"`; any other `Exception` → `error = "<Type>: <message>"`.
7. **Teardown and verdict** (`src/agent.py:215-229`): always `await close_browser(session)`; a close error is recorded only if `error is None`. `duration_s = perf_counter() - start`. `passed, result_line = (None, "")` when `error` is set, else `parse_result(final_text)`. Footer lines: `# duration_s`, `# tool_calls`, optional `# error`, `# result: RESULT: … | MISSING`. Close file.
8. **Return** (`src/agent.py:231-238`): `RunResult(passed, result_line, duration_s, log_path, error, tool_calls)`.

**Log grammar (evidence from 21 run logs):**

| Line shape | Meaning |
|---|---|
| `[+  48.1s] # task: …` / `# model: …` / `# started_at_utc: …` | Run header (settings snapshot, no secrets) |
| `[+  48.1s]` then newline `[tool_call] <name> <json args>` | One AI tool call (each call counted) |
| `[+  48.6s] [tool_result] <name>: <text>` | Tool result string (may contain newlines/JSON) |
| `[+  50.0s]` + newline `[assistant] <streamed text>` | Assistant content for one model turn |
| `[+ 143.4s] # duration_s: …` · `# tool_calls: …` · `# error: …` · `# result: …` | Footer |

## 20. RESULT parsing semantics

`RESULT_RE` (`src/agent.py:24`):

```
^[ \t>*`_\-]*RESULT:[ \t]*(PASS|FAIL)[ \t\r*`_.!]*$
```

with `MULTILINE | IGNORECASE`. `parse_result` (`src/agent.py:39-45`) returns the **last** match, uppercases the verdict, and normalises to `"RESULT: PASS"` / `"RESULT: FAIL"`; no match → `(None, "")`.

| Input example | Result | Reason |
|---|---|---|
| `RESULT: PASS` | `(True, "RESULT: PASS")` | Exact line |
| `- **RESULT: FAIL**` | `(False, "RESULT: FAIL")` | Optional markdown prefix/suffix |
| `RESULT: PASS because the page says Products` | `(None, "")` | Trailing rationale rejected (line not exact) |
| `RESULT: PASS if elements exist; otherwise RESULT: FAIL.` | `(None, "")` | Conditional sentence rejected |
| Two lines, FAIL then PASS | `(True, "RESULT: PASS")` | Last match wins |
| No match | `(None, "")` | Missing → exit 2 |

`tests/test_result_parser.py` covers these cases (9 tests). If a run ended with an error, `parse_result` is not called and `passed=None` (exit 2) even if an earlier turn contained a valid RESULT line.

## 21. Concurrency and execution model

- **One event loop:** `asyncio.run(run_task(...))` in `src/cli.py:75`; all browser, tool, and model calls are async.
- **One browser session per task:** `run_task` opens exactly one `BrowserSession`; all tools resolve the same active page through upstream `aget_current_page` (`context.pages[-1]`).
- **Serialized tool calls:** the middleware trims multi-call AI messages to one call; therefore the LangGraph tools node executes one action at a time (unit-tested in `tests/test_agent.py`).
- **Timeout cancellation:** `asyncio.wait_for` cancels `consume()` after `timeout_s`; `finally` still closes the browser and writes the footer.
- **No threads/worker pools** in application code; concurrency is limited to the Playwright driver process, Chromium processes, and HTTP calls to Ollama.
- **Observed model behaviour:** qwen3:4b streams many empty-content thinking chunks before each tool call or final answer (probe experiment); they are not logged or counted.

## 22. Failure taxonomy (source → detection → outcome)

| Failure | Where detected | State stored | Exit | Evidence |
|---|---|---|---|---|
| Missing task and no `--scenario`, or empty scenario file | `resolve_task` → `parser.error` (`src/cli.py:34-42, 69-72`) | argparse usage error | 2 | Code path (argparse convention); *inference* |
| Invalid numeric env var (e.g. `AGENT_TIMEOUT_S=abc`) | `Settings.from_env` (`src/config.py:47-54`) called from `main` outside `try` | uncaught `ValueError` | process error | *Inference from code path; not exercised* |
| Browser launch or agent setup failure | outer `except` (`src/agent.py:213-214`) | `error = "<Type>: <msg>"` | 2 | Code path |
| Run timeout | `asyncio.wait_for` (`src/agent.py:208-210`) | `error = "timeout after Ns"` | 2 | Run `runs/20261226T085403Z.log` (`--timeout 3`) |
| Graph step limit exceeded | `GraphRecursionError` caught at `src/agent.py:211-212` | `error = "GraphRecursionError: Recursion limit of N reached …"` | 2 | Run `runs/20261226T091644Z.log` (limit 25) |
| Click/fill/select action timeout | respective tool catches `PlaywrightTimeoutError` → returns string (`src/tools.py:125-128, 139-144, 217-220`) | tool result string; model may recover | 0/1 from final verdict | Observed in `runs/20261226T082759Z.log` and gate-report runs |
| Malformed CSS selector (syntax error) | Playwright raises a non-timeout error inside the tool; propagates through `astream` | `error = "Error: Page.click: Unexpected token …"` | 2 | Run `runs/20261226T100537Z.log` (`qwen3:1.7b` trial) |
| No exact RESULT line in final message | `parse_result` → `(None, "")` (`src/agent.py:222`) | `result_line=""`, `passed=None` | 2 (`MISSING`) | Run `runs/20261226T095237Z.log` (`llama3.2:3b` stopped after 1 call) |
| Model's final verdict FAIL | `parse_result` → `(False, "RESULT: FAIL")` | `passed=False` | 1 | Run `runs/20261226T085431Z.log` (false-heading scenario) |
| Early/conditional RESULT text | Final-message-only rule + strict regex (`src/agent.py:185-194, 24`) | ignored | — | Unit tests + `qwen2.5:3b` / `phi4-mini` trials |

## 23. Design rationale and change guide

### 23.1 Rationale traceability

| Design choice | Implementation | Evidence / delta |
|---|---|---|
| Async Playwright started directly (not toolkit helper) | `src/browser.py:27-35` | D-2; helper is synchronous |
| `ClickTool(visible_only=False, playwright_timeout=5000)` | `src/tools.py:48, 231-238` | D-3; `>> visible=1` matched 0 elements; 1 s timeout failed |
| `GetElementsTool` default attributes six names | `src/tools.py:50, 147-170` | D-8, D-15 |
| One tool call per turn | `src/agent.py:66-84` + prompt rule | D-9 |
| Default thinking kept; `--reasoning` flag added | `src/agent.py:87-99`; `src/config.py:16,39` | D-10, D-20 |
| Strict line-anchored RESULT parser, final message only | `src/agent.py:24, 39-45, 185-194` | D-19 |
| Recursion limit 60 | `src/config.py:15` | D-16 |
| Host allowlist | `src/tools.py:53-94, 223-244` | D-12 |

### 23.2 Extending the system

- **Add a browser tool:** subclass `BaseBrowserTool`, define a `BaseModel` input schema, implement `_run` and `_arun`, add the name to `EXPECTED_TOOL_NAMES` / `CUSTOM_TOOL_NAMES` (`src/tools.py:33-43`), append it in `build_tools` (`src/tools.py:247-248`), and add a schema/identity test in `tests/test_tools.py` plus a probe step.
- **Add a scenario:** create `scenarios/<name>.md` with the goal; run `uv run python -m src.cli --scenario scenarios/<name>.md`; record results in a gate report. No code change is needed.
- **Swap model / thinking mode:** `--model NAME` or `OLLAMA_MODEL`; `--reasoning {default,on,off}` or `AGENT_REASONING`. Unit tests do not depend on a model.
- **Edit the prompt:** change `SYSTEM_PROMPT` (`src/prompts.py:3-17`); `tests/test_prompts.py` asserts the required contract sentences.
- **Retire `langchain-community`:** reimplement the 7 upstream tool names inside `src/tools.py`; `build_tools` name check and `EXPECTED_TOOL_NAMES` stay unchanged.

## 24. Verification coverage and detailed-design evidence checklist

**Covered by 41 offline tests:** prompt contract strings (10), middleware behaviour (5), settings/env parsing and immutability (4), CLI helpers/exit codes (5), RESULT parser edge cases (9), tool schemas/names/allowlist (8).

**Not covered by automated tests (gaps):**
- `run_task` orchestration itself (`consume`, log writers, timeout/cancel path) has no pytest-level test; verified only through CLI runs and gate reports.
- No pytest integration test drives a real browser or Ollama (`probes/` and scenario runs fill that role).
- Invalid numeric environment values, browser launch failure, and close failure paths are untested.
- No code-coverage measurement configured.

**Detailed-design checklist:**
- [x] Read all `src/` modules at line level (697 lines) and probes (215 lines)
- [x] Traced every branch of `run_task`, `consume`, `parse_result`, `build_tools`, `after_model`, CLI flow
- [x] Cross-checked behaviour against run logs (`085403Z`, `085431Z`, `091644Z`, `100537Z`, `100733Z`, `092131Z`, `101308Z`, `095237Z`)
- [x] Inspected installed dependencies for upstream behaviour (`aget_current_page`, `get_elements` filtering, `ClickTool` timeout handling, `NavigateTool` scheme validation)
- [x] Separated evidence from inference (invalid-env path marked *inference*)
- [x] Documented failure taxonomy, concurrency model, extension points, and coverage gaps
