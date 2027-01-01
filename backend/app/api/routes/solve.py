"""Student-facing solve view, run/submit, autosave, auto-submit, integrity & standings routes."""

import threading
import time
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.routes.tests import build_standings, execute_and_grade_submission
from app.core.config import Settings, get_settings
from app.core.deps import (
    get_current_user,
    get_email_service,
    get_llm_client,
    get_runner_client,
    verify_csrf,
)
from app.core.security import verify_password
from app.db.base import utc_now
from app.db.session import get_db
from app.models.assessment import (
    Draft,
    IntegrityEvent,
    Submission,
    SubmissionStatus,
    Test,
    TestEnrollment,
    TestProblem,
)
from app.models.problem import Problem, TestCase
from app.models.user import User
from app.schemas.assessment import (
    DraftSaveRequest,
    IntegrityEventCreate,
    JoinTestRequest,
    RunCodeRequest,
    SubmitCodeRequest,
)
from app.schemas.auth import MessageResponse
from app.schemas.problem import StarterCodeRead, TestCasePublicRead
from app.services.ai_service import LLMClient
from app.services.email import EmailService
from app.services.execution import RunnerClient, map_case_verdict

router = APIRouter(prefix="/api/v1/solve", tags=["solve"])

_run_rate_lock = threading.Lock()
_run_timestamps: dict[str, list[float]] = {}


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _check_run_rate_limit(user_id: str, max_per_minute: int) -> None:
    now = time.monotonic()
    with _run_rate_lock:
        recent = [ts for ts in _run_timestamps.get(user_id, []) if now - ts < 60.0]
        if len(recent) >= max_per_minute:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Run rate limit exceeded ({max_per_minute} runs/minute).",
            )
        recent.append(now)
        _run_timestamps[user_id] = recent


