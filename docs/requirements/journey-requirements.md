# Journey Requirements

| ID | Requirement | Journey | Source scenario |
|---|---|---|---|
| REQ-001 | A visitor can open the shop, confirm the login form is present, read the demo account printed on the page, and sign in with exactly that account to reach the product inventory. Invalid sign-in is rejected with a visible error. | UJ-001 | `scenarios/login_demo.md` |
| REQ-002 | A signed-in user can change the product sort order (Name A→Z / Z→A, Price low→high / high→low) and the product list reflects the chosen order. | UJ-002 | `scenarios/sort_order.md` |
| REQ-003 | A signed-in user can add products to the cart and see the cart reflect the exact items and prices added; removing an item updates the cart. | UJ-003 | `scenarios/cart_count.md` |
| REQ-004 | A signed-in user can check out the cart; the order summary Item total equals the sum of the cart item prices, Total equals Item total + Tax, and completion shows the confirmation message. Customer information is required. | UJ-004 | `scenarios/checkout_total.md` |
| REQ-005 | A signed-in user's chosen product sort order persists after adding a product: the sort control keeps its value and the product list order is unchanged while the cart badge updates. | UJ-005 | none (scripted only) |
