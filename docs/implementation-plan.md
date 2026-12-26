# Implementation Plan — Local Ollama + Playwright UI Test Agent

- **Date:** 2026-12-26
- **Status:** Ready for human review — no code written, no models pulled
- **Basis:** `PLAN.md` (source plan), `docs/current-state-spec.md`, `docs/target-state-spec.md`, referenced article
- **Method:** jeff-explore-code-skill (evidence → current-state spec → target-state spec → gap → phased plan)

## 1. Evidence base and limitations

| Evidence | Result |
|---|---|
| Repository | 1 pre-existing file (`PLAN.md`, 163 lines); greenfield; no `.git` |
| CodeGraph | MCP tool not exposed; CLI installed but crashes under WSL (`MODULE_NOT_FOUND`) → structural analysis unavailable |
| GitNexus 1.6.12 | CLI runs, but `status` → "Not a git repository" → no index |
| Git history / blame / PR | Unavailable (no repository, no remote) |
| Runtime probes (2026-12-26) | Ollama 0.21.0 running; models `qwen3-embedding:0.6b`, `openbmb/minicpm5-2b`; GPU RTX 4050 6 GiB with 4,090 MiB free; Python 3.14.4 + uv 0.11.7; stack imports verified in throwaway venv (`/tmp/lc-probe`); Chromium 1260 cached; WSLg headed launch verified; saucedemo login + sort + cart + checkout-step-two flows verified headless |
| Installed-package audit | `PlayWrightBrowserToolkit.get_tools()` returns exactly 7 tools; `click_element` takes `selector` only; no fill/select/wait tool; `playwright_timeout` default 1,000 ms; `from_browser` accepts only browser args |
| Article | Fetched 200; extract `/tmp/wx.txt` (18,033 chars) |

**Limitation:** Because the repo contains no source code, this plan's "current state" is the environment, the article baseline, and the verified package/target-site behaviour. Statements marked *verified* come from probes; statements marked *assumed* are validated in the phase named in §8.

## 2. Gap analysis (current → target)

| ID | Current state (evidence) | Target requirement | Gap | Phase |
|---|---|---|---|---|
| G1 | No `.git`, no `.gitignore`; only `PLAN.md` | Versioned, clean repo with ignored runtime artifacts | Create repo, ignore rules | 0 |
| G2 | No project venv or pins; system Python has no deps (verified) | Pinned Python stack (verified importable: langchain 1.7.1, community 0.4.2, ollama 1.2.0, playwright 1.66.1) | Scaffold + pin via uv | 0 |
| G3 | Ollama has no chat model for the agent (verified) | A GPU-resident chat model | Pull `qwen3:4b` (2.5 GB; 8b 5.2 GB exceeds 4,090 MiB free VRAM) | 1 |
| G4 | Model tool-calling quality on 3.14 stack unmeasured (assumed A1/A2) | Reliable multi-step tool calls, full GPU residency | Measure + gate (fallback 8b / disable thinking) | 1 |
| G5 | Toolkit has **no fill/type tool** (verified from `ClickToolInput`) — article §04 step 4 not executable | `fill_element(selector, text)` tool | Implement custom `BaseBrowserTool` | 2 |
| G6 | Toolkit has **no select-option tool** (verified) — sort control is `<select class="product_sort_container">` (verified live) | `select_option(selector, value)` tool | Implement custom tool | 2 |
| G7 | No browser lifecycle, agent runner, prompt, CLI (greenfield) | `src/browser.py`, `src/agent.py`, `src/prompts.py`, `src/cli.py` | Build + first run | 2–3 |
| G8 | No RESULT parsing, timeout, cleanup, allowlist, logging | Fixed contract, 600 s timeout, `finally` close, `runs/` logs | Harden, test, 3-headed + 1-headless gate | 3–4 |
| G9 | No scenarios; `PLAN.md`'s `cart_total` is not feasible on the cart page (no subtotal label — verified) | S1 login, S2 sort_order, S3 cart_count (+S4 stretch) | Author scenarios, run | 3, 5 |
| G10 | No baseline comparison, README, CI decision | Article §05/§07 trade-off documented; optional CI after 3 headless passes | Optional Phase 6 | 6 |

