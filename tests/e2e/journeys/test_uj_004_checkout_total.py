"""UJ-004 — Checkout item total equals the cart sum (REQ-004)."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.e2e


@pytest.mark.smoke
def test_uj_004_checkout_item_total_equals_cart_sum(inventory_page) -> None:
    added = inventory_page.add_first_products(2)
    cart = inventory_page.open_cart()
    cart.expect_loaded()
    cart.expect_item_count(2)

    checkout = cart.checkout()
    checkout.submit_info("Test", "User", "10001")
    checkout.expect_summary()

    expected_total = round(sum(item["price"] for item in added), 2)
    assert checkout.summary_prices() == [item["price"] for item in added]
    assert checkout.item_total() == pytest.approx(expected_total)
    assert checkout.total() == pytest.approx(checkout.item_total() + checkout.tax())

    checkout.finish()
    checkout.expect_complete()


@pytest.mark.regression
def test_uj_004_checkout_requires_customer_info(inventory_page) -> None:
    inventory_page.add_first_products(1)
    cart = inventory_page.open_cart()
    cart.expect_loaded()

    checkout = cart.checkout()
    checkout.expect_step_one()
    checkout.continue_button.click()
    checkout.expect_error("First Name is required")
