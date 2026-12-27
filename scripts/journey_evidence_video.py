"""Generate a journey evidence video: recorded E2E journey + live dashboards + Allure 3 report.

Usage:
    uv run python scripts/journey_evidence_video.py
    uv run python scripts/journey_evidence_video.py --skip-tour

Outputs (all under runs/journey-video/ by default, gitignored):
    journey-evidence-video.mp4      combined video: scripted journey + live evidence tour
    screenshots/                     per-step screenshots of the journey
    tour-screenshots/                per-surface screenshots (Streamlit, Gradio, Allure, Grafana, Prometheus, Phoenix, GitHub Pages)
    journey-trace.zip                Playwright trace of the journey
    evidence-manifest.json           connected manifest: steps, video verification, surface status
    allure-results/ + allure-report/ Allure 3 report with the video and all evidence attached
    index.html                       overview page (video + screenshots + links)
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
    build_video_allure_result,
    combine_videos,
    record_evidence_tour,
    run_recorded_journey,
    verify_video,
)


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


def _write_index(out_dir: Path, manifest: dict, video_name: str) -> None:
    video_rel = video_name
    rows = "".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            s["name"],
            "OK" if s["ok"] else "FAIL",
            s["title"],
            s["detail"],
            f'<a href="{Path(s["screenshot"]).name if s.get("screenshot") else ""}">shot</a>' if s.get("screenshot") else "",
        )
        for s in manifest["surfaces"]
    ) or "<tr><td colspan='5'>tour skipped</td></tr>"
    steps = "".join(
        f"<li><b>{s['index']:02d} {s['name']}</b> — {s['detail']} "
        f"(<a href='screenshots/{Path(s['screenshot']).name}'>screenshot</a>)</li>"
        for s in manifest["journey"]["steps"]
    )
    verify = manifest["video"]["verification"]
    frames = "".join(
        f"<img src='frames/{Path(f['saved']).name}' width='240' title='{f['label']} brightness {f['brightness']}'>"
        for f in verify.get("frames", [])
    )
    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Journey Evidence Video</title>
<style>body{{font-family:system-ui,Arial,sans-serif;margin:24px;max-width:1200px}}video{{width:100%;max-width:1000px}}table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:6px 10px;font-size:14px}}</style>
</head><body>
<h1>Journey Evidence Video — UJ-001…UJ-004 + live evidence surfaces</h1>
<p>Generated {manifest['generated_at_utc']} · commit {manifest['commit']} · video: {verify.get('width')}x{verify.get('height')} {verify.get('codec')} {verify.get('duration_s')}s ({verify.get('size_bytes')} bytes) · video verified: <b>{verify.get('ok')}</b></p>
<video controls src="{video_rel}"></video>
<p>Allure 3 report: <a href="allure-report/index.html">allure-report/index.html</a> · manifest: <a href="evidence-manifest.json">evidence-manifest.json</a> · trace: <a href="journey-trace.zip">journey-trace.zip</a></p>
<h2>Journey steps (recorded)</h2><ol>{steps}</ol>
<h2>Live evidence surfaces (recorded in the tour)</h2>
<table><tr><th>Surface</th><th>Status</th><th>Title</th><th>Detail</th><th>Screenshot</th></tr>{rows}</table>
<h2>Sampled video frames</h2><div>{frames}</div>
</body></html>
"""
    (out_dir / "index.html").write_text(html, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default=str(ROOT / "runs" / "journey-video"))
    parser.add_argument("--skip-tour", action="store_true", help="Record only the scripted journey (no dashboards)")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    for sub in ("screenshots", "video", "tour-screenshots", "tour-video", "frames", "allure-results", "allure-report"):
        target = out_dir / sub
        if target.exists():
            shutil.rmtree(target)
    out_dir.mkdir(parents=True, exist_ok=True)

    print("=== 1. record scripted journey video (UJ-001…UJ-004) ===")
    record = run_recorded_journey(out_dir, headless=True)

    tour = []
    tour_video = None
    if not args.skip_tour:
        print("=== 2. record live evidence tour ===")
        services = [
            _Service(
                "streamlit",
                "http://127.0.0.1:8511/",
                [
                    sys.executable, "-m", "streamlit", "run", "ui/app.py",
                    "--server.headless", "true", "--server.port", "8511",
                    "--browser.gatherUsageStats", "false",
                ],
                "http://127.0.0.1:8511/_stcore/health",
            ),
            _Service(
                "gradio",
                "http://127.0.0.1:7860/",
                [sys.executable, "ui/gradio_app.py"],
                "http://127.0.0.1:7860/",
            ),
        ]
        try:
            tour, tour_video = record_evidence_tour(out_dir, services=services, headless=True)
        finally:
            for svc in services:
                svc.stop()
    else:
        print("=== 2. evidence tour skipped ===")

    print("=== 3. combine + verify video ===")
    clips = [record.video_path] + ([tour_video] if tour_video else [])
    combined = combine_videos(clips, out_dir / "journey-evidence-video")
    video_ok = verify_video(combined, out_dir / "frames")
    print(json.dumps({k: video_ok[k] for k in ("ok", "duration_s", "width", "height", "codec", "size_bytes", "distinct_frames", "errors")}, indent=2))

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
        "video": {"clips": clips, "combined": str(combined), "verification": video_ok},
        "surfaces": [asdict(s) for s in tour],
    }
    (out_dir / "evidence-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print("=== 4. Allure 3 report ===")
    payload = build_video_allure_result(record, tour, combined, video_ok, manifest, out_dir / "allure-results")
    allure_ok = _allure_generate(out_dir / "allure-results", out_dir / "allure-report")

    _write_index(out_dir, manifest, combined.name)

    surfaces_ok = sum(1 for s in tour if s.ok)
    print("=== summary ===")
    print(f"journey steps: {len(record.steps)} (all PASS: {all(s.result == 'PASS' for s in record.steps)})")
    print(f"video: {combined} ({video_ok.get('duration_s')}s, ok={video_ok.get('ok')})")
    print(f"surfaces: {surfaces_ok}/{len(tour)} OK")
    print(f"allure: {out_dir / 'allure-report' / 'index.html'} (ok={allure_ok}, result status={payload['status']})")
    print(f"overview: {out_dir / 'index.html'}")
    print(f"serve URLs: http://127.0.0.1:8099/runs/journey-video/index.html | .../journey-evidence-video.mp4 | .../allure-report/index.html")
    return 0 if (video_ok.get("ok") and all(s.result == "PASS" for s in record.steps) and allure_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
