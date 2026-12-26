# Plan: Local "Self-Viewing" UI Test Agent (Ollama + Playwright)

Reference article: **"Ollama + Playwright: Running a Local Test Agent That Sees the Page for Itself"** (English rendering of the Chinese original at the link below)
https://mp.weixin.qq.com/s/3rc5elaflAe1sWuLx2Gl4g

Goal: turn "how to click" into "what to verify" — an LLM agent that observes the page
with 7 Playwright tools, decides the next action, and emits a fixed `RESULT: PASS|FAIL`.
Everything runs locally; test data never leaves the machine.

---

## 1. Verified environment snapshot (probed 2026-12-26)

| Item | Finding | Implication |
|---|---|---|
| Project dir | `/mnt/d/dev/ollama-playwright-demo` — empty, not a git repo | Start from scratch; `git init` in Phase 0 |
| OS / HW | WSL2, 16 cores, 23 GiB RAM (11 GiB free), D: 1.3 TiB free | Plenty; only GPU is the constraint |
| GPU | RTX 4050 Laptop, 6 GiB VRAM, **~4.0 GiB free** (1.8 GiB used by desktop) | 8B model (5.2 GiB) does **not** fit; use `qwen3:4b` |
| Ollama | v0.21.0, API up at `localhost:11434`; registry reachable | Ready — only need to pull a chat model |
| Ollama models | `qwen3-embedding:0.6b`, `openbmb/minicpm5-2b:latest`; **no qwen3 chat model** | Pull `qwen3:4b` (2.5 GB); minicpm5-2b usable as a zero-download wiring smoke test |
| Python | 3.14.4, `pip` 25.1.1, `uv` 0.11.7; **no** playwright/langchain installed | Create project venv with `uv`; dry-run + real import of full stack verified OK on 3.14 |
| Python stack (verified in throwaway venv) | `langchain 1.7.1`, `langchain-community 0.4.2`, `langchain-ollama 1.2.0`, `playwright 1.66.1`; `PlayWrightBrowserToolkit`, `create_async_playwright_browser`, `create_agent`, `ChatOllama` all import OK | Article code runs as-is; `langchain-community` prints a sunset DeprecationWarning → pin versions |
| Browsers | `~/.cache/ms-playwright` already has `chromium-1260` + headless shell + ffmpeg; Python Playwright 1.66.1 expects exactly v1260 | `playwright install` is effectively a no-op — no download needed |
| Node | v24.22.3, npm 11.19.1; global `playwright` 1.66.1 comes from **Windows** node (`/mnt/c/Program Files/nodejs`) | Do **not** rely on `npx playwright`; use the Python Playwright stack (project has no local node_modules) |
| Display | WSLg: `DISPLAY=:0`, `WAYLAND_DISPLAY=wayland-0`; **headed Chromium launch to saucedemo.com verified OK** (inputs `user-name`, `password`, `login-button`) | Article's "headed first, headless later" workflow works |
| Network | PyPI, registry.ollama.ai (manifest 200), WeChat article all reachable | Pulls/installs will work |

## 2. Adjustments vs. the article

1. **Model: `qwen3:4b` instead of `qwen3:latest` (8b).** ~4 GiB free VRAM vs 5.2 GB weights.
   `qwen3:4b` (2.5 GB) + 8k context fits fully on GPU. Fallback if planning is too weak:
   `qwen3:8b` with partial CPU offload (works but slower) — only after Phase 3 evidence.
2. **Python venv via `uv`** (not global `pip`) because the project is empty and Python 3.14
   is system-managed. Note `/mnt/d` is DrvFs: if venv/install is slow, keep the venv on the
   WSL filesystem (`UV_PROJECT_ENVIRONMENT=~/.venvs/ollama-playwright-demo`).
3. **`playwright install` can be skipped** (v1260 already cached); run it only as a 2-second sanity check.
4. **Pin `langchain-community==0.4.2`** (sunset package). If the toolkit breaks in a future
   upgrade, fallback is ~50 lines of custom `@tool` wrappers around `page.goto/click/fill/inner_text`
   (or Playwright MCP via `langchain-mcp-adapters`).
5. **Zero-download smoke first:** verify `ChatOllama` wiring against the already-installed
   `openbmb/minicpm5-2b` before spending time on the qwen3 pull.
