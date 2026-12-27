# Lessons Learned — Building and Auditing the Ollama + Playwright UI Test Agent

- **Date:** 2026-12-27
- **Scope:** what this project taught us about local LLM agents, Playwright tooling, verification, evidence, and documentation
- **Evidence trails:** `docs/gate-report-g1-g2.md`, `-g3.md`, `-g4.md`, `-g5.md`, `docs/system-architecture.md` (Parts I–VIII), `docs/user-journey-e2e-plan.md`, `docs/test-matrix/traceability.md`, and run logs in `runs/`

## 1. Audit the real environment before trusting a recipe

The article's recipe looked simple, but the installed `langchain-community 0.4.2` toolkit had **7 tools and no fill/select tool**; `click_element`'s `visible_only=True` appends `>> visible=1`, which matched **0 elements** in Playwright 1.66.1; its 1 s timeout failed on login submit; and `create_async_playwright_browser` is synchronous (unusable inside the async agent loop). These surfaced only by reading installed source and probing the live site — the cart page has no subtotal, and the SPA renders after the URL changes.

**Lesson:** probe the library, the browser, and the target application before designing; record each finding as an evidence-backed delta.

## 2. Separate the deterministic gate from the non-deterministic explorer

- `qwen3:4b` thinking was slow (143–477 s) but the only reliable model; `qwen2.5:7b` was fast on S1 (56 s) but failed S2; `reasoning=False` was worse; smaller models failed in different ways.
- The same prompt passed, then failed S3 once (bare `button` click opened a menu, and the model finished with prose `\boxed{FAIL}`), then passed after one generic selector rule.
- The scripted `pytest-playwright` suite (UJ-001…UJ-005 + UJ-006 evidence video, 13 tests, ~19–23 s) owns the CI gate; LLM acceptance (S1–S3, 207–457 s each) is exploratory and opt-in on a GPU runner.

**Lesson:** don't use a probabilistic agent where a deterministic test can prove the claim; use the agent for exploration and relationship assertions.

## 3. Contracts must be strict and machine-checked

Accumulating assistant text across turns produced false PASSes; a conditional sentence `RESULT: PASS if …` was accepted by a loose regex. The fix: parse **only the final assistant message without tool calls**, anchor `RESULT:` to the whole line, and unit-test malformed verdicts. Tool failures returned as strings let the model recover; crashes (malformed selector) correctly become exit 2.

**Lesson:** define the output contract tightly, test its edge cases, and never trust a verdict without the log evidence behind it (an ungrounded S3 PASS was caught by manual log review).

## 4. Guardrails beat prompt hope

qwen3 batched five tool calls into one message; LangGraph ran them in parallel and fill/click raced the page load. The fix was structural — `SingleToolCallMiddleware` trims to one tool call per turn — alongside a prompt rule.

**Lesson:** when a failure mode can be prevented structurally (middleware, strict parser, schema), don't rely on prompt wording alone. Likewise, read credentials from page text instead of embedding them.

## 5. Prove every step with commands; docs drift fast

Test counts (41 → 53 → 67), prompt contracts, line numbers and statuses went stale repeatedly. In-repo checks (`scripts/verify.py`: pytest, Markdown refs, CJK, Mermaid) and Mermaid CLI validation caught broken references, a re-inserted removed URL, and a broken sequence diagram (`;` is a Mermaid statement separator; HTML entities contain `;`).

**Lesson:** treat docs like code — validate links, diagrams, counts and language in CI; record rationale in gate reports and deltas.

## 6. Tooling choices have hidden costs

- Allure 3 is Node-based (`allure@3.34.1`); the legacy `allure-commandline` needs Java (not installed).
- Arize Phoenix ships a `pytest11` plugin that hangs pytest startup → `-p no:phoenix`.
- Ports 3000/9090/8000 were already used → 3300/9190/8100; containers need the exporter bound to `0.0.0.0` plus `host.docker.internal`.
- GitHub Pages must be enabled (`build_type=workflow`) before `deploy-pages` works.
- `.gitignore` had `*.png`, silently excluding visual baselines until a `!` exception was added.
- Shell hazards: `pkill -f` matched and killed our own shell; `UID` is readonly; unquoted heredocs expand `$` and backticks.

**Lesson:** one primary UI is enough. Adding Gradio, Allure, Grafana and Phoenix was useful, but the biggest value came later from closing verification gaps (acceptance layer, CI, baselines, coverage).

## 7. Process lessons

