# Current-State Specification — Ollama + Playwright UI Test Agent

- **Date:** 2026-12-26
- **Status:** Baseline, pre-implementation (reverse-engineered from the repo, referenced article, and live environment probes)
- **Inputs:** `PLAN.md` (163 lines, repo root) · article <https://mp.weixin.qq.com/s/3rc5elaflAe1sWuLx2Gl4g> (extract `/tmp/wx.txt`, 18,033 chars) · environment probes run 2026-12-26 (below)

## 1. Scope and evidence availability

**Question:** What exists today in `/mnt/d/dev/ollama-playwright-demo` and on this host that an implementation would build on, and what does the referenced article assume?

| Evidence source | Availability | Detail / limitation |
|---|---|---|
| Repository source | None | At probe time `find . -type f` → 1 file: `PLAN.md`. This planning cycle adds `docs/` only; still no application code |
| Git history / blame / PR | Unavailable | `git rev-parse --is-inside-work-tree` → *fatal: not a git repository*; nothing tracked |
| CodeGraph (MCP tool `codegraph-codegraph_explore`) | Not exposed | Tool not present in this session |
| CodeGraph CLI | Installed, broken under WSL | `codegraph --help` → `MODULE_NOT_FOUND ... D:\mnt\c\Users\jeffl\AppData\Local\codegraph\current\lib\dist\bin\codegraph.js` |
| GitNexus CLI 1.6.12 | Available but unusable here | `gitnexus status` → *Not a git repository* |
| GitHub CLI | Logged in (`jeff-gitcode`) | No GitHub remote for this workspace; no PR evidence applicable |
| Runtime probes | Executed | Captured in §3, §5, §7 |
| Referenced article | Fetched | HTTP 200; extract saved to `/tmp/wx.txt` |
| Installed package audit | Executed in a throwaway venv (`/tmp/lc-probe`) | Source of §6 evidence |

Because no source code exists, structural analysis (CodeGraph/GitNexus) yields nothing; the evidence base is `PLAN.md`, the article, and direct runtime probes. Conclusions below distinguish **verified** (probe) from **assumed** (to be proven during implementation).

## 2. Current repository architecture

The repository contains documentation only (`PLAN.md` at probe time; `docs/` added by this planning cycle); nothing is executable or wired together.

```mermaid
flowchart LR
    subgraph REPO["/mnt/d/dev/ollama-playwright-demo (no .git)"]
        PLAN["PLAN.md<br/>163 lines, 8 sections"]
    end
    subgraph HOST["WSL2 host — available but not wired to the repo"]
        OLL["Ollama v0.21.0 :11434<br/>qwen3-embedding:0.6b<br/>openbmb/minicpm5-2b"]
        PY["Python 3.14.4<br/>uv 0.11.7<br/>no project venv"]
        BR["~/.cache/ms-playwright<br/>chromium-1260 + 1255 + 1232"]
        DISP["WSLg DISPLAY=:0<br/>WAYLAND_DISPLAY=wayland-0"]
        GPU["RTX 4050 Laptop, 6 GiB<br/>1,831 MiB used / 4,090 MiB free"]
    end
    PLAN -. "planned build (not started)" .-> PY
    PLAN -. "planned model" .-> OLL
    PLAN -. "planned browser" .-> BR
    BR --> DISP
    OLL --> GPU
```

`PLAN.md` sections (verified): §1 environment snapshot, §2 adjustments vs. article, §3 target layout, §4 Phases 0–6, §5 prompt contract, §6 definition of done, §7 risk table, §8 go/no-go gate.

## 3. Verified runtime baseline (probe evidence)

| Capability | Probe result | Status |
|---|---|---|
| Project directory | Empty except `PLAN.md`; on DrvFs `/mnt/d` | Greenfield |
| Hardware | 16 cores, 23 GiB RAM (11 GiB free), D: 1.3 TiB free | Sufficient |
| GPU | RTX 4050 Laptop, 6141 MiB total, **1831 MiB used, 4090 MiB free** (`nvidia-smi --query-gpu=memory.free`) | Constrains model choice |
| Ollama service | v0.21.0; `GET /api/tags` 200 | Running |
| Ollama models | `qwen3-embedding:0.6b`, `openbmb/minicpm5-2b:latest` — **no qwen3 chat model** | Missing the article's brain |
| Ollama registry | `registry.ollama.ai/v2/library/qwen3/manifests/latest` → 200 | Pull will work |
| Model sizes (registry) | qwen3:latest/8b = 5.2 GB · qwen3:4b = 2.5 GB · qwen3:1.7b = 1.4 GB | 8b does not fit free VRAM |
| Python | 3.14.4; `pip` 25.1.1; `uv` 0.11.7; no playwright/langchain system-wide | Need project venv |
| Python stack (throwaway venv) | `langchain 1.7.1`, `langchain-community 0.4.2`, `langchain-ollama 1.2.0`, `playwright 1.66.1`; all four imports from the article (`PlayWrightBrowserToolkit`, `create_async_playwright_browser`, `create_agent`, `ChatOllama`) import successfully on 3.14 | Stack compatible |
| Dependency warning | Importing `langchain_community` emits sunset `DeprecationWarning` | Pin versions; isolate |
| Browsers | Python Playwright 1.66.1 expects **chromium v1260**; `~/.cache/ms-playwright/chromium-1260` (and 1255, 1232) already present | No browser download needed |
| Node/npx | Node v24.22.3; `npx playwright` 1.66.1 resolves to a **Windows** install at `/mnt/c/Program Files/nodejs/playwright`; no local `node_modules` | Do not use `npx playwright` for this project |
| Display | WSLg `DISPLAY=:0`; headed Chromium launch verified: saucedemo loaded (`Swag Labs`), inputs `user-name`, `password`, `login-button` | Headed-first workflow works |
| Network | PyPI, Ollama registry, saucedemo, WeChat article all reachable | OK |

