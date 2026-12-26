"""UJ-001 — Login with the demo account printed on the page (REQ-001)."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


@pytest.mark.smoke
def test_uj_001_login_with_page_demo_account(login_page) -> None:
    credentials = login_page.demo_credentials()
    assert credentials["usernames"], "demo usernames should be printed on the page"
    assert credentials["password"], "demo password should be printed on the page"

    inventory = login_page.login_with_demo_user()
    inventory.expect_loaded()
    expect(login_page.page).to_have_url(re.compile(r"/inventory\.html$"))


@pytest.mark.regression
def test_uj_001_locked_out_user_is_rejected(login_page) -> None:
    username = login_page.locked_out_user()
    password = login_page.demo_credentials()["password"]

    login_page.submit(username, password)
    login_page.expect_error("locked out")
    expect(login_page.page).not_to_have_url(re.compile(r"/inventory\.html$"))


@pytest.mark.regression
def test_uj_001_wrong_password_is_rejected(login_page) -> None:
    credentials = login_page.demo_credentials()

    login_page.submit(credentials["usernames"][0], credentials["password"] + "-wrong")
    login_page.expect_error("Username and password do not match")
    expect(login_page.page).not_to_have_url(re.compile(r"/inventory\.html$"))
