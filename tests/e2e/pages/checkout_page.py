"""Page object for the SauceDemo checkout flow (steps one, two, and completion)."""

from __future__ import annotations

import re

from playwright.sync_api import Page, expect


class CheckoutPage:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.first_name = page.locator("[data-test='firstName']")
        self.last_name = page.locator("[data-test='lastName']")
        self.postal_code = page.locator("[data-test='postalCode']")
        self.continue_button = page.locator("[data-test='continue']")
        self.error_message = page.locator("[data-test='error']")
        self.subtotal_label = page.locator("[data-test='subtotal-label']")
        self.tax_label = page.locator("[data-test='tax-label']")
        self.total_label = page.locator("[data-test='total-label']")
        self.item_prices = page.locator(".cart_item .inventory_item_price")
        self.finish_button = page.locator("[data-test='finish']")
        self.complete_header = page.locator("[data-test='complete-header']")

    def expect_step_one(self) -> None:
        expect(self.page).to_have_url(re.compile(r"/checkout-step-one\.html$"))
        expect(self.first_name).to_be_visible()

    def submit_info(self, first_name: str, last_name: str, postal_code: str) -> "CheckoutPage":
        self.first_name.fill(first_name)
        self.last_name.fill(last_name)
        self.postal_code.fill(postal_code)
        self.continue_button.click()
        return self

    def expect_error(self, text: str) -> None:
        expect(self.error_message).to_be_visible()
        expect(self.error_message).to_contain_text(text)

    def expect_summary(self) -> None:
        expect(self.page).to_have_url(re.compile(r"/checkout-step-two\.html$"))
        expect(self.subtotal_label).to_contain_text("Item total:")

    @staticmethod
    def _money(text: str) -> float:
        match = re.search(r"\$([0-9]+(?:\.[0-9]+)?)", text)
        assert match, f"no money value in {text!r}"
        return float(match.group(1))

    def summary_prices(self) -> list[float]:
        return [self._money(text) for text in self.item_prices.all_inner_texts()]

    def item_total(self) -> float:
        return self._money(self.subtotal_label.inner_text())

    def tax(self) -> float:
        return self._money(self.tax_label.inner_text())

    def total(self) -> float:
        return self._money(self.total_label.inner_text())

    def finish(self) -> "CheckoutPage":
        self.finish_button.click()
        return self

    def expect_complete(self) -> None:
        expect(self.page).to_have_url(re.compile(r"/checkout-complete\.html$"))
        expect(self.complete_header).to_have_text("Thank you for your order!")
