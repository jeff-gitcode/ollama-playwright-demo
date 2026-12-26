"""UJ-002 — Sort products and verify the displayed order (REQ-002)."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.e2e


@pytest.mark.smoke
def test_uj_002_sort_name_a_to_z(inventory_page) -> None:
    inventory_page.sort_by("az")
    names = inventory_page.wait_for_sorted_names()
    assert len(names) == 6
    assert names == sorted(names)


@pytest.mark.regression
def test_uj_002_sort_name_z_to_a_and_price_orders(inventory_page) -> None:
    inventory_page.sort_by("za")
    names_desc = inventory_page.wait_for_sorted_names(reverse=True)
    assert names_desc == sorted(names_desc, reverse=True)

    inventory_page.sort_by("lohi")
    prices_asc = inventory_page.wait_for_sorted_prices()
    assert prices_asc == sorted(prices_asc)

    inventory_page.sort_by("hilo")
    prices_desc = inventory_page.wait_for_sorted_prices(reverse=True)
    assert prices_desc == sorted(prices_desc, reverse=True)
