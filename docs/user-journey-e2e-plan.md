# User Journey E2E Test Plan (combined)

- **Date:** 2026-12-26
- **Inputs:** `docs/system-architecture.md` (current architecture, Part III journeys J1–J8, Part IV coverage, Part VI/VII evidence & CI) and `docs/user-journey-plan.md` (SDLC best practices for user-journey E2E tests)
- **Method:** `jeff-explore-code-skill` gap analysis → `jeff-sdd-ticket-skill` artefacts → `jeff-playwright-e2e-skill` + `jeff-feature-implementation-skill` delivery
- **Status:** P0–P2 implemented in this cycle

## 1. Scope: two kinds of journeys

| Kind | Document | IDs | Meaning |
|---|---|---|---|
| Tool-user journeys | `docs/system-architecture.md` Part III | J1–J8 | How an engineer sets up, runs, diagnoses, authors, maintains and audits journeys with this repo's tooling |
| Application journeys (E2E target) | this plan + `docs/user-journeys/` | UJ-001…UJ-005 | What the application under test (SauceDemo practice site) must do for a user |

The E2E suite described here tests the **application journeys** (UJ-001 login, UJ-002 sort order, UJ-003 cart count) using the **tooling and evidence model** described in `system-architecture.md` (Part VI traces/screenshots, Allure, Part VII CI). The LLM-agent layer (`tests/acceptance/test_scenarios.py`, S1–S3) stays as an exploratory, opt-in layer; deterministic scripted tests own the CI gates.

## 2. Gap analysis: `user-journey-plan.md` phase → current state → gap

| Plan phase | Current state (`system-architecture.md`) | Gap | Resolution |
|---|---|---|---|
| 1 Requirements | Journey goals exist only as scenario prose (`scenarios/*.md`) | No `REQ-xxx` statements | `docs/requirements/journey-requirements.md` |
| 2 Journey design | Part III J1–J8 (tool-user) + scenario files | No app-journey docs with actor/preconditions/steps | `docs/user-journeys/UJ-001…003-*.md` |
| 3 Acceptance criteria | `tests/acceptance/test_scenarios.py` asserts RESULT + 5 checks | No Given/When/Then, no negative/edge AC | `docs/acceptance-criteria/UJ-*.md` |
| 4 Test planning | Part IV §41 coverage matrix (J1–J8) | No app-journey positive/negative/edge matrix | `docs/test-matrix/traceability.md` |
| 5–6 Playwright implementation | LLM agent scenarios (non-deterministic) + LLM-free probe 02 | No deterministic scripted E2E suite | `tests/e2e/` with `pytest-playwright` pages + journeys |
| 7 Validation | `pytest -m acceptance` (LLM), probes, `scripts/verify.py` | Scripted E2E run in CI without GPU | CI job `e2e-scripted` (`.github/workflows/verify.yml`) |
| 8 Evidence | Trace zip, failure screenshot, Allure 3, Grafana, Phoenix | No requirement→test traceability matrix | `docs/test-matrix/traceability.md`; Allure + traces per test |
| 9 CI/CD | offline verification + gated LLM acceptance | No 3-level scripted pipeline (PR / main / pre-release) | smoke on PR/push, full regression on master, browser matrix documented |
| 10 Release / DoD | Gate reports G-1…G-5 | DoD checklist not tied to scripted E2E and approval gates | §6 below + `user-journey-plan.md` §7–§8 |

## 3. Decisions

| Decision | Choice | Reason |
|---|---|---|
| Test stack | **Python `pytest-playwright`** (0.10.0) | Matches the repo's Python 3.14 toolchain; avoids a second Node test project; the TypeScript layout in `user-journey-plan.md` §3–§4 is mirrored in Python |
| Deterministic vs LLM | Scripted tests gate CI; LLM-agent `tests/acceptance` remains exploratory | `user-journey-plan.md` §5 warns about flakiness; the LLM layer is slow and non-deterministic |
| Locators | Accessible/visible: `get_by_placeholder`, `get_by_role`, `[data-test=…]` | `jeff-playwright-e2e-skill` test design rules |
| Test data | Demo usernames and password are **read from the login page text** (no credentials in code) | Matches the existing prompt rule and the repo's no-secrets policy |
| Markers | `e2e`, `smoke` (critical happy path), `regression` (negative/edge) | PR pipeline runs `-m "e2e and smoke"`; full run uses `-m e2e` |
| Default pytest run | Unit only: `addopts = "-p no:phoenix -m 'not acceptance and not e2e'"` | Keeps `uv run pytest -q` fast and offline |
| Evidence | `--tracing=retain-on-failure --screenshot=only-on-failure --output=runs/e2e`; Allure results uploaded in CI | Aligns with `user-journey-plan.md` §5–§6 |

