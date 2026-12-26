# Acceptance Criteria — UJ-003 Cart Count

## AC-003.1 (smoke) Cart matches the two added products

```
Given the user is signed in and on the inventory page
When the user adds the first two products to the cart
Then the cart badge shows 2
When the user opens the cart page
Then the cart lists exactly 2 items
And their names and prices equal the two products that were added
```

## AC-003.2 (regression) Removing items updates the cart

```
Given the cart contains the two added products and the cart page is open
When the user removes one item
Then the cart lists 1 item
And the cart badge shows 1
When the user removes the remaining item
Then the cart lists 0 items
And the cart badge is no longer visible
```
