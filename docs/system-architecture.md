# System Architecture — Ollama + Playwright Local UI Test Agent

- **Date:** 2026-12-26
- **Repository:** `/mnt/d/dev/ollama-playwright-demo`, branch `master`, HEAD `7da352e` (clean tree, pushed to `github.com/jeff-gitcode/ollama-playwright-demo`)
- **Scope:** architecture of the current implementation (source, tests, probes, runtime dependencies, data flow)
- **Method:** `jeff-explore-code-skill` — targeted source reads and symbol scans, execution-flow tracing, git history, tests, and runtime evidence

## 1. Evidence availability

| Evidence source | Status | Notes |
|---|---|---|
| Repository source | Available | `src/` (7 modules, 936 lines), `ui/app.py` (274 lines), `probes/` (2 files, 215 lines), `tests/` (7 files, 47 tests), `scenarios/` (4 files) |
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
| `src/logview.py` | 239 | Parse run logs and verification checks for the Streamlit UI | `parse_run_log`, `ParsedLog`, `LogStep`, `VerificationCheck`, `verification_checks` |
| `ui/app.py` | 274 | Streamlit 1.69.0 journey UI (Run journey / Verify a run / About) | `main`, `run_journey`, `render_parsed` |
| `probes/01_model_check.py` | 85 | Model reply + toy tool call + latency | `get_weather` (24), `main` (36) |
| `probes/02_toolkit_probe.py` | 130 | No-LLM verification of the 9 tools | `_read_product_names` (28), `_wait_for_names` (35), `run` (44) |
| `tests/` (7 files) | 451 | Offline unit tests (including `test_logview.py`) | 47 tests (see §9) |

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
- [x] Checked relevant source and tests — all seven `src` modules read, 47 tests inventoried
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
- **Method:** `jeff-explore-code-skill` — complete line-level reads of all `src/*.py` modules (936 lines), `ui/app.py` (274 lines), probes (215 lines), and the 47 unit tests; cross-checked against run logs and gate reports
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

**Covered by 47 offline tests:** prompt contract strings (10), middleware behaviour (5), settings/env parsing and immutability (4), CLI helpers/exit codes (5), RESULT parser edge cases (9), tool schemas/names/allowlist (8), run-log parsing and checks (6).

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

---

# Part III — User Journeys (deep dive)

- **Date:** 2026-12-26 (revision HEAD `b3c1983`; Part III updated after the Streamlit UI (Part V) and evidence dashboards (Part VI); audit tooling guide in §34.1–34.5)
- **Method:** `jeff-explore-code-skill` (user-journey mode) — README commands (`README.md:39-63`), scenario goals (`scenarios/*.md`), CLI/entry code (`src/cli.py`, `src/agent.py`), gate reports (`docs/gate-report-g3.md`, `-g4.md`, `-g5.md`), and run logs (`runs/*.log`)
- **Definition:** a user journey here is an actor-level path through documented entry points, the artefacts produced, the signals that tell the user it worked, and the recovery paths when it did not. Statements cite repository evidence; unexercised steps are marked *inference*.

## 25. Actors and journey map

| Actor | Goal | Main touchpoints |
|---|---|---|
| A1 Test engineer / developer | Run one natural-language UI check and trust its verdict | `README.md:39-63` (CLI), README “Web UI (Streamlit)” section, `src/cli.py`, `ui/app.py`, `src/logview.py`, `runs/*.log` |
| A2 Test author | Add or tighten a scenario goal | `scenarios/*.md`, `docs/gate-report-g5.md` |
| A3 Maintainer | Extend tools, prompt, or tests without breaking scenarios | `src/tools.py`, `src/prompts.py`, `tests/`, `probes/` |
| A4 CI operator (optional, not implemented) | Run checks headless in automation | `--headless`, README G-6 “Not started” (`README.md:30`) |

```mermaid
flowchart TD
    A["Clone repository"] --> B["uv sync (README L42)"]
    B --> C["ollama pull qwen3:4b (README L43)"]
    C --> D["Run health probes (README L46-47)"]
    D --> E["Choose a scenario in scenarios/*.md"]
    E --> F["CLI: uv run python -m src.cli --scenario FILE (README L50-52)"]
    E --> U["Optional UI: uv run streamlit run ui/app.py"]
    U --> F
    F --> G["runs/UTC-timestamp.log plus streamed stdout"]
    G --> H{"Exit code"}
    G --> V["UI Verify tab: pick runs/*.log (ui/app.py)"]
    V --> I["Spot-check log evidence"]
    H -->|0 PASS| I
    H -->|1 FAIL| J["Read log, tighten scenario or prompt, rerun"]
    H -->|2 timeout or error or MISSING| K["Read log footer, adjust timeout, scenario, or model, rerun"]
    I --> L{"3 headed plus 1 headless PASS?"}
    L -->|no| E
    J --> E
    K --> E
    L -->|yes| M["Record result in a gate report"]
```

| Journey | Actor | Trigger / command | Artefact produced | Success signal |
|---|---|---|---|---|
| J1 First-time setup | A1 | `uv sync`, `ollama pull qwen3:4b`, probes, `pytest` (`README.md:42-58`); optional UI `uv run streamlit run ui/app.py` (README Web UI section) | `.venv/`, Ollama model | Probes PASS, 47 tests pass |
| J2 Run a scenario | A1 | `uv run python -m src.cli --scenario scenarios/login_demo.md` (`README.md:50`) or **Run journey** tab in `ui/app.py` | `runs/<UTC>.log`, summary block, UI Latest run panel | Exit 0 + `RESULT: PASS` |
| J3 Diagnose outcome | A1 | Read summary + log footer, or **Verify a run** tab in `ui/app.py` | UI/local verification checks, step table | Exit code and log error understood; recovery chosen |
| J4 Author a scenario | A2 | New `scenarios/<name>.md` | Scenario file (+ optional gate report) | Grounded PASS on the new goal |
| J5 Choose model / speed | A1 | `--model`, `--reasoning`, env vars (`README.md:71-83`); same fields in the UI Run journey tab | Model choice recorded in log header | Suitable speed/reliability trade-off |
| J6 Extend the agent | A3 | Edit `src/tools.py`, `src/prompts.py`, tests, probes | Code + tests + gate report | `pytest`, probes, S1–S3 regression PASS |
| J8 Run and verify via UI | A1 | `uv run streamlit run ui/app.py` → Run journey / Verify a run tabs | `runs/<UTC>.log`, parsed step table, checks | Verdict + 5 verification checks (Part V) |
| J7 Scripted baseline / CI | A4 | Not implemented (Phase 6) | — | — |

## 26. J1 — First-time setup and health check

| Step | User action | Evidence / code path | Signal |
|---|---|---|---|
| 1 | Clone the repository, enter the project directory | `README.md:1-9` | Working copy |
| 2 | `uv sync` | `README.md:42`; `.python-version` pins 3.14; `pyproject.toml` pins dependencies | `.venv` created, imports available |
| 3 | `ollama pull qwen3:4b` | `README.md:43`; model registered in Ollama | 2.5 GB model listed |
| 4 | `uv run python probes/01_model_check.py` | `probes/01_model_check.py`; `ChatOllama` chat + toy tool call | `RESULT: chat=PASS tool_call=PASS` |
| 5 | `uv run python probes/02_toolkit_probe.py` | `probes/02_toolkit_probe.py:44-111` (opens Chromium, 9 tools, login, sort, close) | `PROBE RESULT: PASS`, 0 orphan processes |
| 6 | `uv run pytest -q` | `tests/` (47 tests) | `47 passed` |
| 7 | Optional environment checks | `README.md:32-37` (WSLg `DISPLAY=:0`, Chromium v1260, Ollama at `:11434`) | Prerequisites met |
| 8 | Optional UI launch | `uv run streamlit run ui/app.py` (localhost:8501) or `uv run python ui/gradio_app.py` (localhost:7860); Streamlit 1.69.0 / Gradio 6.34.0 dev dependencies | UI serves HTTP 200; Streamlit `/_stcore/health` → ok |

**Failure branches and recovery:**

- **Ollama unreachable** — `ChatOllama` connection error during probe 01 or a run (*inference* from code path; not in run logs) → start Ollama, re-run probe 01.
- **Chromium not installed** — `open_browser` raises (`src/browser.py:29-34`); probe prints traceback and `PROBE RESULT: FAIL` (`probes/02_toolkit_probe.py:114-121`) → install matching Chromium via Playwright.
- **Probe 02 fails on selectors or ordering** — assert failure in probe (`probes/02_toolkit_probe.py:44-111`) → inspect the printed `[tool_result]` lines; the probe is LLM-free, so failures are environmental.
- **Tests fail after an edit** — `pytest` points at the broken unit (see §24 coverage map).

## 27. J2 — Primary journey: run a prepared scenario

Command: `uv run python -m src.cli --scenario scenarios/login_demo.md` (`README.md:50`), optionally `--headless`, `--timeout`, `--model`, `--reasoning` (`README.md:82-83`).

**UI path (optional):** `uv run streamlit run ui/app.py` → **Run journey** tab. The form selects the scenario, model, headless, timeout, and reasoning mode, then runs the same CLI command as a subprocess and streams its output into the page. On completion the **Latest run** panel shows the verdict, the five verification checks, the step table, and the raw log (Part V §46). A second dashboard with the same capabilities is `ui/gradio_app.py` (Gradio, `:7860`, Part VI §51). The run also writes `runs/<ts>-trace.zip` and, on failure, `runs/<ts>-fail.png`. UI smoke evidence is in Part V §47.

| # | User-visible step | System behaviour (evidence) |
|---|---|---|
| 1 | Command starts | `src/cli.py:66-75`: parse args → `resolve_task` reads scenario (`cli.py:34-39`) → `Settings.from_env()` + flag overrides (`cli.py:45-56`) → `asyncio.run(run_task(...))` |
| 2 | Log header appears on stdout | `src/agent.py:114-119, 152-159`: `runs/<UTC>.log` opened; `# task`, `# model`, `# started_at_utc` lines printed with `[+SS.Ss]` prefix |
| 3 | A Chromium window opens (headed) or not (headless) | `src/agent.py:162` → `src/browser.py:27-35`; `open_browser(headless)` starts Playwright and launches Chromium |
| 4 | Long pause before the first action | `qwen3:4b` thinking (observed: 48.1 s to first `navigate_browser` in `docs/gate-report-g3.md:17`; up to 127 s in another run, §24) |
| 5 | Page navigates, inputs fill, button clicks visibly | Tools are built (`src/agent.py:163`, `src/tools.py:223-255`) and called one at a time by the middleware (`src/agent.py:66-84`); each line is logged as `[tool_call]` / `[tool_result]` |
| 6 | Final answer line appears | Last assistant message without tool calls is parsed (`src/agent.py:185-194, 222`, `parse_result` at `39-45`) |
| 7 | Browser closes, summary prints, process exits | `finally: close_browser` (`src/agent.py:215-217`); footer `# duration_s`, `# tool_calls`, `# result`; `=== SUMMARY ===` block (`src/cli.py:76-83`); exit 0 PASS / 1 FAIL / 2 error |

