"""Unit and integration tests for verdict mapping, sandbox hardening, and FR-PROB-08 gate."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.deps import get_runner_client
from app.models.problem import ComparisonMode
from app.models.user import User
from app.services.execution import (
    RawRunnerCase,
    Verdict,
    map_case_verdict,
    summarize_overall_verdict,
)
from tests.conftest import login_and_get_csrf


class FakeRunnerClient:
    """Deterministic runner double returning canned outcomes (zero Docker calls)."""

    def __init__(self, responses: list[RawRunnerCase]) -> None:
        self._responses = responses
        self.calls: list[dict[str, object]] = []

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
        self.calls.append(
            {
                "language": language,
                "source_code": source_code,
                "test_inputs": test_inputs,
                "time_limit_ms": time_limit_ms,
                "memory_limit_kb": memory_limit_kb,
                "stop_on_first_fail": stop_on_first_fail,
            }
        )
        return self._responses


def test_verdict_mapping_all_8_verdicts() -> None:
    mode = ComparisonMode.IGNORE_TRAILING_WHITESPACE
    cases = [
        ("internal_error", "", Verdict.INTERNAL_ERROR),
        ("ce", "", Verdict.COMPILATION_ERROR),
        ("ole", "AAA", Verdict.OUTPUT_LIMIT_EXCEEDED),
        ("tle", "", Verdict.TIME_LIMIT_EXCEEDED),
        ("mle", "", Verdict.MEMORY_LIMIT_EXCEEDED),
        ("re", "", Verdict.RUNTIME_ERROR),
        ("ok", "wrong\n", Verdict.WRONG_ANSWER),
        ("ok", "42  \n", Verdict.ACCEPTED),
    ]
    for status_str, stdout, expected_verdict in cases:
        res = map_case_verdict(
            RawRunnerCase(
                status=status_str,
                stdout=stdout,
                stderr="",
                exit_code=0 if status_str == "ok" else 1,
                time_ms=12,
                memory_kb=1024,
            ),
            expected_output="42\n",
            comparison_mode=mode,
        )
        assert res.verdict == expected_verdict


def test_overall_verdict_precedence() -> None:
    ok = map_case_verdict(
        RawRunnerCase(status="ok", stdout="1", stderr="", exit_code=0, time_ms=1, memory_kb=0),
        expected_output="1",
        comparison_mode=ComparisonMode.TOKEN,
    )
    wa = map_case_verdict(
        RawRunnerCase(status="ok", stdout="2", stderr="", exit_code=0, time_ms=1, memory_kb=0),
        expected_output="1",
        comparison_mode=ComparisonMode.TOKEN,
    )
    tle = map_case_verdict(
        RawRunnerCase(status="tle", stdout="", stderr="", exit_code=None, time_ms=100, memory_kb=0),
        expected_output="1",
        comparison_mode=ComparisonMode.TOKEN,
    )
    ie = map_case_verdict(
        RawRunnerCase(
            status="internal_error",
            stdout="",
            stderr="boom",
            exit_code=None,
            time_ms=0,
            memory_kb=0,
        ),
        expected_output="1",
        comparison_mode=ComparisonMode.TOKEN,
    )
    assert summarize_overall_verdict([ok, ok]) == Verdict.ACCEPTED
    assert summarize_overall_verdict([ok, wa]) == Verdict.WRONG_ANSWER
    assert summarize_overall_verdict([ok, wa, tle]) == Verdict.TIME_LIMIT_EXCEEDED
    assert summarize_overall_verdict([ok, tle, ie]) == Verdict.INTERNAL_ERROR


def test_reference_verification_gate_unlocks_publish(
    client: TestClient, seeded_users: dict[str, User]
) -> None:
    app = client.app
    csrf = login_and_get_csrf(client, "teacher@ocj.example.com", "TeacherPass123!")
    headers = {"X-CSRF-Token": csrf}

    pid = client.post(
        "/api/v1/problems",
        json={
            "title": "Echo Int",
            "statement_md": "Print the integer.",
            "reference_solution_code": "print(input())",
            "reference_solution_lang": "python",
        },
        headers=headers,
    ).json()["id"]

    # Add 2 public + 8 hidden = 10 cases
    for i in range(10):
        client.post(
            f"/api/v1/problems/{pid}/test-cases",
            json={
                "is_public": i < 2,
                "input_data": f"{i}\n",
                "expected_output": f"{i}\n",
            },
            headers=headers,
        )

    # First run: one test fails (WA) -> verified stays False, publish stays 409
    bad_outputs = [
        RawRunnerCase(
            status="ok",
            stdout="999\n" if i == 5 else f"{i}\n",
            stderr="",
            exit_code=0,
            time_ms=10,
            memory_kb=1024,
        )
        for i in range(10)
    ]
    app.dependency_overrides[get_runner_client] = lambda: FakeRunnerClient(bad_outputs)  # type: ignore[attr-defined]
    fail_resp = client.post(f"/api/v1/problems/{pid}/verify-reference", headers=headers)
    assert fail_resp.status_code == 200
    assert fail_resp.json()["verified"] is False
    assert fail_resp.json()["passed_count"] == 9
    assert client.post(f"/api/v1/problems/{pid}/publish", headers=headers).status_code == 409

    # Second run: all 10 pass -> verified=True -> publish succeeds
    good_outputs = [
        RawRunnerCase(
            status="ok", stdout=f"{i}\n", stderr="", exit_code=0, time_ms=10, memory_kb=1024
        )
        for i in range(10)
    ]
    app.dependency_overrides[get_runner_client] = lambda: FakeRunnerClient(good_outputs)  # type: ignore[attr-defined]
    ok_resp = client.post(f"/api/v1/problems/{pid}/verify-reference", headers=headers)
    assert ok_resp.status_code == 200
    assert ok_resp.json()["verified"] is True
    assert ok_resp.json()["passed_count"] == 10

    pub_resp = client.post(f"/api/v1/problems/{pid}/publish", headers=headers)
    assert pub_resp.status_code == 200
    assert pub_resp.json()["status"] == "published"


def test_runner_docker_args_enforce_all_hardening_flags() -> None:
    sandbox_path = Path(__file__).resolve().parents[2] / "runner" / "app" / "sandbox.py"
    text = sandbox_path.read_text(encoding="utf-8")
    required_flags = [
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "65534:65534",
        "--pids-limit",
        "--memory",
        "--memory-swap",
        "--tmpfs",
        "--cpus",
    ]
    for flag in required_flags:
        assert flag in text, f"Missing sandbox hardening flag: {flag}"

    compose_text = (Path(__file__).resolve().parents[2] / "docker-compose.yml").read_text(
        encoding="utf-8"
    )
    # Exactly one docker.sock mount (isolated runner service only)
    assert compose_text.count("/var/run/docker.sock:/var/run/docker.sock") == 1
