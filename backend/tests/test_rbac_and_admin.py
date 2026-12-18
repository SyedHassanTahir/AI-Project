"""Tests for server-enforced RBAC and Admin CRUD, settings, status, and audit logs."""

from fastapi.testclient import TestClient

from app.models.user import User
from tests.conftest import login_and_get_csrf


def test_non_admin_blocked_from_all_admin_routes(
    client: TestClient, seeded_users: dict[str, User]
) -> None:
    for email, pw in [
        ("student@ocj.example.com", "StudentPass123!"),
        ("teacher@ocj.example.com", "TeacherPass123!"),
    ]:
        csrf = login_and_get_csrf(client, email, pw)
        headers = {"X-CSRF-Token": csrf}

        assert client.get("/api/v1/admin/users").status_code == 403
        assert (
            client.post(
                "/api/v1/admin/users",
                json={"email": "x@ocj.example.com", "full_name": "X", "role": "student"},
                headers=headers,
            ).status_code
            == 403
        )
        assert client.get("/api/v1/admin/settings").status_code == 403
        assert client.get("/api/v1/admin/audit-logs").status_code == 403
        assert client.get("/api/v1/admin/system/status").status_code == 403

        client.post("/api/v1/auth/logout", headers=headers)


def test_admin_user_crud_settings_and_audit(
    client: TestClient, seeded_users: dict[str, User]
) -> None:
    csrf = login_and_get_csrf(client, "admin@ocj.example.com", "AdminPass123!", admin=True)
    headers = {"X-CSRF-Token": csrf}

    # Create a teacher
    create_resp = client.post(
        "/api/v1/admin/users",
        json={
            "email": "judge2@ocj.example.com",
            "full_name": "Judge Two",
            "role": "teacher",
            "is_verified": True,
            "send_invite_email": True,
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    created_id = create_resp.json()["id"]

    # List & search
    list_resp = client.get("/api/v1/admin/users?role=teacher&search=Judge")
    assert list_resp.status_code == 200
    assert any(u["email"] == "judge2@ocj.example.com" for u in list_resp.json())

    # Update user
    patch_resp = client.patch(
        f"/api/v1/admin/users/{created_id}",
        json={"is_active": False, "full_name": "Judge Two Updated"},
        headers=headers,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["is_active"] is False

    # Admin cannot self-delete
    admin_id = seeded_users["admin"].id
    self_del = client.delete(f"/api/v1/admin/users/{admin_id}", headers=headers)
    assert self_del.status_code == 400

    # Delete created user
    del_resp = client.delete(f"/api/v1/admin/users/{created_id}", headers=headers)
    assert del_resp.status_code == 200

    # Update platform settings
    settings_resp = client.put(
        "/api/v1/admin/settings",
        json={
            "enabled_languages": ["python", "cpp"],
            "max_time_ms": 5000,
            "max_memory_kb": 262144,
            "ai_enabled": False,
            "smtp_from": "judge@ocj.example.com",
            "smtp_enabled": True,
        },
        headers=headers,
    )
    assert settings_resp.status_code == 200
    assert settings_resp.json()["enabled_languages"] == ["python", "cpp"]
    assert settings_resp.json()["ai_enabled"] is False

    # Reject unsupported language
    bad_settings = client.put(
        "/api/v1/admin/settings",
        json={
            "enabled_languages": ["brainfuck"],
            "max_time_ms": 5000,
            "max_memory_kb": 262144,
            "ai_enabled": True,
            "smtp_enabled": True,
        },
        headers=headers,
    )
    assert bad_settings.status_code == 422

    # Audit logs and system status
    logs = client.get("/api/v1/admin/audit-logs")
    assert logs.status_code == 200
    actions = {entry["action"] for entry in logs.json()}
    expected = {
        "admin.user_created",
        "admin.user_updated",
        "admin.user_deleted",
        "admin.settings_updated",
    }
    assert expected <= actions

    status_resp = client.get("/api/v1/admin/system/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["components"]["database"]["status"] == "healthy"
