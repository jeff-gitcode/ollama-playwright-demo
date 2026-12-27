# UJ-005 — Sort order persists after adding a product

- **Requirement:** REQ-005
- **Business goal:** A signed-in user sorts products, adds one to the cart, and the list keeps the chosen sort order while the cart state updates.
- **Actor:** Signed-in user
- **Application under test:** <https://www.saucedemo.com/>
- **Preconditions:** The login journey UJ-001 succeeds
- **Source scenario (LLM exploratory):** none — scripted only (behaviour verified by probe before writing the test)

## Journey steps

| Step | User action | Expected result |
|---|---|---|
| 1 | Log in with the page demo account | Inventory page shows 6 products |
| 2 | Choose "Price (low to high)" | Prices are in ascending order |
| 3 | Click "Add to cart" on the first product | Cart badge shows 1 |
| 4 | Observe the sort control and product list | Sort still shows "lohi"; names and prices keep the same order |

## Acceptance criteria

See `docs/acceptance-criteria/UJ-005-sort-persists-after-add.md`.

## Test mapping

| Test | Marker |
|---|---|
| `tests/e2e/journeys/test_uj_005_sort_persists.py::test_uj_005_sort_order_persists_after_adding_product` | `regression` |
