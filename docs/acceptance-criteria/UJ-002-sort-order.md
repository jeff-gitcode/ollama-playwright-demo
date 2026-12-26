# Acceptance Criteria — UJ-002 Sort Order

## AC-002.1 (smoke) Name (A to Z) sorts names ascending

```
Given the user is signed in and on the inventory page
When the user selects "Name (A to Z)" in the sort control
Then the six product names are in alphabetical ascending order
```

## AC-002.2 (regression) All four sort orders produce the expected order

```
Given the user is signed in and on the inventory page
When the user selects "Name (Z to A)"
Then the product names are in descending alphabetical order
When the user selects "Price (low to high)"
Then the product prices are in ascending numeric order
When the user selects "Price (high to low)"
Then the product prices are in descending numeric order
```
