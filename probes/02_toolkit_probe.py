"""Probe 2: verify the 9-tool Playwright layer against saucedemo without any LLM."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from langchain_community.tools.playwright.utils import aget_current_page

from src.browser import close_browser, open_browser
from src.config import Settings
from src.tools import EXPECTED_TOOL_NAMES, build_tools

SAUCEDEMO_URL = "https://www.saucedemo.com/"
DEMO_USER = "standard_user"  # public demo account printed on the saucedemo login page
DEMO_PASSWORD = "secret_sauce"


async def _read_product_names(by_name) -> list[str]:
    raw = await by_name["get_elements"].arun(
        {"selector": ".inventory_item_name", "attributes": ["innerText"]}
    )
    return [item["innerText"] for item in json.loads(raw)]


async def _wait_for_names(by_name, predicate, timeout_s: float = 5.0) -> list[str]:
    deadline = time.monotonic() + timeout_s
    names = await _read_product_names(by_name)
    while not predicate(names) and time.monotonic() < deadline:
        await asyncio.sleep(0.2)
        names = await _read_product_names(by_name)
    return names


async def run(headless: bool) -> int:
    session = await open_browser(headless=headless)
    try:
        tools = build_tools(session.browser)
        by_name = {tool.name: tool for tool in tools}
        names = [tool.name for tool in tools]
        print(f"[tools] {len(names)}: {names}")
        assert len(names) == 9 and set(names) == set(EXPECTED_TOOL_NAMES)

        nav = await by_name["navigate_browser"].arun({"url": SAUCEDEMO_URL})
        print(f"[navigate_browser] {nav}")
        assert "status code 200" in nav

        raw = await by_name["get_elements"].arun(
            {"selector": "input", "attributes": ["name"]}
        )
        input_names = [item["name"] for item in json.loads(raw) if item.get("name")]
        print(f"[get_elements] input names: {input_names}")
        assert {"user-name", "password", "login-button"} <= set(input_names)

        print("[fill_element] " + await by_name["fill_element"].arun(
            {"selector": "#user-name", "text": DEMO_USER}
        ))
        print("[fill_element] " + await by_name["fill_element"].arun(
            {"selector": "#password", "text": DEMO_PASSWORD}
        ))
        print("[click_element] " + await by_name["click_element"].arun(
            {"selector": "#login-button"}
        ))

        page = await aget_current_page(session.browser)
        await page.wait_for_selector(".inventory_item_name", timeout=15_000)
        url = await by_name["current_webpage"].arun({})
        print(f"[current_webpage] {url}")
        assert "inventory.html" in str(url)

        before = await _read_product_names(by_name)
        print(f"[names before] {before}")
        assert len(before) == 6, f"expected 6 products, got {len(before)}"

        selected_za = await by_name["select_option"].arun(
            {"selector": ".product_sort_container", "value": "za"}
        )
        print(f"[select_option] {selected_za}")
        desc = await _wait_for_names(by_name, lambda xs: xs == sorted(xs, reverse=True))
        print(f"[names after za] {desc} descending={desc == sorted(desc, reverse=True)}")
        assert desc == sorted(desc, reverse=True), "select_option 'za' did not sort Z to A"

        selected_az = await by_name["select_option"].arun(
            {"selector": ".product_sort_container", "value": "az"}
        )
        print(f"[select_option] {selected_az}")
        asc = await _wait_for_names(by_name, lambda xs: xs == sorted(xs))
        print(f"[names after az] {asc} ascending={asc == sorted(asc)}")
        assert asc == sorted(asc), "select_option 'az' did not sort A to Z"

        text = await by_name["extract_text"].arun({})
        print(f"[extract_text] {len(text)} chars; contains 'Products': {'Products' in text}")
        assert "Products" in text

        links_raw = await by_name["extract_hyperlinks"].arun({})
        links = json.loads(links_raw)
        print(f"[extract_hyperlinks] {len(links)} links")

        print("PROBE RESULT: PASS")
        return 0
    finally:
        await close_browser(session)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--headless", action="store_true", default=Settings.from_env().headless
    )
    args = parser.parse_args()
    print(f"headless={args.headless}")
    try:
        return asyncio.run(run(args.headless))
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        print(f"PROBE RESULT: FAIL ({type(exc).__name__}: {exc})")
        return 1


if __name__ == "__main__":
    sys.exit(main())
