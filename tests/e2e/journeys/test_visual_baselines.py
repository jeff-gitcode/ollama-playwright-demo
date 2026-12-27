"""Visual baseline checks for deterministic journey states (chromium baselines)."""

from __future__ import annotations

import pytest

from pages.login_page import LoginPage
from visual import assert_screenshot_matches

pytestmark = pytest.mark.e2e


@pytest.mark.regression
def test_visual_login_page_baseline(page, browser_name) -> None:
    LoginPage(page).open().expect_form_visible()
    assert_screenshot_matches(page, "login_page", browser_name)


@pytest.mark.regression
def test_visual_cart_two_items_baseline(inventory_page, browser_name) -> None:
    inventory_page.add_first_products(2)
    cart = inventory_page.open_cart()
    cart.expect_loaded()
    cart.expect_item_count(2)
    assert_screenshot_matches(inventory_page.page, "cart_two_items", browser_name)
