"""Unit tests for the system prompt contract."""

from src.prompts import SYSTEM_PROMPT


def test_observe_before_acting_sentence() -> None:
    assert "carefully observe the page structure" in SYSTEM_PROMPT


def test_explain_steps_sentence() -> None:
    assert "explain your test steps" in SYSTEM_PROMPT


def test_fixed_result_line_contract() -> None:
    assert "RESULT: PASS" in SYSTEM_PROMPT
    assert "RESULT: FAIL" in SYSTEM_PROMPT
    assert "one short sentence" in SYSTEM_PROMPT
    assert "a line exactly: RESULT:" in SYSTEM_PROMPT
    assert "no other text, bullets, or boxed formatting" in SYSTEM_PROMPT


def test_read_credentials_from_page() -> None:
    assert "read from the page" in SYSTEM_PROMPT


def test_tool_guidance_present() -> None:
    assert "fill_element" in SYSTEM_PROMPT
    assert "select_option" in SYSTEM_PROMPT


def test_selector_hygiene_guidance() -> None:
    assert "Never assume an element's HTML tag" in SYSTEM_PROMPT
    assert "do not retry the same selector" in SYSTEM_PROMPT
    assert "Never pass a bare tag selector" in SYSTEM_PROMPT
    assert "get_elements" in SYSTEM_PROMPT


def test_single_tool_call_rule() -> None:
    assert "exactly one tool per turn" in SYSTEM_PROMPT
    assert "Never batch multiple tool calls" in SYSTEM_PROMPT


def test_credentials_must_be_read_from_page() -> None:
    assert "call extract_text to read the demo credentials" in SYSTEM_PROMPT
    assert "Never type a credential from memory" in SYSTEM_PROMPT


def test_dropdown_option_rule() -> None:
    assert "selector 'option'" in SYSTEM_PROMPT
    assert "Never guess an option value" in SYSTEM_PROMPT


def test_verify_on_required_page_rules() -> None:
    assert "inspect links with get_elements(selector='a'" in SYSTEM_PROMPT
    assert "Judge RESULT only from values you actually observed" in SYSTEM_PROMPT
