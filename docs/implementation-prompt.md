# Implementation Handoff Prompt

Use this brief to start the implementation session for this repository. The spec and
plan are the source of truth; this file only pins decisions, scope, and constraints.

## Read first

1. `docs/current-state-spec.md` — verified baseline and evidence limitations
2. `docs/target-state-spec.md` — target architecture, FR/NFR, decisions D1–D8, assumptions A1–A5
3. `docs/implementation-plan.md` — gaps, file map, Phases 0–6, gates G-1…G-5, tests, risks
4. `PLAN.md` — original plan (unchanged; deltas are in implementation-plan §9)
5. Skills (linked at `.agents/skills/`):
   - `jeff-feature-implementation-skill/SKILL.md` — delivery workflow (driver)
   - `jeff-playwright-e2e-skill/SKILL.md` — browser probes and scenario tests

Follow the feature-implementation workflow: confirm requirements → inspect evidence →
implement the smallest complete change → add focused tests → report. Use the Playwright
skill for anything browser-facing: state the claim, use observable waits (never fixed
sleeps), close browser/context in `finally`, and report the exact command and output.

## Task

Implement **Phases 0–2** of `docs/implementation-plan.md` in
`/mnt/d/dev/ollama-playwright-demo` and **stop at Gate G-2** for review.

## Locked decisions

- **D1** Primary model `qwen3:4b` (pull 2.5 GB). Use existing `openbmb/minicpm5-2b` only for a
  wiring smoke test. `qwen3:8b` is a fallback only if Gate G-1 fails.
- **D2** Tool layer = 7 upstream `PlayWrightBrowserToolkit` tools + custom `fill_element` +
  custom `select_option` (9 tools total).
- **D3** Agent scenarios S1–S3 belong to Phase 5; S4 is a stretch. Not part of this session.
- **D5** Start with the model's default thinking behaviour; disable thinking only if tool calls
  stall or are malformed.
- **D6** Keep `.venv` in the repo unless `/mnt/d` (DrvFs) is visibly slow.
- **D8** Dev tooling: `pytest` + `pytest-asyncio`.

## Evidence-based corrections to apply

- The installed toolkit has **no fill/type tool** and **no select-option tool**
  (`ClickToolInput` has only `selector`). Implement both custom tools; do not assume the
  article's login flow works with the 7 upstream tools.
- `click_element` defaults to a 1,000 ms timeout. If the probe sees timeouts, construct that
  tool directly with `playwright_timeout=5000` (field verified).
- The saucedemo cart page has no subtotal; the arithmetic relation lives on checkout step two.
  Do not add a cart-subtotal scenario in this session.

## Scope and stop conditions

| Phase | Deliverables | Gate |
|---|---|---|
| 0 — Scaffold | `git init`, `.gitignore`, uv project with pinned deps, `src/__init__.py`, `src/config.py`, `tests/test_config.py`, `probes/`, `scenarios/`, `tests/`, `runs/.gitkeep`; confirm Chromium 1260 is already cached | Imports succeed; `uv run pytest -q` passes; clean `git status` |
| 1 — Brain | `ollama pull qwen3:4b`; `probes/01_model_check.py` (plain reply + toy tool call + latency); confirm GPU residency with `ollama ps` and free VRAM with `nvidia-smi` | **Gate G-1**: structured tool call, GPU-resident, ≥300 MiB free VRAM |
| 2 — Hands | `src/browser.py`, `src/tools.py` (9 tools), `probes/02_toolkit_probe.py` (navigate → 200, `get_elements` names, fill, click login, select `az`, ascending product names, clean close), `tests/test_tools.py` | **Gate G-2**: probe green, 9 tools, no orphan Chromium (`pgrep` baseline unchanged) |

**Stop after Gate G-2.** Do not create `src/agent.py`, `src/prompts.py`, `src/cli.py`,
scenario files, README, or Phase 3+ work. Wait for review.

## Constraints

- Python 3.14 via `uv`; pin `langchain==1.7.1`, `langchain-community==0.4.2`,
  `langchain-ollama==1.2.0`, `playwright==1.66.1` (plus `beautifulsoup4`, `lxml`).
- Use Python Playwright only. `npx playwright` resolves to a Windows install — do not use it.
- Chromium v1260 is already in `~/.cache/ms-playwright`; no browser download is expected.
- WSLg display (`DISPLAY=:0`) is available; headed browser is the default.
- No real credentials anywhere; the saucedemo demo account is public and printed on the page
  (probe files may use it; `src/` and `scenarios/` must not embed credentials).
- Do not modify `PLAN.md`.
- Never claim a pass without the command and its observed output.

## Gate report format

For each gate, report: commands run, observed output summary, files changed, test results,
residual risks/unknowns, and explicitly confirm the next phase has **not** started.