## 4. Phases and deliverables

| Phase | Deliverable | Skill | Exit criterion |
|---|---|---|---|
| P0 Gap analysis (this file) | `docs/user-journey-e2e-plan.md` | `jeff-explore-code-skill` | Gaps mapped to concrete files |
| P1 Journeys + AC + traceability | `docs/requirements/`, `docs/user-journeys/`, `docs/acceptance-criteria/`, `docs/test-matrix/` | `jeff-sdd-ticket-skill` | Every UJ has actor, preconditions, steps, Given/When/Then, test mapping |
| P2 Scripted E2E suite | `tests/e2e/pages/`, `tests/e2e/journeys/`, `tests/e2e/conftest.py` | `jeff-playwright-e2e-skill`, `jeff-feature-implementation-skill` | `uv run pytest -m e2e` green; default unit run unchanged |
| P3 Evidence | Allure results + traces/screenshots from the scripted suite; traceability matrix | `jeff-release-observability-skill` | Trace on failure, Allure attachments, matrix entries |
| P4 CI/CD levels | `.github/workflows/verify.yml` job `e2e-scripted` | `jeff-feature-implementation-skill` | PR runs smoke, master runs full regression; LLM acceptance still gated |
| P5 DoD + approval gates | Checklist below; human approval for AC changes | `jeff-sdlc-orchestrator-skill` | Release review uses the checklist |
| Closure | UJ-004 checkout, visual baselines, cross-browser CI, coverage, Allure Pages, LLM acceptance S1–S3 re-run | — | All Part VIII open items addressed; S1 207.6 s, S2 457.0 s, S3 373.6 s PASS via pytest |

## 5. Test data and environment

- Target: `https://www.saucedemo.com/` (public practice site; base URL set in `pyproject.toml` as `base_url`).
- Credentials: parsed from the login page's visible text (`[data-test='login-credentials']`, `[data-test='login-password']`) — never hardcoded.
- Isolation: each test starts on `/` and logs in independently; no reliance on previous tests.
- Determinism: no sleeps; state-based waits (`expect(...)`, bounded polling for sorted lists).

## 6. Definition of Done (adapted from `user-journey-plan.md` §8)

- [ ] Journey documented (`docs/user-journeys/` (`UJ-*.md`))
- [ ] Acceptance criteria approved (`docs/acceptance-criteria/` (`UJ-*.md`))
- [ ] Positive scenarios tested (marked `smoke`)
- [ ] Negative / edge scenarios tested where applicable (`regression`)
- [ ] Scripted E2E suite green (`uv run pytest -m e2e -q`)
- [ ] Tests independent and repeatable (fresh context per test)
- [ ] No unresolved critical defects in the scripted suite
- [ ] CI pipeline successful (`verify` workflow: offline + `e2e-scripted`; LLM acceptance opt-in)
- [ ] Evidence captured (trace/screenshot on failure; Allure results artifact)
- [ ] Requirements traceability complete (`docs/test-matrix/traceability.md`)
- [ ] Human review completed; AI did not alter acceptance criteria to make a failing test pass

## 7. Out of scope / follow-ups

- Cross-browser matrix: Chromium + Firefox verified locally (smoke 8 passed); WebKit + all three browsers run in CI job `e2e-cross-browser` (manual/tag) with `playwright install --with-deps`.
- S4 `checkout_total` remains excluded from the LLM agent suite; it is now covered by the scripted journey **UJ-004** (`tests/e2e/journeys/test_uj_004_checkout_total.py`).
- Visual baseline diffing (`tests/e2e/visual.py`, Chromium baselines), coverage (`verify.py --coverage`, 62% of `src/`) and GitHub Pages Allure publication (`allure-pages` job) are implemented.
- The LLM-agent acceptance suite still requires a self-hosted GPU runner (`ENABLE_ACCEPTANCE=true`).
