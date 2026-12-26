"""Unit tests for RESULT line parsing."""

from src.agent import parse_result


def test_pass() -> None:
    assert parse_result("Some reasoning.\nRESULT: PASS\n") == (True, "RESULT: PASS")


def test_fail() -> None:
    assert parse_result("The heading was missing.\nRESULT: FAIL") == (False, "RESULT: FAIL")


def test_missing() -> None:
    assert parse_result("The page looked fine to me.") == (None, "")


def test_last_match_wins() -> None:
    text = "RESULT: FAIL\nwait...\nRESULT: PASS\n"
    assert parse_result(text) == (True, "RESULT: PASS")


def test_markdown_wrapped_and_bulleted() -> None:
    assert parse_result("**RESULT: PASS**") == (True, "RESULT: PASS")
    assert parse_result("- RESULT: FAIL") == (False, "RESULT: FAIL")
    assert parse_result("`RESULT: PASS`") == (True, "RESULT: PASS")
    assert parse_result("> RESULT: PASS") == (True, "RESULT: PASS")


def test_crlf_and_lowercase() -> None:
    assert parse_result("ok\r\nresult: pass\r\n") == (True, "RESULT: PASS")


def test_substring_is_not_a_match() -> None:
    assert parse_result("NOTRESULT: PASS") == (None, "")


def test_conditional_sentence_is_not_a_result_line() -> None:
    text = "RESULT: PASS if the expected elements are present and we logged in; otherwise, RESULT: FAIL."
    assert parse_result(text) == (None, "")


def test_result_line_with_trailing_rationale_is_not_accepted() -> None:
    assert parse_result("RESULT: PASS because the page says Products") == (None, "")