## 3. Affected files and components (all new unless marked)

| Path | Action | Purpose | Phase |
|---|---|---|---|
| `docs/current-state-spec.md`, `docs/target-state-spec.md`, `docs/implementation-plan.md` | created (this cycle) | Reviewable spec → plan | — |
| `PLAN.md` | unchanged | Source plan; deltas recorded in §9 | — |
| `.git/`, `.gitignore` | create | Version control; ignore `.venv/`, `runs/`, `__pycache__/`, `.pytest_cache/`, `*.png`, `trace.zip` | 0 |
| `pyproject.toml`, `uv.lock`, `.python-version` | create | Pinned deps (`requires-python >=3.11,<3.15`) | 0 |
| `src/__init__.py` | create | Package marker | 0 |
| `src/config.py` | create | `Settings` dataclass + env overrides | 0 |
| `src/browser.py` | create | `open_browser`, `close_browser` (async Playwright) | 2 |
| `src/tools.py` | create | 7 upstream tools + `FillTool` (`fill_element`) + `SelectOptionTool` (`select_option`); `build_tools` | 2 |
| `src/prompts.py` | create | `SYSTEM_PROMPT` with observation + RESULT contract | 3 |
| `src/agent.py` | create | `create_agent`, astream loop, log writer, RESULT parser, `RunResult` | 3 |
| `src/cli.py` | create | CLI args, exit codes 0/1/2 | 3 |
| `probes/01_model_check.py` | create | Brain check + GPU residency | 1 |
| `probes/02_toolkit_probe.py` | create | No-LLM probe of 9 tools + login/sort smoke | 2 |
| `scenarios/login_demo.md` | create | S1 | 3 |
| `scenarios/sort_order.md` | create | S2 | 5 |
| `scenarios/cart_count.md` | create | S3 | 5 |
| `scenarios/checkout_total.md` | create (stretch) | S4 | 5 |
| `tests/test_result_parser.py`, `tests/test_prompts.py`, `tests/test_tools.py`, `tests/test_config.py` | create | Offline unit tests | 0, 4 |
| `baseline/login_script.py` | create (optional) | Scripted Playwright comparison | 6 |
| `README.md` | create | Usage, prerequisites, decision gate, limits | 4 |

## 4. Phase roadmap

```mermaid
flowchart LR
    P0["Phase 0<br/>Scaffold"] --> P1["Phase 1<br/>Brain: qwen3:4b"]
    P0 --> P2["Phase 2<br/>Tools + probes"]
    P1 --> G1{"Gate G-1<br/>chat + tool call<br/>GPU-resident"}
    P2 --> G2{"Gate G-2<br/>9 tools green<br/>no orphans"}
    G1 --> P3["Phase 3<br/>Agent + S1 login"]
    G2 --> P3
    P3 --> G3{"Gate G-3<br/>1 headed PASS"}
    G3 --> P4["Phase 4<br/>Contract hardening"]
    P4 --> G4{"Gate G-4<br/>3 headed + 1 headless PASS"}
    G4 --> P5["Phase 5<br/>S2 sort, S3 cart"]
    G4 --> P6["Phase 6 (optional)<br/>baseline + CI"]
    P5 --> G5{"Gate G-5<br/>relation scenarios PASS"}
```

Total estimated effort: Phases 0–4 ≈ 2.5–4 h; Phase 5 ≈ 1–1.5 h; Phase 6 ≈ 1 h (optional). Estimates are for this GPU/CPU, not the article's no-GPU laptop.

---

### Phase 0 — Scaffold (≈10 min)

**Prerequisites:** none.
**Files:** `.gitignore`, `pyproject.toml`, `uv.lock`, `src/__init__.py`, `src/config.py`, `tests/test_config.py`, directory skeleton.