**Perceived timeline of the documented S1 pass** (`docs/gate-report-g3.md:15-25`, log `runs/20261226T083235Z.log`):

| Elapsed | What the user sees |
|---|---|
| +48.1 s | `navigate_browser https://www.saucedemo.com/` → status 200 |
| +60.5 s | `get_elements input` → `user-name`, `password`, `login-button` |
| +70.5 s | `extract_text` → demo account text on the page |
| +82.1 s | `fill_element #user-name` → Filled |
| +88.5 s | `fill_element #password` → Filled |
| +97.0 s | `click_element #login-button` → Clicked |
| +139.2 s | `current_webpage` → `…/inventory.html` |
| +142.2 s | assistant: `RESULT: PASS` |
| +143.4 s | `# duration_s: 143.4`, `# tool_calls: 7`, exit 0 |

**Expected durations and outcomes for prepared scenarios** (`docs/gate-report-g4.md:9-14`, `docs/gate-report-g5.md:9-13`, `README.md:124-132`):

| Scenario | Mode | Duration | Tool calls | Verdict |
|---|---|---|---|---|
| S1 `login_demo` | headed | 143.4–207.4 s | 7 | PASS |
| S1 `login_demo` | headless | 264.3 s | 7 | PASS |
| S2 `sort_order` | headed | 477.3 s | 14 | PASS |
| S3 `cart_count` | headed | 303.0 s | 11 | PASS |
| Any scenario | any | 600 s (default) | — | timeout → exit 2 |

**Trust step in the journey:** after exit 0 the user is expected to spot-check the log evidence, because an earlier S3 run printed `RESULT: PASS` without ever opening the cart page (`docs/gate-report-g5.md:21`). The passing S3 log shows the cart page with `$29.99` and `$9.99` (`docs/gate-report-g5.md:12`).

## 28. J3 — Diagnose outcomes and recovery journeys

| What the user sees | Exit | Likely meaning | Recovery (evidence) |
|---|---|---|---|
| Summary `result: RESULT: PASS` | 0 | Verdict line found and PASS | Spot-check log evidence; repeat 3 headed + 1 headless before trusting (`README.md:146-147`, `docs/gate-report-g4.md:9-14`) |
| Summary `result: RESULT: FAIL` | 1 | Verdict line found and FAIL | Read log: real defect or wrong turn. Example: model typed `standard` from memory → login stayed on page (`docs/gate-report-g4.md:20-28`) → tighten scenario/prompt, rerun |
| `error: timeout after Ns`, `# result: MISSING` | 2 | Timeout fired, verdict never reached | Raise `--timeout`, trim the goal, check GPU/VRAM (`README.md:148-150`); observed at `--timeout 3` (`docs/gate-report-g4.md:38`) |
| `error: GraphRecursionError: Recursion limit of N reached` | 2 | Too many graph steps / model loop | Simplify goal, raise `AGENT_RECURSION_LIMIT` (default 60, `src/config.py:15`); observed at limit 25 (`docs/gate-report-g5.md:19`) |
| `result: MISSING` with no timeout | 2 | Final assistant message lacked an exact RESULT line | Use the default model; check the log's last assistant text; observed with a 3B model that stopped after one tool call (`runs/20261226T095237Z.log`) |
| `error: Error: Page.click: Unexpected token…` | 2 | Malformed CSS selector raised by Playwright | Re-run with the default model; observed in a `qwen3:1.7b` trial (`runs/20261226T100537Z.log`) |
| `[tool_result] … Unable to click/fill/select …` | 0/1 | Tool-level timeout returned as a string (not a crash) | Model can retry; check whether the selector matched the observed markup (`src/tools.py:125-128, 139-144, 217-220`) |
| Run finished but a Chromium process lingers | — | Should not happen | Check `ps -eo args \| grep -E '[c]hrome-linux64\|[p]laywright/driver' \| wc -l` → expected 0 (`docs/gate-report-g4.md:45`) |

**Diagnosis checklist for the user:** open the newest log (`runs/` sorted by name/time), read the `# task`, `# model`, `# error` and `# result` lines, then the `[tool_call]`/`[tool_result]` pairs, and confirm the verdict with the tool outputs that justify it. The log lines carry `[+SS.Ss]` elapsed timestamps (`src/agent.py:129-130`), so the slow step is identifiable.

**UI shortcut:** the **Verify a run** tab applies `src/logview.py::verification_checks` to any selected log and renders the step table. It flags a missing RESULT line, a recorded error, tool-call count mismatches, and steps without results (Part V §46).

## 29. J4 — Author or tune a scenario

| Step | Action | Evidence |
|---|---|---|
| 1 | Create `scenarios/<name>.md` containing a plain-language goal | `scenarios/login_demo.md`, `sort_order.md`, `cart_count.md` |
| 2 | End with the verdict instruction: “Report RESULT: PASS or RESULT: FAIL.” | All three active scenarios; parser contract (§20) |
| 3 | Do not write credentials in the scenario | Demo account is read from the page (`README.md:155-156`); `rg 'secret_sauce\|standard_user' scenarios/` → none |
| 4 | Keep the goal to roughly 6–7 tool calls | S4 exclusion: checkout needs ≈10–15 calls vs S2 14 calls = 477 s, S3 11 calls = 303 s (`docs/gate-report-g5.md:49-53`) |
| 5 | If the goal requires visiting another page, name the semantic target (for example “the shopping-cart link with data-test shopping-cart-link”) | S3 needed this hint after the agent clicked the burger menu and hit a 404 on `/cart` (`docs/gate-report-g5.md:22`) |
| 6 | Run headed first | `README.md:49-52` |
| 7 | Inspect the log, then run `--headless` | `README.md:49, 61-63`; S1 headless evidence `docs/gate-report-g4.md:14` |
| 8 | Record result in a gate report | `docs/gate-report-g3.md`, `-g4.md`, `-g5.md` |

**Tuning loop (evidence from S2/S3):** guessed selector/value → prompt rule or tool-default change → rerun. Examples: `select_option value "name-asc"` guessed → option-value rule (`docs/gate-report-g5.md:19`); ungrounded cart PASS → link-inspection and observed-evidence rules (`docs/gate-report-g5.md:21`).

## 30. J5 — Choose model and speed mode

```mermaid
flowchart TD
    A["Need a UI check"] --> B{"Short, simple scenario?"}
    B -->|yes| C["Default qwen3:4b, or --model qwen2.5:7b for speed"]
    B -->|no| D["Use qwen3:4b default and keep the goal to about 6 steps"]
    C --> E["Run headed and inspect the log"]
    D --> E
    E --> F{"Verdict supported by log evidence?"}
    F -->|no| G["Tighten scenario or prompt, or switch back to qwen3:4b"]
    F -->|yes| H{"3 headed plus 1 headless PASS?"}
    H -->|no| E
    H -->|yes| I["Trusted exploratory check, still not a release gate"]
    G --> E
```

| Decision | Options | Evidence |
|---|---|---|
| Model | default `qwen3:4b`; fast opt-in `--model qwen2.5:7b` for simple scenarios only | `README.md:121-132`; `qwen2.5:7b` S1 56 s but S2 failed (`docs/gate-report-g5.md:26-45`) |
| Thinking mode | keep default; avoid `--reasoning off` (slower, leaks reasoning) | `README.md:128`; `src/agent.py:87-99` |
| Headed vs headless | headed while developing/debugging; headless for CI-style runs | S1 headed 143–207 s vs headless 264 s (`docs/gate-report-g4.md:11-14`) |
| Timeout | default 600 s; lower for quick probes or raise for slow scenarios | `src/config.py:13`; timeout evidence `docs/gate-report-g4.md:38` |
| GPU pressure | default `num_ctx` 8192, lower to 4096 if another GPU consumer appears | `README.md:148-150`; `src/config.py:11` |
| Host restriction | set `AGENT_ALLOWED_HOSTS` for anything beyond the demo | `README.md:79`; allowlist proof `docs/gate-report-g4.md:47-58` |

## 31. J6 — Maintainer journey: extend the system safely

| Change | Steps | Verification |
|---|---|---|
| New tool | Subclass `BaseBrowserTool`, define input schema, implement `_run` and `_arun`, add name to `EXPECTED_TOOL_NAMES`, append in `build_tools` (`src/tools.py:33-43, 223-255`), add schema/identity test | `tests/test_tools.py`; add a probe step in `probes/02_toolkit_probe.py`; run probe + scenarios |
| Prompt rule | Edit `SYSTEM_PROMPT` (`src/prompts.py:3-17`) | `tests/test_prompts.py` (10 substring tests); rerun S1–S3 |
| Model default | Change `DEFAULT_MODEL` (`src/config.py:8`) or override `OLLAMA_MODEL` | `tests/test_config.py`; re-measure S1 duration and VRAM |
| Retire `langchain-community` | Reimplement the 7 upstream tool names in `src/tools.py`; `build_tools` name check stays | `tests/test_tools.py`; probe 02; scenario runs |
| Docs | Update `README.md`, this file, and a gate report | Re-run the Mermaid validation and local-reference checks used for this document |

## 32. J7 — Optional future journey: scripted baseline and CI (not implemented)

`README.md:30` lists G-6 as “Not started (optional)”, and `README.md:138-140` bars the agent from release gates. The remaining planned journey (`docs/implementation-plan.md` Phase 6) is: write a ~15-line scripted Playwright login test, record the agent-vs-script timing trade-off, and only after 3 consecutive headless passes wrap S1 in CI. None of these steps exist in code yet — this section is a plan, not current behaviour.

## 33. Pain points and opportunities observed on the journeys

| Pain point | Evidence | Journey impact | Opportunity |
|---|---|---|---|
| Long wait before first action (48–127 s) | `docs/gate-report-g3.md:17`; run `runs/20261226T095340Z.log` (+127.2 s) | User watches an idle terminal | Accept for qwen3:4b; use `qwen2.5:7b` for simple goals; more model benchmarking |
| S2 takes 477 s and S3 303 s | `docs/gate-report-g5.md:11-12` | Near the 600 s timeout, slow feedback | Split goals into smaller checks; trimmed prompts |
| Model can report ungrounded PASS | `docs/gate-report-g5.md:21` (S3 pass without cart page) | User must manually verify each verdict | Evidence-check step in the workflow; future verdict validation |
| Verdict rationale often omitted | `README.md:153-154` | Harder to see why it judged PASS | Prompt already asks for one sentence; parser does not require it |
| Headless is slower than headed (264 s vs 143–207 s) | `docs/gate-report-g4.md:11-14` | CI-style runs take longer | Profile per-step timing in logs |
| Thinking text is not logged (empty chunks) | §18.3; probe observation | User sees pauses without explanation | Expose `reasoning_content` if the model runtime provides it |
| Scenario hints sometimes needed (S3 cart link) | `docs/gate-report-g5.md:22` | Trade-off between declarative goals and reliability | Keep hints semantic (data-test/text), not positional selectors |
| Exit 2 covers timeout, error, and MISSING | `src/cli.py:59-63` | User must read the summary/log to distinguish | Parse `error:` line in summary already printed |
| Thin VRAM margin (~440–490 MiB free) | `README.md:148-150` | Another GPU consumer can trigger CPU spill | Lower `AGENT_NUM_CTX`; stop other GPU workloads |
| No CI or scripted baseline yet | `README.md:30` | The journey stays local and manual | Phase 6 (optional) |

