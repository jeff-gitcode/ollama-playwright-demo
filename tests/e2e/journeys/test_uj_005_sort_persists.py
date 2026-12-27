"""UJ-005 — Sort order persists after adding a product (REQ-005)."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


@pytest.mark.regression
def test_uj_005_sort_order_persists_after_adding_product(inventory_page) -> None:
    inventory_page.sort_by("lohi")
    prices_before = inventory_page.wait_for_sorted_prices()
    names_before = inventory_page.product_names()

    inventory_page.add_first_products(1)
    expect(inventory_page.cart_badge).to_have_text("1")

    assert inventory_page.sort_value() == "lohi"
    assert inventory_page.product_names() == names_before
    assert inventory_page.product_prices() == prices_before
