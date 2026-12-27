# Instructor demo scenarios

## Scenario 01: From deterministic E2E smoke to an audited LLM journey
**Objective:** Run the scripted smoke suite, audit the full scripted suite, then run one natural-language LLM journey and verify its evidence end to end.

**Audience:** Test engineers and developers learning local LLM-driven UI testing  
**Estimated duration:** 20–30 minutes (scripted parts ~20 s; LLM S1 ~3.5 min; the rest is reading evidence)  
**Prerequisites:** [Prerequisites](02-prerequisites.md)

### Setup
- `uv sync`; `ollama pull qwen3:4b`; confirm `uv run python probes/01_model_check.py` → `RESULT: chat=PASS tool_call=PASS`.
- Confirm the target site is reachable: <https://www.saucedemo.com/>.

### Live walkthrough
| Step | Action | Expected result | Evidence |
|---|---|---|---|
| 1 | `uv run pytest -m "e2e and smoke" -q` | 4 passed, 65 deselected (~9–12 s) | terminal output; `tests/e2e/journeys/` |
| 2 | `uv run pytest -m e2e -q` | 13 passed, 56 deselected (~19–23 s) | `tests/e2e/`; `tests/e2e/baselines/` |
| 3 | `uv run pytest -m acceptance -k login_demo -q --alluredir=/tmp/allure-acceptance` | 1 passed in ~200–223 s; run ends `RESULT: PASS` | `runs/<ts>.log`; trace zip; Allure results |
| 4 | `uv run streamlit run ui/app.py` → **Verify a run** | verdict, five checks ✅, step table, trace download | UI; `src/logview.py` |
| 5 | `uv run python scripts/verify.py --skip-model-probe` | `[PASS]` unit, markdown, browser-probe | `scripts/verify.py` summary |

### Instructor talking points
- Why this matters: the same journeys are proved by deterministic tests and explored by an LLM agent; both produce auditable evidence.
- Architecture connection: CLI → agent → 9 Playwright tools → Chromium; logs feed the Verify tabs, Allure, Grafana and Phoenix (see [Architecture](03-architecture.md)).
- Failure mode to explain: `qwen3:4b` once clicked a bare `button` selector (opened the menu) and answered with prose; a selector-hygiene prompt rule plus the strict RESULT parser are the defences.

### Questions to ask learners
1. Why do the scripted tests gate CI while the LLM acceptance tests are opt-in?
2. Which evidence file would you inspect first for a `RESULT: FAIL` run, and what would you look for?

### Reset
From the repository root: `rm -rf runs allure-results allure-report` (gitignored outputs only).

### Verification
Use [Verification](08-verification.md) and mark actual results only after execution.