| Task | Action | Done when |
|---|---|---|
| P0-1 | `git init`; write `.gitignore`; create `src/ probes/ scenarios/ tests/ runs/` (`runs/.gitkeep`) | `git status` lists only intended files |
| P0-2 | `uv init --bare`; set `requires-python = ">=3.11,<3.15"`; `uv add "langchain==1.7.1" "langchain-community==0.4.2" "langchain-ollama==1.2.0" "playwright==1.66.1" beautifulsoup4 lxml`; `uv add --dev pytest pytest-asyncio nest-asyncio` | `uv run python -c "import langchain, langchain_community, langchain_ollama, playwright"` succeeds (verified possible on 3.14) |
| P0-3 | `src/config.py`: `Settings` with `model="qwen3:4b"`, `base_url="http://localhost:11434"`, `temperature=0.5`, `num_ctx=8192`, `headless=False`, `timeout_s=600`, `allowed_hosts=()`, `runs_dir="runs"`; env overrides | Unit test asserts defaults and override parsing |
| P0-4 | Browser sanity: `uv run python -m playwright install --dry-run chromium` | Reports existing `~/.cache/ms-playwright/chromium-1260`; no download |
| P0-5 | If `/mnt/d` DrvFs makes the venv slow: `UV_PROJECT_ENVIRONMENT=~/.venvs/ollama-playwright-demo` (decision D6) | Import time acceptable (<5 s) |

**Tests/verification:** `uv run pytest -q` collects and passes `tests/test_config.py`.
**Acceptance:** clean import; pinned lockfile committed.
**Rollback:** delete created files; remove `.venv`; no host-level changes.

---

### Phase 1 — Brain: pull and verify the model (≈10–20 min, download-bound)

**Prerequisites:** Phase 0.
**Files:** `probes/01_model_check.py`.

| Task | Action | Done when |
|---|---|---|
| P1-1 | Zero-download wiring smoke: `ChatOllama(base_url, model="openbmb/minicpm5-2b:latest", temperature=0.5).invoke("hello")` | Prints a reply (proves wiring; says nothing about tool calling) |
| P1-2 | `ollama pull qwen3:4b` | `ollama list` shows qwen3:4b (2.5 GB) |
| P1-3 | `probes/01_model_check.py`: plain chat + a trivial tool-call check (a toy tool via `llm.bind_tools` or a one-tool `create_agent`); record latency | Tool call returned in structured form (not prose) |
| P1-4 | GPU residency: run a generation, then `ollama ps` and `nvidia-smi --query-gpu=memory.free` | `PROCESSOR` shows GPU (100%); free VRAM ≥ 300 MiB |
| P1-5 | If tool calls loop or are malformed: disable qwen3 thinking (D5) and retry P1-3; if VRAM spills: `num_ctx=4096` → retry P1-4 | Gate G-1 passes on a documented configuration |

**Gate G-1:** model answers; tool call is structured; GPU-resident; logging of model/time in probe output.
**Tests:** `uv run python probes/01_model_check.py` exit 0.
**Rollback:** `ollama rm qwen3:4b` (2.5 GB reclaimed); minicpm5-2b/embedding untouched.

---

### Phase 2 — Browser lifecycle, tools, no-LLM probes (≈20–30 min)

**Prerequisites:** Phase 0 (parallel with Phase 1).
**Files:** `src/browser.py`, `src/tools.py`, `probes/02_toolkit_probe.py`, `tests/test_tools.py`.

| Task | Action | Done when |
|---|---|---|
| P2-1 | `src/browser.py`: `open_browser(headless)` starts Playwright via `async_playwright().start()` + `chromium.launch` and returns a `BrowserSession(playwright, browser)`; `close_browser(session)` closes the browser and stops the driver (see delta D-2) | Probe closes browser in `finally`; no orphan Chromium |
| P2-2 | `src/tools.py` — upstream: `PlayWrightBrowserToolkit.from_browser(async_browser=b).get_tools()` (7) | Tool names match verified list |
| P2-3 | `src/tools.py` — `FillTool(BaseBrowserTool)`: `FillToolInput(selector: str, text: str)`; `name="fill_element"`; `_arun` uses `aget_current_page` + `page.fill(selector, text, timeout=5_000)`; returns `Filled '<selector>'` or `Unable to fill '<selector>'`; never echoes `text` | Unit test checks schema; probe performs real fill |
| P2-4 | `src/tools.py` — `SelectOptionTool(BaseBrowserTool)`: `SelectOptionToolInput(selector: str, value: str)`; `name="select_option"`; `page.select_option(selector, value, timeout=5_000)`; returns `Selected '<value>' in '<selector>'` | Probe selects `az` on `.product_sort_container` |
| P2-5 | `build_tools(async_browser) -> list[BaseTool]`: assert 9 unique names. Construct `ClickTool(async_browser=b, visible_only=False, playwright_timeout=5_000)` directly (both defaults failed in Phase 2, see delta D-3) | `len(build_tools(b)) == 9` |
| P2-6 | `probes/02_toolkit_probe.py` (no LLM): list 9 names → navigate saucedemo → expect "status code 200" → `get_elements(input, ["name"])` → `user-name, password, login-button` (verified) → fill both → click login → re-observe (wait for `.inventory_item`/re-read) → `select_option(...,"az")` → names ascending (verified true) → close | Prints PASS summary; process check unchanged |

