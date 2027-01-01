"""Verdict mapper, isolated Runner HTTP client, and FR-PROB-08 reference verifier."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.problem import ComparisonMode, Problem
from app.models.user import User
from app.services.audit import record_audit
from app.services.comparator import compare_outputs


class Verdict(StrEnum):
    """Standard 8 online judge verdicts (FR-EXEC-03)."""

    ACCEPTED = "Accepted"
    WRONG_ANSWER = "Wrong Answer"
    COMPILATION_ERROR = "Compilation Error"
    RUNTIME_ERROR = "Runtime Error"
    TIME_LIMIT_EXCEEDED = "Time Limit Exceeded"
    MEMORY_LIMIT_EXCEEDED = "Memory Limit Exceeded"
    OUTPUT_LIMIT_EXCEEDED = "Output Limit Exceeded"
    INTERNAL_ERROR = "Internal Error"


@dataclass(frozen=True)
class RawRunnerCase:
    """Raw output returned by the runner microservice for one test input."""

    status: str
    stdout: str
    stderr: str
    exit_code: int | None
    time_ms: int
    memory_kb: int


@dataclass(frozen=True)
class CaseJudgedResult:
    """External verdict after comparing stdout outside the sandbox."""

    verdict: Verdict
    time_ms: int
    memory_kb: int
    reason: str | None = None
    stderr: str = ""


class RunnerClient(Protocol):
    """Interface for calling the self-hosted sandboxed runner service."""

    def execute_batch(
        self,
        *,
        language: str,
        source_code: str,
        test_inputs: list[str],
        time_limit_ms: int,
        memory_limit_kb: int,
        stop_on_first_fail: bool = False,
    ) -> list[RawRunnerCase]:
        """Run code on test inputs and return raw outcomes."""


class HttpRunnerClient:
    """HTTP client communicating with the isolated runner service over internal network."""

    def __init__(self, settings: Settings, max_retries: int = 2) -> None:
        self._base_url = settings.runner_url.rstrip("/")
        self._max_retries = max_retries

    def execute_batch(
        self,
        *,
        language: str,
        source_code: str,
        test_inputs: list[str],
        time_limit_ms: int,
        memory_limit_kb: int,
        stop_on_first_fail: bool = False,
    ) -> list[RawRunnerCase]:
        if not self._base_url:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Runner service URL is not configured.",
            )

        payload = {
            "language": language,
            "source_code": source_code,
            "test_inputs": test_inputs,
            "time_limit_ms": time_limit_ms,
            "memory_limit_kb": memory_limit_kb,
            "stop_on_first_fail": stop_on_first_fail,
        }
        timeout_s = max(15.0, (time_limit_ms / 1000.0) * len(test_inputs) + 20.0)
        last_error = "Runner unavailable"

        for _attempt in range(self._max_retries):
            try:
                resp = httpx.post(
                    f"{self._base_url}/execute", json=payload, timeout=timeout_s
                )
                if resp.status_code != 200:
                    last_error = f"Runner HTTP {resp.status_code}"
                    continue
                data = resp.json()
                return [
                    RawRunnerCase(
                        status=item["status"],
                        stdout=item["stdout"],
                        stderr=item["stderr"],
                        exit_code=item.get("exit_code"),
                        time_ms=int(item.get("time_ms", 0)),
                        memory_kb=int(item.get("memory_kb", 0)),
                    )
                    for item in data["results"]
                ]
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)

        return [
            RawRunnerCase(
                status="internal_error",
                stdout="",
                stderr=f"Runner communication fault: {last_error}",
                exit_code=None,
                time_ms=0,
                memory_kb=0,
            )
            for _ in test_inputs
        ]


def map_case_verdict(
    raw: RawRunnerCase,
    *,
    expected_output: str,
    comparison_mode: ComparisonMode,
    float_epsilon: float = 1e-6,
) -> CaseJudgedResult:
    """Map raw runner status + external output comparison to one of 8 verdicts."""
    status_key = raw.status.strip().lower()
    if status_key == "internal_error":
        return CaseJudgedResult(
            verdict=Verdict.INTERNAL_ERROR,
            time_ms=raw.time_ms,
            memory_kb=raw.memory_kb,
            reason="Platform execution fault (retried automatically).",
            stderr=raw.stderr,
        )
    if status_key == "ce":
        return CaseJudgedResult(
            verdict=Verdict.COMPILATION_ERROR,
            time_ms=raw.time_ms,
            memory_kb=raw.memory_kb,
            reason="Compilation failed.",
            stderr=raw.stderr,
        )
    if status_key == "ole":
        return CaseJudgedResult(
            verdict=Verdict.OUTPUT_LIMIT_EXCEEDED,
            time_ms=raw.time_ms,
            memory_kb=raw.memory_kb,
            reason="Output limit exceeded.",
            stderr=raw.stderr,
        )
    if status_key == "tle":
        return CaseJudgedResult(
            verdict=Verdict.TIME_LIMIT_EXCEEDED,
            time_ms=raw.time_ms,
            memory_kb=raw.memory_kb,
            reason="Time limit exceeded.",
            stderr=raw.stderr,
        )
    if status_key == "mle":
        return CaseJudgedResult(
            verdict=Verdict.MEMORY_LIMIT_EXCEEDED,
            time_ms=raw.time_ms,
            memory_kb=raw.memory_kb,
            reason="Memory limit exceeded.",
            stderr=raw.stderr,
        )
    if status_key == "re":
        return CaseJudgedResult(
            verdict=Verdict.RUNTIME_ERROR,
            time_ms=raw.time_ms,
            memory_kb=raw.memory_kb,
            reason="Runtime error.",
            stderr=raw.stderr,
        )

    cmp_res = compare_outputs(
        raw.stdout, expected_output, comparison_mode, epsilon=float_epsilon
    )
    if cmp_res.passed:
        return CaseJudgedResult(
            verdict=Verdict.ACCEPTED,
            time_ms=raw.time_ms,
            memory_kb=raw.memory_kb,
        )
    return CaseJudgedResult(
        verdict=Verdict.WRONG_ANSWER,
        time_ms=raw.time_ms,
        memory_kb=raw.memory_kb,
        reason=cmp_res.reason,
    )


def summarize_overall_verdict(results: list[CaseJudgedResult]) -> Verdict:
    """Determine overall submission verdict from per-case judged results."""
    if not results:
        return Verdict.INTERNAL_ERROR
    for v in (
        Verdict.INTERNAL_ERROR,
        Verdict.COMPILATION_ERROR,
        Verdict.OUTPUT_LIMIT_EXCEEDED,
        Verdict.TIME_LIMIT_EXCEEDED,
        Verdict.MEMORY_LIMIT_EXCEEDED,
        Verdict.RUNTIME_ERROR,
        Verdict.WRONG_ANSWER,
    ):
        if any(r.verdict == v for r in results):
            return v
    return Verdict.ACCEPTED


def verify_reference_solution(
    db: Session,
    *,
    problem: Problem,
    runner_client: RunnerClient,
    actor: User,
    ip_address: str | None,
) -> dict[str, object]:
    """Run teacher's reference solution against EVERY public and hidden test case (FR-PROB-08)."""
    if not problem.reference_solution_code.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add a reference solution before running verification.",
        )
    if not problem.test_cases:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add test cases before running verification.",
        )

    test_inputs = [tc.input_data for tc in problem.test_cases]
    raw_results = runner_client.execute_batch(
        language=problem.reference_solution_lang,
        source_code=problem.reference_solution_code,
        test_inputs=test_inputs,
        time_limit_ms=problem.time_limit_ms,
        memory_limit_kb=problem.memory_limit_kb,
        stop_on_first_fail=False,
    )

    diagnostics: list[dict[str, object]] = []
    judged_list: list[CaseJudgedResult] = []
    for idx, tc in enumerate(problem.test_cases):
        if idx >= len(raw_results):
            # Compilation or runner error stopped batch early
            last_raw = raw_results[-1]
            judged = map_case_verdict(
                last_raw,
                expected_output=tc.expected_output,
                comparison_mode=problem.comparison_mode,
                float_epsilon=problem.float_epsilon,
            )
        else:
            judged = map_case_verdict(
                raw_results[idx],
                expected_output=tc.expected_output,
                comparison_mode=problem.comparison_mode,
                float_epsilon=problem.float_epsilon,
            )
        judged_list.append(judged)
        diagnostics.append(
            {
                "test_case_id": tc.id,
                "order_index": tc.order_index,
                "is_public": tc.is_public,
                "verdict": judged.verdict.value,
                "time_ms": judged.time_ms,
                "memory_kb": judged.memory_kb,
                "reason": judged.reason,
                "stderr": judged.stderr[:500] if judged.stderr else "",
            }
        )

    passed_count = sum(1 for r in judged_list if r.verdict == Verdict.ACCEPTED)
    all_passed = passed_count == len(problem.test_cases)
    problem.reference_verified = all_passed
    overall = summarize_overall_verdict(judged_list)

    record_audit(
        db,
        "problem.reference_verified" if all_passed else "problem.reference_verification_failed",
        actor_id=actor.id,
        target_type="problem",
        target_id=problem.id,
        metadata={
            "overall_verdict": overall.value,
            "passed_count": passed_count,
            "total_count": len(problem.test_cases),
        },
        ip_address=ip_address,
    )
    db.commit()
    return {
        "verified": all_passed,
        "overall_verdict": overall.value,
        "passed_count": passed_count,
        "total_count": len(problem.test_cases),
        "cases": diagnostics,
    }
