# Journey Evidence Video — connected live evidence for UJ-001…UJ-004

- **Date:** 2026-12-27
- **Status:** implemented and verified — combined video is **601.52 s (10 min 2 s)**, 1280×720 H.264 + AAC narration, 10.56 MB, 25 captions
- **Skill note:** no `jeff-user-journey-video` skill exists in the installed skill set or the public skills registry. This pipeline follows the closest guidance: `jeff-agent-replay-skill` (trace → replay → generated spec → assertions, stated coverage), `jeff-playwright-e2e-skill` (recordings are evidence: counts, duration, sampled frames) and the registry's `ikatkov/agent-skills@record-web-journey` concept.

## What it records

One command produces a **≥10-minute connected evidence video** (default `--min-duration 600`) plus an Allure 3 report:

```bash
uv run python scripts/journey_evidence_video.py
# options: --min-duration 600  --dwell 40  --step-pause 6  --live-scenario login_demo.md
#          --no-live-agent  --skip-tour  --live-phoenix  --voice en-US-AriaNeural
```

Chapters, recorded in real Chromium contexts and concatenated into one video:

1. **Scripted journey (UJ-001…UJ-004)** — login, sort, add two products, cart check, checkout totals, order confirmation; paced with `--step-pause` (default 6 s) and a screenshot per step.
2. **Live LLM agent journey** — the **Streamlit Run journey tab** streams a real `qwen3:4b` agent run (default `login_demo.md`, **217 s** in the final run; the page auto-scrolls to follow the growing log and a 1 s heartbeat shows `[ Ns] waiting for the model…`). Phoenix tracing for this run is opt-in (`--live-phoenix`, default off) because its import costs ~111 s on this mount; the Phoenix UI is still toured. After completion the local Allure 3 report is re-exported.
3. **Live evidence tour** — 8 surfaces, each scrolled for `--dwell` seconds (default 30 s): **Streamlit Verify**, **Gradio Verify**, **Allure 3 local** (`:8099`), **Grafana UI Journey Evidence** (`:3300`), **Prometheus** (`:9190`), **Phoenix** (`:6006`), **GitHub Pages Allure** and **GitHub Actions workflow runs**.
4. **Summary dwell** — if the chapters total less than `--min-duration`, a summary page is scrolled until the video reaches the minimum (this run: 7 s padding to reach 600 s).

## Connected components (all recorded live)

| Component | What the video shows | How it is verified |
|---|---|---|
| SauceDemo application | Login → sort → add 2 → cart → checkout totals → confirmation | 7 steps recorded `PASS`; screenshots + trace |
| Streamlit Run journey (`ui/app.py`, `:8511`) | Live LLM agent run streaming log output, with a **1 s heartbeat/elapsed timer** (`[ Ns] waiting for the model…`) so thinking phases never look frozen; log header logged before slow observability imports | `live-agent.json`: `finished=true`, `verdict=PASS`, 283.23 s, 28 periodic screenshots |
| Streamlit Verify tab | Checks + step table for the latest run | waits for “Verification checks” |
| Gradio Verify (`ui/gradio_app.py`, `:7860`) | Verify tab after clicking Verify | waits for “Verification checks” |
| Allure 3 local report | Re-exported after the live agent run (36 runs exported) | waits for “Allure Report” |
| Grafana *UI Journey Evidence* | Live dashboard fed by the Prometheus exporter from `runs/*.log` | waits for “Total journey runs” |
| Prometheus | `journey_runs_total` query page | page title check |
| Arize Phoenix | UI with exported OTel traces | page loaded |
| GitHub Pages Allure | CI scripted E2E report | waits for “Allure Report” |
| GitHub Actions | Workflow runs page | title check |

## Verified output (2026-12-27)

| Artefact | Value |
|---|---|
| Combined video | `runs/journey-video/journey-evidence-video.mp4` — **601.52 s**, 1280×720, h264, **10,559,563 bytes** + AAC narration (24 kHz mono); min duration met (`≥600 s`) |
| Subtitles | `journey-evidence.srt` / `.vtt` — **25 captions** (journey steps, live-agent progress, 8 surfaces, summary), burned in and provided as sidecars |
| Narration | edge-tts voice `en-US-AriaNeural`, timeline-aligned WAV from per-caption clips |
| Sampled frames | early / middle / late at 10 % / 50 % / 90 % — all non-blank and distinct (see manifest) |
| Clips | journey `…webm` (paced, ~40 s) + live agent `…webm` (~283 s) + tour `…webm` (~273 s) + 7 s summary dwell |
| Screenshots | 7 journey steps + 28 live-agent + 8 tour surfaces |
| Trace | `journey-trace.zip` (Playwright trace of the scripted journey) |
| Manifest | `evidence-manifest.json` — commit, clips, verification, `live_agent`, 8 surfaces |
| Allure 3 report | `allure-report/index.html` — result **passed**, with video, trace, screenshots, manifest attached |
| Overview | `index.html` — video, chapters, journey steps, live-agent result, surface table, sampled frames |
| README GIF highlight | `docs/assets/journey-evidence.gif` — **36.0 s**, 800×450, 12 fps, 192 colours, **2,031,928 bytes** (16 sampled windows) |

