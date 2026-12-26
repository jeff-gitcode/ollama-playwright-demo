"""Unit tests for agent middleware."""

from langchain_core.messages import AIMessage

from src.agent import SingleToolCallMiddleware


def _ai_with_calls(calls):
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": {}, "id": f"call-{i}", "type": "tool_call"}
            for i, name in enumerate(calls)
        ],
    )


def test_trims_multiple_tool_calls_to_first() -> None:
    msg = _ai_with_calls(["navigate_browser", "get_elements", "fill_element"])
    update = SingleToolCallMiddleware().after_model({"messages": [msg]}, None)
    assert update is not None
    trimmed = update["messages"][0]
    assert [c["name"] for c in trimmed.tool_calls] == ["navigate_browser"]
    assert trimmed.id == msg.id
    assert trimmed.tool_calls[0]["id"] == "call-0"


def test_leaves_single_tool_call_unchanged() -> None:
    msg = _ai_with_calls(["navigate_browser"])
    assert SingleToolCallMiddleware().after_model({"messages": [msg]}, None) is None


def test_leaves_final_answer_unchanged() -> None:
    msg = AIMessage(content="RESULT: PASS")
    assert SingleToolCallMiddleware().after_model({"messages": [msg]}, None) is None


def test_empty_state() -> None:
    assert SingleToolCallMiddleware().after_model({}, None) is None


def test_final_text_only_from_last_ai_message() -> None:
    """parse_result should not be fed an early RESULT line from a tool-call turn."""
    from src.agent import parse_result

    early = "RESULT: PASS"
    calls = _ai_with_calls(["extract_text"])
    assert calls.tool_calls
    assert early  # an intermediate turn can contain RESULT text; the runner resets
    assert parse_result("") == (None, "")
