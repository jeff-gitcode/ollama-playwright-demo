# UJ-004 — Checkout totals match the cart

- **Requirement:** REQ-004
- **Business goal:** A signed-in user checks out the cart, enters customer information, and the order summary shows an item total equal to the sum of the cart item prices and a total equal to item total plus tax.
- **Actor:** Signed-in user
- **Application under test:** <https://www.saucedemo.com/>
- **Preconditions:** The login journey UJ-001 succeeds; at least one product is in the cart
- **Source scenario (LLM exploratory):** `scenarios/checkout_total.md` (S4, excluded from the LLM suite for step budget; covered by the scripted suite)

## Journey steps

| Step | User action | Expected result |
|---|---|---|
| 1 | Log in and add the first two products | Cart badge shows 2 |
| 2 | Open the cart and click Checkout | Checkout information form appears |
| 3 | Enter customer info (Test / User / 10001) and click Continue | Order summary page appears |
| 4 | Read Item total, Tax, Total | Item total equals the sum of the two item prices; Total equals Item total + Tax |
| 5 | Click Finish | Confirmation page: "Thank you for your order!" |
| 6 | (Negative) Click Continue with empty customer info | Visible error: "First Name is required" |

## Acceptance criteria

See `docs/acceptance-criteria/UJ-004-checkout-total.md`.

## Test mapping

| Test | Marker |
|---|---|
| `tests/e2e/journeys/test_uj_004_checkout_total.py::test_uj_004_checkout_item_total_equals_cart_sum` | `smoke` |
| `tests/e2e/journeys/test_uj_004_checkout_total.py::test_uj_004_checkout_requires_customer_info` | `regression` |
