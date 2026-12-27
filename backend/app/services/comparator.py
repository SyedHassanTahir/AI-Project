"""Deterministic output comparison engine supporting all 4 PRD modes (FR-PROB-05)."""

import math
from dataclasses import dataclass

from app.models.problem import ComparisonMode


@dataclass(frozen=True)
class ComparisonResult:
    """Result of comparing actual stdout against expected output."""

    passed: bool
    reason: str | None = None


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _strip_trailing_ws(text: str) -> str:
    lines = [line.rstrip(" \t") for line in _normalize_newlines(text).split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def _try_parse_float(token: str) -> float | None:
    try:
        return float(token)
    except ValueError:
        return None


def compare_outputs(
    actual: str,
    expected: str,
    mode: ComparisonMode = ComparisonMode.IGNORE_TRAILING_WHITESPACE,
    *,
    epsilon: float = 1e-6,
) -> ComparisonResult:
    """Compare actual stdout against expected output using the selected mode."""
    if mode == ComparisonMode.EXACT:
        norm_actual = _normalize_newlines(actual)
        norm_expected = _normalize_newlines(expected)
        if norm_actual == norm_expected:
            return ComparisonResult(passed=True)
        return ComparisonResult(passed=False, reason="Output does not match exactly.")

    if mode == ComparisonMode.IGNORE_TRAILING_WHITESPACE:
        if _strip_trailing_ws(actual) == _strip_trailing_ws(expected):
            return ComparisonResult(passed=True)
        return ComparisonResult(
            passed=False, reason="Output differs after ignoring trailing whitespace."
        )

    if mode == ComparisonMode.TOKEN:
        actual_tokens = actual.split()
        expected_tokens = expected.split()
        if actual_tokens == expected_tokens:
            return ComparisonResult(passed=True)
        return ComparisonResult(passed=False, reason="Output token sequence differs.")

    if mode == ComparisonMode.FLOAT_TOLERANCE:
        actual_tokens = actual.split()
        expected_tokens = expected.split()
        if len(actual_tokens) != len(expected_tokens):
            return ComparisonResult(
                passed=False,
                reason=(
                    f"Token count mismatch: got {len(actual_tokens)}, "
                    f"expected {len(expected_tokens)}."
                ),
            )
        for idx, (act_tok, exp_tok) in enumerate(zip(actual_tokens, expected_tokens, strict=True)):
            act_val = _try_parse_float(act_tok)
            exp_val = _try_parse_float(exp_tok)
            if act_val is not None and exp_val is not None:
                if math.isnan(act_val) or math.isnan(exp_val):
                    return ComparisonResult(
                        passed=False, reason=f"NaN encountered at token index {idx}."
                    )
                if math.isinf(act_val) or math.isinf(exp_val):
                    if act_val != exp_val:
                        return ComparisonResult(
                            passed=False, reason=f"Infinity mismatch at token index {idx}."
                        )
                    continue
                diff = abs(act_val - exp_val)
                limit = max(epsilon, epsilon * max(abs(act_val), abs(exp_val)))
                if diff > limit:
                    return ComparisonResult(
                        passed=False,
                        reason=(
                            f"Numeric mismatch at token {idx}: got {act_tok}, "
                            f"expected {exp_tok} (epsilon={epsilon})."
                        ),
                    )
            elif act_tok != exp_tok:
                return ComparisonResult(
                    passed=False,
                    reason=f"Token mismatch at index {idx}: got {act_tok!r}, expected {exp_tok!r}.",
                )
        return ComparisonResult(passed=True)

    return ComparisonResult(passed=False, reason=f"Unsupported comparison mode: {mode}")