6. **Cost estimates from the article are for a no-GPU office laptop.** With the 4050 + 4B model,
   expect well under the article's 3–5 min per run, but keep the same guardrails.

## 3. Target layout

```
ollama-playwright-demo/
├── PLAN.md
├── pyproject.toml / uv.lock      # pinned deps
├── .gitignore                    # .venv/, runs/, *.png, trace.zip
├── src/
│   ├── config.py                 # model, base_url, temperature=0.5, headless flag
│   ├── browser.py                # create_async_playwright_browser + toolkit + close in finally
│   ├── prompts.py                # system prompt incl. fixed RESULT line
│   ├── agent.py                  # create_agent + astream loop, prints & logs reasoning
│   └── cli.py                    # uv run python -m src.cli "<task in natural language>"
├── probes/
│   ├── 01_model_check.py         # ChatOllama.invoke("hello")
│   └── 02_toolkit_probe.py       # article Step 5: navigate + get_elements, no LLM
├── scenarios/
│   ├── login_demo.md             # the article's scenario (account read from the page)
│   ├── cart_total.md             # relation: sum(item prices) == cart total
│   └── sort_order.md             # relation: list is actually sorted A→Z
└── runs/                         # per-run transcript logs (gitignored)
```

## 4. Phased plan

### Phase 0 — Scaffold (≈5 min)
- `git init`, `.gitignore`, `uv init --bare`, `uv add playwright langchain langchain-community langchain-ollama beautifulsoup4 lxml`, `uv add --dev nest-asyncio` (only for notebook use).
- Create `src/` skeleton + `probes/` + `scenarios/` + `runs/`.
- **Done when:** `uv run python -c "import langchain, langchain_community, langchain_ollama, playwright"` succeeds.

### Phase 1 — Brain (≈10–20 min, download-bound)
1. Smoke: ChatOllama(base_url, model=`openbmb/minicpm5-2b:latest`, temperature=0.5).invoke("hello").
2. `ollama pull qwen3:4b` (2.5 GB).
3. `probes/01_model_check.py` against `qwen3:4b`; confirm a plain reply and a trivial tool call.
4. Check `ollama ps` → `PROCESSOR` should be 100% GPU; check `ollama stop` unloads after test.
- **Caveat:** qwen3 may emit long "thinking" blocks; if tool calling stalls, lower/disable thinking
  (ChatOllama `reasoning`/`think` setting or `/no_think`) and keep `num_ctx≈8192`.
- **Done when:** model answers via API, is fully GPU-resident, and VRAM peak leaves ~0.5 GiB headroom.

### Phase 2 — Hands: toolkit probe without the LLM (≈10 min)
- `probes/02_toolkit_probe.py`: `create_async_playwright_browser(headless=False)` →
  `PlayWrightBrowserToolkit.from_browser(...)` → print `len(tools)` (must be 7).
- Manual calls, exactly as article Step 5: `navigate_browser` saucedemo → expect status 200;
  `get_elements(input, ["name"])` → expect `user-name, password, login-button`.
- Inventory the 7 tools: navigate_browser, get_elements, click_element, extract_text,
  extract_hyperlinks, previous_webpage, current_webpage.
- **Done when:** probe output matches; after script exit, no leftover `chrome` processes
  (`pgrep -fa chrome | wc -l` returns to baseline).

### Phase 3 — Assemble the agent, first real run (≈20–30 min)
- `src/agent.py`: `create_agent(model=ChatOllama(...), tools=tools, system_prompt=...)`,
  run with `agent.astream({"messages":[HumanMessage(...)]}, stream_mode="messages")`, print
  tokens live and tee to `runs/<timestamp>.log`.
- Scenario 1 (`scenarios/login_demo.md`): "Open https://www.saucedemo.com/, confirm the login-related elements are present, then log in using the demo account shown on the page." — no credentials in the prompt.
- Expect the article's shape: 5 decision steps, ~3 "look" steps (extract_text → read demo creds,
  get_elements → confirm form) before fill/click/verify.
- **Done when:** run ends with `RESULT: PASS` and the log shows the reasoning trail;
  wall time recorded.