**Gate G-2:** probe green; 9 tools; `pgrep -f chrome-linux64 | wc -l` equals pre-run baseline.
**Tests:** `uv run python probes/02_toolkit_probe.py`; `uv run pytest -q tests/test_tools.py`.
**Rollback:** delete `src/tools.py`, `src/browser.py`, probe; no external state.

---

### Phase 3 — Assemble agent and first end-to-end login run (≈30–60 min)

**Prerequisites:** Gate G-1 and Gate G-2.
**Files:** `src/prompts.py`, `src/agent.py`, `src/cli.py`, `scenarios/login_demo.md`, `tests/test_prompts.py`, `tests/test_result_parser.py`.

| Task | Action | Done when |
|---|---|---|
| P3-1 | `src/prompts.py`: target-state spec §6 prompt (observe first, explain steps, re-observe after action, read creds from page, final `RESULT:` line) | Unit test asserts the article sentences + RESULT requirement |
| P3-2 | `src/agent.py::build_agent`: `create_agent(model=ChatOllama(...), tools=tools, system_prompt=SYSTEM_PROMPT)`; pass `recursion_limit` (e.g., 25) in run config to bound loops | Agent constructs with 9 tools |
| P3-3 | `src/agent.py::run_task`: open browser → build tools → `agent.astream({"messages":[HumanMessage(content=task)]}, stream_mode="messages")`; print tokens; append reasoning, `tool_calls` (name+args), tool results to `runs/<UTC ts>.log`; wrap in `asyncio.wait_for(timeout_s)`; parse last `^\s*RESULT:\s*(PASS|FAIL)\b`; close browser in `finally`; return `RunResult(passed, result_line, duration_s, log_path, error)` | One-run sequence diagram (target spec §2.1) matches log |
| P3-4 | `src/cli.py`: `--scenario FILE` or positional task; `--headless`; `--timeout`; print RESULT line and log path; exit 0 PASS / 1 FAIL / 2 error/missing/timeout | CLI contract testable |
| P3-5 | `scenarios/login_demo.md`: goal sentence only, no credentials (article §02 wording) | File exists, `rg secret_sauce scenarios/` empty |
| P3-6 | Run headed: `uv run python -m src.cli --scenario scenarios/login_demo.md` | Log shows observe steps (`extract_text`, `get_elements`) before first click; ends `RESULT: PASS` |
| P3-7 | Record: duration, tool sequence, step count, model config | Filled into README table |

**Gate G-3:** ≥1 headed PASS with observation-before-action evident in the log.
**Tests:** `uv run pytest -q tests/test_result_parser.py tests/test_prompts.py`; the CLI run above.
**Rollback:** revert commit; delete `runs/` logs.

---

### Phase 4 — Contract hardening and repeatability (≈45–60 min)

**Prerequisites:** Gate G-3.
**Files:** `tests/test_result_parser.py`, `tests/test_config.py`, `src/agent.py`, `src/tools.py` (optional allowlist wrapper), `README.md`.