## 34. User-journey evidence checklist (jeff-explore-code-skill)

- [x] Traced the primary journey from README commands through CLI, agent, tools, browser, log, and exit code (`README.md:39-63`, `src/cli.py:66-83`, `src/agent.py:112-238`)
- [x] Mapped every documented command to its code path and artefact
- [x] Grounded timings and outcomes in gate reports and run logs (`docs/gate-report-g3.md:15-25`, `-g4.md:9-14`, `-g5.md:9-24`)
- [x] Documented failure and recovery branches with evidence; unexercised paths marked *inference*
- [x] Used a Mermaid flowchart for the journey map and the model-choice journey (both validated with Mermaid CLI)
- [x] Identified pain points and opportunities directly from observed evidence
- [x] Preserved existing document sections (architecture §1–§13, detailed design §14–§24) and appended only
- [x] Updated for the Streamlit UI path (J2/J3/J8; Part V §45–48) and its verification evidence
- [x] Added the audit/tracking guide for the evidence stack (§34.1–34.5) and cross-linked Part VI


## 34.1 Tracking and auditing the journey — when to use which tool

The Part III journeys produce evidence at different moments. Use this guide to pick the right surface to **track** a journey while it runs or **audit** it afterwards.

| Moment / question | Tool or component | Command / location | What it proves |
|---|---|---|---|
| Watch the journey live (text) | CLI streamed stdout + `[+SS.Ss]` log lines | `uv run python -m src.cli --scenario …` → `runs/<ts>.log` (`src/agent.py:152-229`) | Sequence, timings, tool arguments and results as they happen |
| Watch the journey live (dashboard) | **Streamlit — Run journey** (`ui/app.py`) or **Gradio — Run journey** (`ui/gradio_app.py`) | `uv run streamlit run ui/app.py` → `http://localhost:8501`; `uv run python ui/gradio_app.py` → `http://127.0.0.1:7860` | Live log, step table, exit code, verdict and the five consistency checks |
| Watch the browser act live | Headed Chromium via WSLg (default) | omit `--headless` (`src/browser.py`) | Visual confirmation of every browser action |
| Did the run pass and is the log consistent? | **Verify a run** tabs (Streamlit / Gradio) or `src/logview.py::verification_checks` | pick `runs/*.log`; `uv run pytest -q tests/test_logview.py` | RESULT line present, no run error, tool-call count matches footer, every step has a result |
| What exactly did the page show at each step? | **Playwright trace** + failure screenshot | `runs/<ts>-trace.zip`, `runs/<ts>-fail.png`; `uv run python -m playwright show-trace runs/<ts>-trace.zip`; rendered in Streamlit | DOM snapshots, screenshots, action timeline, network; pixel proof of failures |
| Need a moving record of the browser session | **Browser video** (`--video` / `AGENT_VIDEO=true`) | `runs/<ts>-video/` (`src/browser.py`) | Recorded replay per page |
| Shareable per-run report with attachments | **Allure 3** | `uv run python scripts/export_allure.py --runs-dir runs --out allure-results --clean`; `npx --yes allure@3.34.1 generate allure-results -o allure-report --clean`; `npx --yes allure@3.34.1 open allure-report` | One result per run, tool-call steps, attachments (log, trace, screenshot), labels and history (`historyId` = goal) |
| Trends and audit across many runs | **Grafana** dashboard *UI Journey Evidence* (Prometheus) | `uv run python scripts/metrics_exporter.py --host 0.0.0.0 --port 8100`; `docker compose -f deploy/grafana/docker-compose.yml up -d`; `http://localhost:3300` | pass/fail/missing counts, latest duration and tool calls per scenario, tool usage totals |
| Why did the model choose that action? | **Arize Phoenix** (optional extra) | `uv sync --extra observability`; `PHOENIX_WORKING_DIR=/tmp/phoenix-data uv run --extra observability phoenix serve` → `:6006`; set `PHOENIX_COLLECTOR_ENDPOINT=http://127.0.0.1:6006/v1/traces`; run the CLI | LLM and tool spans, prompts, timings |
| Automated regression checks | `pytest` (53 tests) + probes 01/02 | `uv run pytest -q`; `uv run python probes/01_model_check.py`; `uv run python probes/02_toolkit_probe.py --headless` | Unit logic (parser, middleware, allowlist, exporters, metrics, telemetry) plus model and 9-tool probes |

### Choosing the right surface quickly

```mermaid
flowchart TD
    Q["Need to track or audit a journey"] --> Q1{"Is the run happening now?"}
    Q1 -->|yes| Q2{"Need text or the browser view?"}
    Q2 -->|text and verdict| U1["Streamlit ui/app.py or Gradio ui/gradio_app.py Run journey"]
    Q2 -->|visual browser| U2["Headed Chromium via WSLg (headless=False default)"]
    Q1 -->|no, it finished| Q3{"What question are you answering?"}
    Q3 -->|"Did it pass and is the log consistent?"| V1["Verify a run tab in Streamlit or Gradio"]
    Q3 -->|"What did the page show at each step?"| V2["Fail screenshot plus Playwright trace viewer"]
    Q3 -->|"Need a shareable per-run report?"| V3["Allure 3 export, generate, open"]
    Q3 -->|"Trends, durations, tool usage across runs?"| V4["Grafana UI Journey Evidence via Prometheus exporter"]
    Q3 -->|"Why did the model choose this action?"| V5["Arize Phoenix traces on port 6006 (optional extra)"]
```

**Default flow:** run via the CLI or Streamlit/Gradio → check the exit code and the Verify-tab checks → on failure open the screenshot and trace → use Allure for shareable reports, Grafana for trends, and Phoenix for model-behaviour questions.

## 34.2 When to use each surface per journey

| Journey | Track while running | Audit after the run | Notes |
|---|---|---|---|
| J1 First-time setup | — | `pytest` (53 tests), probes 01/02, start of Streamlit/Gradio | No scenario evidence exists yet |
| J2 Run a scenario | CLI stdout, Streamlit **Run journey**, Gradio **Run journey**, headed browser | Exit code → **Verify** tab checks → log footer `# trace` / `# screenshot` / `# result` | Use Allure when the run must be shared as a report |
| J3 Diagnose FAIL or timeout | Streamlit/Gradio live log | `runs/<ts>-fail.png` + `show-trace` on the trace zip, Verify tab checks, `# error` line, Phoenix spans if the model reasoning is suspect | Trace answers DOM/network questions; Grafana only shows counts and timings |
| J4 Author or tune a scenario | Run journey tab after editing the goal | Verify tab; compare durations in Grafana; Allure history for repeated goals (`historyId` = goal) | — |
| J5 Choose model or speed | Live `[+SS.Ss]` timings in the log | Grafana `journey_last_duration_seconds` / `journey_last_tool_calls`; Phoenix span timings | Switch via `--model` and `--reasoning` |
| J6 Maintain or extend | `pytest` + probes | Full S1–S3 regression → traces + Verify tabs → Grafana refresh → optional Allure regeneration | — |
| J7 Scripted baseline / CI (not implemented) | — | No automation wired yet; planned: headless runs + logs/traces as CI artifacts (`README.md` G-6) | Proposed only |
| J8 UI run and verify | Streamlit (primary), Gradio (second dashboard) | Both verify the same `runs/*.log` through `src/logview.py` | — |

## 34.3 Evidence retention and what is (not) in git

| Artefact | Produced by | Location | Tracked in git? |
|---|---|---|---|
| Run log | `run_task` | `runs/<timestamp>.log` | No (`runs/` ignored) |
| Playwright trace | tracing (default on) | `runs/<ts>-trace.zip` | No |
| Failure screenshot | captured on non-PASS finalisation | `runs/<ts>-fail.png` | No |
| Browser video | `--video` / `AGENT_VIDEO=true` | `runs/<ts>-video/` | No |
| Allure results / report | `scripts/export_allure.py` + `allure generate` | `allure-results/`, `allure-report/` | No (gitignored) |
| Grafana / Prometheus data | `scripts/metrics_exporter.py` reads logs live | exporter process + containers | No |
| Phoenix traces | `src/telemetry.py` | Phoenix working dir (`/tmp/phoenix-data`) | No |
| Tests, docs, deployment configs | repository | `tests/`, `docs/`, `deploy/` | Yes |

## 34.4 Audit checklist (copy per review)

- [ ] Confirm the run's exit code and the exact `RESULT:` line.
- [ ] Open `runs/<ts>.log` (or the Verify tab) and confirm the five `verification_checks` pass.
- [ ] On FAIL or timeout: inspect `runs/<ts>-fail.png` and the trace (`show-trace`) before changing prompt or model.
- [ ] For shareable evidence: export Allure (`scripts/export_allure.py`) and regenerate the report.
- [ ] For trends: check Grafana *UI Journey Evidence* (the exporter must be running).
- [ ] For model-behaviour questions: open the Phoenix trace on `:6006` when the observability extra is installed.
- [ ] Re-run the 3-headed + 1-headless rule before trusting a scenario (Part III §27).

## 34.5 Limits of the audit tooling

- Dashboards are local only (Streamlit/Gradio on localhost, Grafana anonymous admin on `:3300`, Phoenix on `:6006`); do not expose them on a network.
- Allure 3 needs Node/npx; Phoenix needs the optional extra and starts slowly (~100 s on `/mnt/d`).
- Grafana needs the Docker containers plus the exporter process; it derives everything live from `runs/*.log` (no long-term database beyond Prometheus retention).
- Traces and screenshots are gitignored, so sharing requires attaching the files or generating an Allure report.
- UI smoke tests were manual Playwright sessions; the automated layer is 53 pytest tests.

---

# Part IV — Test and Verification Tooling Inventory (journey coverage)

