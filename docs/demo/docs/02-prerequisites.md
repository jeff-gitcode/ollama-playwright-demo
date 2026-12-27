# Prerequisites

## Hardware and software
| Requirement | Minimum / version | How to verify |
|---|---|---|
| OS | WSL2 on Windows (Linux 6.18 kernel verified); WSLg for headed runs | `uname -a`; `echo $DISPLAY` (returns `:0`) |
| Runtime | Python 3.14.4 via `uv` 0.11.7 (`.python-version` pins 3.14) | `uv --version`; `uv run python -V` |
| Memory | 23 GiB RAM observed (11 GiB free) | `free -h` |
| GPU (optional) | NVIDIA GPU with ~4 GiB free VRAM for `qwen3:4b` (observed: RTX 4050 Laptop 6 GiB, 100% GPU, 4.1 GB loaded); CPU works but is slower | `nvidia-smi --query-gpu=memory.free --format=csv`; `ollama ps` |
| Ollama (required) | 0.21.0 at `http://localhost:11434` with `qwen3:4b` (2.5 GB) | `ollama -v`; `ollama list` |
| Chromium (required) | Playwright 1.66.1 with Chromium v1260 cached | `uv run python -m playwright install --dry-run chromium` |
| Docker (optional) | 29.1.3 for the Grafana/Prometheus stack | `docker --version` |
| Node.js (optional) | 20+ for Allure 3 via `npx --yes allure@3.34.1` | `node -v`; `npx --version` |

## Accounts and access
- No application accounts are required. The SauceDemo practice site prints its demo usernames and shared password on the login page; scripted tests read them from the page text.
- No API keys or tokens are used. Optional Arize Phoenix runs locally.

## Downloads and sample data
- No fixture files: scenario goals are in `scenarios/` (five Markdown files: four SauceDemo scenarios plus the minimal `example_domain.md` starter); visual baselines are in `tests/e2e/baselines/` (Chromium only).

## Preflight
- [ ] Dependencies installed (`uv sync`)
- [ ] Required ports available: 11434 (Ollama), 8501 (Streamlit), 7860 (Gradio), 3300/9190/8100 (Grafana/Prometheus/exporter), 6006 (Phoenix). Note: 3000/9090/8000 were occupied on the reference machine.
- [ ] Sample data accessible (SauceDemo reachable at <https://www.saucedemo.com/>)
- [ ] Credentials supplied via environment variables, not committed (not needed for this demo)