| Task | Action | Done when |
|---|---|---|
| P4-1 | RESULT parser edge cases: `RESULT: PASS`, `RESULT: FAIL`, CRLF, surrounded by markdown/backticks, absent → `None` → exit 2 | Unit tests pass |
| P4-2 | Timeout/cleanup path: short `--timeout` monkeypatched run; assert exit 2, browser closed, log states timeout | Test passes; no orphan Chromium |
| P4-3 | Optional navigation allowlist (FR-12, D4): when `allowed_hosts` set, reject other hosts with a readable tool message; default empty for demo | Unit test with allow/deny; default unchanged |
| P4-4 | Secret hygiene: custom tools never echo typed text; log settings without secrets; failure screenshot optional `runs/<ts>-fail.png` (gitignored) | `rg "secret_sauce|standard_user" src/ scenarios/` empty |
| P4-5 | `README.md`: install (`uv sync`, `ollama pull qwen3:4b`), run commands, model/GPU notes, decision gate (2-of-3), "not a release gate", known limits | README exists; commands copy-pasteable |
| P4-6 | Stability gate: 3 consecutive headed PASS on S1, then 1 `--headless` PASS; 3/3 failure → investigate via logs before proceeding | 3/3 + 1/1 recorded with timestamps |
| P4-7 | Verify exit codes 0/1/2 and `runs/` gitignored (`git status --short` shows no runs) | Checklist ticked |

**Gate G-4:** 3/3 headed + 1/1 headless PASS; all offline tests green; zero orphans; clean exit codes.
**Tests:** `uv run pytest -q`; repeated `uv run python -m src.cli --scenario scenarios/login_demo.md [--headless]`.
**Rollback:** revert Phase 4 commits; keep Phase 3 working baseline.

---

### Phase 5 — Relation-assertion scenarios (≈60–90 min)

**Prerequisites:** Gate G-4.
**Files:** `scenarios/sort_order.md`, `scenarios/cart_count.md`, `scenarios/checkout_total.md` (stretch).

| Task | Action | Done when |
|---|---|---|
| P5-1 | S2 `sort_order.md`: login → `select_option(".product_sort_container","az")` → read 6 names → check ascending (verified achievable live) | ≥1 PASS; log shows the 6 names and comparison |
| P5-2 | S3 `cart_count.md`: login → add 2 items via `[data-test^='add-to-cart']` buttons → click `[data-test='shopping-cart-link']` → re-observe after SPA render → compare cart item count/prices with the two added (verified: `$29.99`, `$9.99`) | ≥1 PASS; log shows count/prices relation |
| P5-3 | S4 `checkout_total.md` (stretch): login → add 2 → cart → checkout → fill `firstName/lastName/postalCode` → continue → read `Item total` (`$39.98` verified) vs sum of item prices | Run only after S2/S3 pass; if >step budget or flaky, mark "scripted-only" and exclude |
| P5-4 | Record per-scenario: PASS count, duration, tool steps; decide final scenario list (D3) | Decision recorded in README |

**Gate G-5:** S2 and S3 each ≥1 PASS (target 2/2); S4 explicitly kept or dropped with reason.
**Tests:** `uv run python -m src.cli --scenario scenarios/<name>.md`.
**Rollback:** remove scenario files; no code changes needed.

---

### Phase 6 — Optional: scripted baseline and CI (time-boxed ≈60 min)

**Prerequisites:** Gate G-4 (can precede/follow Phase 5).

| Task | Action | Done when |
|---|---|---|
| P6-1 | `baseline/login_script.py`: ~15-line scripted Playwright login test (article §05) | Runs in ~2 s, deterministic |
| P6-2 | Timing/quality comparison table: agent vs script (duration, steps, resilience) | Recorded in README |
| P6-3 | CI (only after 3 consecutive headless PASS on S1): Dockerfile or GitHub Actions workflow, headless, traces on failure; never on release gate | Decision recorded; workflow runs S1 only |

**Gate G-6:** comparison documented; CI adopted or explicitly deferred.
**Rollback:** delete baseline/CI files; nothing external depends on them.

## 5. Test strategy

| Level | What | Command | Needs |
|---|---|---|---|
| Unit (offline) | RESULT parser edges, prompt contract, `FillToolInput`/`SelectOptionToolInput` schemas, `Settings` defaults/overrides, allowlist function | `uv run pytest -q` | none |
| Probe — model | ChatOllama reply, toy tool call, latency, GPU residency | `uv run python probes/01_model_check.py` + `ollama ps` | qwen3:4b |
| Probe — browser | 9 tools, navigate 200, get_elements names, fill, select az, ascending names, cleanup | `uv run python probes/02_toolkit_probe.py` | Chromium 1260 (cached) |
| Acceptance — scenarios | S1 ×3 headed + ×1 headless; S2 ×2; S3 ×2; optional S4 ×1 | `uv run python -m src.cli --scenario scenarios/<name>.md [--headless]` | Ollama + browser |
| Regression baseline (optional) | Scripted login vs agent | `uv run python baseline/login_script.py` | Chromium |

