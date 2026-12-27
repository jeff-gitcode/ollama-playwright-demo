"""Generate a >=10-minute connected journey evidence video + Allure 3 report.

Chapters (recorded in real Chromium contexts and concatenated):
  1. Scripted user journey UJ-001…UJ-004 with readable pacing (video, trace, screenshots).
  2. Live LLM agent journey: the Streamlit "Run journey" tab streams a real agent run
     (default scenario login_demo.md); Streamlit is started with
     PHOENIX_COLLECTOR_ENDPOINT so the agent subprocess also exports Phoenix traces.
  3. Live evidence tour with dwell/scroll: Streamlit Verify, Gradio Verify, Allure 3,
     Grafana, Prometheus, Phoenix, GitHub Pages Allure and GitHub Actions.
  4. Summary dwell padded until the video reaches --min-duration seconds (default 600).

Usage:
    uv run python scripts/journey_evidence_video.py
    uv run python scripts/journey_evidence_video.py --min-duration 600 --dwell 30 --step-pause 6
    uv run python scripts/journey_evidence_video.py --skip-tour --no-live-agent
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.journey_video import (  # noqa: E402
    _Service,
    audio_stream_info,
    build_captions,
    build_video_allure_result,
    combine_videos,
    mux_narration_and_subtitles,
    record_evidence_tour,
    record_live_agent_journey,
    record_summary_dwell,
    run_recorded_journey,
    synthesize_narration,
    verify_video,
    video_duration_s,
    write_subtitles,
)

PHOENIX_ENDPOINT = "http://127.0.0.1:6006/v1/traces"


def _git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
        ).stdout.strip()
    except Exception:
        return ""


def _allure_generate(results_dir: Path, report_dir: Path) -> bool:
    candidates = [shutil.which("allure"), "/tmp/allurecheck/node_modules/.bin/allure"]
    cmd = next(([c] for c in candidates if c and Path(c).exists()), None) or ["npx", "--yes", "allure@3.34.1"]
    proc = subprocess.run(
        cmd + ["generate", str(results_dir), "-o", str(report_dir), "--clean"],
        capture_output=True, text=True,
    )
    if proc.returncode == 0:
        print(f"[allure] report generated: {report_dir}")
        return True
    print("[allure] generation failed:", (proc.stderr.strip().splitlines() or ["unknown"])[-1])
    return False


def _export_local_allure() -> bool:
    """Export all run logs into the repo-root allure-results and regenerate allure-report."""
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "export_allure.py"),
         "--runs-dir", str(ROOT / "runs"), "--out", str(ROOT / "allure-results"), "--clean"],
        cwd=ROOT, capture_output=True, text=True,
    )
    print("[allure-export]", (proc.stdout or proc.stderr).strip().splitlines()[-1] if (proc.stdout or proc.stderr).strip() else proc.returncode)
    return proc.returncode == 0 and _allure_generate(ROOT / "allure-results", ROOT / "allure-report")


def _surface_rows(surfaces: list[dict]) -> str:
    if not surfaces:
        return "<tr><td colspan='5'>tour skipped</td></tr>"
    return "".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            s["name"], "OK" if s["ok"] else "FAIL", s["title"], s["detail"],
            f"<a href='tour-screenshots/{Path(s['screenshot']).name}'>shot</a>" if s.get("screenshot") else "",
        )
        for s in surfaces
    )


def _step_items(steps: list[dict]) -> str:
    return "".join(
        f"<li><b>{s['index']:02d} {s['name']}</b> — {s['detail']} "
        f"(<a href='screenshots/{Path(s['screenshot']).name}'>screenshot</a>)</li>"
        for s in steps
    )


def _common_css() -> str:
    return "body{font-family:system-ui,Arial,sans-serif;margin:24px;max-width:1200px}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:6px 10px;font-size:14px}img{max-width:260px;margin:4px}"


def _write_summary(out_dir: Path, manifest: dict) -> None:
    live = manifest.get("live_agent")
    live_html = "skipped"
    if live:
        live_html = (
            f"scenario {live.get('scenario')} · verdict <b>{live.get('verdict')}</b> · "
            f"finished={live.get('finished')} · duration {live.get('duration_s')}s · ok={live.get('ok')}"
        )
        live_shots = "".join(f"<img src='live-screenshots/{Path(p).name}'>" for p in live.get("screenshots", []))
        live_html += f"<div>{live_shots}</div>"
    html = f"""<!doctype html><html><head><meta charset="utf-8"><title>Journey Evidence — Summary</title>
