"""UJ-003 — Add products to the cart and verify items and prices (REQ-003)."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


@pytest.mark.smoke
def test_uj_003_add_two_products_and_verify_cart(inventory_page) -> None:
    added = inventory_page.add_first_products(2)
    assert len(added) == 2
    expect(inventory_page.cart_badge).to_have_text("2")

    cart = inventory_page.open_cart()
    cart.expect_loaded()
    cart.expect_item_count(2)
    assert cart.names() == [item["name"] for item in added]
    assert cart.prices() == [item["price"] for item in added]


@pytest.mark.regression
def test_uj_003_remove_items_updates_cart(inventory_page) -> None:
    inventory_page.add_first_products(2)
    cart = inventory_page.open_cart()
    cart.expect_loaded()
    cart.expect_item_count(2)

    cart.remove_first()
    cart.expect_item_count(1)
    expect(cart.cart_badge).to_have_text("1")

    cart.remove_first()
    cart.expect_item_count(0)
    expect(cart.cart_badge).to_have_count(0)
