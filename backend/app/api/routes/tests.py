"""Teacher & Admin routes for timed tests, drafts, submissions, overrides, analytics & CSV."""

import csv
import io
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import (
    get_client_ip,
    get_email_service,
    get_llm_client,
    get_runner_client,
    require_staff,
    verify_csrf,
)
from app.core.security import hash_password
from app.db.base import utc_now
from app.db.session import get_db
from app.models.assessment import (
    AIJudgeAssessment,
    AIStatus,
    Draft,
    IntegrityEvent,
    Submission,
    SubmissionStatus,
    SubmissionTestResult,
    Test,
    TestEnrollment,
    TestProblem,
)
from app.models.problem import Problem, TestCase
from app.models.user import User, UserRole
from app.schemas.assessment import (
    AIJudgeRead,
    OverrideSubmissionRequest,
    TestAssignStudents,
    TestCreate,
    TestProblemAttach,
    TestReleaseUpdate,
    TestSummaryRead,
    TestUpdate,
)
from app.schemas.auth import MessageResponse
from app.services.admin_service import get_or_create_platform_settings
from app.services.ai_service import LLMClient, evaluate_submission_with_ai
from app.services.audit import record_audit
from app.services.email import EmailService
from app.services.execution import (
    RunnerClient,
    Verdict,
    map_case_verdict,
    summarize_overall_verdict,
)
from app.services.scoring import (
    compute_execution_score,
    compute_hybrid_score,
    compute_student_problem_score,
    detect_disagreement,
)

router = APIRouter(prefix="/api/v1/tests", tags=["tests"])


def execute_and_grade_submission(
    db: Session,
    *,
    submission: Submission,
    test: Test,
    problem: Problem,
    runner_client: RunnerClient,
    llm_client: LLMClient,
) -> Submission:
    """Run execution engine + external comparison + AI Judge + hybrid scoring."""
    submission.status = SubmissionStatus.RUNNING
    db.flush()

    cases = list(
        db.scalars(
            select(TestCase)
            .where(TestCase.problem_id == problem.id)
            .order_by(TestCase.order_index.asc())
        ).all()
    )
    if not cases:
        submission.status = SubmissionStatus.FINISHED
        submission.overall_verdict = Verdict.INTERNAL_ERROR.value
        submission.error_message = "Problem has no test cases."
        submission.finished_at = utc_now()
        db.flush()
        return submission

    raw_results = runner_client.execute_batch(
        language=submission.language,
        source_code=submission.code,
        test_inputs=[tc.input_data for tc in cases],
        time_limit_ms=problem.time_limit_ms,
        memory_limit_kb=problem.memory_limit_kb,
        stop_on_first_fail=problem.stop_on_first_fail,
    )

    # Clear prior per-test rows on rejudge
    for existing in list(submission.test_results):
        db.delete(existing)
    db.flush()

    case_outcomes: list[tuple[bool, bool, float]] = []
    public_summary: list[dict[str, object]] = []
    judged_list = []
    max_time = 0
    max_mem = 0
    first_error: str | None = None

    for idx, tc in enumerate(cases):
        raw = raw_results[idx] if idx < len(raw_results) else raw_results[-1]
        judged = map_case_verdict(
            raw,
            expected_output=tc.expected_output,
            comparison_mode=problem.comparison_mode,
            float_epsilon=problem.float_epsilon,
        )
        judged_list.append(judged)
        max_time = max(max_time, judged.time_ms)
        max_mem = max(max_mem, judged.memory_kb)
        if first_error is None and judged.stderr:
            first_error = judged.stderr[:500]
        passed = judged.verdict == Verdict.ACCEPTED
        case_outcomes.append((tc.is_public, passed, tc.weight))
        if tc.is_public:
            public_summary.append({"verdict": judged.verdict.value, "time_ms": judged.time_ms})

        db.add(
            SubmissionTestResult(
                submission_id=submission.id,
                test_case_id=tc.id,
                order_index=tc.order_index,
                is_public=tc.is_public,
                verdict=judged.verdict.value,
                time_ms=judged.time_ms,
                memory_kb=judged.memory_kb,
                # Never store hidden actual output snippets on student-reachable rows
                actual_output_snippet=(raw.stdout[:500] if tc.is_public else None),
                error_message=(judged.stderr[:500] if (tc.is_public and judged.stderr) else None),
            )
        )

    overall = summarize_overall_verdict(judged_list)
    passed_count = sum(1 for r in judged_list if r.verdict == Verdict.ACCEPTED)

    tp = db.scalar(
        select(TestProblem).where(
            TestProblem.test_id == test.id, TestProblem.problem_id == problem.id
        )
    )
    max_marks = tp.marks_override if (tp and tp.marks_override) else problem.max_marks

    exec_score = compute_execution_score(
        case_outcomes=case_outcomes,
        max_marks=max_marks,
        scoring_mode=test.scoring_mode,
        count_public_in_score=problem.count_public_in_score,
    )

    platform = get_or_create_platform_settings(db)
    ai_enabled = platform.ai_enabled and problem.ai_weight_pct > 0

    existing_ai = db.scalar(
        select(AIJudgeAssessment).where(AIJudgeAssessment.submission_id == submission.id)
    )
    if existing_ai is not None:
        db.delete(existing_ai)
        db.flush()

    ai_row = evaluate_submission_with_ai(
        submission_id=submission.id,
        problem=problem,
        language=submission.language,
        student_code=submission.code,
        overall_verdict=overall.value,
        passed_count=passed_count,
        total_count=len(cases),
        public_results_summary=public_summary,
        llm_client=llm_client,
        ai_enabled=ai_enabled,
    )
    db.add(ai_row)

    ai_available = ai_row.status == AIStatus.COMPLETED
    final_score = compute_hybrid_score(
        execution_score=exec_score,
        ai_score_0_100=ai_row.score,
        max_marks=max_marks,
        ai_weight_pct=problem.ai_weight_pct,
        ai_available=ai_available,
    )
    flagged, flag_reason = detect_disagreement(
        overall_verdict=overall.value,
        execution_score=exec_score,
        max_marks=max_marks,
        ai_score_0_100=ai_row.score,
        hardcoding_or_cheating_suspected=ai_row.hardcoding_or_cheating_suspected,
        detected_issues=list(ai_row.detected_issues_json or []),
        ai_available=ai_available if platform.ai_enabled else True,
    )

    submission.status = SubmissionStatus.FINISHED
    submission.overall_verdict = overall.value
    submission.passed_count = passed_count
    submission.total_count = len(cases)
    submission.execution_score = exec_score
    submission.ai_score = ai_row.score
    submission.final_score = final_score
    submission.flagged_for_review = flagged
    submission.flag_reason = flag_reason
    submission.execution_time_ms = max_time
    submission.memory_kb = max_mem
    submission.error_message = first_error
    submission.finished_at = utc_now()
    db.flush()
    return submission


