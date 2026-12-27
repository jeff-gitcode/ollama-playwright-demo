# Hands-on labs

## Lab 01: Add a new scripted user journey (UJ-005)
**Goal:** Add a small deterministic E2E journey with a requirement, acceptance criterion and traceability entry.  
**Prerequisites:** Complete [Installation](04-installation.md) and the demo scenario.  
**Timebox:** 30 minutes

### Instructions
1. Pick a small SauceDemo behavior that is not covered yet (for example: sorting persists after adding a product, or the checkout form rejects a missing postal code). Add REQ-005 to `docs/requirements/journey-requirements.md`, create journey and acceptance-criteria docs under `docs/user-journeys/` and `docs/acceptance-criteria/`, and add a row to `docs/test-matrix/traceability.md`.
2. Add a page-object method if needed and `tests/e2e/journeys/test_uj_005_*.py` with `@pytest.mark.e2e` and `@pytest.mark.smoke` (or `regression`), using `get_by_role` / `get_by_placeholder` / `data-test` locators and `expect(...)` assertions (no fixed sleeps).
3. Run `uv run pytest -m e2e -q` and `uv run python scripts/verify.py --skip-model-probe`.

### Checkpoints
- [ ] The new test passes in `uv run pytest -m e2e -q` (expected total 14 passed once one test is added: 13 + 1 — verify the actual count)
- [ ] `docs/test-matrix/traceability.md` links REQ-005 → UJ-005 → AC → test

### Stretch exercise
Add a visual baseline for the new state via `tests/e2e/visual.py`, or implement the new journey as an opt-in LLM acceptance scenario under `tests/acceptance/`.

### Reflection
- What changed when the locator strategy changed (role/text vs CSS)?
- How can you verify the output independently?

### Instructor answer key
Expected: the new test passes, traceability is updated, and the `scripts/verify.py` docs check passes. Exact test counts depend on the journeys you add — verify against the actual project before delivery.
