# Acceptance Criteria — UJ-001 Login

## AC-001.1 (smoke) Login succeeds with the demo account printed on the page

```
Given the visitor opens the login page
Then the "Swag Labs" logo, Username and Password fields, and Login button are visible
And the page text shows the accepted demo usernames and the shared password
When the visitor enters the first accepted username and the printed password and clicks Login
Then the browser navigates to /inventory.html
And the "Products" title and product list are visible
```

## AC-001.2 (regression) A locked-out demo user is rejected

```
Given the login page is open
And the locked-out demo username is read from the page text
When the visitor enters that username with the printed password and clicks Login
Then a visible error says the user has been locked out
And the browser remains on the login page
```

## AC-001.3 (regression) A wrong password is rejected

```
Given the login page is open
And the demo username and password are read from the page text
When the visitor enters the username with an incorrect password and clicks Login
Then a visible error says the username and password do not match
And the browser remains on the login page
```
