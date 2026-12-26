"""Export journey run logs to Allure 3 results.

Usage:
    uv run python scripts/export_allure.py --runs-dir runs --out allure-results --clean
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.allure_export import export_run_logs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs-dir", default=str(ROOT / "runs"))
    parser.add_argument("--out", default=str(ROOT / "allure-results"))
    parser.add_argument("--clean", action="store_true", help="Remove the output directory first")
    args = parser.parse_args()

    out_dir = Path(args.out)
    if args.clean and out_dir.exists():
        shutil.rmtree(out_dir)
    summary = export_run_logs(Path(args.runs_dir), out_dir)
    print(
        f"exported {summary['exported']} run(s), "
        f"{summary['attachments']} attachment(s) -> {summary['out_dir']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
