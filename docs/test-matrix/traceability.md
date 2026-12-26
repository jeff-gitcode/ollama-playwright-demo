# Requirement → Journey → Test → Evidence Traceability

| Requirement | Journey | Acceptance criteria | Scripted test (marker) | LLM exploratory scenario | Evidence |
|---|---|---|---|---|---|
| REQ-001 | `docs/user-journeys/UJ-001-login.md` | AC-001.1 (smoke), AC-001.2–3 (regression) in `docs/acceptance-criteria/UJ-001-login.md` | `tests/e2e/journeys/test_uj_001_login.py` (`e2e` + `smoke`/`regression`) | `scenarios/login_demo.md` (S1) | Playwright trace on failure, screenshot on failure, Allure result, CI `allure-results` artifact |
| REQ-002 | `docs/user-journeys/UJ-002-sort-order.md` | AC-002.1 (smoke), AC-002.2 (regression) in `docs/acceptance-criteria/UJ-002-sort-order.md` | `tests/e2e/journeys/test_uj_002_sort_order.py` | `scenarios/sort_order.md` (S2) | same |
| REQ-003 | `docs/user-journeys/UJ-003-cart-count.md` | AC-003.1 (smoke), AC-003.2 (regression) in `docs/acceptance-criteria/UJ-003-cart-count.md` | `tests/e2e/journeys/test_uj_003_cart_count.py` | `scenarios/cart_count.md` (S3) | same |

## CI pipeline levels (from `docs/user-journey-plan.md` §5)

| Level | Command | Runner |
|---|---|---|
| Pull request / push smoke | `uv run pytest -m "e2e and smoke" -q --alluredir=allure-results` | `ubuntu-latest` (hosted, no GPU) |
| Main branch full regression | `uv run pytest -m e2e -q --alluredir=allure-results` | `ubuntu-latest` (hosted, no GPU) |
| Pre-release browsers | `uv run pytest -m e2e -q --browser chromium --browser firefox --browser webkit` (documented, not yet enabled) | self-hosted / extended runner |
| LLM exploratory journeys (opt-in) | `uv run pytest -m acceptance --alluredir=allure-results -q` | self-hosted GPU runner + Ollama (`ENABLE_ACCEPTANCE=true`) |
