# User guide

## Navigation
- Entry URL: Streamlit `http://localhost:8501` (primary), Gradio `http://127.0.0.1:7860`, or the CLI `uv run python -m src.cli --scenario scenarios/login_demo.md`
- Primary menu: **Run journey** and **Verify a run** tabs

## Core workflow
1. Start a UI: `uv run streamlit run ui/app.py` (or `uv run python ui/gradio_app.py`).
2. In **Run journey** choose the scenario, model (`qwen3:4b`), headless, timeout and reasoning mode, press **Run journey**, and watch the live log.
3. In **Verify a run** (or the **Latest run** panel) read the verdict, the five verification checks, the step table, the failure screenshot, and open or download the Playwright trace. From the CLI: `uv run python -m src.cli --scenario scenarios/login_demo.md [--headless] [--no-trace] [--video] [--model NAME] [--timeout SECONDS]`.

## Expected output
- Exit code `0` with `RESULT: PASS`, `1` with `RESULT: FAIL`, `2` for timeout, error or missing RESULT.
- Log footer lines `# duration_s`, `# tool_calls`, `# trace`, `# screenshot` (on failure), `# error`, `# result`.
- Typical durations: scripted E2E smoke ~9–12 s; LLM acceptance S1 200–223 s, S2 457 s, S3 374 s.

## Screenshots
![UI screenshot placeholder — replace with a current capture](../assets/screenshots/placeholder.svg)

Replace the placeholder with a real screenshot and redact sensitive values. No real UI screenshot is committed; visual verification of the UIs is NOT VERIFIED.

## Limitations
The agent is slow and non-deterministic; it is not a release gate. A single run can misread the page (one S3 run clicked a bare `button` and failed). Dashboards are localhost-only; Phoenix needs the optional extra and starts slowly (~100 s on this mount); Allure needs Node/npx; traces and screenshots are gitignored.
