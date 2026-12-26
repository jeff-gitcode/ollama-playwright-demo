"""Serve journey metrics from runs/*.log in Prometheus text format.

Usage:
    uv run python scripts/metrics_exporter.py --host 0.0.0.0 --port 8100
"""

from __future__ import annotations

import argparse
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.metrics import render_metrics


class MetricsHandler(BaseHTTPRequestHandler):
    runs_dir = ROOT / "runs"

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/health":
            body, content_type, code = b"ok\n", "text/plain", 200
        elif path == "/metrics":
            body = render_metrics(self.runs_dir).encode("utf-8")
            content_type, code = "text/plain; version=0.0.4; charset=utf-8", 200
        else:
            body, content_type, code = b"not found\n", "text/plain", 404
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:  # noqa: A003
        return


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs-dir", default=str(ROOT / "runs"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8100)
    args = parser.parse_args()

    MetricsHandler.runs_dir = Path(args.runs_dir)
    server = ThreadingHTTPServer((args.host, args.port), MetricsHandler)
    print(f"Serving metrics on http://{args.host}:{args.port}/metrics")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
