"""Idempotent two-mode database seeder (`essentials` and `demo`).

Usage:
    python -m app.seed --mode essentials
    python -m app.seed --mode demo
"""

import argparse
import os
import sys
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import generate_token, hash_password
from app.db.base import utc_now
from app.db.session import SessionLocal
from app.models.assessment import (
    AggregationMode,
    AIJudgeAssessment,
    AIStatus,
    IntegrityEvent,
    IntegrityEventType,
    ScoringMode,
    Submission,
    SubmissionStatus,
    SubmissionTestResult,
    Test,
    TestEnrollment,
    TestProblem,
)
from app.models.problem import (
    ComparisonMode,
    Problem,
    ProblemDifficulty,
    ProblemStarterCode,
    ProblemStatus,
    TestCase,
)
from app.models.settings import PlatformSettings
from app.models.user import User, UserRole
from app.seed_data import DEMO_PROBLEMS


class SeederConfigurationError(RuntimeError):
    """Raised when required environment credentials are missing."""


DEMO_TEST_TITLE = "Midterm Practice Contest"
DEMO_TEST_ACCESS_CODE = "DEMO2026"
DEMO_TEST_PROBLEM_SLUGS = [
    "sum-of-two-integers",
    "even-or-odd",
    "reverse-words",
    "maximum-subarray-sum",
]


def seed_essentials(db: Session, settings: Settings) -> dict[str, int]:
    """Create initial Admin account from env vars and default PlatformSettings."""
    admin_email = (os.getenv("ADMIN_EMAIL") or settings.admin_email).strip().lower()
    admin_password = os.getenv("ADMIN_PASSWORD") or settings.admin_password

    if not admin_email:
        raise SeederConfigurationError("ADMIN_EMAIL must be set.")
    if not admin_password:
        raise SeederConfigurationError(
            "ADMIN_PASSWORD is not set. Refusing to seed with a default password."
        )

    created_users = 0
    existing_admin = db.scalar(select(User).where(User.email == admin_email))
    if existing_admin is None:
        admin = User(
            email=admin_email,
            full_name="Platform Administrator",
            password_hash=hash_password(admin_password),
            role=UserRole.ADMIN,
            is_verified=True,
            is_active=True,
        )
        db.add(admin)
        created_users += 1

    created_settings = 0
    if db.get(PlatformSettings, 1) is None:
        db.add(PlatformSettings(id=1))
        created_settings += 1

    db.commit()
    return {"admins_created": created_users, "settings_created": created_settings}


def _seed_demo_problems(db: Session, author_id: str | None) -> tuple[dict[str, Problem], int]:
    """Idempotently seed all 10 demo problems with starter codes and 2 pub / 8 hid tests."""
    problems_by_slug: dict[str, Problem] = {}
    created = 0

    for item in DEMO_PROBLEMS:
        slug = str(item["slug"])
        existing = db.scalar(select(Problem).where(Problem.slug == slug))
        if existing is not None:
            problems_by_slug[slug] = existing
            continue

        problem = Problem(
            title=str(item["title"]),
            slug=slug,
            statement_md=str(item["statement_md"]),
            input_format=str(item["input_format"]),
            output_format=str(item["output_format"]),
            constraints=str(item["constraints"]),
            difficulty=item["difficulty"]  # type: ignore[arg-type]
            if isinstance(item["difficulty"], ProblemDifficulty)
            else ProblemDifficulty(str(item["difficulty"])),
            tags=list(item["tags"]),  # type: ignore[arg-type]
            time_limit_ms=2000,
            memory_limit_kb=262144,
            max_marks=100.0,
            comparison_mode=item["comparison_mode"]  # type: ignore[arg-type]
            if isinstance(item["comparison_mode"], ComparisonMode)
            else ComparisonMode(str(item["comparison_mode"])),
            float_epsilon=float(item.get("float_epsilon", 1e-6)),  # type: ignore[arg-type]
            stop_on_first_fail=False,
            count_public_in_score=False,
            ai_weight_pct=int(item.get("ai_weight_pct", 20)),  # type: ignore[arg-type]
            marking_notes=str(item.get("marking_notes", "")),
            reference_solution_code=str(item["reference_solution_code"]),
            reference_solution_lang="python",
            reference_verified=True,
            status=ProblemStatus.PUBLISHED,
            author_id=author_id,
        )
        db.add(problem)
        db.flush()

        starters: dict[str, str] = item["starter_codes"]  # type: ignore[assignment]
        for lang, code in starters.items():
            db.add(ProblemStarterCode(problem_id=problem.id, language=lang, code=code))

        order = 0
        for inp, exp in item["public_tests"]:  # type: ignore[union-attr]
            db.add(
                TestCase(
                    problem_id=problem.id,
                    is_public=True,
                    input_data=str(inp),
                    expected_output=str(exp),
                    weight=1.0,
                    order_index=order,
                )
            )
            order += 1

        for inp, exp in item["hidden_tests"]:  # type: ignore[union-attr]
            db.add(
                TestCase(
                    problem_id=problem.id,
                    is_public=False,
                    input_data=str(inp),
                    expected_output=str(exp),
                    weight=1.0,
                    order_index=order,
                )
            )
            order += 1

        problems_by_slug[slug] = problem
        created += 1

    db.commit()
    return problems_by_slug, created