## 4. Reference baseline from the article

The article proposes a declarative testing agent with three layers (article §02):

1. **Brain** — local Ollama model (`qwen3:latest`, `temperature=0.5`) so test data stays on the machine.
2. **Hands** — `PlayWrightBrowserToolkit` wrapping Playwright API calls as tools the model can call (7 tools).
3. **Persona** — a system prompt requiring: observe page structure before acting; explain each test step; (article §06) end with a fixed `RESULT: PASS|FAIL` line.

Article demo target: `https://www.saucedemo.com/` with accounts printed on the login page.
Article demo trace (§04): navigate → `extract_text` to read demo credentials → `get_elements(input)` to confirm the form → **fill the two inputs** and click `login-button` → re-read page text and confirm `Products` / inventory → conclusion.
Stated cost (§05): declarative ≈ 8 lines of code, 3–5 min per run, tolerant to class changes; imperative ≈ 2 s, brittle to class changes.
Article limits (§06): 4–5-step tasks are the ceiling for local small models; no credentials in prompts; fixed result line required; non-deterministic paths; headed first; close browsers; `nest_asyncio` only for notebooks; slow.
Decision gate (§07): adopt when ≥2 of 3 — UI churn, rarely-run-but-must-verify, relationship assertions — and not for high-frequency regression, pixel/ms assertions, or money/permission hard checks.

## 5. Live behaviour of the demo target (probe evidence)

Verified with Playwright 1.66.1 against the public demo site (headless), using the page-printed demo account:

- Login page exposes demo accounts in its text (`standard_user` / `secret_sauce` present in body text).
- After login, URL is `https://www.saucedemo.com/inventory.html`; 6 products; prices `$29.99, $9.99, $15.99, $49.99, $7.99, $15.99` (A→Z order).
- Sort control: `<select class="product_sort_container">` with options `az:Name (A to Z)`, `za:Name (Z to A)`, `lohi:Price (low to high)`, `hilo:Price (high to low)`. Selecting `az` yields an alphabetically ascending name list (verified true); selecting `lohi` yields ascending prices `[7.99, 9.99, 15.99, 15.99, 29.99, 49.99]` (verified true).
- Add-to-cart: buttons `[data-test^='add-to-cart']`; cart badge `[data-test='shopping-cart-badge']`; cart link `[data-test='shopping-cart-link']`. After adding two items, cart page `.cart_item .inventory_item_price` → `['$29.99', '$9.99']`.
- Cart page has **no subtotal label**; the arithmetic relation lives on checkout step two: `Item total: $39.98`, `Tax: $3.20`, `Total: $43.18` for `$29.99 + $9.99`. Reaching it needs cart → checkout → 3 text fields (`firstName`, `lastName`, `postalCode`) → continue (≈9–10 tool steps).
- The app is an SPA: after a click changes the URL, React may render after `wait_for_url` returns. Reading immediately after `click_element` can return the previous screen (observed twice); selector waits were required for reliable reads.

## 6. Installed toolkit capability audit (verified from installed package)

Source: throwaway venv `/tmp/lc-probe` → `langchain_community/agent_toolkits/playwright/toolkit.py::PlayWrightBrowserToolkit.get_tools` (langchain-community 0.4.2). **Exactly 7 tools** are returned:

