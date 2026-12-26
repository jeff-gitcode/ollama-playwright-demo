"""Application settings for the local UI test agent."""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_MODEL = "qwen3:4b"
DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_TEMPERATURE = 0.5
DEFAULT_NUM_CTX = 8192
DEFAULT_HEADLESS = False
DEFAULT_TIMEOUT_S = 600.0
DEFAULT_RUNS_DIR = "runs"
DEFAULT_RECURSION_LIMIT = 60
DEFAULT_REASONING = "default"
DEFAULT_TRACE = True
DEFAULT_VIDEO = False


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Runtime configuration, overridable through environment variables."""

    model: str = DEFAULT_MODEL
    base_url: str = DEFAULT_BASE_URL
    temperature: float = DEFAULT_TEMPERATURE
    num_ctx: int = DEFAULT_NUM_CTX
    headless: bool = DEFAULT_HEADLESS
    timeout_s: float = DEFAULT_TIMEOUT_S
    allowed_hosts: tuple[str, ...] = ()
    runs_dir: str = DEFAULT_RUNS_DIR
    recursion_limit: int = DEFAULT_RECURSION_LIMIT
    reasoning: str = DEFAULT_REASONING
    trace: bool = DEFAULT_TRACE
    video: bool = DEFAULT_VIDEO

    @classmethod
    def from_env(cls) -> "Settings":
        hosts_raw = os.environ.get("AGENT_ALLOWED_HOSTS", "")
        return cls(
            model=os.environ.get("OLLAMA_MODEL", DEFAULT_MODEL),
            base_url=os.environ.get("OLLAMA_BASE_URL", DEFAULT_BASE_URL),
            temperature=float(os.environ.get("AGENT_TEMPERATURE", DEFAULT_TEMPERATURE)),
            num_ctx=int(os.environ.get("AGENT_NUM_CTX", DEFAULT_NUM_CTX)),
            headless=_env_bool("AGENT_HEADLESS", DEFAULT_HEADLESS),
            timeout_s=float(os.environ.get("AGENT_TIMEOUT_S", DEFAULT_TIMEOUT_S)),
            allowed_hosts=tuple(h.strip() for h in hosts_raw.split(",") if h.strip()),
            runs_dir=os.environ.get("AGENT_RUNS_DIR", DEFAULT_RUNS_DIR),
            recursion_limit=int(os.environ.get("AGENT_RECURSION_LIMIT", DEFAULT_RECURSION_LIMIT)),
            reasoning=os.environ.get("AGENT_REASONING", DEFAULT_REASONING),
            trace=_env_bool("AGENT_TRACE", DEFAULT_TRACE),
            video=_env_bool("AGENT_VIDEO", DEFAULT_VIDEO),
        )