def _seed_demo_test_and_submissions(
    db: Session,
    *,
    judge: User | None,
    students: list[User],
    problems_by_slug: dict[str, Problem],
) -> tuple[int, int]:
    """Idempotently seed 1 ready-to-use timed test and varied sample submissions."""
    tests_created = 0
    existing_test = db.scalar(select(Test).where(Test.access_code == DEMO_TEST_ACCESS_CODE))
    if existing_test is None:
        now = utc_now()
        existing_test = Test(
            title=DEMO_TEST_TITLE,
            description=(
                "Demo timed contest covering basics, strings, conditionals, and Kadane's algorithm."
            ),
            opens_at=now - timedelta(hours=1),
            closes_at=now + timedelta(days=7),
            duration_minutes=90,
            allowed_languages=["python", "cpp", "java", "javascript"],
            max_submissions_per_problem=10,
            scoring_mode=ScoringMode.PARTIAL,
            aggregation_mode=AggregationMode.BEST,
            wrong_attempt_penalty=0.0,
            access_code=DEMO_TEST_ACCESS_CODE,
            results_released=False,
            show_standings=True,
            show_ai_feedback=True,
            created_by=judge.id if judge else None,
        )
        db.add(existing_test)
        db.flush()
        tests_created = 1

        for idx, slug in enumerate(DEMO_TEST_PROBLEM_SLUGS):
            prob = problems_by_slug.get(slug)
            if prob is not None:
                db.add(
                    TestProblem(
                        test_id=existing_test.id,
                        problem_id=prob.id,
                        order_index=idx,
                    )
                )

    for student in students:
        already_enrolled = db.scalar(
            select(TestEnrollment).where(
                TestEnrollment.test_id == existing_test.id,
                TestEnrollment.student_id == student.id,
            )
        )
        if already_enrolled is None:
            db.add(TestEnrollment(test_id=existing_test.id, student_id=student.id))

    db.flush()

    submissions_created = 0
    if len(students) >= 5:
        sum_prob = problems_by_slug.get("sum-of-two-integers")
        eo_prob = problems_by_slug.get("even-or-odd")
        rw_prob = problems_by_slug.get("reverse-words")
        ms_prob = problems_by_slug.get("maximum-subarray-sum")

        samples = [
            {
                "id": "demo-sub-0001-accepted",
                "student": students[0],
                "problem": sum_prob,
                "language": "python",
                "code": "a, b = map(int, input().split())\nprint(a + b)\n",
                "verdict": "Accepted",
                "passed": 10,
                "exec_score": 100.0,
                "ai_score": 96.0,
                "final_score": 99.2,
                "flagged": False,
                "flag_reason": None,
                "ai_label": "likely_correct",
                "ai_issues": [],
                "ai_cheating": False,
                "time_ms": 22,
                "memory_kb": 8192,
                "error_msg": None,
            },
            {
                "id": "demo-sub-0002-wrong",
                "student": students[1],
                "problem": eo_prob,
                "language": "python",
                "code": "n = int(input())\nprint('ODD' if n % 2 == 0 else 'EVEN')\n",
                "verdict": "Wrong Answer",
                "passed": 0,
                "exec_score": 0.0,
                "ai_score": 20.0,
                "final_score": 4.0,
                "flagged": False,
                "flag_reason": None,
                "ai_label": "likely_incorrect",
                "ai_issues": ["inverted_condition"],
                "ai_cheating": False,
                "time_ms": 18,
                "memory_kb": 7900,
                "error_msg": None,
            },
            {
                "id": "demo-sub-0003-flagged-hc",
                "student": students[2],
                "problem": sum_prob,
                "language": "python",
                "code": (
                    "s = input().strip()\n"
                    "if s == '2 3': print(5)\n"
                    "elif s == '-4 10': print(6)\n"
                    "else:\n    a, b = map(int, s.split()); print(a + b)\n"
                ),
                "verdict": "Accepted",
                "passed": 10,
                "exec_score": 100.0,
                "ai_score": 25.0,
                "final_score": 85.0,
                "flagged": True,
                "flag_reason": "AI Judge suspected hard-coding of public examples.",
                "ai_label": "partially_correct",
                "ai_issues": ["hardcoded_output", "public_example_special_casing"],
                "ai_cheating": True,
                "time_ms": 25,
                "memory_kb": 8400,
                "error_msg": None,
            },
            {
                "id": "demo-sub-0004-tle",
                "student": students[3],
                "problem": ms_prob,
                "language": "python",
                "code": (
                    "n = int(input())\n"
                    "arr = list(map(int, input().split()))\n"
                    "best = max(sum(arr[i:j]) for i in range(n) for j in range(i+1, n+1))\n"
                    "print(best)\n"
                ),
                "verdict": "Time Limit Exceeded",
                "passed": 5,
                "exec_score": 37.5,
                "ai_score": 45.0,
                "final_score": 39.38,
                "flagged": False,
                "flag_reason": None,
                "ai_label": "partially_correct",
                "ai_issues": ["suboptimal_complexity"],
                "ai_cheating": False,
                "time_ms": 2001,
                "memory_kb": 16384,
                "error_msg": "Execution exceeded 2000ms limit.",
            },
            {
                "id": "demo-sub-0005-ce",
                "student": students[4],
                "problem": rw_prob,
                "language": "cpp",
                "code": "#include <iostream>\nint main() { std::cout << missing_var }\n",
                "verdict": "Compilation Error",
                "passed": 0,
                "exec_score": 0.0,
                "ai_score": 5.0,
                "final_score": 1.0,
                "flagged": False,
                "flag_reason": None,
                "ai_label": "likely_incorrect",
                "ai_issues": ["compilation_error"],
                "ai_cheating": False,
                "time_ms": 0,
                "memory_kb": 0,
                "error_msg": "error: 'missing_var' was not declared in this scope",
            },
        ]

        now = utc_now()
        for sample in samples:
            prob = sample["problem"]
            if prob is None or db.get(Submission, str(sample["id"])) is not None:
                continue
            sub = Submission(
                id=str(sample["id"]),
                student_id=sample["student"].id,  # type: ignore[union-attr]
                test_id=existing_test.id,
                problem_id=prob.id,  # type: ignore[union-attr]
                language=str(sample["language"]),
                code=str(sample["code"]),
                status=SubmissionStatus.FINISHED,
                overall_verdict=str(sample["verdict"]),
                passed_count=int(sample["passed"]),  # type: ignore[arg-type]
                total_count=10,
                execution_score=float(sample["exec_score"]),  # type: ignore[arg-type]
                ai_score=float(sample["ai_score"]),  # type: ignore[arg-type]
                final_score=float(sample["final_score"]),  # type: ignore[arg-type]
                flagged_for_review=bool(sample["flagged"]),
                flag_reason=sample["flag_reason"],  # type: ignore[arg-type]
                execution_time_ms=int(sample["time_ms"]),  # type: ignore[arg-type]
                memory_kb=int(sample["memory_kb"]),  # type: ignore[arg-type]
                error_message=sample["error_msg"],  # type: ignore[arg-type]
                finished_at=now,
            )
            db.add(sub)
            db.flush()

            cases = list(
                db.scalars(
                    select(TestCase)
                    .where(TestCase.problem_id == prob.id)  # type: ignore[union-attr]
                    .order_by(TestCase.order_index)
                ).all()
            )
            for idx, tc in enumerate(cases):
                passed = idx < int(sample["passed"])  # type: ignore[arg-type]
                db.add(
                    SubmissionTestResult(
                        submission_id=sub.id,
                        test_case_id=tc.id,
                        order_index=idx,
                        is_public=tc.is_public,
                        verdict="Accepted" if passed else str(sample["verdict"]),
                        time_ms=int(sample["time_ms"]) if passed else 0,  # type: ignore[arg-type]
                        memory_kb=int(sample["memory_kb"]),  # type: ignore[arg-type]
                    )
                )

            db.add(
                AIJudgeAssessment(
                    submission_id=sub.id,
                    status=AIStatus.COMPLETED,
                    assessment=str(sample["ai_label"]),
                    score=float(sample["ai_score"]),  # type: ignore[arg-type]
                    reasoning="Seeded demo AI Judge assessment.",
                    detected_issues_json=list(sample["ai_issues"]),  # type: ignore[arg-type]
                    estimated_time_complexity="O(n)",
                    estimated_space_complexity="O(1)",
                    code_quality_notes="Demo seeded review record.",
                    confidence=0.88,
                    hardcoding_or_cheating_suspected=bool(sample["ai_cheating"]),
                    model_name="mock-judge-v1",
                    prompt_version="ai_judge_v1.0",
                    raw_response='{"seeded": true}',
                )
            )
            submissions_created += 1

        if db.get(IntegrityEvent, "demo-integrity-0001") is None and sum_prob is not None:
            db.add(
                IntegrityEvent(
                    id="demo-integrity-0001",
                    student_id=students[2].id,
                    test_id=existing_test.id,
                    problem_id=sum_prob.id,
                    event_type=IntegrityEventType.PASTE,
                    metadata_json={"source": "seed_demo"},
                )
            )

    db.commit()
    return tests_created, submissions_created


