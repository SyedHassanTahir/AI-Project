"""Tests for idempotent essentials/demo database seeding, 10-problem ref check & missing secrets."""

import subprocess
import sys

import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.assessment import (
    AIJudgeAssessment,
    IntegrityEvent,
    Submission,
    Test,
    TestEnrollment,
)
from app.models.problem import ComparisonMode, Problem, ProblemStarterCode, TestCase
from app.models.settings import PlatformSettings
from app.models.user import User, UserRole
from app.seed import DEMO_TEST_ACCESS_CODE, SeederConfigurationError, seed_demo, seed_essentials
from app.services.comparator import compare_outputs


def test_seeder_refuses_missing_admin_password(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    settings = Settings(admin_email="admin@ocj.example.com", admin_password="")
    with pytest.raises(SeederConfigurationError):
        seed_essentials(db_session, settings)


def test_seeder_essentials_and_demo_are_idempotent(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ADMIN_EMAIL", "admin@ocj.example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "EnvAdminPass123!")
    monkeypatch.setenv("DEMO_USER_PASSWORD", "EnvDemoPass123!")
    settings = Settings(admin_email="admin@ocj.example.com", admin_password="EnvAdminPass123!")

    first = seed_essentials(db_session, settings)
    assert first == {"admins_created": 1, "settings_created": 1}

    second = seed_essentials(db_session, settings)
    assert second == {"admins_created": 0, "settings_created": 0}
    assert db_session.query(User).filter(User.role == UserRole.ADMIN).count() == 1
    assert db_session.query(PlatformSettings).count() == 1

    demo1 = seed_demo(db_session, settings)
    assert demo1["demo_users_created"] == 12
    assert demo1["problems_created"] == 10
    assert demo1["tests_created"] == 1
    assert demo1["submissions_created"] == 5

    # Verify dataset invariants (DEVOPS-04, TEST-11)
    assert db_session.query(User).filter(User.role == UserRole.TEACHER).count() >= 2
    assert db_session.query(User).filter(User.role == UserRole.STUDENT).count() >= 10
    problems = db_session.query(Problem).all()
    assert len(problems) == 10
    for prob in problems:
        pub = db_session.query(TestCase).filter_by(problem_id=prob.id, is_public=True).count()
        hid = db_session.query(TestCase).filter_by(problem_id=prob.id, is_public=False).count()
        starters = db_session.query(ProblemStarterCode).filter_by(problem_id=prob.id).count()
        assert pub >= 2, f"{prob.slug} has only {pub} public test cases"
        assert hid >= 8, f"{prob.slug} has only {hid} hidden test cases"
        assert starters == 4, f"{prob.slug} has only {starters} starter codes"

    test = db_session.query(Test).filter_by(access_code=DEMO_TEST_ACCESS_CODE).one()
    assert db_session.query(TestEnrollment).filter_by(test_id=test.id).count() == 10
    assert db_session.query(Submission).count() == 5
    assert db_session.query(AIJudgeAssessment).count() == 5
    assert db_session.query(IntegrityEvent).count() == 1

    # Re-run seed_demo: strictly zero duplicates
    demo2 = seed_demo(db_session, settings)
    assert demo2["demo_users_created"] == 0
    assert demo2["problems_created"] == 0
    assert demo2["tests_created"] == 0
    assert demo2["submissions_created"] == 0
    assert db_session.query(Problem).count() == 10
    assert db_session.query(Submission).count() == 5


def test_every_seeded_reference_solution_passes_all_test_cases(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify all 10 seeded Python reference solutions pass 100% of their own tests (TEST-11)."""
    monkeypatch.setenv("ADMIN_EMAIL", "admin@ocj.example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "EnvAdminPass123!")
    monkeypatch.setenv("DEMO_USER_PASSWORD", "EnvDemoPass123!")
    settings = Settings(admin_email="admin@ocj.example.com", admin_password="EnvAdminPass123!")
    seed_demo(db_session, settings)

    problems = db_session.query(Problem).all()
    assert len(problems) == 10

    for prob in problems:
        cases = (
            db_session.query(TestCase)
            .filter_by(problem_id=prob.id)
            .order_by(TestCase.order_index)
            .all()
        )
        assert len(cases) >= 10
        for tc in cases:
            proc = subprocess.run(
                [sys.executable, "-c", prob.reference_solution_code],
                input=tc.input_data,
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            assert proc.returncode == 0, (
                f"{prob.slug} case #{tc.order_index} failed rc={proc.returncode}: {proc.stderr}"
            )
            result = compare_outputs(
                actual=proc.stdout,
                expected=tc.expected_output,
                mode=ComparisonMode(prob.comparison_mode),
                epsilon=prob.float_epsilon,
            )
            assert result.passed, (
                f"{prob.slug} case #{tc.order_index} mismatch ({result.reason}): "
                f"actual={proc.stdout!r} expected={tc.expected_output!r}"
            )
