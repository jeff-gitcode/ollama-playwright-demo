"""Unit tests for agent settings."""

from src.config import Settings


def test_defaults() -> None:
    s = Settings()
    assert s.model == "qwen3:4b"
    assert s.base_url == "http://localhost:11434"
    assert s.temperature == 0.5
    assert s.num_ctx == 8192
    assert s.headless is False
    assert s.timeout_s == 600.0
    assert s.allowed_hosts == ()
    assert s.runs_dir == "runs"
    assert s.recursion_limit == 60
    assert s.reasoning == "default"
    assert s.trace is True
    assert s.video is False


def test_from_env_defaults(monkeypatch) -> None:
    for name in (
        "OLLAMA_MODEL",
        "OLLAMA_BASE_URL",
        "AGENT_TEMPERATURE",
        "AGENT_NUM_CTX",
        "AGENT_HEADLESS",
        "AGENT_TIMEOUT_S",
        "AGENT_ALLOWED_HOSTS",
        "AGENT_RUNS_DIR",
        "AGENT_RECURSION_LIMIT",
        "AGENT_REASONING",
        "AGENT_TRACE",
        "AGENT_VIDEO",
    ):
        monkeypatch.delenv(name, raising=False)
    assert Settings.from_env() == Settings()


def test_from_env_overrides(monkeypatch) -> None:
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3:8b")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("AGENT_TEMPERATURE", "0.2")
    monkeypatch.setenv("AGENT_NUM_CTX", "4096")
    monkeypatch.setenv("AGENT_HEADLESS", "true")
    monkeypatch.setenv("AGENT_TIMEOUT_S", "120")
    monkeypatch.setenv("AGENT_ALLOWED_HOSTS", "www.saucedemo.com, example.test")
    monkeypatch.setenv("AGENT_RUNS_DIR", "out/runs")
    monkeypatch.setenv("AGENT_RECURSION_LIMIT", "40")
    monkeypatch.setenv("AGENT_REASONING", "off")
    monkeypatch.setenv("AGENT_TRACE", "false")
    monkeypatch.setenv("AGENT_VIDEO", "true")

    s = Settings.from_env()
    assert s.model == "qwen3:8b"
    assert s.base_url == "http://127.0.0.1:11434"
    assert s.temperature == 0.2
    assert s.num_ctx == 4096
    assert s.headless is True
    assert s.timeout_s == 120.0
    assert s.allowed_hosts == ("www.saucedemo.com", "example.test")
    assert s.runs_dir == "out/runs"
    assert s.recursion_limit == 40
    assert s.reasoning == "off"
    assert s.trace is False
    assert s.video is True


def test_settings_is_frozen() -> None:
    s = Settings()
    try:
        s.model = "other"  # type: ignore[misc]
    except Exception as exc:  # FrozenInstanceError
        assert type(exc).__name__ == "FrozenInstanceError"
    else:
        raise AssertionError("Settings should be immutable")