<style>{_common_css()}</style></head><body>
<h1>Journey Evidence Video — summary</h1>
<p>Generated {manifest['generated_at_utc']} · commit {manifest['commit']}</p>
<h2>1. Scripted journey (UJ-001…UJ-004)</h2><ol>{_step_items(manifest['journey']['steps'])}</ol>
<h2>2. Live LLM agent journey (Streamlit Run tab)</h2><p>{live_html}</p>
<h2>3. Live evidence surfaces</h2>
<table><tr><th>Surface</th><th>Status</th><th>Title</th><th>Detail</th><th>Screenshot</th></tr>{_surface_rows(manifest.get('surfaces', []))}</table>
<p>The complete video with all chapters is available in <code>index.html</code> / <code>journey-evidence-video.mp4</code>.</p>
</body></html>"""
    (out_dir / "summary.html").write_text(html, encoding="utf-8")


def _write_index(out_dir: Path, manifest: dict, video_name: str) -> None:
    verify = manifest["video"]["verification"]
    frames = "".join(
        f"<img src='frames/{Path(f['saved']).name}' title='{f['label']} brightness {f['brightness']}'>"
        for f in verify.get("frames", [])
    )
    live = manifest.get("live_agent")
    live_html = "skipped"
    if live:
        live_html = (
            f"scenario {live.get('scenario')} · verdict <b>{live.get('verdict')}</b> · "
            f"duration {live.get('duration_s')}s · ok={live.get('ok')} · "
            f"<a href='live-agent.json'>live-agent.json</a> · screenshots: "
            + ", ".join(f"<a href='live-screenshots/{Path(p).name}'>{Path(p).name}</a>" for p in live.get("screenshots", []))
        )
    clips = "".join(f"<li>{Path(c).name}</li>" for c in manifest["video"].get("clips", []))
    summary_link = " · summary: <a href='summary.html'>summary.html</a>" if (out_dir / "summary.html").exists() else ""
    subs = manifest["video"].get("subtitles") or {}
    audio_flag = (manifest["video"].get("audio") or {}).get("has_audio")
    html = f"""<!doctype html><html><head><meta charset="utf-8"><title>Journey Evidence Video</title>