**Exit-code contract under test:** 0 PASS · 1 FAIL · 2 timeout/exception/missing RESULT line.
**Flake policy:** any scenario that fails once after passing must be re-run with log review before being trusted (NFR-1: not a gate).

## 6. Rollout, rollback, observability

**Rollout order:** P0 → (P1 ∥ P2) → G-1 & G-2 → P3 → G-3 → P4 → G-4 → P5 → G-5 → optional P6. The agent suite stays outside any release pipeline; the scripted baseline remains the deterministic path.

**Rollback:**
- Every phase is additive on a local repo: `git revert` the phase commit or delete its files.
- Model: `ollama rm qwen3:4b` reclaims 2.5 GB; pre-existing models untouched.
- Python: delete `.venv` / `UV_PROJECT_ENVIRONMENT` dir; no system packages installed.
- Browser cache `~/.cache/ms-playwright` is pre-existing and not modified by this work.
- No production services, datasets, or external APIs are touched.

**Observability:**
- `runs/<UTC timestamp>.log`: task, model/settings (no secrets), each reasoning block, each tool call (name + args), each tool result, final RESULT, duration, exit code, `--headless` flag.
- Run summary printed to stdout (RESULT line, log path, duration).
- Health checks: `ollama ps` (processors), `nvidia-smi --query-gpu=memory.free`, `pgrep -f chrome-linux64 | wc -l`.
- Optional failure screenshot `runs/<ts>-fail.png` (gitignored).

## 7. Risks and mitigations

| ID | Risk | Evidence / trigger | Mitigation |
|---|---|---|---|
| R1 | 4B model plans poorly on multi-step tasks | Phase 1/3 logs: loops, ignored tools | Keep scenarios ≤6 steps; fallback `qwen3:8b` partial offload; drop S4 |
| R2 | Malformed tool calls / long thinking blocks | Phase 1 probe | Disable thinking (D5); `recursion_limit`; lower temperature only if path diverges |
| R3 | `click_element` defaults unusable: 1,000 ms timeout; `visible_only=True` appends `>> visible=1` (0 matches in Playwright 1.66.1) | Confirmed in Phase 2 probe: "Unable to click on element '#login-button'" | Construct `ClickTool(async_browser=..., visible_only=False, playwright_timeout=5_000)` in `build_tools` |
| R4 | Stale reads after SPA click (observed in probes) | Phase 3 log shows old screen | Prompt "re-observe after every action"; optional `wait_for_element` custom tool if still frequent |
| R5 | VRAM spill (4,090 MiB free; 4b = 2.5 GB weights + KV) | Phase 1 `ollama ps` shows CPU | `num_ctx=4096`, one model at a time, `OLLAMA_MAX_LOADED_MODELS=1` |
| R6 | `langchain-community` sunset breaks toolkit | DeprecationWarning observed | Pin `0.4.2`; isolate in `src/tools.py`; fallback custom Playwright tools (B) |
| R7 | DrvFs `/mnt/d` slows venv/imports | Phase 0 import time | `UV_PROJECT_ENVIRONMENT=~/.venvs/ollama-playwright-demo` |
| R8 | Orphan Chromium processes | `pgrep` after runs | Single context per task, `finally` close, probe asserts baseline |
| R9 | Windows `npx playwright` vs Linux Chromium confusion | `which playwright` points to `/mnt/c/Program Files/nodejs/playwright` | Use only Python Playwright; never `npx playwright` in this project |
| R10 | Secrets in prompts/logs | `rg` check | Demo accounts read from page; no user credentials accepted; custom tools echo selector only |
| R11 | Non-deterministic path treated as gate | Article §06/§07 | NFR-1 trust rule + README gate; scripted baseline for hard assertions |

## 8. Assumptions and open decisions (from target spec §8)

