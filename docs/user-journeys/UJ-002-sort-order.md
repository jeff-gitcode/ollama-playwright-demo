# UJ-002 — Sort products and verify the displayed order

- **Requirement:** REQ-002
- **Business goal:** A signed-in user switches the product sort order and the list reflects the chosen order.
- **Actor:** Signed-in user
- **Application under test:** <https://www.saucedemo.com/>
- **Preconditions:** The login journey UJ-001 succeeds
- **Source scenario (LLM exploratory):** `scenarios/sort_order.md`

## Journey steps

| Step | User action | Expected result |
|---|---|---|
| 1 | Log in with the page demo account | Inventory page shows 6 products |
| 2 | Choose "Name (A to Z)" | Product names are in alphabetical ascending order |
| 3 | Choose "Name (Z to A)" | Product names are in alphabetical descending order |
| 4 | Choose "Price (low to high)" | Product prices are in ascending numeric order |
| 5 | Choose "Price (high to low)" | Product prices are in descending numeric order |

## Acceptance criteria

See `docs/acceptance-criteria/UJ-002-sort-order.md`.

## Test mapping

| Test | Marker |
|---|---|
| `tests/e2e/journeys/test_uj_002_sort_order.py::test_uj_002_sort_name_a_to_z` | `smoke` |
| `tests/e2e/journeys/test_uj_002_sort_order.py::test_uj_002_sort_name_z_to_a_and_price_orders` | `regression` |