<style>{_common_css()} video{{width:100%;max-width:1000px}}</style></head><body>
<h1>Journey Evidence Video — connected live evidence</h1>
<p>Generated {manifest['generated_at_utc']} · commit {manifest['commit']} · video: {verify.get('width')}x{verify.get('height')} {verify.get('codec')} {verify.get('duration_s')}s ({verify.get('size_bytes')} bytes) · video verified: <b>{verify.get('ok')}</b> · min duration met: <b>{manifest['video'].get('min_duration_met')}</b> · narration: {subs.get('voice')} ({subs.get('captions')} captions) · audio: <b>{audio_flag}</b> · subtitles: <a href="journey-evidence.srt">SRT</a> / <a href="journey-evidence.vtt">VTT</a></p>
<video controls src="{video_name}"><track kind="subtitles" src="journey-evidence.srt" srclang="en" label="English" default></video>
<p>Allure 3 report: <a href="allure-report/index.html">allure-report/index.html</a> · manifest: <a href="evidence-manifest.json">evidence-manifest.json</a> · trace: <a href="journey-trace.zip">journey-trace.zip</a>{summary_link}</p>
<h2>Chapters / clips</h2><ol>{clips}</ol>
<h2>1. Scripted journey (UJ-001…UJ-004)</h2><ol>{_step_items(manifest['journey']['steps'])}</ol>
<h2>2. Live LLM agent journey (Streamlit Run tab)</h2><p>{live_html}</p>
<h2>3. Live evidence surfaces</h2>
<table><tr><th>Surface</th><th>Status</th><th>Title</th><th>Detail</th><th>Screenshot</th></tr>{_surface_rows(manifest.get('surfaces', []))}</table>
<h2>Sampled video frames</h2><div>{frames}</div>
</body></html>"""
    (out_dir / "index.html").write_text(html, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default=str(ROOT / "runs" / "journey-video"))
    parser.add_argument("--min-duration", type=float, default=600.0, help="Minimum video length in seconds (default 600 = 10 min)")
    parser.add_argument("--dwell", type=float, default=40.0, help="Seconds to scroll on each evidence surface")
    parser.add_argument("--voice", default="en-US-AriaNeural", help="edge-tts voice for narration")
    parser.add_argument("--step-pause", type=float, default=6.0, help="Pause after each scripted journey step")
    parser.add_argument("--live-scenario", default="login_demo.md", help="Scenario for the live Streamlit agent run")
    parser.add_argument("--no-live-agent", action="store_true", help="Skip the live LLM agent chapter")
    parser.add_argument("--skip-tour", action="store_true", help="Skip the live evidence surface tour")
    parser.add_argument("--live-phoenix", action="store_true", help="Enable Phoenix tracing for the live LLM run (adds ~110 s import time)")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    for sub in (
        "screenshots", "video", "live-screenshots", "live-video",
        "tour-screenshots", "tour-video", "summary-video", "frames",
        "allure-results", "allure-report",
    ):
        target = out_dir / sub
        if target.exists():
            shutil.rmtree(target)
    for f in ("summary.html", "index.html", "evidence-manifest.json", "live-agent.json", "concat.txt"):
        if (out_dir / f).exists():
            (out_dir / f).unlink()
    out_dir.mkdir(parents=True, exist_ok=True)
    started_all = time.perf_counter()

    print("=== 1. record scripted journey video (UJ-001…UJ-004) ===")
    record = run_recorded_journey(out_dir, headless=True, step_pause_s=args.step_pause)

    services = [
        _Service(
            "streamlit", "http://127.0.0.1:8511/",
            [sys.executable, "-m", "streamlit", "run", "ui/app.py",
             "--server.headless", "true", "--server.port", "8511",
             "--browser.gatherUsageStats", "false"],
            "http://127.0.0.1:8511/_stcore/health",
            env=({"PHOENIX_COLLECTOR_ENDPOINT": PHOENIX_ENDPOINT} if args.live_phoenix else None),
        ),
        _Service(
            "gradio", "http://127.0.0.1:7860/",
            [sys.executable, "ui/gradio_app.py"],
            "http://127.0.0.1:7860/",
        ),
        _Service(
            "static", "http://127.0.0.1:8099/",
            [sys.executable, "-m", "http.server", "8099", "--bind", "127.0.0.1"],
            "http://127.0.0.1:8099/allure-report/index.html",
        ),
    ]
    clips = [record.video_path]
    live = None
    tour = []
    try:
        print("=== 2. live LLM agent journey via Streamlit Run tab ===")
        _export_local_allure()  # ensure Allure page exists before the tour
        if args.no_live_agent:
            print("live agent skipped")
        else:
            for svc in services:
                if svc.name == "streamlit":
                    ok = svc.ensure()
                    print(f"[service] streamlit ready={ok}")
            live, live_clip = record_live_agent_journey(
                out_dir, scenario=args.live_scenario, streamlit_url="http://127.0.0.1:8511/"
            )
            clips.append(live_clip)
            print(f"[live-agent] verdict={live['verdict']} finished={live['finished']} duration={live['duration_s']}s ok={live['ok']}")
            _export_local_allure()  # include the fresh agent run in the Allure report

        print("=== 3. live evidence tour ===")
        if args.skip_tour:
            print("tour skipped")
        else:
            tour, tour_clip = record_evidence_tour(
                out_dir, services=services, headless=True, dwell_s=args.dwell
            )
            if tour_clip:
                clips.append(tour_clip)
    finally:
        for svc in services:
            svc.stop()

    print("=== 4. combine + pad to minimum duration ===")
    combined = combine_videos(clips, out_dir / "journey-evidence-video")
    duration = video_duration_s(combined)
    print(f"combined duration before padding: {duration:.1f}s (min {args.min_duration:.0f}s)")
    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": _git_commit(),
        "journey": {
            "started_at_utc": record.started_at_utc,
            "duration_s": record.duration_s,
            "steps": [asdict(s) for s in record.steps],
            "video_clip": record.video_path,
            "trace": record.trace_path,
        },
        "live_agent": live,
        "surfaces": [asdict(s) for s in tour],
    }
    pad_used = False
    if duration < args.min_duration:
        pad_used = True
        need = args.min_duration - duration + 3.0
        print(f"recording summary dwell for {need:.1f}s to reach {args.min_duration:.0f}s")
        _write_summary(out_dir, manifest)
        pad_clip = record_summary_dwell(out_dir, out_dir / "summary.html", need, headless=True)
        clips.append(pad_clip)
        combined = combine_videos(clips, out_dir / "journey-evidence-video")
        duration = video_duration_s(combined)
    print(f"final combined duration: {duration:.1f}s")

    print("=== 5. subtitles + voice narration + verify ===")
    clip_durations = [video_duration_s(c) for c in clips]
    captions = build_captions(manifest, clip_durations, pad_used=pad_used)
    srt, vtt = write_subtitles(captions, out_dir)
    narration = synthesize_narration(captions, duration, out_dir, voice=args.voice)
    silent = out_dir / "journey-evidence-video-silent.mp4"
    if silent.exists():
        silent.unlink()
    shutil.move(str(combined), str(silent))
    combined = mux_narration_and_subtitles(
        silent, narration, srt, out_dir / "journey-evidence-video.mp4", out_dir
    )
    duration = video_duration_s(combined)
    video_ok = verify_video(combined, out_dir / "frames")
    audio = audio_stream_info(combined)
    video_ok["has_audio"] = audio.get("has_audio", False)
    if not audio.get("has_audio"):
        video_ok["errors"].append("no audio stream in narrated video")
        video_ok["ok"] = False
    min_met = duration >= args.min_duration
    if not min_met:
        video_ok["errors"].append(f"duration {duration:.1f}s < minimum {args.min_duration:.0f}s")
        video_ok["ok"] = False
    print(json.dumps({k: video_ok.get(k) for k in ("ok", "duration_s", "width", "height", "codec", "size_bytes", "distinct_frames", "has_audio", "errors")}, indent=2))
    print(f"captions: {len(captions)} | voice: {args.voice} | audio: {audio}")

    manifest["video"] = {
        "clips": clips,
        "combined": str(combined),
        "silent_video": str(silent),
        "verification": video_ok,
        "min_duration_met": min_met,
        "audio": audio,
        "subtitles": {"srt": str(srt), "vtt": str(vtt), "voice": args.voice, "captions": len(captions)},
    }
    (out_dir / "evidence-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    payload = build_video_allure_result(
        record, tour, combined, video_ok, manifest, out_dir / "allure-results", live_agent=live
    )
    allure_ok = _allure_generate(out_dir / "allure-results", out_dir / "allure-report")
    _write_index(out_dir, manifest, combined.name)

    surfaces_ok = sum(1 for s in tour if s.ok)
    journey_ok = all(s.result == "PASS" for s in record.steps)
    live_ok = live is None or bool(live.get("ok"))
    tour_ok = (not tour) or surfaces_ok == len(tour)
    print("=== summary ===")
    print(f"total wall time: {time.perf_counter() - started_all:.0f}s")
    print(f"journey steps: {len(record.steps)} (all PASS: {journey_ok})")
    print(f"live agent: {'skipped' if live is None else (live['verdict'] + ' ' + str(live['duration_s']) + 's ok=' + str(live['ok']))}")
    print(f"surfaces: {surfaces_ok}/{len(tour)} OK")
    print(f"video: {combined} ({video_ok.get('duration_s')}s, ok={video_ok.get('ok')}, min_duration_met={min_met})")
    print(f"subtitles: {srt} | {vtt} | voice={args.voice} ({len(captions)} captions) | audio={audio}")
    print(f"allure: {out_dir / 'allure-report' / 'index.html'} (ok={allure_ok}, result status={payload['status']})")
    print("serve: http://127.0.0.1:8099/runs/journey-video/index.html | .../journey-evidence-video.mp4 | .../allure-report/index.html")
    ok = video_ok.get("ok") and journey_ok and live_ok and tour_ok and allure_ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
