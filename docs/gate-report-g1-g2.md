# Gate Report — Phases 0–2 (Gates G-1 and G-2)

- **Date:** 2026-12-26
- **Scope executed:** Phase 0 (scaffold), Phase 1 (model), Phase 2 (browser + 9-tool layer)
- **Status:** Gate G-1 PASS · Gate G-2 PASS · **Phase 3 not started**
- **Driver workflow:** `jeff-feature-implementation-skill` (delivery) + `jeff-playwright-e2e-skill` (browser probes)

## 1. Gate results

| Gate | Criterion | Result | Evidence |
|---|---|---|---|
| G-1 | Chat reply, structured toy tool call, GPU-resident, ≥300 MiB free VRAM | **PASS** | `probes/01_model_check.py` → `RESULT: chat=PASS tool_call=PASS` |
| G-2 | Probe green, 9 tools, no orphan Chromium | **PASS** | `probes/02_toolkit_probe.py` (headed 9.0 s + headless) → `PROBE RESULT: PASS`; process count 0 before and after |

### G-1 measurements

```
model=qwen3:4b base_url=http://localhost:11434 temperature=0.5 num_ctx=8192 reasoning=default
[chat] 5.6s content='Hello!'
[tool] 5.7s tool_calls=[{'name': 'get_weather', 'args': {'city': 'Sydney'}, 'type': 'tool_call'}]
RESULT: chat=PASS tool_call=PASS
```

- Cold run (model load included): 38.3 s chat, 4.1 s tool call. Warm run: 5.6 s / 5.7 s.
- `ollama ps` while loaded: `qwen3:4b  4.1 GB  100% GPU  CONTEXT 8192`.
- `nvidia-smi` while loaded: total 6,141 MiB · used 5,434 MiB · **free 487 MiB** (≥300 MiB target met; baseline before load was 4,114 MiB free).

### G-2 measurements

```
[tools] 9: ['click_element', 'navigate_browser', 'previous_webpage', 'extract_text',
            'extract_hyperlinks', 'get_elements', 'current_webpage', 'fill_element', 'select_option']
[navigate_browser] Navigating to https://www.saucedemo.com/ returned status code 200
[get_elements] input names: ['user-name', 'password', 'login-button']
[fill_element] Filled '#user-name'
[fill_element] Filled '#password'
[click_element] Clicked element '#login-button'
[current_webpage] https://www.saucedemo.com/inventory.html
[names before] ['Sauce Labs Backpack', 'Sauce Labs Bike Light', 'Sauce Labs Bolt T-Shirt',
                'Sauce Labs Fleece Jacket', 'Sauce Labs Onesie', 'Test.allTheThings() T-Shirt (Red)']
[select_option] Selected 'za' in '.product_sort_container'   → descending=True
[select_option] Selected 'az' in '.product_sort_container'   → ascending=True
[extract_text] 1502 chars; contains 'Products': True
[extract_hyperlinks] 6 links
PROBE RESULT: PASS
```

- Headed (`DISPLAY=:0` via WSLg): PASS. `--headless`: PASS.
- Orphan processes: `ps -eo args | grep -E '[c]hrome-linux64|[p]laywright/driver' | wc -l` → 0 before, 0 after.
- The probe selects `za` first because saucedemo's default order is already A→Z; `za`→`az` proves `select_option` actually changes state.

## 2. Commands and results

| Command | Outcome |
|---|---|
| `uv sync` (venv Python 3.14.4 after `uv python pin 3.14`) | OK; 350 MB `.venv` |
| `uv run pytest -q` | **9 passed**, 1 warning (`langchain-community` sunset deprecation) |
| `uv run python probes/01_model_check.py` | exit 0, `RESULT: chat=PASS tool_call=PASS` |
| `uv run python probes/02_toolkit_probe.py` | exit 0, `PROBE RESULT: PASS` (9.0 s) |
| `uv run python probes/02_toolkit_probe.py --headless` | exit 0, `PROBE RESULT: PASS` |
| `rg -n 'secret_sauce\|standard_user' src/ scenarios/` | no matches (demo account only in `probes/`) |
| `ollama list` | `qwen3:4b` 2.5 GB present (pulled in 52.6 s) |

