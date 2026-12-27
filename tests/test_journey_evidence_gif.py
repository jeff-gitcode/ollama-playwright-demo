"""Unit and smoke tests for scripts/journey_evidence_gif.py."""

from __future__ import annotations

import shutil
import subprocess

import pytest

from scripts.journey_evidence_gif import (
    DEFAULT_SEGMENTS,
    build_filter,
    convert,
    parse_segment,
)


def test_default_segments_cover_chapters_within_video():
    assert len(DEFAULT_SEGMENTS) == 16
    total = sum(end - start for start, end in DEFAULT_SEGMENTS)
    assert total == pytest.approx(35.8)
    assert all(0 <= start < end <= 601.52 for start, end in DEFAULT_SEGMENTS)
    # Chronological, non-overlapping windows sampled from the 601.52 s recording.
    assert all(a[1] <= b[0] for a, b in zip(DEFAULT_SEGMENTS, DEFAULT_SEGMENTS[1:]))


def test_parse_segment_accepts_dash_and_colon():
    assert parse_segment("1.2-3.4") == (1.2, 3.4)
    assert parse_segment("10:20") == (10.0, 20.0)


@pytest.mark.parametrize("spec", ["", "abc", "10", "5-5", "9-2", "-1-2", "1:2:3"])
def test_parse_segment_rejects_invalid(spec):
    with pytest.raises(ValueError):
        parse_segment(spec)


def test_build_filter_trims_concats_and_palette_optimizes():
    fc = build_filter([(1.2, 3.4), (10.0, 12.0)], fps=10, width=640, colors=128)
    assert "[0:v]trim=start=1.200:end=3.400,setpts=PTS-STARTPTS[v0]" in fc
    assert "[v0][v1]concat=n=2:v=1:a=0" in fc
    assert "fps=10" in fc
    assert "scale=640:-2:flags=lanczos" in fc
    assert "palettegen=max_colors=128:stats_mode=diff" in fc
    assert "paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle" in fc


def test_build_filter_requires_segments():
    with pytest.raises(ValueError):
        build_filter([])


def test_convert_reports_missing_video(tmp_path):
    missing = tmp_path / "missing.mp4"
    with pytest.raises(FileNotFoundError, match="video not found"):
        convert(missing, tmp_path / "out.gif", [(0.0, 1.0)])


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_convert_builds_verified_gif(tmp_path):
    video = tmp_path / "sample.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=size=320x180:rate=10:duration=2",
            "-pix_fmt", "yuv420p", str(video),
        ],
        check=True,
    )
    out = tmp_path / "out.gif"
    segments = [(0.2, 0.7), (1.0, 1.5)]
    result = convert(video, out, segments, fps=5, width=160, colors=32)
    assert out.exists()
    assert result["ok"], result["problems"]
    assert result["width"] == 160 and result["height"] == 90
    assert result["segments"] == 2
    assert result["distinct_sampled_frames"] == 2
    assert result["frames"] >= 5
