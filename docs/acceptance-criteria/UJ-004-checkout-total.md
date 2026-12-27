# Acceptance Criteria — UJ-004 Checkout Totals

## AC-004.1 (smoke) Item total equals the sum of item prices and total equals item total plus tax

```
Given the user is signed in and has added two products to the cart
When the user checks out, enters Test / User / 10001, and continues to the order summary
Then the summary lists the two item prices
And the Item total equals the sum of the two item prices
And the Total equals Item total plus Tax
When the user clicks Finish
Then the confirmation page says "Thank you for your order!"
```

## AC-004.2 (regression) Customer information is required

```
Given the user is on the checkout information form with one item in the cart
When the user clicks Continue without entering customer information
Then a visible error says "First Name is required"
```
