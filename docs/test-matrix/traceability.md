# Requirement → Journey → Test → Evidence Traceability

| Requirement | Journey | Acceptance criteria | Scripted test (marker) | LLM exploratory scenario | Evidence |
|---|---|---|---|---|---|
| REQ-001 | `docs/user-journeys/UJ-001-login.md` | AC-001.1 (smoke), AC-001.2–3 (regression) in `docs/acceptance-criteria/UJ-001-login.md` | `tests/e2e/journeys/test_uj_001_login.py` (`e2e` + `smoke`/`regression`) | `scenarios/login_demo.md` (S1) | Playwright trace on failure, screenshot on failure, Allure result, CI `allure-results` artifact |
| REQ-002 | `docs/user-journeys/UJ-002-sort-order.md` | AC-002.1 (smoke), AC-002.2 (regression) in `docs/acceptance-criteria/UJ-002-sort-order.md` | `tests/e2e/journeys/test_uj_002_sort_order.py` | `scenarios/sort_order.md` (S2) | same |
| REQ-003 | `docs/user-journeys/UJ-003-cart-count.md` | AC-003.1 (smoke), AC-003.2 (regression) in `docs/acceptance-criteria/UJ-003-cart-count.md` | `tests/e2e/journeys/test_uj_003_cart_count.py` | `scenarios/cart_count.md` (S3) | same |
| REQ-004 | `docs/user-journeys/UJ-004-checkout-total.md` | AC-004.1 (smoke), AC-004.2 (regression) in `docs/acceptance-criteria/UJ-004-checkout-total.md` | `tests/e2e/journeys/test_uj_004_checkout_total.py` | `scenarios/checkout_total.md` (S4, excluded from LLM suite) | same |
| REQ-005 | `docs/user-journeys/UJ-005-sort-persists-after-add.md` | AC-005.1 (regression) in `docs/acceptance-criteria/UJ-005-sort-persists-after-add.md` | `tests/e2e/journeys/test_uj_005_sort_persists.py` | none (scripted only) | Playwright trace on failure, screenshot on failure, Allure result, CI `allure-results` artifact |

## CI pipeline levels (from `docs/user-journey-plan.md` §5)

| Level | Command | Runner |
|---|---|---|
| Pull request / push smoke | `uv run pytest -m "e2e and smoke" -q --alluredir=allure-results` | `ubuntu-latest` (hosted, no GPU) |
| Main branch full regression | `uv run pytest -m e2e -q --alluredir=allure-results` | `ubuntu-latest` (hosted, no GPU) |
| Pre-release browsers | `uv run pytest -m "e2e and smoke" -q --browser chromium --browser firefox --browser webkit` (CI job `e2e-cross-browser`, manual/tag; Chromium+Firefox also run locally) | `ubuntu-latest` (installs with `--with-deps`) |
| LLM exploratory journeys (opt-in) | `uv run pytest -m acceptance --alluredir=allure-results -q` | self-hosted GPU runner + Ollama (`ENABLE_ACCEPTANCE=true`) |

## Visual baselines and coverage

- Visual baselines: `tests/e2e/baselines/login_page.png`, `tests/e2e/baselines/cart_two_items.png` (Chromium only; `UPDATE_BASELINES=1` re-records; mismatches write `runs/e2e/diff-*.png`).
- Coverage: `uv run python scripts/verify.py --skip-model-probe --coverage` → `coverage.xml`; measured **62%** of `src/` (797 statements, 305 missed) with the unit suite.
- Allure report on GitHub Pages: CI job `allure-pages` deploys the scripted E2E report to https://jeff-gitcode.github.io/ollama-playwright-demo/ on master push / manual dispatch.

## LLM exploratory acceptance runs (via pytest + Allure)

| Scenario | Command | Result | Duration |
|---|---|---|---|
| S1 `login_demo` | `uv run pytest -m acceptance -k login_demo -q --alluredir=…` | PASS | 207.6 s |
| S2 `sort_order` | `uv run pytest -m acceptance -k sort_order -q --alluredir=…` | PASS | 457.0 s |
| S3 `cart_count` | `uv run pytest -m acceptance -k cart_count -q --alluredir=…` | PASS (after rerun) | 373.6 s |

S3's first pytest run (473 s) ended `RESULT: MISSING`: the agent clicked a bare `button` selector (opened the menu) and finished with prose instead of an exact `RESULT:` line. A generic prompt rule was added — never pass a bare tag selector; narrow by text or `data-test`/id — and the rerun passed.

## Journey evidence video

| Evidence | Produced by | Verified |
|---|---|---|
| Combined ≥10-minute video (MP4 H.264 1280x720 + AAC narration, 601.52 s, 10,559,563 bytes, 25 burned-in captions) | `scripts/journey_evidence_video.py` / `src/journey_video.py` + edge-tts (`en-US-AriaNeural`) | 7 journey steps PASS; live LLM agent PASS (217.15 s, auto-scroll + heartbeat every 1 s); ffprobe metadata + audio stream; 3 non-blank distinct sampled frames; minimum duration met |
| Allure 3 report with video, trace, 43 screenshots and manifest attached | orchestrator + Allure CLI | `runs/journey-video/allure-report/index.html` (result passed; HTTP 200) |
| Live agent chapter (Streamlit Run tab streaming) | `record_live_agent_journey` | `live-agent.json`: finished=true, verdict=PASS, 28 screenshots; Phoenix endpoint set |
| Playwright trace, screenshots, manifest | recorded journey (`context.tracing`, `page.screenshot`) | `runs/journey-video/journey-trace.zip`, `screenshots/` (7), `tour-screenshots/` (8), `evidence-manifest.json` |
| Live surfaces in the video tour (8) | `record_evidence_tour` | Streamlit Verify, Gradio Verify, Allure local, Grafana, Prometheus, Phoenix, GitHub Pages, GitHub Actions — 8/8 OK |
| Recorded-video regression test | `tests/e2e/journeys/test_uj_006_journey_video.py` | passes in `uv run pytest -m e2e -q` (13 passed) |
