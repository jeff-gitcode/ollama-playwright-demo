"""Page object for the SauceDemo product inventory page."""

from __future__ import annotations

import re
import time

from playwright.sync_api import Page, expect

from pages.cart_page import CartPage


class InventoryPage:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.title = page.locator("[data-test='title']")
        self.sort_select = page.get_by_role("combobox")
        self.item_names = page.locator("[data-test='inventory-item-name']")
        self.item_prices = page.locator(".inventory_item_price")
        self.cart_link = page.locator("[data-test='shopping-cart-link']")
        self.cart_badge = page.locator("[data-test='shopping-cart-badge']")

    def expect_loaded(self) -> None:
        expect(self.page).to_have_url(re.compile(r"/inventory\.html$"))
        expect(self.title).to_have_text("Products")
        expect(self.item_names).to_have_count(6)

    def sort_by(self, value: str) -> None:
        self.sort_select.select_option(value)

    def sort_value(self) -> str:
        return self.sort_select.input_value()

    def product_names(self) -> list[str]:
        return [name.strip() for name in self.item_names.all_inner_texts()]

    def product_prices(self) -> list[float]:
        return [self._price_value(text) for text in self.item_prices.all_inner_texts()]

    @staticmethod
    def _price_value(text: str) -> float:
        return float(text.replace("$", "").strip())

    def _wait_until_sorted(self, getter, reverse: bool = False, timeout_s: float = 5.0):
        deadline = time.monotonic() + timeout_s
        values = getter()
        while values != sorted(values, reverse=reverse) and time.monotonic() < deadline:
            self.page.wait_for_timeout(100)
            values = getter()
        return values

    def wait_for_sorted_names(self, reverse: bool = False, timeout_s: float = 5.0) -> list[str]:
        return self._wait_until_sorted(self.product_names, reverse=reverse, timeout_s=timeout_s)

    def wait_for_sorted_prices(self, reverse: bool = False, timeout_s: float = 5.0) -> list[float]:
        return self._wait_until_sorted(self.product_prices, reverse=reverse, timeout_s=timeout_s)

    def add_first_products(self, count: int) -> list[dict[str, object]]:
        """Add the first ``count`` products and return their names and prices."""
        added: list[dict[str, object]] = []
        for index in range(count):
            button = self.page.get_by_role("button", name="Add to cart").first
            card = button.locator("xpath=ancestor::div[contains(@class, 'inventory_item')]")
            name = card.locator("[data-test='inventory-item-name']").inner_text().strip()
            price = self._price_value(card.locator(".inventory_item_price").inner_text())
            button.click()
            expect(self.cart_badge).to_have_text(str(index + 1))
            added.append({"name": name, "price": price})
        return added

    def open_cart(self) -> CartPage:
        self.cart_link.click()
        return CartPage(self.page)
