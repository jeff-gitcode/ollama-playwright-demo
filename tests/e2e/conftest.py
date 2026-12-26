"""Fixtures for deterministic scripted E2E journeys (pytest-playwright)."""

from __future__ import annotations

import pytest

from pages.inventory_page import InventoryPage
from pages.login_page import LoginPage

BASE_URL = "https://www.saucedemo.com"


@pytest.fixture(scope="session")
def base_url() -> str:
    """Application under test for the scripted journeys."""
    return BASE_URL


@pytest.fixture
def login_page(page) -> LoginPage:
    """Open the login page and confirm its form is visible."""
    login = LoginPage(page).open()
    login.expect_form_visible()
    return login


@pytest.fixture
def inventory_page(login_page) -> InventoryPage:
    """Sign in with the demo account printed on the page and wait for inventory."""
    inventory = login_page.login_with_demo_user()
    inventory.expect_loaded()
    return inventory
