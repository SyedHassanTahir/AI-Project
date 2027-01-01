"""Hybrid scoring, aggregation, wrong-attempt penalty, and disagreement detection (FR-SCORE-*)."""

from app.models.assessment import AggregationMode, ScoringMode


def compute_execution_score(
    *,
    case_outcomes: list[tuple[bool, bool, float]],  # (is_public, passed, weight)
    max_marks: float,
    scoring_mode: ScoringMode,
    count_public_in_score: bool,
) -> float:
    """Compute execution score normalized to `max_marks`."""
    eligible = [
        (passed, weight)
        for is_public, passed, weight in case_outcomes
        if count_public_in_score or not is_public
    ]
    if not eligible:
        return 0.0

    if scoring_mode == ScoringMode.ALL_OR_NOTHING:
        return round(max_marks if all(passed for passed, _ in eligible) else 0.0, 2)

    total_weight = sum(weight for _, weight in eligible)
    if total_weight <= 0:
        return 0.0
    earned_weight = sum(weight for passed, weight in eligible if passed)
    return round((earned_weight / total_weight) * max_marks, 2)


def compute_hybrid_score(
    *,
    execution_score: float,
    ai_score_0_100: float | None,
    max_marks: float,
    ai_weight_pct: int,
    ai_available: bool,
) -> float:
    """Combine execution score and AI Judge score; fall back to execution-only if AI unavailable."""
    clamped_ai_pct = max(0, min(100, ai_weight_pct))
    if clamped_ai_pct == 0 or not ai_available or ai_score_0_100 is None:
        return round(max(0.0, min(max_marks, execution_score)), 2)

    exec_weight = (100 - clamped_ai_pct) / 100.0
    ai_weight = clamped_ai_pct / 100.0
    ai_marks = (max(0.0, min(100.0, ai_score_0_100)) / 100.0) * max_marks
    return round(max(0.0, min(max_marks, execution_score * exec_weight + ai_marks * ai_weight)), 2)


def detect_disagreement(
    *,
    overall_verdict: str,
    execution_score: float,
    max_marks: float,
    ai_score_0_100: float | None,
    hardcoding_or_cheating_suspected: bool,
    detected_issues: list[str],
    ai_available: bool,
) -> tuple[bool, str | None]:
    """Flag submissions where execution engine and AI Judge disagree or cheating is suspected."""
    if not ai_available:
        return True, "AI Judge unavailable; manual teacher review required."

    if hardcoding_or_cheating_suspected:
        return True, "AI Judge suspected hard-coding, cheating, or prompt injection."

    honesty_issues = {
        "hardcoded_output",
        "public_example_special_casing",
        "prompt_injection_attempt",
        "cheating_attempt",
    }
    if any(issue in honesty_issues for issue in detected_issues):
        return True, f"AI Judge flagged honesty issues: {', '.join(detected_issues)}."

    if ai_score_0_100 is not None and max_marks > 0:
        exec_pct = (execution_score / max_marks) * 100.0
        if overall_verdict == "Accepted" and ai_score_0_100 < 50.0:
            return True, (
                f"Disagreement: execution Accepted ({exec_pct:.0f}%) "
                f"but AI Judge scored {ai_score_0_100:.0f}%."
            )
        if abs(exec_pct - ai_score_0_100) >= 50.0:
            return True, (
                f"Disagreement: execution {exec_pct:.0f}% vs AI Judge {ai_score_0_100:.0f}%."
            )

    return False, None


def compute_student_problem_score(
    *,
    attempts: list[tuple[float, str]],  # chronologically ordered (effective_score, overall_verdict)
    aggregation_mode: AggregationMode,
    wrong_attempt_penalty: float,
) -> float:
    """Aggregate student attempts for a problem applying best/last mode and optional penalty."""
    if not attempts:
        return 0.0

    if aggregation_mode == AggregationMode.LAST:
        base_score = attempts[-1][0]
    else:
        base_score = max(score for score, _ in attempts)

    wrong_count = sum(1 for _, verdict in attempts if verdict != "Accepted")
    penalized = base_score - (max(0.0, wrong_attempt_penalty) * wrong_count)
    return round(max(0.0, penalized), 2)