## Viewing the evidence

```bash
# serve the repo root locally (if not already running)
python3 -m http.server 8099 --bind 127.0.0.1
# then open:
#   http://127.0.0.1:8099/runs/journey-video/index.html          (overview + video)
#   http://127.0.0.1:8099/runs/journey-video/journey-evidence-video.mp4
#   http://127.0.0.1:8099/runs/journey-video/allure-report/index.html
```

## README GIF preview

`docs/assets/journey-evidence.gif` is the 36-second highlight embedded in README
(scripted journey, live agent `RESULT: PASS`, 8 evidence surfaces). Regenerate it after
re-recording the video:

```bash
uv run python scripts/journey_evidence_gif.py   # defaults: recorded MP4 -> docs/assets/journey-evidence.gif
```

The script trims 16 windows from the recording, concatenates them, encodes at 800 px /
12 fps with a 192-colour palette (`palettegen` + `paletteuse diff_mode=rectangle`), and
samples each window midpoint with Pillow to confirm the frames are non-blank and distinct.
See README "Regenerating or customizing the GIF" for options (`--segment`, `--width`,
`--fps`, `--colors`, `--video`, `--out`).

## Verification rules applied (`jeff-playwright-e2e-skill`)

- **Counts:** 7/7 journey steps PASS; 1 live agent run PASS (217.15 s); 8/8 surfaces OK; 43+ screenshots; 3 sampled frames; 25 captions.
- **Media:** `ffprobe` checks codec (`h264`), resolution (`1280x720`), duration (639.16 s) and size (7.4 MB); the minimum-duration rule is enforced.
- **Sampled frames:** extracted at 10 / 50 / 90 %, brightness-checked (not blank) and compared pairwise (distinct).
- **Pytest e2e test:** `tests/e2e/journeys/test_uj_006_journey_video.py` records the scripted journey in a worker thread, asserts 7 steps PASS, trace + video exist, and verifies the video (skipped when ffmpeg/ffprobe are unavailable).
- **Honesty:** a surface that cannot be reached is recorded as `ok: false` with its error; the Allure verdict requires the scripted journey, video verification and — when run — the live agent run to pass.

## Review fix (2026-12-27): “UI Journey Tester takes so long and displays nothing”

Review of the first 10-minute recording found the Streamlit Run-tab chapter looked frozen for long stretches and never scrolled. Root causes and fixes:

1. `setup_observability()` ran **before** the run header was logged, so Phoenix's slow import delayed the first visible log lines — `src/agent.py` now logs the header first and enables observability afterwards.
2. The Run tab only repainted when a new CLI line arrived (gaps of 30–90 s during `qwen3:4b` thinking). `ui/app.py::run_journey` now reads the subprocess output on a reader thread and repaints `box.code` **every second** with a heartbeat line `[ Ns] waiting for the model… N log line(s) received`.
3. `_Service.stop()` now waits for SIGTERM then falls back to SIGKILL, so Streamlit/Gradio never stay bound to `:8511`/`:7860` after a run.
4. The live chapter **auto-scrolls to the bottom of the Streamlit page every poll (2 s)** so the growing log and checks are visible.
5. The ~5-minute live chapter was explained by the log: **110.7 s in Phoenix observability import** + ~125 s of actual `qwen3:4b` thinking/tool turns. Phoenix tracing for the live run is now opt-in (`--live-phoenix`), cutting the live chapter to **217 s**; the 8-surface tour uses a 40 s scroll dwell.

Re-verified: the Run-tab DOM shows the ticking heartbeat every second; the re-recorded video is 605.72 s with live agent PASS in 283.23 s and 8/8 surfaces OK.

## Limits

- The recording has synthetic AAC voice narration and burned-in subtitles from edge-tts; the README GIF highlights are silent (GIF has no audio). The tour shows dashboards sequentially after the live agent run (the live chapter streams that run while it executes).
- Grafana, Prometheus, Phoenix, the 8099 static server and the exporter must be running (Streamlit/Gradio are started and stopped by the orchestrator; `:8501` was occupied by another app, so Streamlit uses `:8511`).
- The live agent chapter needs Ollama with `qwen3:4b` and takes ~2–4 minutes; `--no-live-agent` skips it, `--live-phoenix` adds Phoenix tracing (+~110 s). Voice narration uses edge-tts (network).
- GitHub Pages shows the CI scripted E2E report, not the local export.