Decisions D1–D8 are tracked in `docs/target-state-spec.md` §8. Defaults proposed:
D1 `qwen3:4b` · D2 7 upstream + 2 custom tools · D3 S1–S3 (S4 stretch) · D4 optional host allowlist, off for demo · D5 start default thinking, disable if stalled · D6 in-repo `.venv` unless slow · D7 custom `select_option` · D8 pytest + pytest-asyncio.
Open assumptions A1–A5 are validated at Gates G-1/G-3/G-4 as listed there.

## 9. Deltas from `PLAN.md` (why this plan differs)

| `PLAN.md` item | Delta in this plan | Evidence |
|---|---|---|
| §4 Phase 2: probe the 7 toolkit tools | Phase 2 also **implements** `fill_element` and `select_option` | Toolkit audit: no fill/select tool in `PlayWrightBrowserToolkit` |
| §4 Phase 5: `cart_total` subtotal on cart page | Replaced by `cart_count` (S3); subtotal relation moved to stretch `checkout_total` (S4) | Live probe: cart page has no subtotal label; checkout step two shows `Item total: $39.98` |
| §5 prompt contract | Adds "re-observe after every action" and "tool results may lag SPA render" | Observed render-after-navigation race |
| §4 Phase 3 "first real run" | Adds gate G-3 and a `recursion_limit` loop bound | Article §06 pitfall 1 (loop risk on 4B) |
| D-2 · Phase 2 browser creation via `create_async_playwright_browser` | `src/browser.py` uses `async_playwright().start()` + `chromium.launch()` and keeps the Playwright handle for `stop()` (delta D-2) | Helper is synchronous (`run_until_complete`) — unusable inside the async agent loop, and it exposes no handle to stop the driver |
| D-3 · Phase 2 assumes upstream `click_element` defaults work | `build_tools` constructs `ClickTool(visible_only=False, playwright_timeout=5_000)` (delta D-3) | `>> visible=1` matches 0 elements in Playwright 1.66.1; the 1,000 ms timeout fails on login submit |
| D-8 · Upstream `get_elements` defaults to `["innerText"]` | `GetElementsTool` subclass defaults to `innerText,id,name,type,value` | Run 1 log: `get_elements {"selector": "input"}` → `[]`; form controls have no innerText |
| D-9 · One tool call per assistant turn assumed | `SingleToolCallMiddleware` trims an AI message to its first tool call; prompt requires exactly one tool per turn | Run 2 log: qwen3 batched 5 tool calls in one message; LangGraph ran them in parallel and fill/click raced page load → FAIL |
| D-10 · D5 fallback: disable thinking if tool calls stall | Thinking stays at default; `reasoning=False` rejected | Toy check: `reasoning=False` gave 4 duplicate tool calls + leaked thinking (28.8 s) vs one clean call with thinking (16.4 s) |
| D-11 · No per-step timing in run logs | Log lines prefixed with `[+SS.Ss]` elapsed time; assistant text prefixed `[assistant]` | Run 1 could not attribute 600 s across 9 tool calls |
| D-12 · P4-3 optional navigation allowlist | Implemented `is_host_allowed` + `NavigateTool` subclass; `build_tools(async_browser, allowed_hosts=())`; wired from `Settings.allowed_hosts`; default empty keeps demo behaviour | Toolkit security note (arbitrary hosts allowed); FR-12 |
| D-13 · S1 goal "log in using the demo account shown on the page" | Scenario says "read the demo account printed on the page, then log in using exactly that account"; prompt requires `extract_text` before typing credentials and forbids typing from memory | Headed run `083800Z`: model typed `standard` from memory, login stayed on the login page, `RESULT: FAIL` |
| D-14 · Final answer "RESULT … with the basis" | Prompt now asks for one short justification sentence, then a line exactly `RESULT: PASS` or `RESULT: FAIL`; parser unchanged | Run `083235Z` answered with bare `RESULT: PASS` |
| D-15 · `get_elements` defaults lacked `data-test` | Defaults are `innerText,id,name,type,value,data-test`; prompt lists `input`, `option`, `button, a` and the attributes | S2/S3 need option values and add-to-cart / cart-link attributes |
| D-16 · `recursion_limit` default 25 | Raised to 60 | S2 run `091644Z`: `GraphRecursionError: limit 25` after 9 calls (middleware adds graph steps) |
| D-17 · Dropdown value assumed known | Prompt requires `get_elements(selector='option', attributes=['value','innerText'])` before `select_option`; tool description updated | S2 run `091644Z` guessed `name-asc` → `Unable to select` |
| D-18 · Agent skipped opening the cart; then navigated to `/cart` (404) and timed out | Prompt requires opening requested pages via links and judging RESULT only from observed values; S3 goal names the cart link (`data-test "shopping-cart-link"`) | S3 run `092954Z` PASS without cart page; run `093804Z` clicked menu, 404 on `/cart`, timeout 600 s |
| D-19 · RESULT parser accepted intermediate turns and conditional sentences | `final_text` only from the last no-tool AIMessage; `RESULT_RE` anchored to the whole line | `qwen2.5:3b` and `phi4-mini` trials produced false PASSes |
| D-20 · Model choice under speed pressure | Default stays `qwen3:4b`; added `--model` (already) and `--reasoning {default,on,off}`; `qwen2.5:7b` documented as opt-in fast mode for simple scenarios | S1 speeds: qwen3:4b 143–207 s vs qwen2.5:7b 56 s; qwen2.5:7b failed S2; other candidates rejected |
| D-21 · S4 checkout_total stretch scenario | Excluded from the agent suite (file kept as documentation) | ≈10–15 tool calls; S2 14 calls = 477 s, S3 11 calls = 303 s → exceeds 600 s budget |
| Everything else (§1, §2, §3, §4 Phases 0–6 core, §6–§8) | Kept, restated with traceable IDs | Probe evidence matches |

