"""Convert the journey evidence video into a README-sized animated GIF.

By default the 10-minute recording is condensed into a ~36-second highlight that
covers the scripted UJ-001…UJ-004 journey, the live LLM agent run, and the
8-surface evidence tour, then encoded with a shared palette and rectangle diffing
so the GIF stays small enough to embed in README.md.

Requires ffmpeg/ffprobe on PATH and Pillow (dev dependency).

Usage:
    uv run python scripts/journey_evidence_gif.py
    uv run python scripts/journey_evidence_gif.py --video runs/journey-video/journey-evidence-video.mp4
    uv run python scripts/journey_evidence_gif.py --segment 0:10 --segment 60:70
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VIDEO = ROOT / "runs" / "journey-video" / "journey-evidence-video.mp4"
DEFAULT_OUT = ROOT / "docs" / "assets" / "journey-evidence.gif"

# (start_s, end_s) windows sampled from the 601.5 s recording; total = 35.8 s.
DEFAULT_SEGMENTS: list[tuple[float, float]] = [
    (1.2, 3.4),      # UJ-001 login form and page credentials
    (8.0, 10.2),     # UJ-001 login submit -> inventory
    (14.2, 16.4),    # UJ-002 sort: Price low to high
    (26.4, 28.6),    # UJ-003 cart count and prices
    (32.6, 36.4),    # UJ-004 checkout totals
    (38.8, 41.0),    # UJ-004 order confirmation
    (45.5, 48.5),    # live LLM agent chapter (Streamlit Run tab)
    (254.5, 260.5),  # live LLM agent finished: RESULT: PASS
    (271.0, 272.5),  # surface: Streamlit Verify
    (312.0, 313.5),  # surface: Gradio Verify
    (353.0, 354.5),  # surface: Allure 3
    (395.0, 396.5),  # surface: Grafana
    (439.0, 440.5),  # surface: Prometheus
    (481.0, 482.5),  # surface: Phoenix
    (525.0, 526.5),  # surface: GitHub Pages Allure
    (569.0, 570.5),  # surface: GitHub Actions
]

SEGMENT_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*[-:]\s*(\d+(?:\.\d+)?)\s*$")


def parse_segment(spec: str) -> tuple[float, float]:
    """Parse 'START-END' or 'START:END' seconds into a (start, end) tuple."""
    match = SEGMENT_RE.match(spec)
    if not match:
        raise ValueError(f"invalid segment {spec!r}; expected START-END in seconds")
    start, end = float(match.group(1)), float(match.group(2))
    if start < 0 or end <= start:
        raise ValueError(f"invalid segment {spec!r}; need 0 <= start < end")
    return start, end


def build_filter(
    segments: list[tuple[float, float]],
    *,
    fps: int = 12,
    width: int = 800,
    colors: int = 192,
) -> str:
    """Return the ffmpeg filter_complex that trims, concatenates and GIF-encodes."""
    if not segments:
        raise ValueError("at least one segment is required")
    parts = [
        f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS[v{i}]"
        for i, (start, end) in enumerate(segments)
    ]
    labels = "".join(f"[v{i}]" for i in range(len(segments)))
    parts.append(
        f"{labels}concat=n={len(segments)}:v=1:a=0,"
        f"fps={fps},scale={width}:-2:flags=lanczos,split[pal][gif]"
    )
    parts.append(
        f"[pal]palettegen=max_colors={colors}:stats_mode=diff:reserve_transparent=0[p]"
    )
    parts.append(
        "[gif][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle[out]"
    )
    return ";".join(parts)


def verify_gif(path: Path, segments: list[tuple[float, float]], fps: int) -> dict:
    """Sample each segment's midpoint and check the frames are non-blank and distinct."""
    from PIL import Image, ImageSequence, ImageStat

    image = Image.open(path)
    width, height = image.size
    duration_ms = 0
    sampled: dict[int, tuple[float, float, str]] = {}
    midpoints: list[float] = []
    elapsed = 0.0
    for start, end in segments:
        midpoints.append(elapsed + (end - start) / 2)
        elapsed += end - start

    frames = 0
    for index, frame in enumerate(ImageSequence.Iterator(image)):
        duration_ms += frame.info.get("duration", image.info.get("duration", 0))
        for seg_index, midpoint in enumerate(midpoints):
            if seg_index not in sampled and index >= int(midpoint * fps):
                rgb = frame.convert("RGB")
                stat = ImageStat.Stat(rgb)
                mean = sum(stat.mean) / 3
                stddev = sum(stat.stddev) / 3
                digest = hashlib.md5(rgb.tobytes()).hexdigest()
                sampled[seg_index] = (mean, stddev, digest)
        frames = index + 1

    problems: list[str] = []
    for seg_index, (start, end) in enumerate(segments):
        if seg_index not in sampled:
            problems.append(f"segment {seg_index + 1} ({start:.1f}-{end:.1f}s) has no frame")
            continue
        mean, stddev, _ = sampled[seg_index]
        if stddev < 5 or not (3 <= mean <= 252):
            problems.append(
                f"segment {seg_index + 1} ({start:.1f}-{end:.1f}s) looks blank "
                f"(mean={mean:.1f}, stddev={stddev:.1f})"
            )
    digests = [value[2] for value in sampled.values()]
    if len(set(digests)) != len(digests):
        problems.append("sampled segment frames are not all distinct")

    return {
        "ok": not problems,
        "problems": problems,
        "width": width,
        "height": height,
        "frames": frames,
        "duration_s": round(duration_ms / 1000, 2),
        "segments": len(segments),
        "distinct_sampled_frames": len(set(digests)),
        "size_bytes": path.stat().st_size,
    }