- **Date:** 2026-12-26 (revision HEAD `50f6cc7`, includes the Streamlit UI — see Part V)
- **Method:** `jeff-explore-code-skill` — inventory of every test/verification component in the repository, mapped to the user journeys in Part III (J1–J8, including the Streamlit UI path from Part V)
- **Current-tree re-check (post-UI):** `uv run pytest -q` → **47 passed** (6.60 s, 1 `langchain-community` deprecation warning); `probes/01_model_check.py` → `RESULT: chat=PASS tool_call=PASS` (44.7 s); `probes/02_toolkit_probe.py --headless` → `PROBE RESULT: PASS`; Streamlit UI smoke → health ok, Playwright UI checks passed (Part V §47); orphan browser/driver processes → **0**.

## 35. Verification stack at a glance

```mermaid
flowchart TB
    subgraph L1["L1 Offline unit tests - pytest (47)"]
        T1["test_prompts.py - 10"]
        T2["test_result_parser.py - 9"]
        T3["test_tools.py - 8"]
        T4["test_agent.py - 5"]
        T5["test_cli.py - 5"]
        T6["test_config.py - 4"]
        T7["test_logview.py - 6"]
    end
    subgraph L2["L2 Component probes"]
        P1["probes/01_model_check.py<br/>chat + toy tool call"]
        P2["probes/02_toolkit_probe.py<br/>9 tools + saucedemo, no LLM"]
    end
    subgraph L3["L3 Scenario acceptance"]
        S1["S1 scenarios/login_demo.md"]
        S2["S2 scenarios/sort_order.md"]
        S3["S3 scenarios/cart_count.md"]
        S4["S4 scenarios/checkout_total.md<br/>excluded, documented only"]
    end
    subgraph L4["L4 Evidence and gates"]
        LOG["runs/*.log - 23 local logs, gitignored"]
        GATE["docs/gate-report-g1-g2.md to gate-report-g5.md"]
        ARCH["docs/system-architecture.md<br/>architecture, detailed design, journeys"]
    end
    L1 --> L2
    L2 --> L3
    L3 --> LOG
    LOG --> GATE
    GATE --> ARCH
```

| Layer | Tooling | Runs against | Speed | Automated by pytest? |
|---|---|---|---|---|
| L1 Unit | pytest 9.2.0, pytest-asyncio 1.5.0 (`pyproject.toml:14-24`) | Pure Python, no model/browser | ~8 s (47 tests) | Yes |
| L2 Probe | standalone Python scripts (`probes/`) | Ollama model / real Chromium + saucedemo | 10–45 s | No (manual command) |
| L3 Scenario acceptance | CLI + qwen3:4b + Chromium | Live saucedemo.com | 143–477 s per scenario | No (manual run + gate report) |
| L4 Evidence | `runs/*.log`, gate reports, this document | Run artefacts and docs | — | No (reviewed manually) |

## 36. Automated unit-test tooling (L1)

Runner configuration: `pyproject.toml:21-24` — `testpaths = ["tests"]`, `pythonpath = ["."]`, `asyncio_default_fixture_loop_scope = "function"`. Command: `uv run pytest -q` (`README.md:58`).

| Test file | Tests | What it verifies | Representative evidence |
|---|---|---|---|
| `tests/test_prompts.py` | 10 | Every required sentence/rule in `SYSTEM_PROMPT`: observe-first, explain steps, RESULT line, page-read credentials, tool guidance, selector hygiene, single-tool rule, credential rule, dropdown option rule, required-page/evidence rules | `test_fixed_result_line_contract`, `test_selector_hygiene_guidance` |
| `tests/test_result_parser.py` | 9 | `parse_result` semantics: PASS, FAIL, missing, last-match-wins, markdown wrapping, CRLF/lowercase, substring rejection, conditional-sentence rejection, trailing-rationale rejection | `test_conditional_sentence_is_not_a_result_line` |
| `tests/test_tools.py` | 8 | 9 expected tool names; `FillTool` / `SelectOptionTool` identity and input schemas; `GetElementsTool` enhanced defaults; `is_host_allowed`; `NavigateTool` identity | `test_get_elements_enhanced_defaults`, `test_host_allowlist_helper` |
| `tests/test_agent.py` | 5 | `SingleToolCallMiddleware`: trims multiple tool calls to the first, leaves single call untouched, leaves final answer untouched, empty state; final-message reset assertion | `test_trims_multiple_tool_calls_to_first` |
| `tests/test_cli.py` | 5 | Exit-code mapping 0/1/2; task resolution (scenario file, positional, missing→ValueError); CLI overrides for empty/headless/timeout/model/ reasoning | `test_exit_codes`, `test_make_settings_overrides` |
| `tests/test_config.py` | 4 | Default values, `from_env()` defaults equality, env overrides (all vars), frozen dataclass | `test_from_env_overrides`, `test_settings_is_frozen` |
| `tests/test_logview.py` | 6 | Log parsing and verification checks: timestamped steps/results/assistant, missing RESULT + multiline error, step without result, footer FAIL, legacy unprefixed format | `test_legacy_log_without_timestamps`, `test_verification_checks_all_pass` |

**What L1 cannot prove:** anything requiring a model, a browser, the live site, or the `run_task` orchestration loop (§24, §42).

## 37. Component probe tooling (L2)

| Probe | Command | What it verifies | Success signal | Limitations |
|---|---|---|---|---|
| Model probe `probes/01_model_check.py` | `uv run python probes/01_model_check.py [--reasoning default\|on\|off]` (`README.md:46`; probe lines 36-81) | `ChatOllama` plain reply and a toy tool call (`get_weather`, line 66); latency printed for both | `RESULT: chat=PASS tool_call=PASS` (line 80), exit 0 | Does not verify GPU residency itself (manual `ollama ps`), no real browser tools |
| Browser probe `probes/02_toolkit_probe.py` | `uv run python probes/02_toolkit_probe.py [--headless]` (`README.md:47`; probe lines 114-125) | 9 tools via `build_tools` (line 47); navigate → 200; `get_elements input` names; fill username/password; click login; waits for `.inventory_item_name`; `current_webpage` → inventory; 6 product names; `select_option za` → descending then `az` → ascending (polled ≤5 s); `extract_text` contains `Products`; `extract_hyperlinks`; cleanup in `finally` | `PROBE RESULT: PASS` (line 108), exit 0 | No LLM; depends on live saucedemo and its public demo account (hard-coded at lines 24-25); no negative-path checks |

## 38. Scenario acceptance and gate tooling (L3/L4)

**Runner:** `uv run python -m src.cli --scenario scenarios/<file>.md` (`README.md:50-52`), options `--headless`, `--timeout`, `--model`, `--reasoning`; output = streamed trace + `=== SUMMARY ===` + exit code (`src/cli.py:66-83`); artefact `runs/<UTC>.log` (`src/agent.py:114-119`).

| Scenario | File | Verified result | Log | Gate reference |
|---|---|---|---|---|
| S1 `login_demo` | `scenarios/login_demo.md` | 3 headed PASS (159.7 / 143.4 / 171.3 s) + 1 headless PASS (264.3 s), 7 calls | `runs/…T084029Z`, `…T084329Z`, `…T084608Z`, `…T084921Z` | `docs/gate-report-g4.md:9-14` |
| S1 regression | same | PASS 207.4 s, 7 calls (post-Phase-5 prompt) | `runs/20261226T101308Z.log` | `docs/gate-report-g5.md:13` |
| S2 `sort_order` | `scenarios/sort_order.md` | PASS 477.3 s, 14 calls; option values read, `az` selected, 6 names ascending | `runs/20261226T092131Z.log` | `docs/gate-report-g5.md:11` |
| S3 `cart_count` | `scenarios/cart_count.md` | PASS 303.0 s, 11 calls; cart showed `$29.99` + `$9.99` | `runs/20261226T100733Z.log` | `docs/gate-report-g5.md:12` |
| S4 `checkout_total` | `scenarios/checkout_total.md` | Excluded from agent suite (≈10–15 calls vs 600 s budget) | — | `docs/gate-report-g5.md:49-53` |

**Gate reports as verification artefacts:**

| Gate report | Covers |
|---|---|
| `docs/gate-report-g1-g2.md` | G-1 model probe + GPU residency; G-2 9 tools + probe + cleanup |
| `docs/gate-report-g3.md` | G-3 first S1 PASS, trace timestamps |
| `docs/gate-report-g4.md` | G-4 3 headed + 1 headless; exit codes 0/1/2; timeout/cleanup; allowlist; README |
| `docs/gate-report-g5.md` | G-5 S2/S3 verified PASS; model speed study; S4 exclusion |
| `docs/target-state-spec.md` §7, `docs/implementation-plan.md` §5 | Acceptance criteria / test strategy traceability |

**Exit-code and negative-path checks (evidence):**

| Check | Command / scenario | Observed | Evidence |
|---|---|---|---|
| Exit 0 | headless S1 | `RESULT: PASS` | `docs/gate-report-g4.md:36` |
| Exit 1 | temporary false-heading scenario in `/tmp` | 91.7 s, 4 calls, `RESULT: FAIL` | `docs/gate-report-g4.md:37` |
| Exit 2 (timeout) | `--headless --timeout 3` on S1 | 4.5 s, `timeout after 3s`, `MISSING` | `docs/gate-report-g4.md:38` |
| Exit 2 (recursion) | S2 with limit 25 | `GraphRecursionError` after 9 calls | `docs/gate-report-g5.md:19` |
| Exit 2 (missing RESULT) | model stopped after one tool call | `RESULT: MISSING` | `runs/20261226T095237Z.log` |
| Exit 2 (malformed selector) | `qwen3:1.7b` trial | `Page.click: Unexpected token` | `runs/20261226T100537Z.log` |

## 39. Diagnostics and manual verification commands used

| Concern | Command | Expected | Evidence |
|---|---|---|---|
| GPU residency | `ollama ps` and `nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader` | `100% GPU`, ctx 8192; free ≥300 MiB (~443–492 MiB observed) | `README.md:148-150`; `docs/gate-report-g1-g2.md` |
| Orphan browser/driver | `ps -eo args \| grep -E '[c]hrome-linux64\|[p]laywright/driver' \| wc -l` | `0` before and after runs | `docs/gate-report-g4.md:45`; today → 0 |
| Credentials in code/scenarios | `rg -n 'secret_sauce\|standard_user' src/ scenarios/ tests/` | no matches | today → none |
| Removed article link | search Markdown/text for the removed article link (purged from files in commit `7da352e`) | no matches in working tree | today → none |
| Markdown language | `rg -n '[\p{Han}\p{Hiragana}\p{Katakana}\p{Hangul}]' --glob '*.md'` | no matches | today → none |
| Mermaid rendering | `mmdc -i block.mmd -o block.svg` using `@mermaid-js/mermaid-cli` 12.2.0 + cached Chromium 1260 (`/tmp/mmdcheck`, not a repo dependency) | every block renders non-empty SVG | all 9 blocks in this document pass after Part IV append |
| Local doc references | Python scan of backticked paths against the filesystem | 0 missing | validated for this document |
| Run-log inventory | `ls runs/*.log \| wc -l` | 23 local logs (gitignored) | today → 23 |