## 10. Traceability matrix

| Requirement | Phase | Verified by |
|---|---|---|
| FR-1 CLI + exit codes | 3 | AC-1, P4-7 |
| FR-2 9 tools | 2 | AC-2, probe 02 |
| FR-3 `fill_element` | 2 | AC-2, unit test |
| FR-4 `select_option` | 2 | AC-2, unit test |
| FR-5 prompt contract | 3 | AC-7, `tests/test_prompts.py` |
| FR-6 run log | 3–4 | AC-1, AC-3 |
| FR-7 lifecycle/cleanup | 2, 4 | AC-2, P4-2 |
| FR-8 timeout | 4 | AC-7, P4-2 |
| FR-9 headed/headless | 3–4 | AC-3 |
| FR-10 no embedded creds | 4 | AC-8 |
| FR-11 scenarios | 3, 5 | AC-3, AC-4, AC-5 |
| FR-12 allowlist | 4 | unit test |
| NFR-1 trust boundary | 3–5 | 3-headed + 1-headless rule |
| NFR-2 GPU/perf | 1, 3 | AC-6 |
| NFR-3 observability | 3–4 | AC-1, run log format |
| NFR-4 maintainability | 0 | `uv.lock` pinned |
| NFR-5 security | 4 | AC-8 |
| NFR-6 portability | 0 | D6 check |

## 11. Required-evidence checklist (skill)

- [x] Located an entry point — current: none (greenfield); target entry `src/cli.py`
- [x] Built the relevant call chain — article flow + target sequence diagram (§4, target spec §2.1)
- [x] Examined dependencies — installed-package audit + verified stack versions
- [x] Checked relevant source and tests — no repo source/tests exist; package source inspected
- [x] Checked git history or explicitly stated unavailable — stated: not a git repo
- [x] Checked blame/introducing change — N/A (no history)
- [x] Checked related pull requests — N/A (no remote)
- [x] Compared recent changes for regressions — N/A
- [x] Verified ownership only when useful — N/A
- [x] Distinguished evidence from inference — *verified* vs *assumed* labels
- [x] Identified affected components — §3
- [x] Generated/reviewed a specification before planning — `docs/current-state-spec.md`, `docs/target-state-spec.md`
- [x] Marked target-state assumptions and open decisions — D1–D8, A1–A5

## 12. Next action

Human review of `docs/target-state-spec.md` (especially decisions D1–D3) → approve → start Phase 0. No code changes are made by this plan.
