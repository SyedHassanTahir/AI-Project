"""Unit tests for all 4 output comparison modes (FR-PROB-05, TC-001..TC-004)."""

from app.models.problem import ComparisonMode
from app.services.comparator import compare_outputs


def test_exact_mode() -> None:
    assert compare_outputs("hello\n", "hello\n", ComparisonMode.EXACT).passed is True
    assert compare_outputs("hello\r\n", "hello\n", ComparisonMode.EXACT).passed is True
    assert compare_outputs("hello \n", "hello\n", ComparisonMode.EXACT).passed is False
    assert compare_outputs("hello", "hello\n", ComparisonMode.EXACT).passed is False


def test_ignore_trailing_whitespace_mode() -> None:
    mode = ComparisonMode.IGNORE_TRAILING_WHITESPACE
    assert compare_outputs("1 2   \n3\t\n\n", "1 2\n3\n", mode).passed is True
    assert compare_outputs("1 2\r\n3", "1 2\n3\n", mode).passed is True
    # Internal whitespace difference still fails
    assert compare_outputs("1  2\n", "1 2\n", mode).passed is False


def test_token_mode() -> None:
    mode = ComparisonMode.TOKEN
    assert compare_outputs("1   2\n\t3\n", "1 2 3", mode).passed is True
    assert compare_outputs("1 2", "1 2 3", mode).passed is False
    assert compare_outputs("1 3 2", "1 2 3", mode).passed is False


def test_float_tolerance_mode() -> None:
    mode = ComparisonMode.FLOAT_TOLERANCE
    assert compare_outputs("3.1415926", "3.1415929", mode, epsilon=1e-6).passed is True
    assert compare_outputs("3.14", "3.15", mode, epsilon=1e-6).passed is False
    assert compare_outputs("1000000.0", "1000000.5", mode, epsilon=1e-6).passed is True
    assert compare_outputs("ans 1.0000001", "ans 1.0", mode, epsilon=1e-6).passed is True
    assert compare_outputs("wrong 1.0", "ans 1.0", mode, epsilon=1e-6).passed is False
    assert compare_outputs("1.0 2.0", "1.0", mode, epsilon=1e-6).passed is False
    assert compare_outputs("nan", "nan", mode, epsilon=1e-6).passed is False
    assert compare_outputs("inf", "inf", mode, epsilon=1e-6).passed is True
    assert compare_outputs("-inf", "inf", mode, epsilon=1e-6).passed is False
    assert compare_outputs("-0.0", "0.0", mode, epsilon=1e-6).passed is True
    assert compare_outputs("1e-7", "0.0", mode, epsilon=1e-6).passed is True
    assert compare_outputs("1.4142135624", "1.4142135", mode, epsilon=1e-6).passed is True


def test_edge_cases_empty_and_multiline_modes() -> None:
    assert compare_outputs("", "", ComparisonMode.EXACT).passed is True
    assert compare_outputs("", "\n\n", ComparisonMode.IGNORE_TRAILING_WHITESPACE).passed is True
    assert compare_outputs("   \n\t ", "", ComparisonMode.TOKEN).passed is True
    assert compare_outputs("a  b", "a b", ComparisonMode.IGNORE_TRAILING_WHITESPACE).passed is False
    assert compare_outputs("a\r\nb\r\n", "a\nb\n", ComparisonMode.TOKEN).passed is True