## 40. Runtime and dependency components required for verification

| Component | Version / default | Role | Evidence |
|---|---|---|---|
| Python | 3.14.4 via `uv` 0.11.7 | Runtime | `.python-version`; `pyproject.toml:4` (`>=3.11,<3.15`) |
| Core stack | `langchain==1.7.1`, `langchain-community==0.4.2`, `langchain-ollama==1.2.0`, `playwright==1.66.1`, `beautifulsoup4>=4.15.0`, `lxml>=6.2.1` | Agent, tools, browser | `pyproject.toml:5-12` |
| Dev/test stack | `pytest>=9.2.0`, `pytest-asyncio>=1.5.0`, `nest-asyncio>=1.6.0` | L1 tests | `pyproject.toml:14-19` |
| Ollama | 0.21.0 at `http://localhost:11434` | Model serving | `src/config.py:9`; `README.md:37` |
| Default model | `qwen3:4b` (2.5 GB weights, 4.1 GB loaded, 100% GPU, ctx 8192) | Agent brain | `README.md:121-126`; `docs/gate-report-g1-g2.md` |
| Fast/trial models present locally | `qwen2.5:7b` (fast opt-in), `qwen2.5:3b`, `llama3.2:3b`, `phi4-mini`, `qwen3:1.7b` (rejected) | Speed experiments only | `README.md:124-132`; `docs/gate-report-g5.md:26-45` |
| Chromium | v1260 via Playwright 1.66.1 (`~/.cache/ms-playwright`) | Browser runtime | `README.md:34-35` |
| Display | WSLg `DISPLAY=:0` | Headed runs | `README.md:34` |
| Target site | `https://www.saucedemo.com/` | Scenarios and probe | `scenarios/*.md`; `probes/02_toolkit_probe.py:23` |
| Logs | `runs/<UTC>.log` | Per-run evidence | `src/agent.py:114-119`; `.gitignore` |

## 41. Journey-to-verification coverage matrix

| Journey (Part III) | Verification components | Automated today? | Evidence | Coverage gaps |
|---|---|---|---|---|
| J1 First-time setup | `probes/01_model_check.py`, `probes/02_toolkit_probe.py`, `pytest` | Partly (unit tests local; probes manual) | Today: probe 01 PASS, probe 02 PASS, 47 tests pass | No script checks Ollama service / Chromium cache before running; no `uv sync` smoke script |
| J2 Run a prepared scenario | S1–S3 scenarios, exit-code tests, run logs, gate reports; Streamlit **Run journey** tab (`ui/app.py`) | Partly (unit tests for CLI helpers; scenario runs manual; UI smoke manual) | `docs/gate-report-g4.md:9-14`, `docs/gate-report-g5.md:9-13`, Part V §47 | Scenario runs are not in pytest or CI; no automated assertion that scenario PASS is grounded in log evidence |
| J3 Diagnose and recover | `tests/test_cli.py::test_exit_codes`, `tests/test_result_parser.py`, `tests/test_logview.py`; UI **Verify a run** tab; manual timeout/recursion/missing/crash checks | Partly | `docs/gate-report-g4.md:32-45`, `docs/gate-report-g5.md:17-24`, logs `085403Z`, `091644Z`, `095237Z`, `100537Z`, Part V §47 | No pytest test for `run_task` timeout/cleanup or invalid env vars; orphan check manual |
| J4 Author/tune a scenario | `tests/test_prompts.py` (contract), scenario files, gate-report workflow | No (authoring is manual) | `docs/gate-report-g5.md:17-23` (tuning loop) | No scenario linter (goal must request RESULT, no credentials), secret scan manual |
| J5 Choose model/speed | `probes/01_model_check.py --reasoning`, g5 speed table, `tests/test_config.py` | No benchmark harness | `README.md:119-132`, `docs/gate-report-g5.md:26-45` | Speed/VRAM measurements are manual; no regression benchmark |
| J6 Maintain/extend | `pytest` (47), probes, S1–S3 reruns, docs checks | Partly | Today: 47 tests, probes PASS | No CI/pre-commit; Mermaid CLI validation is ad hoc (`/tmp/mmdcheck`, not in repo) |
| J8 UI run and verify (Part V) | `ui/app.py`, `src/logview.py`, `tests/test_logview.py`, Playwright UI smoke | Partly (parser unit-tested; UI smoke manual) | Part V §47 | UI smoke not committed as a pytest test; no start/cancel UI test |
| J7 Scripted baseline / CI | `tests/` only (unit) | No | `README.md:30` (G-6 not started) | Entire Phase 6 unimplemented |

## 42. Verification gaps and recommendations

> **Status update (Part VII):** offline CI (`.github/workflows/verify.yml`), the acceptance pytest layer (`tests/acceptance/test_scenarios.py`), and the in-repo docs/Mermaid check (`scripts/verify.py`) now exist; visual baselines and coverage measurement remain open.

1. **No CI / pre-commit:** all checks are manual commands; add a CI job running `uv run pytest -q` and the two probes (probe 02 with `--headless`) on push.
2. **No pytest-level integration test:** `run_task`, `consume`, log writers, timeout/cancel and cleanup paths are verified only by scripted runs; add a mocked-agent test for timeout/cleanup/exit codes.
3. **No automated scenario evidence check:** a PASS must be justified by observed tool results; today a reviewer reads the log (S3 ungrounded PASS was caught manually, `docs/gate-report-g5.md:21`).
4. **Probe 02 depends on live saucedemo and hard-coded public demo credentials** (`probes/02_toolkit_probe.py:23-25`); acceptable for a practice site, but pin or serve a local fixture for repeatability.
5. **No coverage measurement:** add `pytest-cov` if quantitative coverage is wanted.
6. **No Mermaid/reference check in the repository:** the validation used `@mermaid-js/mermaid-cli` in `/tmp`; a small doc-check script (now `scripts/verify.py`) would make it repeatable.
7. **No invalid-environment tests:** bad numeric env values are an inferred uncaught-`ValueError` path (§15).
8. **`runs/` grows unbounded (23 logs today):** add retention if used regularly.
9. **No license file** and **no benchmark harness** for model choice.

## 43. Verification command cheat-sheet (as re-run on 2026-12-26, current tree)

| Step | Command | Observed result |
|---|---|---|
| Unit tests | `uv run pytest -q` | `47 passed, 1 warning in 6.60s` |
| Log-view tests | `uv run pytest -q tests/test_logview.py` | 6 passed (included in the 47) |
| Model probe | `uv run python probes/01_model_check.py` | `RESULT: chat=PASS tool_call=PASS` (44.7 s) |
| Browser probe | `uv run python probes/02_toolkit_probe.py --headless` | `PROBE RESULT: PASS` (9 tools, `za`/`az` sort) |
| Streamlit UI | `uv run streamlit run ui/app.py` (or `--server.headless true --server.port 8765`) | health ok ≈12 s; Playwright UI smoke passed (Part V §47) |
| Scenario S1 | `uv run python -m src.cli --scenario scenarios/login_demo.md [--headless]` | PASS 143.4–207.4 s headed / 264.3 s headless |
| Scenario S2 | `uv run python -m src.cli --scenario scenarios/sort_order.md` | PASS 477.3 s, 14 calls |
| Scenario S3 | `uv run python -m src.cli --scenario scenarios/cart_count.md` | PASS 303.0 s, 11 calls |
| Orphan check | `ps -eo args \| grep -E '[c]hrome-linux64\|[p]laywright/driver' \| wc -l` | `0` |
| Secrets scan | `rg -n 'secret_sauce\|standard_user' src/ scenarios/ tests/` | none |
| Docs diagrams | `mmdc` on every fenced `mermaid` block | all 17 blocks across README and docs render to SVG |

## 44. Tooling-inventory evidence checklist (jeff-explore-code-skill)

- [x] Located every test/verification entry point: pytest files (47 tests), 2 probes, 4 scenario files, 4 gate reports, run logs, doc checks, Streamlit UI (`ui/app.py`)
- [x] Mapped each component to the user journeys J1–J8 (§41, including the Streamlit UI path from Part V)
- [x] Re-ran L1 (pytest) and L2 (probes 01/02) against the current tree and recorded outputs (§43)
- [x] Cited source, test, doc, and gate-report line references
- [x] Distinguished automated vs manual vs missing verification; marked the inferred invalid-env path
- [x] Noted tooling outside the repo (Ollama models, Chromium cache, `/tmp/mmdcheck` Mermaid CLI, gitignored `runs/`)
- [x] Preserved all existing sections (Part I architecture, Part II detailed design, Part III user journeys)

---

# Part V — Streamlit Journey UI (addendum)

- **Date:** 2026-12-26
- **Scope:** local UI wrapper for running and verifying journeys (Part III J2/J3), added after Parts I–IV
- **Note on earlier counts:** Part I §2/§4 and Part IV were written before this addendum (6 `src/` modules, 41 tests). With this addendum the codebase has 7 `src/` modules (+`src/logview.py`), `ui/app.py`, and 47 tests.

## 45. Components

| Component | Lines | Responsibility | Key symbols |
|---|---|---|---|
| `ui/app.py` | 274 | Streamlit 1.69.0 app: Run journey, Verify a run, About tabs | `main`, `run_journey`, `render_parsed`, `_summary_value`, `scenario_paths`, `recent_logs` |
| `src/logview.py` | 239 | Parse `runs/*.log` (timestamped and legacy formats) and run deterministic verification checks | `parse_run_log`, `ParsedLog`, `LogStep`, `VerificationCheck`, `verification_checks` |
| `tests/test_logview.py` | 112 | Unit tests for parsing, legacy format, missing RESULT/error continuation, missing tool result, footer FAIL | 6 tests (suite total 47) |

```mermaid
flowchart LR
    U["User in browser"] --> UI["ui/app.py (Streamlit 1.69.0)"]
    UI -->|"Run journey button"| P["subprocess: python -m src.cli --scenario ... --model ... --timeout ... --reasoning ..."]
    P --> RUN["src/agent.py::run_task"]
    RUN --> LOG["runs/UTC-timestamp.log"]
    LOG --> LV["src/logview.py::parse_run_log"]
    UI -->|"Verify a run tab: pick log"| LV
    LV --> RP["ui/app.py::render_parsed: verdict, checks, step table, raw log"]
```

## 46. How the UI maps to the user journeys