- Gates G-1…G-5 prevented building on unverified layers; each failure became a documented delta with evidence.
- Human spot-checks of PASS evidence are required; automation was added afterwards.
- Prompt changes are behaviour changes: after adding the bare-tag selector rule we re-ran S1–S3 acceptance to confirm no regressions.
- The AI must never change acceptance criteria to make a failing test pass; fix selector guidance or the test harness instead.

## 8. Prompt and documentation changes triggered by these lessons

| Lesson | Change | File |
|---|---|---|
| Toolkit capability gaps | Custom `fill_element`/`select_option`, `get_elements` defaults, click override, host allowlist | `src/tools.py` |
| Parallel tool-call race | `SingleToolCallMiddleware` + one-tool-per-turn prompt rule | `src/agent.py`, `src/prompts.py` |
| False PASS on loose diagnostic checks | Final-message-only parsing, strict whole-line `RESULT_RE` | `src/agent.py`, `tests/test_result_parser.py` |
| Credentials, selector hygiene, dropdown values, link inspection, observed-evidence rules | Prompt rules + substring tests | `src/prompts.py`, `tests/test_prompts.py`, `docs/target-state-spec.md` |
| S3 bare `button` failure | Rule: never pass a bare tag selector; narrow by text or `data-test`/id | `src/prompts.py` |
| S3 boxed/prose final line | Rule: the final line must contain no other text, bullets, or boxed formatting | `src/prompts.py` |
| Docs drift | `scripts/verify.py` (pytest + Markdown refs + Mermaid), traceability matrix, gate reports, plan docs | `scripts/verify.py`, `docs/user-journey-e2e-plan.md`, `docs/test-matrix/traceability.md` |
| Non-deterministic scenario runs | Opt-in pytest acceptance layer + deterministic `pytest-playwright` E2E UJ-001…UJ-005 | `tests/acceptance/`, `tests/e2e/` |
| CI without a GPU | Offline verification job, scripted E2E job, cross-browser job, Allure Pages deploy, gated LLM acceptance job | `.github/workflows/verify.yml` |

## 9. What we'd do differently next time

1. Start with the strict `RESULT` parser and single-tool-call middleware from day one.
2. Do the capability audit before following an article's recipe.
3. Add the acceptance pytest layer and CI before building extra dashboards.
4. Put timestamps on every log event and build a verification script immediately.
5. Keep shared helpers pure and unit-tested (`logview`, `allure_export`, `metrics`, `telemetry`).
6. Check `git status` and ignore rules after adding any binary/baseline asset.
7. Assume the model will be wrong sometimes: design recovery paths and human spot-checks of evidence.
8. Treat the README as a deliverable: write the general-purpose path first, and back every documented flow and visual with a verified, reproducible asset.

## 10. Quick checklist for future sessions

- [ ] Probe environment and dependency versions before coding against an example
- [ ] Write the spec and plan before implementation; keep decisions in a delta table
- [ ] Guardrail the agent loop (one tool call per turn, loop/time bounds, cleanup in `finally`)
- [ ] Parse verdicts strictly; unit-test malformed outputs
- [ ] Keep scripted deterministic tests as the gate; LLM tests stay opt-in
- [ ] Record evidence (logs, traces, screenshots, Allure) and a requirement→test traceability matrix
- [ ] Validate Markdown, Mermaid, refs, and counts in CI
- [ ] Review git status for ignored/untracked assets before committing
- [ ] Make the README work for a different app, not only the bundled demo (task/scenario, config, outputs, API, UIs, extension points)
- [ ] Codify derived media (GIFs/previews) in a script; verify size, frame counts and sampled frames
- [ ] Capture screenshots from live UI/dashboard surfaces; validate DOM text and image stats, crop, and optimize
- [ ] Stop temporary servers by PID and verify ports after cleanup

## 11. Session 2 — making the project usable and visible (2026-12-27)

A follow-up session turned demo-centric docs into general-purpose documentation,
published the 10-minute evidence video as a README GIF, and added screenshots for every
UI/dashboard/tooling surface. What it taught:

### 11.1 A demo README is not a product README

The README explained the SauceDemo journeys and evidence pipeline, but not how to point
the agent at another app. The new `Use it on your own web app (general purpose)` section
covers the real user path: inline task vs plain-text scenario file, how to write a
verifiable goal, the 9-tool capability table, configuration, exit codes/evidence, the
Python API (`run_task` + `Settings`), the UI entry points, and extension points. A
minimal non-SauceDemo starter (`scenarios/example_domain.md`) is verified through the
CLI (69.1 s, 2 tool calls, PASS) and both UIs (Streamlit 77.6 s, Gradio 109.3 s, PASS).