def convert(
    video: Path,
    out: Path,
    segments: list[tuple[float, float]],
    *,
    fps: int = 12,
    width: int = 800,
    colors: int = 192,
) -> dict:
    """Encode the highlight GIF with ffmpeg and verify it with Pillow."""
    if not video.exists():
        raise FileNotFoundError(
            f"video not found: {video}; record it first with "
            "`uv run python scripts/journey_evidence_video.py`"
        )
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg not found on PATH; install ffmpeg to build the GIF")
    out.parent.mkdir(parents=True, exist_ok=True)
    filter_complex = build_filter(segments, fps=fps, width=width, colors=colors)
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(video),
        "-filter_complex", filter_complex,
        "-map", "[out]", "-loop", "0",
        str(out),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip().splitlines()
        raise RuntimeError(f"ffmpeg failed: {detail[-1] if detail else proc.returncode}")
    return verify_gif(out, segments, fps)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", default=str(DEFAULT_VIDEO), help="Source MP4 recording")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="Output GIF path")
    parser.add_argument(
        "--segment",
        action="append",
        default=None,
        metavar="START-END",
        help="Highlight window in seconds (repeatable; overrides the default 16 windows)",
    )
    parser.add_argument("--width", type=int, default=800, help="Output width in px (default 800)")
    parser.add_argument("--fps", type=int, default=12, help="Output frame rate (default 12)")
    parser.add_argument("--colors", type=int, default=192, help="Palette size (default 192)")
    args = parser.parse_args(argv)

    try:
        segments = (
            [parse_segment(spec) for spec in args.segment]
            if args.segment
            else list(DEFAULT_SEGMENTS)
        )
    except ValueError as exc:
        parser.error(str(exc))

    total = sum(end - start for start, end in segments)
    print(
        f"building {args.out} from {len(segments)} segment(s) "
        f"({total:.1f}s highlight, {args.width}px @ {args.fps} fps, {args.colors} colors)"
    )
    try:
        result = convert(
            Path(args.video), Path(args.out), segments,
            fps=args.fps, width=args.width, colors=args.colors,
        )
    except (RuntimeError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(
        f"gif: {args.out} — {result['width']}x{result['height']}, "
        f"{result['frames']} frames, {result['duration_s']:.2f}s, "
        f"{result['size_bytes']:,} bytes ({result['size_bytes'] / 1_048_576:.2f} MB)"
    )
    print(
        f"verified: ok={result['ok']}, {result['segments']} segment(s), "
        f"{result['distinct_sampled_frames']}/{result['segments']} distinct non-blank samples"
    )
    for problem in result["problems"]:
        print(f"  - {problem}", file=sys.stderr)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