| Journey (Part III) | CLI path | UI path | Notes |
|---|---|---|---|
| J1 First-time setup | `uv sync`, probes, pytest | `uv run streamlit run ui/app.py` (after setup) | UI requires the same prerequisites; `uv sync` installs Streamlit from the dev group |
| J2 Run a scenario | `uv run python -m src.cli --scenario …` | Run journey tab: scenario select, model, headless, timeout, reasoning → subprocess | Uses the same CLI (`src/cli.py:66-83`), no new execution path; output streams into the page (flush ≥0.25 s) |
| J3 Diagnose/verify | Read `runs/*.log` manually | Verify a run tab / Latest run panel | `parse_run_log` extracts verdict, steps (tool, args, duration, result), errors; `verification_checks` evaluates 5 consistency checks |
| J4–J6 | CLI + tests + gates | CLI + tests + gates (unchanged) | UI does not replace automated verification |

## 47. UI verification evidence

- `uv run pytest -q` → **47 passed** (6 new `tests/test_logview.py` tests: timestamped sample, all checks pass, missing RESULT + multiline error, tool call without result, footer FAIL, legacy unprefixed log).
- Parser sweep: all **24** local `runs/*.log` files parse; footer tool-call counts match parsed step counts for all logs that record a count (the experimental `reasoning=off` log `095340Z` contains leaked model text that mimics log lines; its extra phantom steps are flagged by the “Every tool call has a result” check).
- Streamlit server smoke: `uv run streamlit run ui/app.py --server.headless true --server.port 8765` → `/_stcore/health` returns `ok` in ≈12 s; no server-side errors.
- Playwright UI smoke against the running page:
  - title “UI Journey Tester” visible; tabs “Run journey”, “Verify a run”, “About” present;
  - Verify tab rendered a real PASS log (`RESULT: PASS`, “Verification checks”, “Journey steps”);
  - toggled “Headless browser”, set timeout 10 s, clicked “Run journey” → the page showed `Latest run`, `timeout after 10s`, `MISSING`, and exit code; a new log `runs/20261226T113533Z.log` was produced (`# error: timeout after 10s`, `# result: MISSING`);
  - 0 orphan Chromium/Playwright-driver processes after the UI run.

## 48. Limits and gaps of the UI addendum

- Single-user local tool: while a journey runs, the Streamlit script thread blocks (one run at a time); no queue or cancellation button.
- No authentication/exposure controls; bind it to localhost (default Streamlit behaviour) and do not expose it on a network.
- Verify tab lists logs present on disk when the page reruns; externally created logs appear after a page refresh/rerun.
- UI smoke test was performed manually with Playwright in this session; it is not a pytest test committed to the repo.
- Allure 3 was evaluated but not adopted; the UI uses Streamlit from the Python dev dependency group (`pyproject.toml`).

---

# Part VI — Evidence Dashboards, Reports and LLM Observability (addendum)

- **Date:** 2026-12-26
- **Scope:** additional evidence surfaces added after Part V: Playwright trace/screenshots, Gradio dashboard, Allure 3 export, Grafana/Prometheus metrics, and optional Arize Phoenix tracing.
- **Note on counts:** Part IV lists 47 tests; the suite now has **53 tests** (3 new test files) and `src/` has 10 modules (`+allure_export.py`, `+metrics.py`, `+telemetry.py`).

## 49. Added components

| Component | Lines | Responsibility | Key symbols / config |
|---|---|---|---|
| `src/browser.py` (extended) | — | One instrumented browser context: tracing, video, `active_page` helper | `open_browser(headless, trace_path, video_dir)`, `BrowserSession.context`, `active_page`, `close_browser` saves trace |
| `src/agent.py` (extended) | — | Writes trace/screenshot footers, captures failure screenshot, calls `setup_observability()` | `RunResult.trace_path`, `RunResult.screenshot_path`, `# trace:` / `# screenshot:` log lines |
| `ui/gradio_app.py` | 233 | Second UI dashboard (Gradio 6.34.0): Run journey streaming + Verify a run | `run_journey` generator, `verify_log`, `build_demo`; `:7860` |
| `src/allure_export.py` + `scripts/export_allure.py` | 166 + 40 | Convert `runs/*.log` into Allure 3 results with steps + attachments | `build_result`, `export_run_logs` |
| `src/metrics.py` + `scripts/metrics_exporter.py` | 118 + 64 | Prometheus text metrics from run logs over HTTP | `render_metrics`, `MetricsHandler`; `:8100` |
| `deploy/grafana/` | 27 + 277 | Prometheus + Grafana compose stack, provisioning, dashboard JSON (8 panels) | `docker-compose.yml`, `prometheus.yml`, `dashboards/journeys.json`; Grafana `:3300`, Prometheus `:9190` |
| `src/telemetry.py` | 59 | Optional OpenTelemetry/Phoenix tracing for LangChain | `setup_observability()`; env `PHOENIX_COLLECTOR_ENDPOINT`, `PHOENIX_PROJECT_NAME` |
| `tests/test_allure_export.py`, `test_metrics_exporter.py`, `test_telemetry.py` | 68 + 48 + 8 | Unit tests for the three new modules | 6 new tests (total 53) |

```mermaid
flowchart LR
    RT["src/agent.py::run_task"] --> LOG["runs/UTC.log"]
    RT --> TRACE["runs/UTC-trace.zip"]
    RT --> SHOT["runs/UTC-fail.png"]
    RT -->|"OTel spans, optional"| PHX["Arize Phoenix :6006"]
    LOG --> LV["src/logview.py"]
    TRACE --> LV
    SHOT --> LV
    LV --> ST["Streamlit ui/app.py :8501"]
    LV --> GR["Gradio ui/gradio_app.py :7860"]
    LOG --> AE["src/allure_export.py -> allure-results"]
    AE --> AL["Allure 3 report"]
    LV --> ME["src/metrics.py -> scripts/metrics_exporter.py :8100"]
    ME --> PR["Prometheus :9190"]
    PR --> GF["Grafana :3300 dashboard UI Journey Evidence"]
```

## 50. Playwright trace, failure screenshot, video

- `open_browser(headless, trace_path, video_dir)` creates one context and starts `context.tracing.start(screenshots=True, snapshots=True)` when `trace_path` is set (`src/browser.py`), and optionally `record_video_dir`.
- `run_task` derives `runs/<stamp>-trace.zip` and `runs/<stamp>-video/` from settings (`AGENT_TRACE` default true, `AGENT_VIDEO` default false; CLI `--no-trace`, `--video`).
- In `finally`, if the preliminary verdict is not PASS (FAIL, timeout, missing verdict, error), `active_page(session).screenshot(...)` saves `runs/<stamp>-fail.png` before closing. `close_browser` stops tracing into the zip, closes the context, browser, and driver.
- Footer log lines `# trace: runs/…-trace.zip` and `# screenshot: runs/…-fail.png` are parsed by `src/logview.py` (`ParsedLog.trace_path`, `screenshot_path`).
- Streamlit renders the failure screenshot and offers a trace download/hint; Gradio shows trace/screenshot paths in its status markdown.
- **Verified:** a `--headless --timeout 2` run (`runs/20261226T115507Z.log`) produced `runs/20261226T115507Z-trace.zip` (2,142 B), `runs/20261226T115507Z-fail.png` (4,254 B), footer lines parsed, exit 2, 0 orphan processes. A standalone browser smoke produced a 123 KB trace and 24 KB screenshot.

## 51. Gradio dashboard (second UI)

- `ui/gradio_app.py` — Gradio 6.34.0 `Blocks`: **Run journey** (scenario dropdown, model, headless, timeout, reasoning → `run_journey` generator streams CLI output, parsing partial logs for live step rows) and **Verify a run** (log dropdown → `verify_log` renders status markdown, step table, raw log). Both reuse `src/logview.py` and run the same `src/cli.py` subprocess.
- **Verified:** server `http://127.0.0.1:7860` returned HTTP 200 after 18 s; Playwright smoke: title visible, both tabs present, **Verify** produced “Verification checks”, **Run journey** with headless + timeout 10 s showed “Exit code 2”, `timeout after 10s`, `MISSING`, and checks; port released, 0 orphans.

## 52. Allure 3 report

