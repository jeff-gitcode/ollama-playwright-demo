"""Optional LLM observability: export LangChain traces to Arize Phoenix via OpenTelemetry.

Enabled only when ``PHOENIX_COLLECTOR_ENDPOINT`` is set (for example
http://127.0.0.1:6006/v1/traces). Requires the optional dependency extra::

    uv sync --extra observability

Environment variables:
    PHOENIX_COLLECTOR_ENDPOINT  OTLP HTTP endpoint (e.g. http://127.0.0.1:6006/v1/traces)
    PHOENIX_PROJECT_NAME        project name shown in Phoenix (default: ollama-playwright-demo)
"""

from __future__ import annotations

import os
from threading import Lock

_lock = Lock()
_initialised = False
_last_error: str | None = None


def setup_observability() -> bool:
    """Enable Phoenix/OpenInference tracing for LangChain if configured.

    Returns True when tracing is active. Never raises: a misconfiguration is
    reported on stdout and the journey continues without observability.
    """
    global _initialised, _last_error
    endpoint = os.environ.get("PHOENIX_COLLECTOR_ENDPOINT")
    if not endpoint:
        return _initialised
    with _lock:
        if _initialised:
            return True
        if _last_error is not None and os.environ.get("PHOENIX_RETRY") != "1":
            return False
        try:
            from openinference.instrumentation.langchain import LangChainInstrumentor
            from phoenix.otel import register
        except ImportError:
            _last_error = "missing observability packages"
            print(
                "[telemetry] observability packages are not installed; "
                "run: uv sync --extra observability"
            )
            return False
        project = os.environ.get("PHOENIX_PROJECT_NAME", "ollama-playwright-demo")
        try:
            tracer_provider = register(
                project_name=project, endpoint=endpoint, auto_instrument=False
            )
            LangChainInstrumentor().instrument(tracer_provider=tracer_provider)
        except Exception as exc:  # noqa: BLE001
            _last_error = f"{type(exc).__name__}: {exc}"
            print(f"[telemetry] failed to enable Phoenix tracing: {_last_error}")
            return False
        _initialised = True
        return True