| # | Tool name | Class / module | Input schema | Observed limitation |
|---|---|---|---|---|
| 1 | `navigate_browser` | `NavigateTool` (`tools/playwright/navigate.py`) | `url` | `page.goto(url)`; returns status code; default `load` wait |
| 2 | `get_elements` | `GetElementsTool` (`get_elements.py`) | `selector`, `attributes` (default `innerText`) | JSON list; empty values omitted; no auto-wait (`query_selector_all`) |
| 3 | `click_element` | `ClickTool` (`click.py`) | **`selector` only** | No text input; default `playwright_timeout = 1_000` ms; appends `>> visible=1` |
| 4 | `extract_text` | `ExtractTextTool` (`extract_text.py`) | — | Whole-page inner text |
| 5 | `extract_hyperlinks` | `ExtractHyperlinksTool` (`extract_hyperlinks.py`) | — | All links on page |
| 6 | `previous_webpage` | `NavigateBackTool` (`navigate_back.py`) | — | Browser back |
| 7 | `current_webpage` | `CurrentWebPageTool` (`current_page.py`) | — | Current URL |

```mermaid
flowchart LR
    T["PlayWrightBrowserToolkit<br/>7 tools (verified)"] --> C{"Can it enter text<br/>into an input?"}
    C -- "click_element has selector only" --> N["No fill / type / keyboard tool"]
    C -->|"—"| S{"Can it choose<br/>a select option?"}
    S -->|"no select_option tool"| N2["Select options unreachable via click_element"]
    N --> G1["Gap: article §04 step 4<br/>'fill username/password' is not executable as written"]
    N2 --> G2["Gap: sort-order scenario needs select_option"]
```

**Key finding (direct evidence):** `PlayWrightBrowserToolkit` contains **no fill/type/keyboard/select-option/wait tool**. `ClickToolInput` declares only `selector: str` (`tools/playwright/click.py`). Therefore the article's login scenario cannot type into the two inputs with the 7 tools as-is, and sorting via `<select>` cannot be driven either. At least one custom tool (`fill_element`) is required; a second (`select_option`) is required for the sort scenario.

Additional direct evidence from the package:

- `BaseBrowserTool.from_browser(sync_browser, async_browser)` accepts **only** browser arguments (`tools/playwright/base.py`); per-tool defaults such as `playwright_timeout` must be set when constructing a tool directly (`ClickTool(async_browser=..., playwright_timeout=5000)`).
- `aget_current_page(browser)` (`tools/playwright/utils.py`) returns the active page or creates a context/page when none exists — the pattern a custom tool should reuse.
- `create_async_playwright_browser` is a **synchronous** function; it calls `run_until_complete` on the event loop (`tools/playwright/utils.py`), so it cannot be awaited inside the async agent loop and leaves no Playwright handle for stopping the driver.
- `ClickTool.visible_only=True` (the default) appends `>> visible=1` to the selector. Verified against saucedemo with Playwright 1.66.1: `#login-button` → 1 match, `#login-button >> visible=true` → 1 match, `#login-button >> visible=1` → **0 matches**. The default click therefore cannot find the login button. The 1,000 ms default timeout also fails on the login submit navigation.
- Tool docstrings carry a **security note**: by default navigation allows arbitrary URLs (the tool limits schemes to http/https, but not hosts); restrict hosts for non-demo use.

## 7. Technical debt, risks, unknowns (current state)

Technical debt in the current state:

- `PLAN.md` is documentation only: no `.git`, no lockfile, no `.gitignore`, no tests, no executable check.
- `PLAN.md` assumes the article's 7-tool login flow works; §6 shows it cannot type into inputs without an added tool.
- `PLAN.md` lists `sort_order` and `cart_total` as scenarios without noting they need an extra `select_option` tool and a ~9-step checkout flow respectively (§5).

Risks / assumptions pending verification:

- qwen3:4b tool-calling quality and speed on this GPU are unmeasured (model not pulled).
- VRAM for qwen3:4b at `num_ctx=8192` with 4,090 MiB free is estimated, not measured.
- `langchain-community` is sunset; a future upgrade can break the toolkit (0.4.2 pinned).
- Headed WSLg stability across repeated runs is unproven beyond one launch.
- Whether `openbmb/minicpm5-2b` supports tool calling is unknown.
- Phase 2 confirmed that ClickTool defaults are unusable on saucedemo: the 1,000 ms timeout fails on login submit and `visible_only=True` (`>> visible=1`) matches 0 elements in Playwright 1.66.1. Resolved in `src/tools.py` by constructing `ClickTool(visible_only=False, playwright_timeout=5_000)`.

Unknowns that cannot be answered from current evidence:

- Actual run duration and step count per scenario with qwen3:4b.
- Whether the 4B model can complete the ~6-step cart-count and sort scenarios reliably.
- Whether `RunResult` parsing can rely on a single `RESULT:` line from qwen3 (vs. thinking text).

## 8. Summary

The repository is a greenfield single document; the host already provides Ollama, a fitting Chromium cache, WSLg, and a Python stack that imports all article APIs unchanged. Two evidence-based corrections to `PLAN.md` are required before implementation: add a `fill_element` tool (and `select_option` for sort), and avoid assuming the cart subtotal exists on the cart page. Everything else in `PLAN.md` remains consistent with probe evidence.
