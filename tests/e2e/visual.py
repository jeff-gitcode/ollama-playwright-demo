"""Visual baseline comparison helpers for the scripted E2E journeys."""

from __future__ import annotations

import io
import os
from pathlib import Path

import pytest
from PIL import Image, ImageChops

BASELINES_DIR = Path(__file__).resolve().parent / "baselines"
DIFF_DIR = Path(__file__).resolve().parents[2] / "runs" / "e2e"


def _changed_pixels(baseline: Image.Image, current: Image.Image) -> int:
    diff = ImageChops.difference(baseline, current)
    red, green, blue = diff.split()
    merged = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    histogram = merged.histogram()
    return sum(histogram[1:])


def assert_screenshot_matches(
    page,
    name: str,
    browser_name: str,
    threshold: float = 0.002,
) -> None:
    """Compare the current viewport screenshot with a stored baseline.

    Baselines are recorded for chromium only. Set UPDATE_BASELINES=1 to (re)record.
    """
    if browser_name != "chromium":
        pytest.skip(f"visual baseline {name!r} is recorded for chromium only")
    BASELINES_DIR.mkdir(parents=True, exist_ok=True)
    baseline_path = BASELINES_DIR / f"{name}.png"
    shot = page.screenshot(animations="disabled")
    if os.environ.get("UPDATE_BASELINES") == "1" or not baseline_path.exists():
        baseline_path.write_bytes(shot)
        pytest.skip(f"baseline recorded at {baseline_path.name}; rerun to compare")
    baseline = Image.open(baseline_path).convert("RGB")
    current = Image.open(io.BytesIO(shot)).convert("RGB")
    if baseline.size != current.size:
        pytest.fail(
            f"visual size mismatch for {name!r}: baseline={baseline.size}, current={current.size}"
        )
    changed = _changed_pixels(baseline, current)
    ratio = changed / (current.size[0] * current.size[1])
    if ratio > threshold:
        DIFF_DIR.mkdir(parents=True, exist_ok=True)
        diff_path = DIFF_DIR / f"diff-{name}.png"
        ImageChops.difference(baseline, current).save(diff_path)
        pytest.fail(
            f"visual mismatch for {name!r}: {ratio:.4%} of pixels differ "
            f"(threshold {threshold:.2%}); diff saved to {diff_path}"
        )
