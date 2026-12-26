"""Unit tests for optional Phoenix observability setup."""

from src.telemetry import setup_observability


def test_disabled_without_endpoint(monkeypatch) -> None:
    monkeypatch.delenv("PHOENIX_COLLECTOR_ENDPOINT", raising=False)
    assert setup_observability() is False
