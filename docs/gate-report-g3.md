# Gate Report — Phase 3 (Gate G-3)

- **Date:** 2026-12-26
- **Status:** **Gate G-3 PASS** (1 headed PASS) · Phase 4 not started
- **Passing log:** `runs/20261226T083235Z.log`

## 1. Gate result

| Gate | Criterion | Result | Evidence |
|---|---|---|---|
| G-3 | ≥1 headed PASS with observation-before-action in the log | **PASS** | exit 0 · `RESULT: PASS` · 143.4 s · 7 tool calls · headed (WSLg) |

Passing trace (elapsed time from log):

| At | Event |
|---|---|
| +48.1 s | `navigate_browser https://www.saucedemo.com/` → status 200 |
| +60.5 s | `get_elements input` (defaults: innerText,id,name,type,value) → `user-name`, `password`, `login-button` (type=submit) |
| +70.5 s | `extract_text` → finds demo account text on the page |
| +82.1 s | `fill_element #user-name` → Filled |
| +88.5 s | `fill_element #password` → Filled |
| +97.0 s | `click_element #login-button` → Clicked |
| +139.2 s | `current_webpage` → `https://www.saucedemo.com/inventory.html` |
| +142.2 s | assistant: `RESULT: PASS` |
| +143.4 s | duration 143.4 s · tool_calls 7 · result `RESULT: PASS` |

Observation steps (`get_elements`, `extract_text`) occurred before the first action, matching the article's "look before act" shape.

## 2. Runs attempted (evidence of the two failure modes that were fixed)

| # | Log | Duration | Outcome | Root cause |
|---|---|---|---|---|
| 1 | `runs/20261226T081502Z.log` | 601.8 s | exit 2, `timeout after 600s`, RESULT MISSING (9 calls) | Model picked `button#login-button` (0 matches; the control is `<input type="submit" id="login-button">`), and `get_elements("input")` returned `[]` because upstream defaults to `attributes=["innerText"]`. After the failed click/get_elements loop, the model kept thinking until the timeout. |
| 2 | `runs/20261226T082759Z.log` | 167.3 s | exit 1, `RESULT: FAIL` (5 calls) | After prompt + `get_elements` fixes, qwen3 emitted **5 tool calls in one AI message** (navigate, get_elements, fill, fill, click). LangGraph executed them concurrently; fill/click raced page load and failed, and the model correctly reported FAIL. |
| 3 | `runs/20261226T083235Z.log` | 143.4 s | **exit 0, `RESULT: PASS`** (7 calls) | Single-tool-call middleware + prompt rule → strictly sequential observe→act loop. |

## 3. Fixes applied between runs

| Fix | File | Evidence it was needed |
|---|---|---|
| Selector-hygiene system prompt rules (never assume tag; inspect `input` with explicit attributes; don't retry the same failing selector) | `src/prompts.py` | Run 1 (`button#login-button`) |
| Prompt rule: exactly one tool per turn, never batch; removed the earlier "fewest tool calls" wording | `src/prompts.py` | Run 2 (batched 5 calls) |
| `GetElementsTool` subclass with default attributes `innerText,id,name,type,value` | `src/tools.py` | Run 1 (`get_elements(input)` → `[]`) |
| `SingleToolCallMiddleware` — `after_model` trims an AI message to its first tool call | `src/agent.py` | Run 2 (parallel tools raced) |
| Per-event elapsed timestamps `[+SS.Ss]` and `[assistant]` prefix in run logs | `src/agent.py` | Time could not be attributed in run 1 |
| `Settings.recursion_limit` (default 25, `AGENT_RECURSION_LIMIT`) | `src/config.py`, `tests/test_config.py` | Loop bound planned for P3-2 |

Deliberately **not** changed: qwen3 thinking mode stays at default. A toy check with `reasoning=False` produced 4 duplicate tool calls and leaked raw thinking into the answer (28.8 s vs 16.4 s), so disabling thinking is worse on this model.

## 4. Files added/changed in Phase 3

- `src/prompts.py`, `src/agent.py`, `src/cli.py`
- `scenarios/login_demo.md` (goal only, no credentials)
- `tests/test_prompts.py`, `tests/test_result_parser.py`, `tests/test_agent.py`
- `src/config.py` (+ `recursion_limit`), `src/tools.py` (enhanced `get_elements`), `tests/test_config.py`, `tests/test_tools.py`

## 5. Verification

- `uv run pytest -q` → **28 passed**, 1 warning (`langchain-community` sunset deprecation)
- `uv run python probes/02_toolkit_probe.py --headless` → `PROBE RESULT: PASS` after the `get_elements` change
- Orphan check: `ps -eo args | grep -E '[c]hrome-linux64|[p]laywright/driver' | wc -l` → 0 after the run
- GPU: `ollama ps` → `qwen3:4b 4.1 GB 100% GPU ctx 8192`; `nvidia-smi` free VRAM 443 MiB (target ≥300 MiB)
- Secret scan: `rg 'secret_sauce|standard_user' src/ scenarios/ tests/` → none
- `runs/` stays gitignored

## 6. Residual risks / observations

- **qwen3 thinking dominates wall time:** first turn 48 s, 42 s gap after the click, ~6–8 s between later turns. Total 143 s is within the 180 s target for S1 but leaves modest headroom.
- **Thin VRAM margin:** 443 MiB free while the model is loaded (target ≥300 MiB).
- **Verdict rationale missing:** the final assistant text was only `RESULT: PASS` without the "basis for judgment" the prompt asks for. Worth tightening in Phase 4 (not blocking G-3).
- **Trust rule still due:** G-3 needs 1 pass only; **Gate G-4** requires 3 consecutive headed PASS runs plus 1 headless PASS.
- `langchain-community` sunset deprecation warning remains; pinned and isolated.

## 7. Stop condition confirmed

Not started: Phase 4 hardening (tests for timeout path, optional allowlist, README, 3+1 repeatability run), Phase 5 scenarios, Phase 6 baseline/CI.