@router.get("", response_model=list[TestSummaryRead])
def list_tests(_staff: User = Depends(require_staff), db: Session = Depends(get_db)):
    tests = list(db.scalars(select(Test).order_by(Test.created_at.desc())).all())
    return [TestSummaryRead.model_validate(t) for t in tests]


@router.post("", response_model=TestSummaryRead, status_code=status.HTTP_201_CREATED)
def create_test(
    payload: TestCreate,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
):
    if payload.closes_at <= payload.opens_at:
        raise HTTPException(status_code=400, detail="closes_at must be after opens_at.")
    test = Test(
        title=payload.title.strip(),
        description=payload.description,
        opens_at=payload.opens_at,
        closes_at=payload.closes_at,
        duration_minutes=payload.duration_minutes,
        allowed_languages=payload.allowed_languages,
        max_submissions_per_problem=payload.max_submissions_per_problem,
        scoring_mode=payload.scoring_mode,
        aggregation_mode=payload.aggregation_mode,
        wrong_attempt_penalty=payload.wrong_attempt_penalty,
        access_code=payload.access_code.strip() if payload.access_code else None,
        access_password_hash=(
            hash_password(payload.access_password) if payload.access_password else None
        ),
        show_standings=payload.show_standings,
        show_ai_feedback=payload.show_ai_feedback,
        created_by=staff.id,
    )
    db.add(test)
    db.flush()
    record_audit(
        db,
        "test.created",
        actor_id=staff.id,
        target_type="test",
        target_id=test.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(test)
    return TestSummaryRead.model_validate(test)


@router.get("/{test_id}")
def get_test_detail(
    test_id: str, _staff: User = Depends(require_staff), db: Session = Depends(get_db)
) -> dict[str, object]:
    test = db.scalar(
        select(Test)
        .options(selectinload(Test.problems), selectinload(Test.enrollments))
        .where(Test.id == test_id)
    )
    if test is None:
        raise HTTPException(status_code=404, detail="Test not found.")

    prob_rows = []
    for tp in test.problems:
        prob = db.get(Problem, tp.problem_id)
        if prob is not None:
            prob_rows.append(
                {
                    "problem_id": prob.id,
                    "title": prob.title,
                    "difficulty": prob.difficulty.value,
                    "order_index": tp.order_index,
                    "max_marks": tp.marks_override or prob.max_marks,
                    "ai_weight_pct": prob.ai_weight_pct,
                }
            )

    enrolled_rows = []
    for en in test.enrollments:
        student = db.get(User, en.student_id)
        if student is not None:
            enrolled_rows.append(
                {
                    "student_id": student.id,
                    "email": student.email,
                    "full_name": student.full_name,
                    "started_at": en.started_at.isoformat() if en.started_at else None,
                    "expires_at": en.expires_at.isoformat() if en.expires_at else None,
                }
            )

    return {
        "test": TestSummaryRead.model_validate(test).model_dump(),
        "problems": prob_rows,
        "enrollments": enrolled_rows,
    }


@router.patch("/{test_id}", response_model=TestSummaryRead)
def update_test(
    test_id: str,
    payload: TestUpdate,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
):
    test = db.get(Test, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Test not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(test, field, val)
    record_audit(
        db,
        "test.updated",
        actor_id=staff.id,
        target_type="test",
        target_id=test.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(test)
    return TestSummaryRead.model_validate(test)


@router.post("/{test_id}/problems", response_model=MessageResponse)
def attach_problem(
    test_id: str,
    payload: TestProblemAttach,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
):
    test = db.get(Test, test_id)
    problem = db.get(Problem, payload.problem_id)
    if test is None or problem is None:
        raise HTTPException(status_code=404, detail="Test or problem not found.")
    existing = db.scalar(
        select(TestProblem).where(
            TestProblem.test_id == test_id, TestProblem.problem_id == payload.problem_id
        )
    )
    if existing:
        existing.order_index = payload.order_index
        existing.marks_override = payload.marks_override
    else:
        db.add(
            TestProblem(
                test_id=test_id,
                problem_id=payload.problem_id,
                order_index=payload.order_index,
                marks_override=payload.marks_override,
            )
        )
    db.commit()
    return MessageResponse(message="Problem attached to test.")


@router.post("/{test_id}/assign")
def assign_students(
    test_id: str,
    payload: TestAssignStudents,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> dict[str, object]:
    test = db.get(Test, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Test not found.")
    assigned = 0
    missing: list[str] = []
    for raw_email in payload.student_emails:
        email = raw_email.strip().lower()
        student = db.scalar(
            select(User).where(User.email == email, User.role == UserRole.STUDENT)
        )
        if student is None:
            missing.append(email)
            continue
        exists = db.scalar(
            select(TestEnrollment).where(
                TestEnrollment.test_id == test_id, TestEnrollment.student_id == student.id
            )
        )
        if exists is None:
            db.add(TestEnrollment(test_id=test_id, student_id=student.id))
            email_service.send_test_assigned_email(
                db,
                recipient=student.email,
                full_name=student.full_name,
                test_title=test.title,
                test_id=test.id,
            )
            assigned += 1
    record_audit(
        db,
        "test.students_assigned",
        actor_id=staff.id,
        target_type="test",
        target_id=test_id,
        metadata={"assigned": assigned, "missing": missing},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"assigned_count": assigned, "missing_emails": missing}


@router.get("/{test_id}/drafts")
def list_student_drafts(
    test_id: str, _staff: User = Depends(require_staff), db: Session = Depends(get_db)
) -> list[dict[str, object]]:
    drafts = list(
        db.scalars(
            select(Draft).where(Draft.test_id == test_id).order_by(Draft.updated_at.desc())
        ).all()
    )
    out = []
    for d in drafts:
        student = db.get(User, d.student_id)
        problem = db.get(Problem, d.problem_id)
        out.append(
            {
                "id": d.id,
                "student_email": student.email if student else d.student_id,
                "problem_title": problem.title if problem else d.problem_id,
                "language": d.language,
                "code": d.code,
                "updated_at": d.updated_at.isoformat(),
            }
        )
    return out


@router.get("/{test_id}/submissions")
def list_test_submissions_staff(
    test_id: str, _staff: User = Depends(require_staff), db: Session = Depends(get_db)
) -> list[dict[str, object]]:
    subs = list(
        db.scalars(
            select(Submission)
            .options(
                selectinload(Submission.test_results),
                selectinload(Submission.ai_assessment),
            )
            .where(Submission.test_id == test_id)
            .order_by(Submission.created_at.desc())
        ).all()
    )
    out = []
    for s in subs:
        student = db.get(User, s.student_id)
        problem = db.get(Problem, s.problem_id)
        integrity_count = len(
            list(
                db.scalars(
                    select(IntegrityEvent.id).where(
                        IntegrityEvent.test_id == test_id,
                        IntegrityEvent.student_id == s.student_id,
                    )
                ).all()
            )
        )
        out.append(
            {
                "id": s.id,
                "student_email": student.email if student else s.student_id,
                "student_name": student.full_name if student else "",
                "problem_id": s.problem_id,
                "problem_title": problem.title if problem else s.problem_id,
                "language": s.language,
                "code": s.code,
                "is_auto_submitted": s.is_auto_submitted,
                "status": s.status.value,
                "overall_verdict": s.overall_verdict,
                "passed_count": s.passed_count,
                "total_count": s.total_count,
                "execution_score": s.execution_score,
                "ai_score": s.ai_score,
                "final_score": s.final_score,
                "override_score": s.override_score,
                "teacher_feedback": s.teacher_feedback,
                "flagged_for_review": s.flagged_for_review,
                "flag_reason": s.flag_reason,
                "execution_time_ms": s.execution_time_ms,
                "integrity_event_count": integrity_count,
                "ai_assessment": (
                    AIJudgeRead.model_validate(s.ai_assessment).model_dump()
                    if s.ai_assessment
                    else None
                ),
                "test_results": [
                    {
                        "order_index": r.order_index,
                        "is_public": r.is_public,
                        "verdict": r.verdict,
                        "time_ms": r.time_ms,
                        "memory_kb": r.memory_kb,
                    }
                    for r in s.test_results
                ],
                "created_at": s.created_at.isoformat(),
            }
        )
    return out


@router.patch("/{test_id}/submissions/{submission_id}/override")
def override_submission(
    test_id: str,
    submission_id: str,
    payload: OverrideSubmissionRequest,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    sub = db.scalar(
        select(Submission).where(Submission.id == submission_id, Submission.test_id == test_id)
    )
    if sub is None:
        raise HTTPException(status_code=404, detail="Submission not found.")
    sub.override_score = payload.override_score
    sub.teacher_feedback = payload.teacher_feedback
    if payload.flagged_for_review is not None:
        sub.flagged_for_review = payload.flagged_for_review
    record_audit(
        db,
        "submission.overridden",
        actor_id=staff.id,
        target_type="submission",
        target_id=sub.id,
        metadata={"override_score": payload.override_score},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {
        "id": sub.id,
        "override_score": sub.override_score,
        "teacher_feedback": sub.teacher_feedback,
        "flagged_for_review": sub.flagged_for_review,
    }


@router.post("/{test_id}/submissions/{submission_id}/rejudge", response_model=MessageResponse)
def rejudge_submission(
    test_id: str,
    submission_id: str,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
    runner_client: RunnerClient = Depends(get_runner_client),
    llm_client: LLMClient = Depends(get_llm_client),
):
    sub = db.scalar(
        select(Submission).where(Submission.id == submission_id, Submission.test_id == test_id)
    )
    test = db.get(Test, test_id)
    if sub is None or test is None:
        raise HTTPException(status_code=404, detail="Submission or test not found.")
    problem = db.get(Problem, sub.problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found.")

    execute_and_grade_submission(
        db,
        submission=sub,
        test=test,
        problem=problem,
        runner_client=runner_client,
        llm_client=llm_client,
    )
    record_audit(
        db,
        "submission.rejudged",
        actor_id=staff.id,
        target_type="submission",
        target_id=sub.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return MessageResponse(message=f"Rejudged submission: {sub.overall_verdict}")


@router.post("/{test_id}/release", response_model=TestSummaryRead)
def release_results(
    test_id: str,
    payload: TestReleaseUpdate,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
):
    test = db.scalar(
        select(Test).options(selectinload(Test.enrollments)).where(Test.id == test_id)
    )
    if test is None:
        raise HTTPException(status_code=404, detail="Test not found.")
    was_released = test.results_released
    test.results_released = payload.results_released
    if payload.show_standings is not None:
        test.show_standings = payload.show_standings
    if payload.show_ai_feedback is not None:
        test.show_ai_feedback = payload.show_ai_feedback

    if payload.results_released and not was_released:
        for en in test.enrollments:
            student = db.get(User, en.student_id)
            if student is not None:
                email_service.send_results_released_email(
                    db,
                    recipient=student.email,
                    full_name=student.full_name,
                    test_title=test.title,
                    test_id=test.id,
                )

    record_audit(
        db,
        "test.results_released" if payload.results_released else "test.results_hidden",
        actor_id=staff.id,
        target_type="test",
        target_id=test.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(test)
    return TestSummaryRead.model_validate(test)


def build_standings(db: Session, test: Test) -> list[dict[str, object]]:
    """Compute per-student leaderboard using test aggregation mode & wrong-attempt penalty."""
    subs = list(
        db.scalars(
            select(Submission)
            .where(Submission.test_id == test.id)
            .order_by(Submission.created_at.asc())
        ).all()
    )
    grouped: dict[tuple[str, str], list[tuple[float, str]]] = {}
    for s in subs:
        effective = s.override_score if s.override_score is not None else s.final_score
        grouped.setdefault((s.student_id, s.problem_id), []).append(
            (float(effective), s.overall_verdict or "")
        )

    student_totals: dict[str, float] = {}
    solved_counts: dict[str, int] = {}
    for (student_id, _pid), attempts in grouped.items():
        score = compute_student_problem_score(
            attempts=attempts,
            aggregation_mode=test.aggregation_mode,
            wrong_attempt_penalty=test.wrong_attempt_penalty,
        )
        student_totals[student_id] = round(student_totals.get(student_id, 0.0) + score, 2)
        if any(verdict == "Accepted" for _, verdict in attempts):
            solved_counts[student_id] = solved_counts.get(student_id, 0) + 1

    rows = []
    for student_id, total_score in student_totals.items():
        student = db.get(User, student_id)
        rows.append(
            {
                "student_id": student_id,
                "student_name": student.full_name if student else student_id,
                "solved_count": solved_counts.get(student_id, 0),
                "total_score": total_score,
            }
        )
    rows.sort(
        key=lambda r: (
            -float(r["total_score"]),
            -int(r["solved_count"]),
            str(r["student_name"]),
        )
    )
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
    return rows


@router.get("/{test_id}/standings")
def get_standings_staff(
    test_id: str, _staff: User = Depends(require_staff), db: Session = Depends(get_db)
) -> list[dict[str, object]]:
    test = db.get(Test, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Test not found.")
    return build_standings(db, test)


@router.get("/{test_id}/analytics")
def get_test_analytics(
    test_id: str, _staff: User = Depends(require_staff), db: Session = Depends(get_db)
) -> dict[str, object]:
    test = db.get(Test, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Test not found.")
    subs = list(db.scalars(select(Submission).where(Submission.test_id == test_id)).all())
    total = len(subs)
    verdicts = Counter(s.overall_verdict or "Unknown" for s in subs)
    accepted = verdicts.get("Accepted", 0)
    scores = [s.override_score if s.override_score is not None else s.final_score for s in subs]
    avg_score = round(sum(scores) / len(scores), 2) if scores else 0.0
    flagged_count = sum(1 for s in subs if s.flagged_for_review)

    return {
        "total_submissions": total,
        "acceptance_rate_pct": round((accepted / total) * 100.0, 2) if total else 0.0,
        "average_score": avg_score,
        "flagged_count": flagged_count,
        "verdict_distribution": dict(verdicts),
    }


@router.get("/{test_id}/export-csv")
def export_results_csv(
    test_id: str, _staff: User = Depends(require_staff), db: Session = Depends(get_db)
) -> Response:
    test = db.get(Test, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Test not found.")
    subs = list(
        db.scalars(
            select(Submission)
            .where(Submission.test_id == test_id)
            .order_by(Submission.created_at.asc())
        ).all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "submission_id",
            "student_email",
            "problem_title",
            "language",
            "verdict",
            "passed",
            "total",
            "execution_score",
            "ai_score",
            "final_score",
            "override_score",
            "flagged",
        ]
    )
    for s in subs:
        student = db.get(User, s.student_id)
        problem = db.get(Problem, s.problem_id)
        writer.writerow(
            [
                s.id,
                student.email if student else s.student_id,
                problem.title if problem else s.problem_id,
                s.language,
                s.overall_verdict or "",
                s.passed_count,
                s.total_count,
                s.execution_score,
                "" if s.ai_score is None else s.ai_score,
                s.final_score,
                "" if s.override_score is None else s.override_score,
                s.flagged_for_review,
            ]
        )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="test_{test_id}_results.csv"'},
    )
