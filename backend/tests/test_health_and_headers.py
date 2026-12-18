"""Tests for /health endpoint, security headers, and friendly error formatting."""

from fastapi.testclient import TestClient


def test_health_check_and_security_headers(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    assert body["components"]["database"]["status"] == "healthy"

    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert "x-request-id" in resp.headers
    assert "content-security-policy" in resp.headers