## 3. Files created / changed

- **Phase 0:** `.gitignore`, `pyproject.toml`, `uv.lock`, `.agents/skills/*` (symlinks), `docs/implementation-prompt.md`, `src/__init__.py`, `src/config.py`, `tests/test_config.py`, `runs/.gitkeep`
- **Phase 1:** `.python-version` (3.14), `probes/01_model_check.py`
- **Phase 2:** `src/browser.py`, `src/tools.py`, `tests/test_tools.py`, `probes/02_toolkit_probe.py`
- **Docs updated with implementation deltas:** `docs/current-state-spec.md`, `docs/target-state-spec.md`, `docs/implementation-plan.md`, this report
- **Unchanged:** `PLAN.md`

## 4. Deviations from the plan (evidence-based)

| # | Planned | Actual | Evidence |
|---|---|---|---|
| D-2 | Use `create_async_playwright_browser(headless=...)` | `open_browser()` uses `async_playwright().start()` + `chromium.launch()`, returns `BrowserSession(playwright, browser)`; `close_browser()` closes the browser **and stops the driver** | Helper is synchronous and calls `run_until_complete` (`tools/playwright/utils.py`); cannot run inside the async agent loop and exposes no handle to stop the driver |
| D-3 | Upstream `click_element` defaults | `build_tools` constructs `ClickTool(visible_only=False, playwright_timeout=5_000)` | First probe: `[click_element] Unable to click on element '#login-button'`. Diagnostic: `#login-button` count=1 vs `#login-button >> visible=1` count=0 (`visible=true` count=1); plain click with 5 s timeout works in 0.08 s |
| D-4 | Implement `_arun` only | Custom tools also implement sync `_run` | First probe raised `TypeError: Can't instantiate abstract class FillTool without an implementation for abstract method '_run'` |
| D-5 | uv project on Python 3.14 | `uv python pin 3.14` + recreated `.venv` (was 3.12.13) | uv picked 3.12 because no `.python-version` existed; docs/probes target 3.14.4 |
| D-6 | pytest config `testpaths` | also `pythonpath = ["."]` and `asyncio_default_fixture_loop_scope = "function"` | Pytest collection failed to import `src`; warning silenced |
| D-7 | Probes invoke toolkit's `create_async_playwright_browser` / `az` check | Probes bootstrap `sys.path` and check `za` then `az` | Direct `python probes/*.py` cannot import `src` without bootstrap; default sort order is already `az` |

## 5. Residual risks / unknowns

- **VRAM margin is thin:** 487 MiB free while qwen3:4b is loaded (target ≥300 MiB). Any other GPU consumer can force a CPU spill; Phase 3 should watch `ollama ps` and lower `num_ctx` to 4096 if needed.
- **Agent behaviour untested:** qwen3:4b under `create_agent` with 9 tools is still unproven (Phase 3). SPA render-after-click lag remains an expected issue; prompt re-observation is planned.
- **`langchain-community` is sunset:** kept pinned at 0.4.2 and isolated in `src/tools.py`.
- **Headed stability:** one headed probe passed; the 3-consecutive-headed-pass rule is due at Gate G-4.
- **Probe hardcodes the public saucedemo demo account** (in `probes/` only; `src/` and `scenarios/` contain no credentials).
- **`visible_only=False`** means clicks match hidden duplicates if present; acceptable for saucedemo, worth revisiting for other sites.

## 6. Stop condition confirmed

Not created / not started: `src/agent.py`, `src/prompts.py`, `src/cli.py`, `scenarios/*.md`, `README.md`, `tests/test_result_parser.py`, `tests/test_prompts.py`, `baseline/`, CI. Phase 3 awaits review and Gate G-2 sign-off.
