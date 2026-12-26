"""Unit tests for the custom browser tools (no browser required)."""

from src.tools import (
    DEFAULT_ELEMENT_ATTRIBUTES,
    EXPECTED_TOOL_NAMES,
    FillTool,
    FillToolInput,
    GetElementsTool,
    GetElementsToolInput,
    NavigateTool,
    is_host_allowed,
    SelectOptionTool,
    SelectOptionToolInput,
)


def test_expected_tool_names() -> None:
    assert len(EXPECTED_TOOL_NAMES) == 9
    assert len(set(EXPECTED_TOOL_NAMES)) == 9
    assert "fill_element" in EXPECTED_TOOL_NAMES
    assert "select_option" in EXPECTED_TOOL_NAMES


def test_fill_tool_identity() -> None:
    assert FillTool.model_fields["name"].default == "fill_element"
    assert "CSS selector" in FillTool.model_fields["description"].default


def test_fill_tool_input_schema() -> None:
    fields = FillToolInput.model_fields
    assert set(fields) == {"selector", "text"}
    assert fields["selector"].is_required()
    assert fields["text"].is_required()


def test_select_option_tool_identity() -> None:
    assert SelectOptionTool.model_fields["name"].default == "select_option"
    assert "<select>" in SelectOptionTool.model_fields["description"].default


def test_select_option_input_schema() -> None:
    fields = SelectOptionToolInput.model_fields
    assert set(fields) == {"selector", "value"}
    assert fields["selector"].is_required()
    assert fields["value"].is_required()


def test_get_elements_enhanced_defaults() -> None:
    assert set(DEFAULT_ELEMENT_ATTRIBUTES) == {"innerText", "id", "name", "type", "value", "data-test"}
    assert GetElementsTool.model_fields["name"].default == "get_elements"
    parsed = GetElementsToolInput(selector="input")
    assert parsed.attributes == list(DEFAULT_ELEMENT_ATTRIBUTES)
    explicit = GetElementsToolInput(selector="input", attributes=["name"])
    assert explicit.attributes == ["name"]


def test_host_allowlist_helper() -> None:
    assert is_host_allowed("https://www.saucedemo.com/", ()) is True
    assert is_host_allowed("https://www.saucedemo.com/", ("saucedemo.com",)) is True
    assert is_host_allowed("https://saucedemo.com/x", ("saucedemo.com",)) is True
    assert is_host_allowed("https://evil.com/", ("saucedemo.com",)) is False
    assert is_host_allowed("not a url", ("saucedemo.com",)) is False
    assert is_host_allowed("https://ok.test/", ("other.test", "ok.test")) is True


def test_navigate_tool_identity() -> None:
    assert NavigateTool.model_fields["name"].default == "navigate_browser"
    assert NavigateTool.model_fields["allowed_hosts"].default == ()
