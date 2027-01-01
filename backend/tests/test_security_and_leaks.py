"""Phase 7 security, hidden-test leak sweep, timer, and rate-limit tests (TEST-03, TEST-09)."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.deps import get_llm_client, get_runner_client
from app.models.assessment import Test, TestEnrollment
from app.models.problem import Problem, ProblemStatus
from app.models.user import User
from app.services.ai_service import MockLLMProvider
from app.services.execution import RawRunnerCase
from tests.conftest import login_and_get_csrf


class FailingRunner:
    """Deterministic runner returning wrong output so hidden cases fail."""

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
        return [
            RawRunnerCase(
                status="ok",
                stdout="WRONG_STUDENT_OUT\n",
                stderr="",
                exit_code=0,
                time_ms=8,
                memory_kb=512,
            )
            for _ in test_inputs
        ]


def test_hidden_test_case_leak_sweep_all_student_endpoints(
    client: TestClient,
    db_session: Session,
    seeded_users: dict[str, User],
) -> None:
    """Crawl every student-accessible route with canary hidden strings (TC-015, TC-016)."""
    canary_in = "SUPER_SECRET_CANARY_IN_994411"
    canary_out = "SUPER_SECRET_CANARY_OUT_885522"

    app = client.app
    app.dependency_overrides[get_llm_client] = lambda: MockLLMProvider()  # type: ignore[attr-defined]
    app.dependency_overrides[get_runner_client] = lambda: FailingRunner()  # type: ignore[attr-defined]

    try:
        t_csrf = login_and_get_csrf(client, "teacher@ocj.example.com", "TeacherPass123!")
        t_headers = {"X-CSRF-Token": t_csrf}

        prob_resp = client.post(
            "/api/v1/problems",
            json={
                "title": "Leak Sweep Problem",
                "statement_md": "Double the input.",
                "constraints": "1 <= x <= 100",
                "max_marks": 100,
                "ai_weight_pct": 20,
                "reference_solution_code": "print(int(input())*2)",
                "reference_solution_lang": "python",
                "starter_codes": [{"language": "python", "code": "# starter\n"}],
            },
            headers=t_headers,
        )
        assert prob_resp.status_code == 201
        pid = prob_resp.json()["id"]

        client.post(
            f"/api/v1/problems/{pid}/test-cases",
            json={"is_public": True, "input_data": "3\n", "expected_output": "6\n"},
            headers=t_headers,
        )
        client.post(
            f"/api/v1/problems/{pid}/test-cases",
            json={
                "is_public": False,
                "input_data": canary_in,
                "expected_output": canary_out,
            },
            headers=t_headers,
        )

        # Mark published in DB for student access
        prob = db_session.get(Problem, pid)
        assert prob is not None
        prob.status = ProblemStatus.PUBLISHED
        prob.reference_verified = True
        db_session.commit()

        now = datetime.now(UTC)
        test = Test(
            title="Leak Sweep Test",
            opens_at=now - timedelta(minutes=5),
            closes_at=now + timedelta(hours=2),
            duration_minutes=60,
            allowed_languages=["python"],
            max_submissions_per_problem=2,
            access_code="LEAKTEST1",
            results_released=True,
            show_standings=True,
            show_ai_feedback=True,
        )
        db_session.add(test)
        db_session.flush()
        db_session.add(TestEnrollment(test_id=test.id, student_id=seeded_users["student"].id))
        db_session.commit()

        # Attach problem via API
        att = client.post(
            f"/api/v1/tests/{test.id}/problems",
            json={"problem_id": pid, "order_index": 0},
            headers=t_headers,
        )
        assert att.status_code in (200, 201)

        s_csrf = login_and_get_csrf(client, "student@ocj.example.com", "StudentPass123!")
        s_headers = {"X-CSRF-Token": s_csrf}

        responses_to_audit: list[str] = []

        for path in [
            "/api/v1/problems/student/catalog",
            f"/api/v1/problems/student/{pid}",
            "/api/v1/solve/tests",
            f"/api/v1/solve/tests/{test.id}",
            f"/api/v1/solve/tests/{test.id}/problems/{pid}",
            f"/api/v1/solve/tests/{test.id}/submissions",
            f"/api/v1/solve/tests/{test.id}/standings",
        ]:
            r = client.get(path)
            assert r.status_code == 200, f"Unexpected {r.status_code} on {path}: {r.text}"
            responses_to_audit.append(r.text)

        # Run on public tests + custom input
        run_r = client.post(
            f"/api/v1/solve/tests/{test.id}/problems/{pid}/run",
            json={"language": "python", "code": "print(0)", "custom_input": "9\n"},
            headers=s_headers,
        )
        assert run_r.status_code == 200
        responses_to_audit.append(run_r.text)

        # Submit failing code against public + hidden canary tests
        sub_r = client.post(
            f"/api/v1/solve/tests/{test.id}/problems/{pid}/submit",
            json={"language": "python", "code": "print(0)"},
            headers=s_headers,
        )
        assert sub_r.status_code in (200, 201)
        responses_to_audit.append(sub_r.text)

        # Check submissions list after failing hidden tests
        subs_after = client.get(f"/api/v1/solve/tests/{test.id}/submissions")
        assert subs_after.status_code == 200
        responses_to_audit.append(subs_after.text)

        # Audit every single response payload for canary substrings
        for idx, body in enumerate(responses_to_audit):
            assert canary_in not in body, f"Hidden input canary leaked in response #{idx}"
            assert canary_out not in body, f"Hidden expected canary leaked in response #{idx}"
    finally:
        app.dependency_overrides.pop(get_llm_client, None)  # type: ignore[attr-defined]
        app.dependency_overrides.pop(get_runner_client, None)  # type: ignore[attr-defined]


def test_sqli_and_xss_payload_safety(
    client: TestClient, seeded_users: dict[str, User]
) -> None:
    """Classic SQLi & XSS strings must never trigger 500s or unauthorized access (TC-043)."""
    sqli_payloads = [
        "' OR '1'='1",
        "admin@ocj.example.com' --",
        "\"; DROP TABLE users; --",
    ]
    for payload in sqli_payloads:
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": payload, "password": "wrong"},
        )
        assert resp.status_code in (401, 422, 429)

    t_csrf = login_and_get_csrf(client, "teacher@ocj.example.com", "TeacherPass123!")
    t_headers = {"X-CSRF-Token": t_csrf}

    # Stored XSS string is safely serialized as JSON (not executed server-side)
    xss = "<script>alert('xss')</script>"
    prob = client.post(
        "/api/v1/problems",
        json={
            "title": "XSS Check Problem",
            "statement_md": f"Compute sum. {xss}",
            "constraints": "1 <= n <= 10",
            "max_marks": 50,
            "ai_weight_pct": 0,
            "reference_solution_code": "print(1)",
            "reference_solution_lang": "python",
        },
        headers=t_headers,
    )
    assert prob.status_code == 201
    assert "application/json" in prob.headers.get("content-type", "")


def test_server_clock_timer_and_submission_cap(
    client: TestClient,
    db_session: Session,
    seeded_users: dict[str, User],
) -> None:
    """Server-clock remaining_seconds works and max_submissions_per_problem enforces cap."""
    app = client.app
    app.dependency_overrides[get_llm_client] = lambda: MockLLMProvider()  # type: ignore[attr-defined]
    app.dependency_overrides[get_runner_client] = lambda: FailingRunner()  # type: ignore[attr-defined]

    try:
        t_csrf = login_and_get_csrf(client, "teacher@ocj.example.com", "TeacherPass123!")
        t_headers = {"X-CSRF-Token": t_csrf}

        pid = client.post(
            "/api/v1/problems",
            json={
                "title": "Cap Test Problem",
                "statement_md": "Print 1.",
                "max_marks": 100,
                "ai_weight_pct": 0,
                "reference_solution_code": "print(1)",
                "reference_solution_lang": "python",
            },
            headers=t_headers,
        ).json()["id"]
        client.post(
            f"/api/v1/problems/{pid}/test-cases",
            json={"is_public": True, "input_data": "", "expected_output": "1\n"},
            headers=t_headers,
        )
        prob = db_session.get(Problem, pid)
        assert prob is not None
        prob.status = ProblemStatus.PUBLISHED
        prob.reference_verified = True
        db_session.commit()

        now = datetime.now(UTC)
        test = Test(
            title="Timer Cap Test",
            opens_at=now - timedelta(minutes=10),
            closes_at=now + timedelta(minutes=30),
            duration_minutes=20,
            allowed_languages=["python"],
            max_submissions_per_problem=1,
            access_code="CAPTEST1",
        )
        db_session.add(test)
        db_session.flush()
        db_session.add(TestEnrollment(test_id=test.id, student_id=seeded_users["student"].id))
        db_session.commit()

        client.post(
            f"/api/v1/tests/{test.id}/problems",
            json={"problem_id": pid, "order_index": 0},
            headers=t_headers,
        )

        s_csrf = login_and_get_csrf(client, "student@ocj.example.com", "StudentPass123!")
        s_headers = {"X-CSRF-Token": s_csrf}

        join_r = client.post(
            f"/api/v1/solve/tests/{test.id}/join",
            json={"access_code": "CAPTEST1"},
            headers=s_headers,
        )
        assert join_r.status_code in (200, 201)

        overview = client.get(f"/api/v1/solve/tests/{test.id}")
        assert overview.status_code == 200
        rem = overview.json()["remaining_seconds"]
        assert 0 < rem <= 20 * 60 + 5

        first = client.post(
            f"/api/v1/solve/tests/{test.id}/problems/{pid}/submit",
            json={"language": "python", "code": "print(0)"},
            headers=s_headers,
        )
        assert first.status_code in (200, 201)

        # Second submission exceeds max_submissions_per_problem=1
        second = client.post(
            f"/api/v1/solve/tests/{test.id}/problems/{pid}/submit",
            json={"language": "python", "code": "print(1)"},
            headers=s_headers,
        )
        assert second.status_code in (409, 429)
    finally:
        app.dependency_overrides.pop(get_llm_client, None)  # type: ignore[attr-defined]
        app.dependency_overrides.pop(get_runner_client, None)  # type: ignore[attr-defined]
