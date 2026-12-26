# UJ-001 — Login with the demo account printed on the page

- **Requirement:** REQ-001
- **Business goal:** An unauthenticated visitor opens the shop, confirms the login controls are present, reads the demo account printed on the page, and signs in to reach the product inventory.
- **Actor:** Visitor (unauthenticated)
- **Application under test:** <https://www.saucedemo.com/> (SauceDemo practice site)
- **Preconditions:** Site reachable; JavaScript enabled; no prior session required
- **Source scenario (LLM exploratory):** `scenarios/login_demo.md`

## Journey steps

| Step | User action | Expected result |
|---|---|---|
| 1 | Open the login page | "Swag Labs" logo, Username and Password fields, and a Login button are visible |
| 2 | Read the demo credentials printed on the page | Accepted usernames and the shared password appear in page text |
| 3 | Enter an accepted username and the printed password | Inputs accept the values |
| 4 | Click Login | Browser navigates to `/inventory.html`; the "Products" title and product list are visible |
| 5 | (Negative) Log in as a locked-out demo user | Visible error: "Epic sadface: Sorry, this user has been locked out." |
| 6 | (Negative) Log in with a wrong password | Visible error about username/password mismatch |

## Acceptance criteria

See `docs/acceptance-criteria/UJ-001-login.md`.

## Test mapping

| Test | Marker |
|---|---|
| `tests/e2e/journeys/test_uj_001_login.py::test_uj_001_login_with_page_demo_account` | `smoke` |
| `tests/e2e/journeys/test_uj_001_login.py::test_uj_001_locked_out_user_is_rejected` | `regression` |
| `tests/e2e/journeys/test_uj_001_login.py::test_uj_001_wrong_password_is_rejected` | `regression` |
