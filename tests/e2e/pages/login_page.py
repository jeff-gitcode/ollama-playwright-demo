"""Page object for the SauceDemo login page (visible/accessible locators only)."""

from __future__ import annotations

from playwright.sync_api import Page, expect

from pages.inventory_page import InventoryPage


class LoginPage:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.logo = page.locator(".login_logo")
        self.username = page.get_by_placeholder("Username")
        self.password = page.get_by_placeholder("Password")
        self.login_button = page.get_by_role("button", name="Login")
        self.error_message = page.locator("[data-test='error']")
        self.credentials = page.locator("[data-test='login-credentials']")
        self.password_hint = page.locator("[data-test='login-password']")

    def open(self) -> "LoginPage":
        self.page.goto("/")
        return self

    def expect_form_visible(self) -> None:
        expect(self.logo).to_have_text("Swag Labs")
        expect(self.username).to_be_visible()
        expect(self.password).to_be_visible()
        expect(self.login_button).to_be_visible()

    def demo_credentials(self) -> dict[str, object]:
        """Read the demo credentials printed on the login page (never hardcoded)."""
        lines = [line.strip() for line in self.credentials.inner_text().splitlines() if line.strip()]
        usernames = lines[1:]
        password = self.password_hint.inner_text().splitlines()[-1].strip()
        return {"usernames": usernames, "password": password}

    def locked_out_user(self) -> str:
        usernames = self.demo_credentials()["usernames"]
        return next(name for name in usernames if "locked" in name)

    def submit(self, username: str, password: str) -> InventoryPage:
        self.username.fill(username)
        self.password.fill(password)
        self.login_button.click()
        return InventoryPage(self.page)

    def login_with_demo_user(self) -> InventoryPage:
        credentials = self.demo_credentials()
        return self.submit(credentials["usernames"][0], credentials["password"])

    def expect_error(self, text: str) -> None:
        expect(self.error_message).to_be_visible()
        expect(self.error_message).to_contain_text(text)
