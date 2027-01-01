"""End-to-end API tests for Phase 4 & 5: tests, join, autosave, run, submit, leaks & release."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.deps import get_llm_client, get_runner_client
from app.core.security import hash_password
from app.models.problem import Problem, ProblemStatus
from app.models.user import User, UserRole
from app.services.ai_service import MockLLMProvider
from app.services.email import FakeEmailTransport
from app.services.execution import RawRunnerCase
from tests.conftest import login_and_get_csrf


class ScriptedRunner:
    def __init__(self, outputs: list[str]) -> None:
        self._outputs = outputs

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
        res = []
        for idx, _inp in enumerate(test_inputs):
            out = self._outputs[idx] if idx < len(self._outputs) else "0\n"
            res.append(
                RawRunnerCase(
                    status="ok",
                    stdout=out,
                    stderr="",
                    exit_code=0,
                    time_ms=15,
                    memory_kb=1024,
                )
            )
        return res


def test_full_test_solve_leak_protection_idor_ai_and_release_flow(
    client: TestClient,
    db_session: Session,
    seeded_users: dict[str, User],
    fake_transport: FakeEmailTransport,
) -> None:
    app = client.app
    app.dependency_overrides[get_llm_client] = lambda: MockLLMProvider()  # type: ignore[attr-defined]

    # Add a second student for IDOR verification
    student2 = User(
        email="student2@ocj.example.com",
        full_name="Bob Student",
        password_hash=hash_password("StudentPass123!"),
        role=UserRole.STUDENT,
        is_verified=True,
        is_active=True,
    )
    db_session.add(student2)
    db_session.commit()

    # Teacher creates problem with 2 public + 2 hidden canary tests
    t_csrf = login_and_get_csrf(client, "teacher@ocj.example.com", "TeacherPass123!")
    t_headers = {"X-CSRF-Token": t_csrf}

    pid = client.post(
        "/api/v1/problems",
        json={
            "title": "Double It",
            "statement_md": "Print 2*x.",
            "constraints": "x <= 1000",
            "max_marks": 100,
            "ai_weight_pct": 20,
            "reference_solution_code": "print(int(input())*2)",
            "reference_solution_lang": "python",
            "starter_codes": [{"language": "python", "code": "# starter\n"}],
        },
        headers=t_headers,
    ).json()["id"]

    client.post(
        f"/api/v1/problems/{pid}/test-cases",
        json={"is_public": True, "input_data": "2\n", "expected_output": "4\n"},
        headers=t_headers,
    )
    client.post(
        f"/api/v1/problems/{pid}/test-cases",
        json={
            "is_public": False,
            "input_data": "CANARY_HID_INPUT_777",
            "expected_output": "CANARY_HID_EXPECTED_888",
        },
        headers=t_headers,
    )
    prob = db_session.get(Problem, pid)
    assert prob is not None
    prob.status = ProblemStatus.PUBLISHED
    db_session.commit()

    # Teacher creates timed test with access code + password
    now = datetime.now(UTC)
    test_resp = client.post(
        "/api/v1/tests",
        json={
            "title": "Midterm Quiz",
            "opens_at": (now - timedelta(minutes=10)).isoformat(),
            "closes_at": (now + timedelta(hours=2)).isoformat(),
            "duration_minutes": 60,
            "allowed_languages": ["python"],
            "max_submissions_per_problem": 5,
            "scoring_mode": "partial",
            "aggregation_mode": "best",
            "access_code": "MID2026",
            "access_password": "SecretQuizPassword!",
            "show_standings": True,
            "show_ai_feedback": True,
        },
        headers=t_headers,
    )
    assert test_resp.status_code == 201, test_resp.text
    tid = test_resp.json()["id"]

    assert (
        client.post(
            f"/api/v1/tests/{tid}/problems",
            json={"problem_id": pid, "order_index": 0},
            headers=t_headers,
        ).status_code
        == 200
    )

    # AI Test Case Assistant endpoint works and computes outputs via runner
    app.dependency_overrides[get_runner_client] = lambda: ScriptedRunner(["0\n", "-1\n"])  # type: ignore[attr-defined]
    ai_prop = client.post(
        f"/api/v1/problems/{pid}/ai-test-assistant/propose?count=2", headers=t_headers
    )
    assert ai_prop.status_code == 200
    assert len(ai_prop.json()["proposed_cases"]) == 2
    assert ai_prop.json()["proposed_cases"][0]["expected_output"] == "0\n"

    # Assign student2 -> triggers test_assigned email
    assign_resp = client.post(
        f"/api/v1/tests/{tid}/assign",
        json={"student_emails": ["student2@ocj.example.com"]},
        headers=t_headers,
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["assigned_count"] == 1
    assert any("Test assigned" in m.subject for m in fake_transport.sent_messages)

    client.post("/api/v1/auth/logout", headers=t_headers)

    # Student 1 joins with wrong code (403) then correct code + password (200)
    s1_csrf = login_and_get_csrf(client, "student@ocj.example.com", "StudentPass123!")
    s1_headers = {"X-CSRF-Token": s1_csrf}

    assert (
        client.post(
            f"/api/v1/solve/tests/{tid}/join",
            json={"access_code": "WRONG"},
            headers=s1_headers,
        ).status_code
        == 403
    )
    joined = client.post(
        f"/api/v1/solve/tests/{tid}/join",
        json={"access_code": "MID2026", "access_password": "SecretQuizPassword!"},
        headers=s1_headers,
    )
    assert joined.status_code == 200
    assert joined.json()["remaining_seconds"] > 0

    # Student views problem -> zero hidden canary strings
    p_view = client.get(f"/api/v1/solve/tests/{tid}/problems/{pid}")
    assert p_view.status_code == 200
    assert "CANARY_HID_INPUT_777" not in p_view.text
    assert "CANARY_HID_EXPECTED_888" not in p_view.text

    # Autosave draft
    assert (
        client.put(
            f"/api/v1/solve/tests/{tid}/problems/{pid}/draft",
            json={"language": "python", "code": "print(int(input()) * 2)"},
            headers=s1_headers,
        ).status_code
        == 200
    )

    # Integrity event logged
    assert (
        client.post(
            f"/api/v1/solve/tests/{tid}/problems/{pid}/integrity",
            json={"event_type": "tab_switch"},
            headers=s1_headers,
        ).status_code
        == 200
    )

    # Run public tests + custom input
    app.dependency_overrides[get_runner_client] = lambda: ScriptedRunner(["4\n", "20\n"])  # type: ignore[attr-defined]
    run_resp = client.post(
        f"/api/v1/solve/tests/{tid}/problems/{pid}/run",
        json={"language": "python", "code": "print(int(input()) * 2)", "custom_input": "10\n"},
        headers=s1_headers,
    )
    assert run_resp.status_code == 200
    assert len(run_resp.json()["results"]) == 2
    assert run_resp.json()["results"][0]["verdict"] == "Accepted"

    # Submit code failing hidden test -> ZERO canary leak & score hidden before release
    app.dependency_overrides[get_runner_client] = lambda: ScriptedRunner(["4\n", "WRONG\n"])  # type: ignore[attr-defined]
    sub_resp = client.post(
        f"/api/v1/solve/tests/{tid}/problems/{pid}/submit",
        json={"language": "python", "code": "if arr == [1]: print(4)"},
        headers=s1_headers,
    )
    assert sub_resp.status_code == 201
    sid = sub_resp.json()["id"]
    assert sub_resp.json()["overall_verdict"] == "Wrong Answer"
    assert sub_resp.json()["final_score"] is None
    assert sub_resp.json()["ai_feedback"] is None
    assert "CANARY_HID_INPUT_777" not in sub_resp.text
    assert "CANARY_HID_EXPECTED_888" not in sub_resp.text
    assert any("Submission received" in m.subject for m in fake_transport.sent_messages)

    # Auto-submit captures latest draft
    auto_res = client.post(f"/api/v1/solve/tests/{tid}/auto-submit", headers=s1_headers)
    assert auto_res.status_code == 200
    assert auto_res.json()["auto_submitted_count"] == 1

    # Standings blocked before release
    assert client.get(f"/api/v1/solve/tests/{tid}/standings").status_code == 403
    client.post("/api/v1/auth/logout", headers=s1_headers)

    # IDOR check: Student 2 cannot read Student 1's submission
    s2_csrf = login_and_get_csrf(client, "student2@ocj.example.com", "StudentPass123!")
    assert client.get(f"/api/v1/solve/submissions/{sid}").status_code == 403
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": s2_csrf})

    # Teacher inspects drafts, submissions, analytics, overrides, rejudges, exports CSV & releases
    t_csrf = login_and_get_csrf(client, "teacher@ocj.example.com", "TeacherPass123!")
    t_headers = {"X-CSRF-Token": t_csrf}

    drafts = client.get(f"/api/v1/tests/{tid}/drafts")
    assert drafts.status_code == 200
    assert len(drafts.json()) == 1

    subs = client.get(f"/api/v1/tests/{tid}/submissions")
    assert subs.status_code == 200
    assert any(s["flagged_for_review"] for s in subs.json())
    assert subs.json()[0]["integrity_event_count"] == 1

    ov = client.patch(
        f"/api/v1/tests/{tid}/submissions/{sid}/override",
        json={
            "override_score": 45,
            "teacher_feedback": "Good attempt",
            "flagged_for_review": False,
        },
        headers=t_headers,
    )
    assert ov.status_code == 200

    rejudge = client.post(
        f"/api/v1/tests/{tid}/submissions/{sid}/rejudge", headers=t_headers
    )
    assert rejudge.status_code == 200

    analytics = client.get(f"/api/v1/tests/{tid}/analytics")
    assert analytics.status_code == 200
    assert analytics.json()["total_submissions"] == 2

    csv_resp = client.get(f"/api/v1/tests/{tid}/export-csv")
    assert csv_resp.status_code == 200
    assert "submission_id,student_email" in csv_resp.text

    rel = client.post(
        f"/api/v1/tests/{tid}/release",
        json={"results_released": True, "show_standings": True, "show_ai_feedback": True},
        headers=t_headers,
    )
    assert rel.status_code == 200
    assert any("Results released" in m.subject for m in fake_transport.sent_messages)
    client.post("/api/v1/auth/logout", headers=t_headers)

    # Student 1 now sees released score, feedback, AI feedback & standings
    login_and_get_csrf(client, "student@ocj.example.com", "StudentPass123!")
    after = client.get(f"/api/v1/solve/submissions/{sid}")
    assert after.status_code == 200
    assert after.json()["final_score"] == 45
    assert after.json()["teacher_feedback"] == "Good attempt"
    assert after.json()["ai_feedback"] is not None
    standings = client.get(f"/api/v1/solve/tests/{tid}/standings")
    assert standings.status_code == 200
    assert len(standings.json()) >= 1
