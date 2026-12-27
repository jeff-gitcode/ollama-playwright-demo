"""UJ-006 / evidence — record the full scripted journey as a verified video."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from src.journey_video import run_recorded_journey_in_thread, verify_video

pytestmark = pytest.mark.e2e


@pytest.mark.regression
def test_uj_006_full_journey_recorded_as_verified_video(tmp_path: Path) -> None:
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        pytest.skip("ffmpeg/ffprobe not available for video verification")
    record = run_recorded_journey_in_thread(tmp_path / "journey-video", headless=True)

    assert len(record.steps) == 7
    assert all(step.result == "PASS" for step in record.steps)
    assert all(Path(step.screenshot).exists() for step in record.steps if step.screenshot)

    video = Path(record.video_path or "")
    trace = Path(record.trace_path or "")
    assert video.exists() and video.stat().st_size > 0
    assert trace.exists() and trace.stat().st_size > 0

    verification = verify_video(video, tmp_path / "frames")
    assert verification["ok"], verification
    assert verification["distinct_frames"] is True
    assert verification["duration_s"] >= 2.0