### Phase 4 — Harden the contract (≈30–45 min)
- System prompt final line requirement: `Finally, output one line: RESULT: PASS or RESULT: FAIL, with the basis for your judgment.`
  (keep the article's two key sentences: observe before acting; explain each step).
- Always close browser/context in `finally`; one context per task; wrap run in `asyncio.wait_for` (e.g., 600 s).
- Add a "no secrets in prompt / use page-shown demo accounts" rule to README.
- Run the login scenario **3× headed**, all PASS, similar step count → then flip `headless=True`
  and run once more. Keep WSLg headed as the default for debugging.
- **Done when:** 3/3 headed PASS + 1 headless PASS, zero zombie chrome, logs stored.

### Phase 5 — Relation-assertion scenarios (≈45–60 min, only after Phase 4 is green)
Pick 2 short scenarios that verify *relationships* (the article's sweet spot, 4–5 steps max):
- `cart_total.md`: add 2 items → sum item prices from the list == cart badge/subtotal.
- `sort_order.md`: switch sort to "Name (A to Z)" → extract names → verify ascending order.
Optional: `inventory_count.md` — product cards == "N items" label.
- **Done when:** each scenario has ≥1 PASS with the relationship arithmetic visible in the log.
- Stop adding scenarios beyond 4–5 steps per task; long flows make the 4B model loop.

### Phase 6 — Optional: baseline comparison & CI (time-boxed)
- Write the same login check as a ~10-line scripted Playwright test (article §5) and time both;
  record the trade-off (deterministic seconds vs. flaky-tolerant minutes).
- Only after 3+ consecutive headless passes: wrap `src/cli.py` in a CI job / Dockerfile.
  Do **not** put the agent in the release gate; keep hard assertions in scripts (article §7–8).

## 5. Prompt contract (starting point)

```
You are a professional software test engineer. Use the browser toolkit (Playwright Toolkit) to verify web page functionality.
Before performing any action, carefully observe the page structure first, and explain your test steps one at a time.
Do not guess page content; all accounts and data must be read from the page or use test accounts.
Finally, you must output one line: RESULT: PASS or RESULT: FAIL, with the basis for your judgment.
```
Task text goes in the user message; never put real accounts/passwords in it (they land in logs/traces).

## 6. Definition of done (overall)
- `uv run python -m src.cli "<scenario>"` runs end-to-end on `qwen3:4b`, logs to `runs/`, always prints a `RESULT:` line.
- 3/3 headed + 1/1 headless PASS on login; ≥1 PASS each on cart_total and sort_order.
- No orphan Chromium processes; no secrets in prompts or logs.
- README documents the decision rule (when to use the agent vs. scripted tests).

## 7. Risks & mitigations (article's 8 pitfalls → this machine)

| Risk | On this box | Mitigation |
|---|---|---|
| 4B planning ceiling | 4–5 step tasks only; may loop | Short scenarios; cap steps/timeout; fallback to `qwen3:8b` partial offload |
| Real creds in prompt | Logs/traces persist in `runs/` | Demo accounts read from page; `.gitignore runs/` |
| No assertion → prose | Model says "looks fine" | Fixed `RESULT:` line in system prompt |
| Nondeterministic paths (temp 0.5) | Exploration/smoke only | Not a release gate; deterministic checks stay scripted |
| headless debugging blind | WSLg headed verified OK | Headed for 3 runs, then headless |
| Zombie Chrome | Verified baseline check works | One context per task, `finally: close()` |
| Event-loop conflict in Jupyter | CLI script avoids it | `nest_asyncio` only for notebooks |
| Slow | Much faster on GPU/4B than article's laptop | Keep agent out of high-frequency regression |
| `langchain-community` sunset | DeprecationWarning seen | Pin exact versions in `uv.lock`; fallback custom tools/MCP |
| `/mnt/d` DrvFs slowness | venv/imports may lag | If slow: `UV_PROJECT_ENVIRONMENT=~/.venvs/...` |
| VRAM contention (desktop uses ~1.8 GiB) | 4.09 GiB free; 1 model at a time | `OLLAMA_MAX_LOADED_MODELS=1`, `num_ctx=8192`, `ollama ps` check |

## 8. Go / no-go gate for expanding usage (from article §7)
Adopt for a scenario when **≥2 of 3** hold: (a) UI/selectors change often, (b) rarely-run but must-verify,
(c) verifying a *relationship* (sums, averages, sort order, counts). Avoid for: high-frequency regression
suites, pixel/ms-precision assertions, money/permission hard checks, release gates.
