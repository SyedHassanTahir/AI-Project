"""Tests for Problem Bank CRUD, limits, RBAC, bulk upload, publish gate & hidden isolation."""

import io
import json
import zipfile

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.problem import Problem, ProblemStatus
from app.models.user import User
from tests.conftest import login_and_get_csrf


def test_student_blocked_from_staff_problem_routes(
    client: TestClient, seeded_users: dict[str, User]
) -> None:
    csrf = login_and_get_csrf(client, "student@ocj.example.com", "StudentPass123!")
    headers = {"X-CSRF-Token": csrf}

    assert client.get("/api/v1/problems").status_code == 403
    assert (
        client.post(
            "/api/v1/problems",
            json={"title": "Blocked Problem"},
            headers=headers,
        ).status_code
        == 403
    )
    assert client.get("/api/v1/problems/student/catalog").status_code == 200


def test_teacher_problem_crud_limits_clone_and_publish_gate(
    client: TestClient, seeded_users: dict[str, User]
) -> None:
    csrf = login_and_get_csrf(client, "teacher@ocj.example.com", "TeacherPass123!")
    headers = {"X-CSRF-Token": csrf}

    # Exceeding Admin max_time_ms (default 10000ms) is rejected
    too_slow = client.post(
        "/api/v1/problems",
        json={"title": "Too Slow", "time_limit_ms": 20000},
        headers=headers,
    )
    assert too_slow.status_code == 400

    # Create valid draft problem
    created = client.post(
        "/api/v1/problems",
        json={
            "title": "Two Sum",
            "statement_md": "Given an array and target, return indices.",
            "input_format": "N target then N ints",
            "output_format": "Two indices",
            "constraints": "N <= 10^5",
            "difficulty": "easy",
            "tags": ["arrays", "Hash-Map"],
            "time_limit_ms": 2000,
            "memory_limit_kb": 262144,
            "max_marks": 100,
            "ai_weight_pct": 20,
            "marking_notes": "Must be O(N).",
            "reference_solution_code": "print('0 1')",
            "reference_solution_lang": "python",
            "starter_codes": [{"language": "python", "code": "# write solution\n"}],
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    problem_id = created.json()["id"]
    assert created.json()["status"] == "draft"
    assert created.json()["reference_verified"] is False

    # Add 2 public + 8 hidden test cases
    for i in range(2):
        r = client.post(
            f"/api/v1/problems/{problem_id}/test-cases",
            json={
                "is_public": True,
                "input_data": f"pub_in_{i}",
                "expected_output": f"pub_out_{i}",
                "weight": 1.0,
            },
            headers=headers,
        )
        assert r.status_code == 201

    # Publishing before 8 hidden tests fails with 400
    assert (
        client.post(f"/api/v1/problems/{problem_id}/publish", headers=headers).status_code == 400
    )

    for i in range(8):
        r = client.post(
            f"/api/v1/problems/{problem_id}/test-cases",
            json={
                "is_public": False,
                "input_data": f"SECRET_HIDDEN_IN_{i}",
                "expected_output": f"SECRET_HIDDEN_OUT_{i}",
                "weight": 2.0,
            },
            headers=headers,
        )
        assert r.status_code == 201

    # With 2 public + 8 hidden + ref solution, publish still blocks (409) until runner verifies
    pub_blocked = client.post(f"/api/v1/problems/{problem_id}/publish", headers=headers)
    assert pub_blocked.status_code == 409

    # Clone works and preserves test cases as a new draft
    cloned = client.post(f"/api/v1/problems/{problem_id}/clone", headers=headers)
    assert cloned.status_code == 201
    assert cloned.json()["id"] != problem_id
    assert len(cloned.json()["test_cases"]) == 10

    # List staff summary shows counts
    summary = client.get("/api/v1/problems?difficulty=easy&search=Two")
    assert summary.status_code == 200
    row = next(p for p in summary.json() if p["id"] == problem_id)
    assert row["public_test_count"] == 2
    assert row["hidden_test_count"] == 8

    # Update & archive & delete draft copy
    patched = client.patch(
        f"/api/v1/problems/{problem_id}",
        json={"max_marks": 50, "starter_codes": [{"language": "cpp", "code": "int main(){}"}]},
        headers=headers,
    )
    assert patched.status_code == 200
    assert patched.json()["max_marks"] == 50
    assert len(patched.json()["starter_codes"]) == 2

    archived = client.post(f"/api/v1/problems/{problem_id}/archive", headers=headers)
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"

    # Cannot delete archived problem; draft clone can be deleted
    assert client.delete(f"/api/v1/problems/{problem_id}", headers=headers).status_code == 400
    draft_clone_id = cloned.json()["id"]
    assert client.delete(f"/api/v1/problems/{draft_clone_id}", headers=headers).status_code == 200


def test_bulk_upload_json_csv_zip_and_path_traversal_guard(
    client: TestClient, seeded_users: dict[str, User]
) -> None:
    csrf = login_and_get_csrf(client, "teacher@ocj.example.com", "TeacherPass123!")
    headers = {"X-CSRF-Token": csrf}

    pid = client.post(
        "/api/v1/problems", json={"title": "Bulk Upload Problem"}, headers=headers
    ).json()["id"]

    # JSON upload with 1 valid + 1 malformed entry
    json_bytes = json.dumps(
        [
            {"input_data": "1\n", "expected_output": "1\n", "is_public": True, "weight": 2},
            {"input_data": "missing_expected"},
        ]
    ).encode("utf-8")
    r_json = client.post(
        f"/api/v1/problems/{pid}/test-cases/bulk-upload",
        files={"file": ("cases.json", json_bytes, "application/json")},
        headers=headers,
    )
    assert r_json.status_code == 200
    assert r_json.json()["created_count"] == 1
    assert r_json.json()["skipped_count"] == 1

    # CSV upload
    csv_bytes = b"input_data,expected_output,is_public,weight\n2,4,false,1.5\n3,9,true,1\n"
    r_csv = client.post(
        f"/api/v1/problems/{pid}/test-cases/bulk-upload",
        files={"file": ("cases.csv", csv_bytes, "text/csv")},
        headers=headers,
    )
    assert r_csv.status_code == 200
    assert r_csv.json()["created_count"] == 2

    # Valid ZIP upload with paired .in / .out
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("sample_1.in", "10\n")
        zf.writestr("sample_1.out", "20\n")
        zf.writestr("hidden_1.in", "99\n")
        zf.writestr("hidden_1.ans", "198\n")
        zf.writestr("orphan.in", "5\n")
    r_zip = client.post(
        f"/api/v1/problems/{pid}/test-cases/bulk-upload",
        files={"file": ("cases.zip", zip_buf.getvalue(), "application/zip")},
        headers=headers,
    )
    assert r_zip.status_code == 200
    assert r_zip.json()["created_count"] == 2
    assert r_zip.json()["skipped_count"] == 1

    # Malicious ZIP with path traversal rejected (400)
    evil_buf = io.BytesIO()
    with zipfile.ZipFile(evil_buf, "w") as zf:
        zf.writestr("../evil.in", "bad")
    r_evil = client.post(
        f"/api/v1/problems/{pid}/test-cases/bulk-upload",
        files={"file": ("evil.zip", evil_buf.getvalue(), "application/zip")},
        headers=headers,
    )
    assert r_evil.status_code == 400


def test_hidden_test_cases_never_leak_to_student_endpoints(
    client: TestClient, db_session: Session, seeded_users: dict[str, User]
) -> None:
    t_csrf = login_and_get_csrf(client, "teacher@ocj.example.com", "TeacherPass123!")
    t_headers = {"X-CSRF-Token": t_csrf}

    pid = client.post(
        "/api/v1/problems",
        json={
            "title": "Secret Test Problem",
            "statement_md": "Print double.",
            "marking_notes": "PRIVATE_MARKING_NOTE_CANARY",
            "reference_solution_code": "PRIVATE_REF_CODE_CANARY",
        },
        headers=t_headers,
    ).json()["id"]

    client.post(
        f"/api/v1/problems/{pid}/test-cases",
        json={"is_public": True, "input_data": "PUBLIC_IN_1", "expected_output": "PUBLIC_OUT_1"},
        headers=t_headers,
    )
    client.post(
        f"/api/v1/problems/{pid}/test-cases",
        json={
            "is_public": False,
            "input_data": "HIDDEN_INPUT_CANARY_XYZ",
            "expected_output": "HIDDEN_EXPECTED_CANARY_XYZ",
        },
        headers=t_headers,
    )
    client.post("/api/v1/auth/logout", headers=t_headers)

    # Mark published directly in DB for Phase 2 isolation test (Phase 3 wires real runner gate)
    prob = db_session.get(Problem, pid)
    assert prob is not None
    prob.status = ProblemStatus.PUBLISHED
    db_session.commit()

    # Log in as student and inspect catalog + detail payloads
    login_and_get_csrf(client, "student@ocj.example.com", "StudentPass123!")
    catalog = client.get("/api/v1/problems/student/catalog")
    assert catalog.status_code == 200
    assert "HIDDEN_INPUT_CANARY_XYZ" not in catalog.text
    assert "PRIVATE_REF_CODE_CANARY" not in catalog.text

    detail = client.get(f"/api/v1/problems/student/{pid}")
    assert detail.status_code == 200
    body = detail.text
    assert "PUBLIC_IN_1" in body
    assert "PUBLIC_OUT_1" in body
    for canary in (
        "HIDDEN_INPUT_CANARY_XYZ",
        "HIDDEN_EXPECTED_CANARY_XYZ",
        "PRIVATE_MARKING_NOTE_CANARY",
        "PRIVATE_REF_CODE_CANARY",
    ):
        assert canary not in body
