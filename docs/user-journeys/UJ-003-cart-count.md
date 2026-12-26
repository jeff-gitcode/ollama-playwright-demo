# UJ-003 — Add products to the cart and verify items and prices

- **Requirement:** REQ-003
- **Business goal:** A signed-in user adds the first two products to the cart and the cart shows exactly those items with matching prices; removing an item updates the cart.
- **Actor:** Signed-in user
- **Application under test:** <https://www.saucedemo.com/>
- **Preconditions:** The login journey UJ-001 succeeds
- **Source scenario (LLM exploratory):** `scenarios/cart_count.md`

## Journey steps

| Step | User action | Expected result |
|---|---|---|
| 1 | Log in and note the first two product names and prices | Inventory page shows products with prices |
| 2 | Click "Add to cart" for the first two products | Cart badge shows 2 |
| 3 | Open the cart page | Cart lists exactly 2 items |
| 4 | Compare cart items with the added products | Names and prices match the two added products |
| 5 | (Edge) Remove one item | Cart shows 1 item and the badge updates to 1 |
| 6 | (Edge) Remove the last item | Cart has 0 items and the badge is gone |

## Acceptance criteria

See `docs/acceptance-criteria/UJ-003-cart-count.md`.

## Test mapping

| Test | Marker |
|---|---|
| `tests/e2e/journeys/test_uj_003_cart_count.py::test_uj_003_add_two_products_and_verify_cart` | `smoke` |
| `tests/e2e/journeys/test_uj_003_cart_count.py::test_uj_003_remove_items_updates_cart` | `regression` |