**Lesson:** document the generic path first (task → run → result → evidence → adapt) and
present the bundled demo as an example of it; back each documented flow with one cheap,
repeatable run against a non-demo target.

### 11.2 Derived media must be scripted, sized and verified

A full 10-minute GIF would be roughly 20 MB at README quality (a 36 s 640 px test was
1.24 MB; linear scaling ×16.7). Instead `scripts/journey_evidence_gif.py` trims 16
highlight windows (35.8 s total), concatenates them, and encodes 800×450 at 12 fps with
a 192-colour shared palette (`palettegen stats_mode=diff`, `paletteuse
dither=bayer:diff_mode=rectangle`). Direct encoding from the source produced 2.03 MB;
a two-pass version through a crf-20 intermediate MP4 produced 2.31 MB — the simpler
direct filter graph was also smaller. The script samples each window's midpoint with
Pillow (non-blank via mean/stddev, distinct via MD5), and 13 unit tests cover segment
parsing, filter construction, missing input, and a real ffmpeg smoke render from
synthetic video.

**Lesson:** make every derived/summary asset reproducible from its source with a
checked-in script, verify it mechanically (size, frame count, sampled frames), and ship
a highlight rather than a huge full-length GIF in a README.

### 11.3 Screenshots are evidence too — capture live and validate mechanically

Eleven README screenshots were captured from running surfaces: Streamlit Verify, Gradio
Run + Verify, Playwright Trace Viewer, journey evidence overview, Allure result detail,
Grafana, Prometheus, Phoenix, GitHub Pages Allure, and GitHub Actions. Reusing the
evidence tour's wait conditions (`_surface_*` in `src/journey_video.py`) made capture
reliable; each capture also logged the page title/body excerpt, and Pillow checked
dimensions, mean, stddev and content bands. Practical pitfalls found:

- Streamlit scrolls inside its own container: `full_page=True` at a 1000 px viewport
  captured only 1000 px. Capture with a tall viewport (1500 px) and crop the excess
  whitespace (1500 → 940 px).
- Gradio scrolls the document, so `full_page=True` works (1867 px); crop the raw-log
  block to keep the README image compact (1867 → 1425 px).
- Wait for explicit DOM text (`RESULT: PASS`, `Verification checks`) plus a settle delay;
  a Gradio Verify click needed ~3 s before the checks rendered.
- Stop started servers by PID (saved in files), then check listening ports. `pkill -f`
  matched the cleanup shell itself and returned exit -15 while leaving children alive —
  the same shell hazard as §6.
- `.gitignore` `*.png` caught the new screenshots again; add a narrow negation
  (`!docs/assets/screenshots/*.png`) and confirm with `git check-ignore -v`.
- When images cannot be visually inspected, assert content from the live DOM text plus
  image statistics, and crop/title captions from observed values.

**Lesson:** treat screenshots as checked evidence: capture from live services with
explicit wait conditions, validate with DOM text and image stats, crop/optimize, and
verify ignore rules before committing.

### 11.4 Keep derived docs honest

While editing, `docs/user-journey-video-evidence.md` still said "The video is silent"
after AAC narration had been added, and `docs/demo/` still said four scenario files and
53 unit tests after `example_domain.md` and the GIF tests landed. Update stale sections
in the same change that makes them stale, and re-run the command before writing counts.

### 11.5 Changes from this session

| Area | Change | Files |
|---|---|---|
| General-purpose guide | 7-step guide, tool/config tables, Python API, starter scenario | `README.md`, `scenarios/example_domain.md` |
| GIF pipeline | Highlight script, 13 unit/smoke tests, 36 s README GIF | `scripts/journey_evidence_gif.py`, `tests/test_journey_evidence_gif.py`, `docs/assets/journey-evidence.gif` |
| Screenshots | 12 PNGs (1 general-purpose + 11 surfaces) embedded by README section | `docs/assets/general-purpose-usage.png`, `docs/assets/screenshots/` |
| Ignore rules | Allow `docs/assets/*.png` and `docs/assets/screenshots/*.png` | `.gitignore` |
| Docs sync | GIF regeneration, silent-video fix, scenario/unit/e2e counts | `docs/user-journey-video-evidence.md`, `docs/demo/README.md`, `docs/demo/docs/02-prerequisites.md`, `06-demo-scenarios.md`, `08-verification.md` |