def seed_demo(db: Session, settings: Settings) -> dict[str, int]:
    """Seed essentials plus judges, students, 10 problems, ready test, and sample submissions."""
    summary = seed_essentials(db, settings)
    demo_password = os.getenv("DEMO_USER_PASSWORD") or generate_token(12)

    demo_accounts = [
        ("judge1@ocj.example.com", "Judge One", UserRole.TEACHER),
        ("judge2@ocj.example.com", "Judge Two", UserRole.TEACHER),
    ] + [(f"student{i}@ocj.example.com", f"Student {i}", UserRole.STUDENT) for i in range(1, 11)]

    created_demo = 0
    for email, full_name, role in demo_accounts:
        if db.scalar(select(User).where(User.email == email)) is None:
            db.add(
                User(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(demo_password),
                    role=role,
                    is_verified=True,
                    is_active=True,
                )
            )
            created_demo += 1

    db.commit()

    judge = db.scalar(select(User).where(User.email == "judge1@ocj.example.com"))
    students = list(
        db.scalars(
            select(User).where(User.role == UserRole.STUDENT).order_by(User.email)
        ).all()
    )

    problems_by_slug, problems_created = _seed_demo_problems(db, judge.id if judge else None)
    tests_created, submissions_created = _seed_demo_test_and_submissions(
        db, judge=judge, students=students, problems_by_slug=problems_by_slug
    )

    summary["demo_users_created"] = created_demo
    summary["problems_created"] = problems_created
    summary["tests_created"] = tests_created
    summary["submissions_created"] = submissions_created
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed Online Code Judge database.")
    parser.add_argument(
        "--mode",
        choices=["essentials", "demo"],
        default="essentials",
        help="Seed only essentials (admin + settings) or include demo data.",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    if settings.is_production and args.mode == "demo":
        print("ERROR: Demo seeding is disabled when APP_ENV=production.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        try:
            result = (
                seed_essentials(db, settings)
                if args.mode == "essentials"
                else seed_demo(db, settings)
            )
        except SeederConfigurationError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    print(f"Seed ({args.mode}) complete: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
