"""Page object for the SauceDemo cart page."""

from __future__ import annotations

import re

from playwright.sync_api import Page, expect

from pages.checkout_page import CheckoutPage


class CartPage:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.title = page.locator("[data-test='title']")
        self.items = page.locator(".cart_item")
        self.item_names = page.locator(".cart_item .inventory_item_name")
        self.item_prices = page.locator(".cart_item .inventory_item_price")
        self.cart_badge = page.locator("[data-test='shopping-cart-badge']")

    def expect_loaded(self) -> None:
        expect(self.page).to_have_url(re.compile(r"/cart\.html$"))
        expect(self.title).to_have_text("Your Cart")

    def expect_item_count(self, count: int) -> None:
        expect(self.items).to_have_count(count)

    def names(self) -> list[str]:
        return [name.strip() for name in self.item_names.all_inner_texts()]

    def prices(self) -> list[float]:
        return [float(text.replace("$", "").strip()) for text in self.item_prices.all_inner_texts()]

    def remove_first(self) -> None:
        self.page.get_by_role("button", name="Remove").first.click()

    def checkout(self) -> CheckoutPage:
        self.page.locator("[data-test='checkout']").click()
        checkout = CheckoutPage(self.page)
        checkout.expect_step_one()
        return checkout
