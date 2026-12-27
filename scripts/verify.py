"""One-command verification for the offline layers of this repository.

Steps (each can be skipped with flags):
  1. Unit tests (`pytest`, acceptance tests excluded by pytest addopts)
  2. Markdown checks: balanced code fences, no CJK characters, local backticked
     references exist (except `runs/`, which is gitignored session evidence)
  3. Mermaid rendering when `--mermaid-cmd /path/to/mmdc` is supplied
  4. Browser probe (`probes/02_toolkit_probe.py --headless`)
  5. Model probe (`probes/01_model_check.py`) when Ollama is reachable

Usage:
    uv run python scripts/verify.py
    uv run python scripts/verify.py --skip-model-probe
    uv run python scripts/verify.py --mermaid-cmd /path/to/mmdc --puppeteer-config /path/to/puppeteer.json
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL_REF_RE = re.compile(
    r"`((?:src|ui|tests|scenarios|docs|scripts|deploy|probes|runs)/[\w./-]+|pyproject\.toml|README\.md|PLAN\.md)`"
)
CJK_RE = re.compile(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")
MERMAID_RE = re.compile(r"^```mermaid\n(.*?)\n```", re.M | re.S)


def markdown_files() -> list[Path]:
    files = [ROOT / "README.md", ROOT / "PLAN.md"]
    files += sorted((ROOT / "docs").rglob("*.md"))
    return [path for path in files if path.exists()]


def check_markdown() -> list[str]:
    problems: list[str] = []
    for path in markdown_files():
        rel = path.relative_to(ROOT)
        text = path.read_text(encoding="utf-8")
        fences = re.findall(r"^```", text, re.M)
        if len(fences) % 2:
            problems.append(f"{rel}: unbalanced code fences ({len(fences)})")
        if CJK_RE.search(text):
            problems.append(f"{rel}: contains CJK characters")
        for ref in sorted(set(LOCAL_REF_RE.findall(text))):
            if ref.startswith("runs/"):
                continue  # gitignored session evidence
            if not (ROOT / ref).exists():
                problems.append(f"{rel}: missing referenced path {ref}")
    return problems


def check_mermaid(mmdc_cmd: str, puppeteer_config: str | None, timeout: float) -> list[str]:
    blocks: list[tuple[str, str]] = []
    for path in markdown_files():
        rel = path.relative_to(ROOT)
        for index, match in enumerate(MERMAID_RE.finditer(path.read_text(encoding="utf-8")), 1):
            blocks.append((f"{rel}#{index}", match.group(1)))
    if not blocks:
        return []
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="verify-mermaid-") as tmp:
        src = Path(tmp) / "in.mmd"
        out = Path(tmp) / "out.svg"
        for label, body in blocks:
            src.write_text(body + "\n", encoding="utf-8")
            if out.exists():
                out.unlink()
            cmd = [mmdc_cmd, "-q"]
            if puppeteer_config:
                cmd += ["-p", puppeteer_config]
            cmd += ["-i", str(src), "-o", str(out)]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            if proc.returncode != 0 or not out.exists():
                detail = (proc.stderr.strip().splitlines() or ["render failed"])[-1]
                problems.append(f"{label}: {detail[:160]}")
    print(f"rendered {len(blocks) - len(problems)}/{len(blocks)} mermaid block(s)")
    return problems


def run_cmd(name: str, cmd: list[str], timeout: float) -> tuple[bool, str]:
    print(f"\n=== {name} ===\n$ {' '.join(cmd)}")
    started = time.perf_counter()
    try:
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        print(f"TIMEOUT after {timeout:g}s")
        return False, f"timeout after {timeout:g}s"
    elapsed = time.perf_counter() - started
    output = (proc.stdout + proc.stderr).strip()
    if output:
        print("\n".join(output.splitlines()[-12:]))
    print(f"exit={proc.returncode} ({elapsed:.1f}s)")
    return proc.returncode == 0, f"exit {proc.returncode} ({elapsed:.1f}s)"


def ollama_reachable(base_url: str) -> bool:
    try:
        with urllib.request.urlopen(base_url.rstrip("/") + "/api/tags", timeout=3) as response:
            return response.status == 200
    except Exception:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-unit", action="store_true", help="Skip pytest")
    parser.add_argument("--skip-browser-probe", action="store_true", help="Skip probe 02")
    parser.add_argument("--skip-model-probe", action="store_true", help="Skip probe 01")
    parser.add_argument("--mermaid-cmd", help="Path to a Mermaid CLI (mmdc) binary")
    parser.add_argument("--puppeteer-config", help="Puppeteer config JSON for mmdc (-p)")
    parser.add_argument("--timeout", type=float, default=1800.0, help="Per-step timeout in seconds")
    parser.add_argument("--coverage", action="store_true", help="Collect coverage for src/ (term + coverage.xml)")
    args = parser.parse_args()

    results: list[tuple[str, bool, str]] = []

    if not args.skip_unit:
        pytest_cmd = [sys.executable, "-m", "pytest", "-q"]
        if args.coverage:
            pytest_cmd += ["--cov=src", "--cov-report=term-missing", "--cov-report=xml"]
        ok, detail = run_cmd("unit tests (pytest)", pytest_cmd, args.timeout)
        results.append(("unit-tests", ok, detail))

    markdown_problems = check_markdown()
    print("\n=== markdown checks ===")
    if markdown_problems:
        print("\n".join(f"- {problem}" for problem in markdown_problems))
    else:
        print("all checks passed")
    results.append(("markdown", not markdown_problems, f"{len(markdown_problems)} problem(s)"))

    if args.mermaid_cmd:
        mermaid_problems = check_mermaid(args.mermaid_cmd, args.puppeteer_config, args.timeout)
        print("\n=== mermaid checks ===")
        if mermaid_problems:
            print("\n".join(f"- {problem}" for problem in mermaid_problems))
        else:
            print("all diagrams rendered")
        results.append(("mermaid", not mermaid_problems, f"{len(mermaid_problems)} problem(s)"))
    else:
        print("\n=== mermaid checks ===\nskipped (pass --mermaid-cmd /path/to/mmdc to enable)")
        results.append(("mermaid", True, "skipped"))

    if not args.skip_browser_probe:
        ok, detail = run_cmd(
            "browser probe (probes/02_toolkit_probe.py)",
            [sys.executable, "probes/02_toolkit_probe.py", "--headless"],
            args.timeout,
        )
        results.append(("browser-probe", ok, detail))

    if not args.skip_model_probe:
        base_url = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
        if ollama_reachable(base_url):
            ok, detail = run_cmd(
                "model probe (probes/01_model_check.py)",
                [sys.executable, "probes/01_model_check.py"],
                args.timeout,
            )
            results.append(("model-probe", ok, detail))
        else:
            print(f"\n=== model probe ===\nskipped (Ollama not reachable at {base_url})")
            results.append(("model-probe", True, "skipped: ollama unreachable"))

    print("\n=== verify summary ===")
    failed = False
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
        failed = failed or not ok
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