- `scripts/export_allure.py` calls `src/allure_export.py::export_run_logs`: one Allure result JSON per `runs/*.log` (uuid, stable `historyId` from the goal, `status` passed/failed/broken, start/stop from `# started_at_utc` + `# duration_s`), one step per tool call (name + args, duration, status), labels (`suite=user-journey`, `story=<scenario or custom>`, `result`), parameters (`tool_calls`, `duration_s`), and attachments: the run log, trace zip, and failure screenshot when present (resolved relative to the runs directory's parent).
- **Verified:** exported **26 runs / 30 attachments** to `/tmp/allure-results-journeys`; Allure CLI 3.34.1 generated a **3.4 MB** report (44 files) with exit 0. `allure-results/` and `allure-report/` are gitignored. Allure 3 is the npm package `allure@3.34.1` (Node ≥20; no Java — the installed `allure-commandline` wrapper needs Java and is unused).

## 53. Grafana + Prometheus metrics

- `src/metrics.py::render_metrics` aggregates `runs/*.log` (scenario matched by comparing the task text with `scenarios/*.md`, else `custom`) into:
  `journey_runs_total{result=pass|fail|missing}`, `journey_scenario_runs_total{scenario,result}`, `journey_last_duration_seconds{scenario}`, `journey_last_tool_calls{scenario}`, `journey_last_run_timestamp_seconds{scenario}`, `journey_tool_calls_total{tool}`.
- `scripts/metrics_exporter.py` serves `/metrics` and `/health` (default `0.0.0.0:8100` because 8000 is occupied). `deploy/grafana/docker-compose.yml` runs Prometheus (host `:9190`) and Grafana (`:3300`, anonymous admin) with provisioning for the datasource and dashboard **UI Journey Evidence** (8 panels: total runs, PASS, non-pass, tracked scenarios, last duration, last tool calls, runs by scenario/result, tool usage).
- **Verified:** exporter `/health` → `ok`; metrics include `journey_runs_total{result="pass"} 13`, `fail 3`, `missing 10`; Prometheus target `journey-exporter` is **up** (`host.docker.internal:8100`); Prometheus query returns the same series; Grafana `/api/health` database ok (v13.4.1); `/api/search` returns `UI Journey Evidence` (`journey-evidence`, 8 panels); a Grafana→Prometheus datasource-proxied query returns per-scenario durations (`cart_count 11.2`, `custom 601.9`, `login_demo 3.5`, `sort_order 89.6`).
- Stack is currently running: Grafana <http://localhost:3300>, Prometheus <http://localhost:9190>, exporter `:8100`. Stop with `docker compose -f deploy/grafana/docker-compose.yml down` and kill the exporter PID (`/tmp/metrics_exporter.pid`).

## 54. LLM observability — Arize Phoenix (optional)

- `src/telemetry.py::setup_observability()` returns False unless `PHOENIX_COLLECTOR_ENDPOINT` is set; when set, it registers `phoenix.otel.register(project_name=…, endpoint=…, auto_instrument=False)` and instruments LangChain via `openinference.instrumentation.langchain.LangChainInstrumentor`. Any failure prints a message and never aborts the journey.
- Declared as an optional extra in `pyproject.toml` (`[project.optional-dependencies] observability = [arize-phoenix>=23.3.0, openinference-instrumentation-langchain>=0.1.94]`); installed with `uv sync --extra observability`. `run_task` logs `# observability: phoenix` when active.
- **Verified:** Phoenix 23.3.0 started with `uv run --no-sync phoenix serve` (env `PHOENIX_HOST=127.0.0.1`, `PHOENIX_PORT=6006`; note `serve` accepts no host/port flags) and returned HTTP 200 after 108 s; `setup_observability()` returned True with `PHOENIX_COLLECTOR_ENDPOINT=http://127.0.0.1:6006/v1/traces`; a `ChatOllama` call completed and the Phoenix server logged `POST /v1/traces HTTP/1.1 200` (span export succeeded).
- **Pitfall fixed:** Phoenix installs a `pytest11` plugin (`phoenix.client.pytest._plugin`) that hangs pytest startup in this environment; `pyproject.toml` pytest config now has `addopts = "-p no:phoenix"`, restoring the 53-test suite.
- Phoenix is currently running at <http://localhost:6006> (working dir `/tmp/phoenix-data`).

## 55. Journey and evidence mapping (extends Parts III–IV)

| Journey | New evidence surface | How to use |
|---|---|---|
| J2 Run a scenario | Playwright trace zip, failure screenshot, Gradio Run journey tab | `show-trace runs/<ts>-trace.zip`; `ui/gradio_app.py` Run tab streams the same CLI |
| J3 Verify a run | Streamlit/Gradio verify panels, Allure results, Grafana dashboard | Streamlit image + trace download; Gradio Verify tab; `export_allure.py` → Allure 3; Grafana `UI Journey Evidence` |
| J5 Choose model/speed | Metrics `journey_last_duration_seconds{scenario}`, `journey_last_tool_calls{scenario}`; Phoenix spans show LLM timing | Grafana panels; Phoenix trace UI `:6006` |
| J6 Maintain/extend | 53 unit tests (incl. Allure/metrics/telemetry); trace/screenshot assertions via parser tests | `uv run pytest -q`; Grafana/Phoenix after changes |
| J8 UI run/verify | Streamlit (primary), Gradio (second dashboard) | Both reuse `src/logview.py` and `src/cli.py` |

## 56. Verification summary (current tree)

| Check | Result |
|---|---|
| `uv run pytest -q` | **53 passed**, 1 warning, 5.98 s |
| Trace/screenshot smoke (`--timeout 2 --headless`) | exit 2, trace zip + fail.png written, 0 orphans |
| Gradio dashboard smoke (Playwright) | title + tabs + Verify checks + timeout run exit 2; port freed; 0 orphans |
| Allure export + generate | 26 runs, 30 attachments, 3.4 MB report, exit 0 |
| Prometheus scrape / query | target `up`; `journey_runs_total{result="pass"} 13` etc. |
| Grafana | `/api/health` ok; dashboard `journey-evidence` (8 panels); proxied query returns data |
| Phoenix | HTTP 200 on `:6006`; `setup_observability()` True; `POST /v1/traces` → 200 |
| Mermaid docs | all fenced blocks across README + docs render to SVG via Mermaid CLI 12.2.0 |
| Orphans / secrets | 0 orphan Chromium/driver; no credentials in `src/`/`scenarios/`/`tests/` |

## 57. Limits, ports and gaps

- **Ports:** 3000/9090/8000 were already used by existing containers, so this stack uses Grafana `3300`, Prometheus `9190`, exporter `8100`; exporter must bind `0.0.0.0` for container scraping.
- **Runtime dependencies outside the repo:** Docker (Grafana stack), Node/npx (`allure@3.34.1`), the optional Python extra (Phoenix), and the locally cached Chromium.
- **Slow startup on `/mnt/d`:** Phoenix import/startup ≈100 s; gradio/streamlit first load ≈15–20 s.
- **UI automation smoke tests are manual Playwright sessions**, not committed pytest tests; only `src/logview.py`, `src/allure_export.py`, `src/metrics.py`, and `src/telemetry.py` have unit coverage.
- **No CI** wiring for the dashboards yet; Allure/Grafana/Phoenix are local evidence surfaces.
- **Trace overhead:** tracing is on by default; use `--no-trace` for minimal runs.

---

# Part VII — Acceptance Tests, Verification Script and CI (addendum)

- **Date:** 2026-12-26
- **Scope:** closes the verification gaps listed in Part IV §42: scenario-level pytest integration with Allure, an in-repo one-command verifier, and a GitHub Actions workflow.
- **Note on counts:** the suite now collects **56 tests** — 53 unit tests (default run) + 3 opt-in acceptance tests (S1–S3), deselected by default.

## 58. Acceptance pytest layer

- File: `tests/acceptance/test_scenarios.py` — parametrized over `scenarios/*.md` excluding `checkout_total.md` (S4, excluded for step budget).
- Markers: `acceptance` and `slow`, registered in `pyproject.toml`; default `addopts` excludes both acceptance and E2E (`-m 'not acceptance and not e2e'`), so `uv run pytest -q` stays fast (53 passed, 16 deselected) while `uv run pytest -m acceptance` overrides the `-m` expression and selects the 3 scenarios.
- Each test: `asyncio.run(run_task(goal, settings))` with overrides from `Settings.from_env()` → `headless` defaults to True unless `JOURNEY_ACCEPTANCE_HEADED=1`; `JOURNEY_ACCEPTANCE_MODEL`, `JOURNEY_ACCEPTANCE_TIMEOUT`, `JOURNEY_ACCEPTANCE_RUNS_DIR` override model/timeout/runs dir.
- Allure annotations: `epic="UI journey"`, `feature=<scenario>`, `story`, severity `CRITICAL`, parameters (`model`, `headless`), steps (`Run journey`, `Attach evidence`, `Verify log consistency`); attachments: `run-summary` (TEXT), `run.log` (TEXT), `playwright-trace.zip` (ZIP), `failure-screenshot.png` (PNG when the run failed).
- Assertions: all five `verification_checks` pass (RESULT line, no error, tool calls parsed, count matches footer, every tool call has a result) and `result.passed is True`.
- **Verified:** `uv run pytest -m acceptance -k login_demo -q --alluredir=/tmp/allure-acceptance` → **1 passed, 55 deselected in 223.4 s**; result JSON + 3 text attachments + trace zip + container JSONs written; Allure 3 generated a **4.2 MB** report (exit 0). The run log `runs/20261226T214712Z.log` ends with `RESULT: PASS`, `# duration_s: 216.7`, `# trace: runs/20261226T214712Z-trace.zip`.

## 59. `scripts/verify.py` — one-command verification

| Step | What it runs | Flag to skip |
|---|---|---|
| Unit tests | `python -m pytest -q` (53 passed, 16 deselected) | `--skip-unit` |
| Markdown checks | balanced fences, no CJK characters, every backticked local path exists (excluding gitignored `runs/`) | — (always runs) |
| Mermaid rendering | renders every fenced `mermaid` block with `--mermaid-cmd` (optionally `--puppeteer-config`) | omit `--mermaid-cmd` to skip |
| Browser probe | `probes/02_toolkit_probe.py --headless` | `--skip-browser-probe` |
| Model probe | `probes/01_model_check.py` if Ollama is reachable at `OLLAMA_BASE_URL` (auto-skip otherwise) | `--skip-model-probe` |

- Prints a `=== verify summary ===` table (`[PASS]`/`[FAIL]` per step) and exits non-zero if any executed step failed; `--timeout` caps each subprocess (default 1800 s).
- **Verified locally:** `uv run python scripts/verify.py --skip-model-probe --mermaid-cmd /tmp/mmdcheck/node_modules/.bin/mmdc --puppeteer-config /tmp/mmdcheck/puppeteer-config.json` → `[PASS] unit-tests 16.8s`, `[PASS] markdown 0 problem(s)`, `rendered 19/19 mermaid block(s)`, `[PASS] browser-probe 16.6s`; total **51.8 s**, exit 0.

## 60. GitHub Actions workflow

`.github/workflows/verify.yml` (validated via YAML parse):

| Job | Trigger | Runner | Steps |
|---|---|---|---|
| `offline-verification` | `push`, `pull_request`, `workflow_dispatch` | `ubuntu-latest`, timeout 20 min | checkout → `astral-sh/setup-uv@v5` (Python 3.14, cache) → `uv sync --locked` → `playwright install --with-deps chromium` → `uv run python scripts/verify.py --skip-model-probe` |
| `acceptance-journeys` | gated by repository variable `ENABLE_ACCEPTANCE == 'true'` | `[self-hosted, linux, x64]` (needs GPU + Ollama with `qwen3:4b`), timeout 60 min | checkout → setup-uv → `uv sync --locked` → `uv run pytest -m acceptance --alluredir=allure-results -q` → upload `allure-results` artifact |

- Hosted runners cannot run `qwen3:4b` in reasonable time, which is why journey acceptance is opt-in on a self-hosted runner; the offline job has no GPU/model dependency.
- GitHub Pages is **not enabled** for the repository (API returned 404); Allure HTML publishing remains a manual step (`npx --yes allure@3.34.1 generate/open`).

## 61. Effect on the journey and tooling coverage

| Journey | Before | Now |
|---|---|---|
| J1 First-time setup | probes + pytest | plus `scripts/verify.py` as one-command health check |
| J2 Run scenario | CLI/UI manual | **`uv run pytest -m acceptance`** runs S1–S3 headless with assertions |
| J3 Diagnose | Verify tabs + trace | acceptance failure attaches log/trace/screenshot to Allure automatically |
| J6 Maintain/extend | pytest + probes manual | `verify.py` (unit + docs + mermaid + probe) + GitHub Actions offline CI |
| J8 UI run/verify | Streamlit/Gradio manual | unchanged (UI smoke still manual) |

## 62. Remaining gaps (after this addendum)

- **Visual baseline diff** (recommendation #3) not implemented — screenshots are still failure-only evidence.
- Acceptance S2/S3 were not re-run through the pytest layer during this session (S1 was: 223 s); full `-m acceptance` needs ~15 min on this GPU.
- No code-coverage measurement; UI smoke tests remain manual Playwright sessions; no pytest test drives the browser UI itself.
- The acceptance CI job requires a self-hosted GPU runner and the `ENABLE_ACCEPTANCE` repository variable.
- Mermaid rendering in `verify.py` needs an `mmdc` binary and Puppeteer config supplied by the caller; CI currently runs without the Mermaid step.
- GitHub Pages / static Allure hosting not enabled; Allure CLI still comes from npx (`allure@3.34.1`).

---

# Part VIII — Scripted E2E Journey Layer (addendum)

- **Date:** 2026-12-26
- **Scope:** implements P0–P2 of `docs/user-journey-e2e-plan.md` — deterministic Playwright E2E tests for the application journeys UJ-001…UJ-003, built on `jeff-playwright-e2e-skill` + `jeff-feature-implementation-skill`.
- **Test counts (after the §68 closure):** 69 collected = 53 unit (default run) + 13 scripted E2E (`e2e`) + 3 LLM acceptance (`acceptance`). Default `uv run pytest -q` → **53 passed, 16 deselected**.

## 63. Components added

| Path | Purpose |
|---|---|
| `docs/user-journey-e2e-plan.md` | Combined plan: two journey kinds, gap analysis vs `docs/user-journey-plan.md`, decisions, phases P0–P5, DoD |
| `docs/requirements/journey-requirements.md` | REQ-001…REQ-003 statements |
| `docs/user-journeys/UJ-001-login.md`, `UJ-002-sort-order.md`, `UJ-003-cart-count.md` | Actor, preconditions, step→expected tables, test mapping |
| `docs/acceptance-criteria/UJ-*.md` | Given/When/Then ACs (smoke + regression) |
| `docs/test-matrix/traceability.md` | REQ ↔ journey ↔ AC ↔ test ↔ evidence matrix + CI pipeline levels |
| `tests/e2e/conftest.py` | `base_url` (`https://www.saucedemo.com`), `login_page` and `inventory_page` fixtures |
| `tests/e2e/pages/login_page.py` | `LoginPage`: visible/accessible locators, reads demo credentials from page text (no hardcoded credentials), `locked_out_user`, `submit`, `expect_error` |
| `tests/e2e/pages/inventory_page.py` | `InventoryPage`: 6 products, `sort_by`, sorted-name/price polling, `add_first_products`, `open_cart` |
| `tests/e2e/pages/cart_page.py` | `CartPage`: title, item count, names, prices, `remove_first` |
| `tests/e2e/journeys/test_uj_001_login.py` | 3 tests (1 smoke, 2 regression) |
| `tests/e2e/journeys/test_uj_002_sort_order.py` | 2 tests (1 smoke, 1 regression covering all four sort orders) |
| `tests/e2e/journeys/test_uj_003_cart_count.py` | 2 tests (1 smoke, 1 regression for removal) |

`pyproject.toml`: `pythonpath = [".", "tests/e2e"]`, `base_url = "https://www.saucedemo.com"`, markers `e2e`/`smoke`/`regression`, and `addopts = "-p no:phoenix -m 'not acceptance and not e2e' --tracing=retain-on-failure --screenshot=only-on-failure --output=runs/e2e"`.

## 64. Running the scripted layer

| Command | Tests | Observed |
|---|---|---|
| `uv run pytest -q` | 53 unit (default) | 53 passed, 16 deselected, ~8.6 s |
| `uv run pytest -m "e2e and smoke" -q` | 4 critical happy paths | **4 passed, 65 deselected, 11.55 s** |
| `uv run pytest -m e2e -q` | all 13 scripted journeys | **13 passed, 56 deselected, 18.7–22.7 s** |
| `uv run pytest -m e2e --alluredir=allure-results -q` | scripted + Allure results | same tests, Allure JSON written |

Design rules applied (`jeff-playwright-e2e-skill`): one journey per test, role/placeholder/`data-test` locators, `expect` auto-retrying assertions, no fixed sleeps (bounded state polling for sorted lists), fresh browser context per test, credentials read from page text.

## 65. Evidence and traceability

- `--tracing=retain-on-failure --screenshot=only-on-failure --output=runs/e2e` (gitignored) captures trace/screenshot only for failures; passing runs stay clean (observed: no artefacts after the green runs).
- Allure results via `--alluredir=allure-results`; CI uploads the artifact `e2e-allure-results`.
- `docs/test-matrix/traceability.md` links REQ-001…003 → UJ docs → AC docs → `tests/e2e/journeys/*` → LLM scenario → evidence.
- The LLM-agent layer (`tests/acceptance/test_scenarios.py`, S1–S3) stays exploratory and opt-in; scripted tests own the deterministic gate.

## 66. CI pipeline levels (`.github/workflows/verify.yml`)

| Job | Trigger | Content |
|---|---|---|
| `offline-verification` | push / PR / manual | unit tests + Markdown checks + browser probe (`scripts/verify.py --skip-model-probe`) |
| `e2e-scripted` (new) | push / PR / manual | hosted Ubuntu: Playwright Chromium install → `pytest -m "e2e and smoke"` on PR/push, `pytest -m e2e` on `refs/heads/master` push → upload `allure-results` artifact |
| `acceptance-journeys` | gated `ENABLE_ACCEPTANCE=true` | self-hosted GPU runner + Ollama; `pytest -m acceptance` |

Pre-release cross-browser (`--browser chromium --browser firefox --browser webkit`) is documented in the traceability matrix but not yet enabled in CI.

## 67. Verification evidence and remaining gaps

- Observed after the §68 closure: default unit run 53 passed / 16 deselected; scripted smoke 4 passed; scripted full 13 passed; 0 orphan Chromium processes; `scripts/verify.py` Markdown/Mermaid checks include nested `docs/**/*.md` (21/21 Mermaid blocks).
- Remaining: cross-browser matrix not enabled; S4 checkout journey still excluded; visual baseline diff and coverage measurement open; LLM acceptance still needs the self-hosted GPU runner; GitHub Pages for Allure HTML not enabled.

## 68. Follow-up: closure of the Part VIII open items

| Open item (§67) | Resolution | Evidence |
|---|---|---|
| Cross-browser matrix | CI job `e2e-cross-browser` (manual/tag) installs Chromium + Firefox + WebKit and runs the scripted smoke across all three; locally Chromium + Firefox smoke passed | `uv run pytest -m "e2e and smoke" -q --browser chromium --browser firefox` → 8 passed; WebKit needs `--with-deps` (not installable without sudo locally) |
| S4 checkout journey | Scripted **UJ-004** (REQ-004): `docs/user-journeys/UJ-004-checkout-total.md`, `docs/acceptance-criteria/UJ-004-checkout-total.md`, `tests/e2e/pages/checkout_page.py`, `tests/e2e/journeys/test_uj_004_checkout_total.py` | `Item total == sum(item prices)` and `Total == Item total + Tax` on SauceDemo checkout; empty form shows "First Name is required" |
| Visual baselines | `tests/e2e/visual.py` (Pillow diff, threshold 0.2%, Chromium-only baselines, `UPDATE_BASELINES=1` re-record, diff to `runs/e2e/diff-*.png`), `tests/e2e/journeys/test_visual_baselines.py`, baselines `tests/e2e/baselines/login_page.png` (24 KB) and `cart_two_items.png` (43 KB) | Full scripted E2E run → **13 passed** (after baselines recorded) |
| Coverage | `pytest-cov` 7.1.0 + `scripts/verify.py --coverage` (`--cov=src --cov-report=term-missing --cov-report=xml`), CI uploads `coverage.xml` | **62%** of `src/` (797 statements, 305 missed); `coverage.xml` generated |
| GitHub Pages (Allure HTML) | Pages enabled (`build_type=workflow`, https://jeff-gitcode.github.io/ollama-playwright-demo/); CI job `allure-pages` downloads `e2e-allure-results`, runs `npx --yes allure@3.34.1 generate`, deploys via `actions/deploy-pages` | Workflow run verified after push |
| LLM acceptance S1–S3 via pytest | Ran `uv run pytest -m acceptance` per scenario; added a generic rule never to click bare tag selectors after S3 first failed | S1 207.6 s PASS · S2 457.0 s PASS · S3 373.6 s PASS (after rerun; first S3 run 473 s ended `RESULT: MISSING` because the agent clicked bare `button` and finished with prose) |

**Test counts after closure:** 69 collected = 53 unit (default run) + 13 scripted E2E (`e2e`) + 3 LLM acceptance (`acceptance`); default `uv run pytest -q` → **53 passed, 16 deselected**.

**LLM acceptance results (pytest + Allure):** S1 login 207.6 s, S2 sort_order 457.0 s, S3 cart_count 373.6 s — all `RESULT: PASS` through `uv run pytest -m acceptance -k <scenario> --alluredir=…`. S3 needed one rerun after the bare-tag selector rule was added (`src/prompts.py`). The LLM layer remains exploratory/non-deterministic; the scripted UJ-001…UJ-005 suite is the CI gate.

**Lessons learned across the build:** see `docs/lessons-learned.md`.

## 69. Journey evidence video pipeline

- **Components:** `src/journey_video.py` (recorded UJ-001…UJ-004 journey with pacing, screenshots, trace and video; live Streamlit Run-tab LLM agent recorder with Phoenix endpoint; dwelled tour across 8 surfaces; ffprobe/ffmpeg video verification with duration + distinct-frame checks; summary-dwell padding; Allure payload builder including live-agent and surface steps), `scripts/journey_evidence_video.py` (orchestrator: journey → live agent → Allure re-export → tour → pad to `--min-duration` → verify → Allure generate → overview HTML), `tests/e2e/journeys/test_uj_006_journey_video.py` (regression test: 7 steps PASS, trace/video exist, video verified).
- **Surfaces recorded in the video tour (8):** Streamlit Verify (`:8511`, started by the orchestrator with `PHOENIX_COLLECTOR_ENDPOINT`; `:8501` is occupied by another app), Gradio Verify (`:7860`), Allure 3 local (`:8099`), Grafana *UI Journey Evidence* (`:3300`), Prometheus (`:9190`), Phoenix (`:6006`), GitHub Pages Allure report, GitHub Actions workflow runs.
- **Chapters (≥10 min requirement):** paced scripted journey (~40 s) → live LLM agent run in the Streamlit Run tab (`qwen3:4b`, 332.65 s PASS, 28 periodic screenshots, Phoenix traces exported) → Allure re-export → dwelled tour (30 s per surface) → summary dwell padding only if needed.
- **Verified (2026-12-27, after scroll + subtitles + narration):** combined video **601.52 s**, 1280×720, h264, 10,559,563 bytes, AAC narration (24 kHz mono), `≥600 s` minimum met; 25 burned-in captions (`journey-evidence.srt`/`.vtt`); sampled frames non-blank and distinct; 7/7 journey steps PASS; live agent PASS (217.15 s, auto-scrolling Run tab, 1 s heartbeat, Phoenix opt-in); 8/8 surfaces OK (40 s dwell); Allure result `passed`; served URLs HTTP 200. Root cause of the earlier ~5-min live chapter: 110.7 s Phoenix import + ~125 s model loop.
- **Skill adaptation:** no `jeff-user-journey-video` skill is installed or published; the pipeline applies `jeff-agent-replay-skill` + `jeff-playwright-e2e-skill` recording-verification rules (counts, duration, sampled frames) and the registry's `record-web-journey` concept.