def _require_enrollment(db: Session, test_id: str, student_id: str) -> tuple[Test, TestEnrollment]:
    test = db.get(Test, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Test not found.")
    enrollment = db.scalar(
        select(TestEnrollment).where(
            TestEnrollment.test_id == test_id, TestEnrollment.student_id == student_id
        )
    )
    if enrollment is None:
        raise HTTPException(status_code=403, detail="Join this test before accessing problems.")
    return test, enrollment


def _remaining_seconds(test: Test, enrollment: TestEnrollment) -> int:
    now = utc_now()
    deadline = _as_utc(test.closes_at)
    if enrollment.expires_at is not None:
        deadline = min(deadline, _as_utc(enrollment.expires_at))
    return max(0, int((deadline - now).total_seconds()))


def _serialize_submission_student(sub: Submission, test: Test) -> dict[str, object]:
    """Strict student submission DTO (FR-SOLVE-04, FR-PROB-03).

    Hidden test cases return ONLY order_index, is_public=False, verdict, time_ms, memory_kb.
    NO input_data, expected_output, actual_output, or hidden stderr ever leaves the server.
    """
    ai_block = None
    if test.results_released and test.show_ai_feedback and sub.ai_assessment is not None:
        ai_block = {
            "status": sub.ai_assessment.status.value,
            "assessment": sub.ai_assessment.assessment,
            "reasoning": sub.ai_assessment.reasoning,
            "estimated_time_complexity": sub.ai_assessment.estimated_time_complexity,
            "estimated_space_complexity": sub.ai_assessment.estimated_space_complexity,
            "code_quality_notes": sub.ai_assessment.code_quality_notes,
        }

    return {
        "id": sub.id,
        "problem_id": sub.problem_id,
        "language": sub.language,
        "is_auto_submitted": sub.is_auto_submitted,
        "status": sub.status.value,
        "overall_verdict": sub.overall_verdict,
        "passed_count": sub.passed_count,
        "total_count": sub.total_count,
        "execution_time_ms": sub.execution_time_ms,
        "memory_kb": sub.memory_kb,
        "error_message": sub.error_message,
        "final_score": (
            (sub.override_score if sub.override_score is not None else sub.final_score)
            if test.results_released
            else None
        ),
        "teacher_feedback": sub.teacher_feedback if test.results_released else "",
        "ai_feedback": ai_block,
        "test_results": [
            {
                "order_index": r.order_index,
                "is_public": r.is_public,
                "verdict": r.verdict,
                "time_ms": r.time_ms,
                "memory_kb": r.memory_kb,
            }
            for r in sub.test_results
        ],
        "created_at": sub.created_at.isoformat(),
    }


@router.get("/tests")
def list_available_tests(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    tests = list(db.scalars(select(Test).order_by(Test.opens_at.desc())).all())
    enrolled_ids = set(
        db.scalars(
            select(TestEnrollment.test_id).where(TestEnrollment.student_id == user.id)
        ).all()
    )
    items = []
    for t in tests:
        items.append(
            {
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "opens_at": t.opens_at.isoformat(),
                "closes_at": t.closes_at.isoformat(),
                "duration_minutes": t.duration_minutes,
                "requires_access_code": bool(t.access_code),
                "enrolled": t.id in enrolled_ids,
                "results_released": t.results_released,
            }
        )
    return {"server_now": utc_now().isoformat(), "tests": items}


@router.post("/tests/{test_id}/join")
def join_test(
    test_id: str,
    payload: JoinTestRequest,
    user: User = Depends(get_current_user),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    test = db.get(Test, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Test not found.")

    enrollment = db.scalar(
        select(TestEnrollment).where(
            TestEnrollment.test_id == test_id, TestEnrollment.student_id == user.id
        )
    )
    if enrollment is None:
        if test.access_code and (payload.access_code or "").strip() != test.access_code:
            raise HTTPException(status_code=403, detail="Invalid access code.")
        if test.access_password_hash and not verify_password(
            payload.access_password or "", test.access_password_hash
        ):
            raise HTTPException(status_code=403, detail="Invalid test password.")
        enrollment = TestEnrollment(test_id=test_id, student_id=user.id)
        db.add(enrollment)

    now = utc_now()
    if enrollment.started_at is None:
        enrollment.started_at = now
        personal_end = now + timedelta(minutes=test.duration_minutes)
        enrollment.expires_at = min(personal_end, _as_utc(test.closes_at))
    db.commit()
    return {
        "test_id": test.id,
        "server_now": now.isoformat(),
        "remaining_seconds": _remaining_seconds(test, enrollment),
    }


@router.get("/tests/{test_id}")
def get_solve_test_overview(
    test_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    test, enrollment = _require_enrollment(db, test_id, user.id)
    links = list(
        db.scalars(
            select(TestProblem)
            .where(TestProblem.test_id == test_id)
            .order_by(TestProblem.order_index.asc())
        ).all()
    )
    problems_out = []
    for link in links:
        prob = db.get(Problem, link.problem_id)
        if prob is None:
            continue
        subs = list(
            db.scalars(
                select(Submission.overall_verdict).where(
                    Submission.test_id == test_id,
                    Submission.student_id == user.id,
                    Submission.problem_id == prob.id,
                )
            ).all()
        )
        if not subs:
            p_status = "not_attempted"
        elif any(v == "Accepted" for v in subs):
            p_status = "solved"
        else:
            p_status = "attempted"

        problems_out.append(
            {
                "id": prob.id,
                "title": prob.title,
                "difficulty": prob.difficulty.value,
                "max_marks": link.marks_override or prob.max_marks,
                "status": p_status,
                "submissions_used": len(subs),
            }
        )

    return {
        "test_id": test.id,
        "title": test.title,
        "allowed_languages": test.allowed_languages,
        "max_submissions_per_problem": test.max_submissions_per_problem,
        "results_released": test.results_released,
        "show_standings": test.show_standings,
        "show_ai_feedback": test.show_ai_feedback,
        "server_now": utc_now().isoformat(),
        "remaining_seconds": _remaining_seconds(test, enrollment),
        "problems": problems_out,
    }


@router.get("/tests/{test_id}/problems/{problem_id}")
def get_solve_problem(
    test_id: str,
    problem_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    test, _en = _require_enrollment(db, test_id, user.id)
    link = db.scalar(
        select(TestProblem).where(
            TestProblem.test_id == test_id, TestProblem.problem_id == problem_id
        )
    )
    if link is None:
        raise HTTPException(status_code=404, detail="Problem is not part of this test.")
    problem = db.scalar(
        select(Problem)
        .options(selectinload(Problem.starter_codes))
        .where(Problem.id == problem_id)
    )
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found.")

    # STRICT ISOLATION (FR-PROB-03): query ONLY public test cases
    public_cases = list(
        db.scalars(
            select(TestCase)
            .where(TestCase.problem_id == problem_id, TestCase.is_public.is_(True))
            .order_by(TestCase.order_index.asc())
        ).all()
    )
    drafts = list(
        db.scalars(
            select(Draft).where(
                Draft.student_id == user.id,
                Draft.test_id == test_id,
                Draft.problem_id == problem_id,
            )
        ).all()
    )

    return {
        "id": problem.id,
        "title": problem.title,
        "statement_md": problem.statement_md,
        "input_format": problem.input_format,
        "output_format": problem.output_format,
        "constraints": problem.constraints,
        "time_limit_ms": problem.time_limit_ms,
        "memory_limit_kb": problem.memory_limit_kb,
        "max_marks": link.marks_override or problem.max_marks,
        "allowed_languages": test.allowed_languages,
        "starter_codes": [
            StarterCodeRead.model_validate(sc).model_dump() for sc in problem.starter_codes
        ],
        "public_test_cases": [
            TestCasePublicRead.model_validate(tc).model_dump() for tc in public_cases
        ],
        "drafts": {d.language: d.code for d in drafts},
    }


@router.put("/tests/{test_id}/problems/{problem_id}/draft", response_model=MessageResponse)
def save_draft(
    test_id: str,
    problem_id: str,
    payload: DraftSaveRequest,
    user: User = Depends(get_current_user),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
):
    _require_enrollment(db, test_id, user.id)
    draft = db.scalar(
        select(Draft).where(
            Draft.student_id == user.id,
            Draft.test_id == test_id,
            Draft.problem_id == problem_id,
            Draft.language == payload.language,
        )
    )
    if draft is None:
        db.add(
            Draft(
                student_id=user.id,
                test_id=test_id,
                problem_id=problem_id,
                language=payload.language,
                code=payload.code,
            )
        )
    else:
        draft.code = payload.code
        draft.updated_at = utc_now()
    db.commit()
    return MessageResponse(message="Draft saved.")


@router.post("/tests/{test_id}/problems/{problem_id}/run")
def run_public_tests(
    test_id: str,
    problem_id: str,
    payload: RunCodeRequest,
    user: User = Depends(get_current_user),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    runner_client: RunnerClient = Depends(get_runner_client),
) -> dict[str, object]:
    test, _en = _require_enrollment(db, test_id, user.id)
    if payload.language not in test.allowed_languages:
        raise HTTPException(status_code=400, detail="Language not allowed for this test.")
    _check_run_rate_limit(user.id, settings.max_runs_per_minute)

    problem = db.get(Problem, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found.")

    public_cases = list(
        db.scalars(
            select(TestCase)
            .where(TestCase.problem_id == problem_id, TestCase.is_public.is_(True))
            .order_by(TestCase.order_index.asc())
        ).all()
    )
    inputs = [tc.input_data for tc in public_cases]
    if payload.custom_input is not None:
        inputs.append(payload.custom_input)

    if not inputs:
        return {"results": []}

    raw_results = runner_client.execute_batch(
        language=payload.language,
        source_code=payload.code,
        test_inputs=inputs,
        time_limit_ms=problem.time_limit_ms,
        memory_limit_kb=problem.memory_limit_kb,
        stop_on_first_fail=False,
    )

    out = []
    for idx, tc in enumerate(public_cases):
        raw = raw_results[idx] if idx < len(raw_results) else raw_results[-1]
        judged = map_case_verdict(
            raw,
            expected_output=tc.expected_output,
            comparison_mode=problem.comparison_mode,
            float_epsilon=problem.float_epsilon,
        )
        out.append(
            {
                "label": f"Public #{idx + 1}",
                "input_data": tc.input_data,
                "expected_output": tc.expected_output,
                "actual_output": raw.stdout,
                "verdict": judged.verdict.value,
                "time_ms": judged.time_ms,
                "memory_kb": judged.memory_kb,
                "error_message": judged.stderr[:500] if judged.stderr else None,
            }
        )

    if payload.custom_input is not None:
        raw_custom = raw_results[-1]
        out.append(
            {
                "label": "Custom Input",
                "input_data": payload.custom_input,
                "expected_output": None,
                "actual_output": raw_custom.stdout,
                "verdict": "Executed" if raw_custom.status == "ok" else raw_custom.status.upper(),
                "time_ms": raw_custom.time_ms,
                "memory_kb": raw_custom.memory_kb,
                "error_message": raw_custom.stderr[:500] if raw_custom.stderr else None,
            }
        )
    return {"results": out}


@router.post("/tests/{test_id}/problems/{problem_id}/submit", status_code=status.HTTP_201_CREATED)
def submit_solution(
    test_id: str,
    problem_id: str,
    payload: SubmitCodeRequest,
    user: User = Depends(get_current_user),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
    runner_client: RunnerClient = Depends(get_runner_client),
    llm_client: LLMClient = Depends(get_llm_client),
    email_service: EmailService = Depends(get_email_service),
) -> dict[str, object]:
    test, _en = _require_enrollment(db, test_id, user.id)
    if payload.language not in test.allowed_languages:
        raise HTTPException(status_code=400, detail="Language not allowed for this test.")

    problem = db.get(Problem, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found.")

    active_count = db.scalar(
        select(func.count(Submission.id)).where(
            Submission.test_id == test_id,
            Submission.student_id == user.id,
            Submission.problem_id == problem_id,
            Submission.status.in_([SubmissionStatus.QUEUED, SubmissionStatus.RUNNING]),
        )
    )
    if active_count and int(active_count) > 0:
        raise HTTPException(
            status_code=409,
            detail="You already have an active submission in progress for this problem.",
        )

    used_count = db.scalar(
        select(func.count(Submission.id)).where(
            Submission.test_id == test_id,
            Submission.student_id == user.id,
            Submission.problem_id == problem_id,
        )
    )
    if int(used_count or 0) >= test.max_submissions_per_problem:
        raise HTTPException(
            status_code=429,
            detail=f"Submission limit reached ({test.max_submissions_per_problem} max).",
        )

    sub = Submission(
        student_id=user.id,
        test_id=test_id,
        problem_id=problem_id,
        language=payload.language,
        code=payload.code,
        status=SubmissionStatus.QUEUED,
    )
    db.add(sub)
    db.flush()

    execute_and_grade_submission(
        db,
        submission=sub,
        test=test,
        problem=problem,
        runner_client=runner_client,
        llm_client=llm_client,
    )
    email_service.send_submission_received_email(
        db,
        recipient=user.email,
        full_name=user.full_name,
        problem_title=problem.title,
        submission_id=sub.id,
        verdict=sub.overall_verdict or "Finished",
    )
    db.commit()
    db.refresh(sub)
    return _serialize_submission_student(sub, test)


@router.post("/tests/{test_id}/auto-submit")
def auto_submit_drafts(
    test_id: str,
    user: User = Depends(get_current_user),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
    runner_client: RunnerClient = Depends(get_runner_client),
    llm_client: LLMClient = Depends(get_llm_client),
) -> dict[str, object]:
    """Capture and auto-submit latest autosaved drafts when test time expires (FR-SOLVE-06)."""
    test, enrollment = _require_enrollment(db, test_id, user.id)
    drafts = list(
        db.scalars(
            select(Draft)
            .where(Draft.test_id == test_id, Draft.student_id == user.id)
            .order_by(Draft.updated_at.desc())
        ).all()
    )
    latest_by_problem: dict[str, Draft] = {}
    for d in drafts:
        if d.problem_id not in latest_by_problem and d.code.strip():
            latest_by_problem[d.problem_id] = d

    submitted_ids = []
    for pid, draft in latest_by_problem.items():
        problem = db.get(Problem, pid)
        if problem is None:
            continue
        sub = Submission(
            student_id=user.id,
            test_id=test_id,
            problem_id=pid,
            language=draft.language,
            code=draft.code,
            is_auto_submitted=True,
            status=SubmissionStatus.QUEUED,
        )
        db.add(sub)
        db.flush()
        execute_and_grade_submission(
            db,
            submission=sub,
            test=test,
            problem=problem,
            runner_client=runner_client,
            llm_client=llm_client,
        )
        submitted_ids.append(sub.id)

    enrollment.auto_submitted_at = utc_now()
    db.commit()
    return {"auto_submitted_count": len(submitted_ids), "submission_ids": submitted_ids}


@router.get("/tests/{test_id}/submissions")
def list_own_submissions(
    test_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, object]]:
    test, _en = _require_enrollment(db, test_id, user.id)
    subs = list(
        db.scalars(
            select(Submission)
            .options(
                selectinload(Submission.test_results),
                selectinload(Submission.ai_assessment),
            )
            .where(Submission.test_id == test_id, Submission.student_id == user.id)
            .order_by(Submission.created_at.desc())
        ).all()
    )
    return [_serialize_submission_student(s, test) for s in subs]


@router.get("/submissions/{submission_id}")
def get_own_submission(
    submission_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    sub = db.scalar(
        select(Submission)
        .options(
            selectinload(Submission.test_results),
            selectinload(Submission.ai_assessment),
        )
        .where(Submission.id == submission_id)
    )
    if sub is None or sub.student_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this submission.")
    test = db.get(Test, sub.test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Test not found.")
    return _serialize_submission_student(sub, test)


@router.get("/tests/{test_id}/standings")
def get_standings_student(
    test_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, object]]:
    test, _en = _require_enrollment(db, test_id, user.id)
    if not test.results_released or not test.show_standings:
        raise HTTPException(
            status_code=403, detail="Standings are not currently released for this test."
        )
    return build_standings(db, test)


@router.post("/tests/{test_id}/problems/{problem_id}/integrity", response_model=MessageResponse)
def log_integrity_event(
    test_id: str,
    problem_id: str,
    payload: IntegrityEventCreate,
    user: User = Depends(get_current_user),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
):
    _require_enrollment(db, test_id, user.id)
    db.add(
        IntegrityEvent(
            student_id=user.id,
            test_id=test_id,
            problem_id=problem_id,
            event_type=payload.event_type,
            metadata_json=payload.metadata,
        )
    )
    db.commit()
    return MessageResponse(message="Event logged.")
