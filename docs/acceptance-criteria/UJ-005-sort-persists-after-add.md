# Acceptance Criteria — UJ-005 Sort Persists After Add

## AC-005.1 (regression) Adding a product keeps the selected sort order

```
Given the user is signed in and on the inventory page
When the user selects "Price (low to high)"
Then the prices are in ascending order
When the user adds the first product to the cart
Then the cart badge shows 1
And the sort control still has value "lohi"
And the product names and prices remain in the same order
```
