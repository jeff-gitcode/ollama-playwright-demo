# Journey Evidence Video — connected live evidence for UJ-001…UJ-004

- **Date:** 2026-12-27
- **Status:** implemented and verified (video + Allure report generated)
- **Skill note:** no `jeff-user-journey-video` skill exists in the installed skill set or the public skills registry. This pipeline follows the closest available guidance: **`jeff-agent-replay-skill`** (trace → replay → generated spec → assertions, stated coverage), **`jeff-playwright-e2e-skill`** (recordings are evidence: counts, duration, sampled frames) and the registry's `ikatkov/agent-skills@record-web-journey` idea.

## What it produces

One command records the scripted user journey (UJ-001 login, UJ-002 sort, UJ-003 cart, UJ-004 checkout) in a real browser, then tours every live evidence surface in the same recorded session and stitches everything into a single verified video with an Allure 3 report:

```bash
uv run python scripts/journey_evidence_video.py
# optional: --skip-tour  (journey video only)   --out-dir runs/journey-video
```

Outputs under `runs/journey-video/` (gitignored):

| Artefact | Meaning |
|---|---|
| `journey-evidence-video.mp4` | Combined video: recorded journey + live evidence tour (H.264, 1280x720, ~26.5 s) |
| `screenshots/01…07-*.png` | One screenshot per journey step |
| `tour-screenshots/01…07-*.png` | One screenshot per live evidence surface |
| `journey-trace.zip` | Playwright trace of the journey (screenshots + DOM snapshots) |
| `frames/` | Three sampled frames used to verify the video is non-blank and non-static |
| `evidence-manifest.json` | Connected manifest: commit, steps, clips, video verification, surface statuses |
| `allure-results/` + `allure-report/` | Allure 3 report with the video, trace, 14 screenshots and manifest attached |
| `index.html` | Overview page: video, journey steps, surface table, sampled frames, links |

## Connected components (all recorded live)

| Component | What the video shows | How it is verified |
|---|---|---|
| SauceDemo application | Login → sort → add 2 → cart → checkout totals → order confirmation with assertions | 7 steps recorded as `PASS` in the manifest; page objects from `tests/e2e/pages/` |
| Streamlit UI (`ui/app.py`) | **Verify a run** tab with checks and step table | Started by the orchestrator on `:8511` (`:8501` is occupied by another app on this host); waits for “Verification checks” |
| Gradio dashboard (`ui/gradio_app.py`) | **Verify a run** tab after clicking Verify | Started on `:7860`; waits for “Verification checks” |
| Allure 3 local report | Rendered report from the latest exported run logs | `http://127.0.0.1:8099/allure-report/index.html`; waits for “Allure Report” |
| Grafana *UI Journey Evidence* | Dashboard fed by the Prometheus exporter from `runs/*.log` | `:3300`; waits for “Total journey runs” |
| Prometheus | `journey_runs_total` query page | `:9190`; page title check |
| Arize Phoenix | UI showing exported OTel traces | `:6006`; page loaded |
| GitHub Pages Allure report | CI scripted E2E Allure report | https://jeff-gitcode.github.io/ollama-playwright-demo/; waits for “Allure Report” |

## Verification rules applied (`jeff-playwright-e2e-skill`)

- **Counts:** 7 journey steps PASS, 7/7 live surfaces OK, 14 screenshots, 3 sampled frames.
- **Media:** `ffprobe` checks codec (`h264`), resolution (`1280x720`), duration (26.52 s) and size (355,045 bytes).
- **Sampled frames:** frames at 10 %, 50 % and 90 % of the video are extracted, brightness-checked (not blank) and compared pairwise (all distinct).
- **Pytest e2e test:** `tests/e2e/journeys/test_uj_006_journey_video.py` records the journey in a worker thread, asserts 7 steps PASS, trace + video exist, and runs the same video verification (skipped when ffmpeg/ffprobe are unavailable).
- **Honesty:** a surface that cannot be reached is recorded as `ok: false` in the manifest with its error; the video verdict depends on the journey assertions and video verification only.

## Viewing the evidence

```bash
# serve the repo root locally (if not already running)
python3 -m http.server 8099 --bind 127.0.0.1
# then open:
#   http://127.0.0.1:8099/runs/journey-video/index.html
#   http://127.0.0.1:8099/runs/journey-video/journey-evidence-video.mp4
#   http://127.0.0.1:8099/runs/journey-video/allure-report/index.html
```

## Limits

- The video is a headless-browser recording; dashboards are toured sequentially after the journey (same video) rather than shown side-by-side.
- Streamlit/Gradio are started and stopped by the orchestrator; Grafana, Prometheus, Phoenix, the 8099 static server and the exporter must already be running (surfaces that are down are reported as failed).
- GitHub Pages shows the CI scripted E2E report (from the e2e-scripted job), not the local export.
- The combined video is silent (no narration); steps are labelled in the manifest, screenshots and index page.
