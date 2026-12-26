# Gate Report — Phase 4 (Gate G-4)

- **Date:** 2026-12-26
- **Status:** **Gate G-4 PASS** — Phase 4 hardening complete · Phase 5 not started
- **Criterion:** 3 consecutive headed PASS + 1 headless PASS on S1; exit codes 0/1/2; timeout cleanup; allowlist; README

## 1. Stability gate (S1, current implementation)

| # | Mode | Log | Duration | Tool calls | Outcome |
|---|---|---|---|---|---|
| 1 | headed | `runs/20261226T084029Z.log` | 159.7 s | 7 | **PASS** (exit 0) |
| 2 | headed | `runs/20261226T084329Z.log` | 143.4 s | 6 | **PASS** (exit 0) |
| 3 | headed | `runs/20261226T084608Z.log` | 171.3 s | 6 | **PASS** (exit 0) |
| 4 | headless | `runs/20261226T084921Z.log` | 264.3 s | 7 | **PASS** (exit 0) |

All runs used the full observe→act sequence (`navigate_browser` → `get_elements` →
`extract_text` → `fill_element` ×2 → `click_element #login-button` → `extract_text` or
`current_webpage` → `RESULT: PASS`).

**Pre-hardening failure that was fixed:** headed run `runs/20261226T083800Z.log` (88.6 s,
6 calls) returned `RESULT: FAIL`. The model skipped `extract_text` and typed `standard`
from memory instead of `standard_user`; the login stayed on the login page and the agent
correctly reported FAIL. Fixes (delta D-13):

- Prompt rule: call `extract_text` and copy demo credentials exactly; never type
  credentials from memory.
- Scenario wording: "read the demo account printed on the page, then log in using
  exactly that account".

The 3 consecutive headed passes above were all run after these changes.

## 2. Exit-code verification (P4-7)

| Exit | Meaning | Check | Evidence |
|---|---|---|---|
| 0 | PASS | headless S1 | `runs/20261226T084921Z.log` |
| 1 | FAIL | negative scenario in `/tmp`: confirm a "Welcome Back" heading that does not exist | `runs/20261226T085431Z.log` — 91.7 s, 4 tool calls, `get_elements(h1/h2)` → `[]`, `extract_text` → no such heading, `RESULT: FAIL`, exit 1 |
| 2 | timeout / error / missing RESULT | `--headless --timeout 3` on S1 | `runs/20261226T085403Z.log` — 4.5 s, `error: timeout after 3s`, `# result: MISSING`, exit 2 |

`tests/test_cli.py` also unit-tests the PASS/FAIL/missing/error → 0/1/2 mapping.

## 3. Timeout / cleanup path (P4-2)

- Timeout run above exited 2 with a clean log footer and `RESULT: MISSING`.
- Orphan check after every run: `ps -eo args | grep -E '[c]hrome-linux64|[p]laywright/driver' | wc -l` → **0**.

## 4. Navigation allowlist (P4-3 / FR-12)

`build_tools(browser, allowed_hosts=("example.com",))`:

```
Navigation to 'www.saucedemo.com' is not allowed (allowed hosts: example.com)
Navigating to https://example.com/ returned status code 200
```

`is_host_allowed` matches exact hosts and subdomains; an empty allowlist (default)
preserves the demo behaviour. Wired through `Settings.allowed_hosts` → `run_task` →
`build_tools` → `NavigateTool` subclass. Unit-tested in `tests/test_tools.py`.

## 5. Files added / changed

- `README.md` (new)
- `src/tools.py` — `is_host_allowed`, `NavigateTool` subclass with `allowed_hosts`,
  `build_tools(async_browser, allowed_hosts=())`
- `src/agent.py` — passes `settings.allowed_hosts` into `build_tools`
- `src/prompts.py` — credential-reading rule; final answer: one-sentence justification then `RESULT:` line
- `scenarios/login_demo.md` — explicit "read the demo account printed on the page" wording
- `tests/test_cli.py` (new), `tests/test_tools.py`, `tests/test_prompts.py`
- Docs synced: `docs/target-state-spec.md`, `docs/implementation-plan.md`

## 6. Verification summary

- `uv run pytest -q` → **36 passed**, 1 warning (`langchain-community` sunset deprecation)
- `uv run python probes/02_toolkit_probe.py --headless` → `PROBE RESULT: PASS`
- Secret scan: `rg 'secret_sauce|standard_user' src/ scenarios/ tests/` → none
- `runs/` remains gitignored; no orphan browser/driver processes

## 7. Residual risks

- **Wall time:** headed 143–171 s, headless 264 s (qwen3 thinking dominates). Within the
  600 s timeout and close to the 180 s S1 target for headed runs.
- **VRAM margin:** ~443–492 MiB free with `qwen3:4b` loaded (`num_ctx` 8192).
- **Rationale sentence:** the model frequently outputs only `RESULT: PASS` despite the
  prompt asking for a one-sentence justification; the parser does not require it.
- **4B nondeterminism:** one headed run took a wrong turn before hardening; G-4's 3-pass
  rule improves confidence but is not a guarantee.
- **Allowlist off by default** (demo); enable `AGENT_ALLOWED_HOSTS` for any other use.

## 8. Stop condition confirmed

Phase 5 not started: `scenarios/sort_order.md`, `scenarios/cart_count.md`,
`scenarios/checkout_total.md` do not exist yet.
