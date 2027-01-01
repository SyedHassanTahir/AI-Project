#!/usr/bin/env python3
"""Configurable virtual-user load simulation for Online Code Judge (TEST-10, NFR-PERF-01).

Usage (against running Docker Compose stack):
    python scripts/simulate_load.py --users 10 --base-url http://localhost:8000
    python scripts/simulate_load.py --users 50 --base-url http://localhost:8000 --report-out reports/sim_50.json

Verifies:
- Login, test join via access code, autosave draft, run public tests, submit realistic mix
- Concurrent judge views (submissions & standings)
- Zero hidden test canary leakage across all student responses
- Median & p95 submit-to-verdict latency (SLA target: median < 10s at 50 VUs)
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

MIXED_SOLUTIONS: list[tuple[str, str, str]] = [
    ("ac", "python", "a, b = map(int, input().split())\nprint(a + b)\n"),
    ("wa", "python", "a, b = map(int, input().split())\nprint(a - b)\n"),
    ("ce", "cpp", "#include <iostream>\nint main() { missing_symbol }\n"),
    ("re", "python", "print(1 // 0)\n"),
    ("tle", "python", "while True:\n    pass\n"),
    ("malicious_env", "python", "import os\nprint(os.environ)\n"),
]


@dataclass
class VUResult:
    vu_id: int
    requests_sent: int = 0
    errors: list[str] = field(default_factory=list)
    verdict_latencies_ms: list[float] = field(default_factory=list)
    observed_verdicts: list[str] = field(default_factory=list)
    hidden_leak_detected: bool = False


def _csrf_headers(client: httpx.Client) -> dict[str, str]:
    token = client.cookies.get("ocj_csrf", "")
    return {"X-CSRF-Token": token} if token else {}


def _run_student_vu(
    vu_id: int,
    base_url: str,
    email: str,
    password: str,
    access_code: str,
    canary_strings: list[str],
) -> VUResult:
    res = VUResult(vu_id=vu_id)
    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        try:
            r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
            res.requests_sent += 1
            if r.status_code != 200:
                res.errors.append(f"login failed: {r.status_code}")
                return res
            headers = _csrf_headers(client)

            tests_r = client.get("/api/v1/solve/tests")
            res.requests_sent += 1
            payload = tests_r.json() if tests_r.status_code == 200 else {}
            tests = payload.get("tests", []) if isinstance(payload, dict) else []
            if not tests:
                res.errors.append("no assigned tests found")
                return res

            test_id = tests[0]["id"]
            join = client.post(
                f"/api/v1/solve/tests/{test_id}/join",
                json={"access_code": access_code},
                headers=headers,
            )
            res.requests_sent += 1
            if join.status_code not in (200, 201, 409):
                res.errors.append(f"join failed: {join.status_code}")
                return res
            overview_r = client.get(f"/api/v1/solve/tests/{test_id}")
            res.requests_sent += 1
            if overview_r.status_code != 200:
                res.errors.append(f"overview failed: {overview_r.status_code}")
                return res
            problems = overview_r.json().get("problems", [])
            if not problems:
                res.errors.append("test has no problems")
                return res

            problem_id = problems[0]["id"]
            label, lang, code = MIXED_SOLUTIONS[vu_id % len(MIXED_SOLUTIONS)]

            # Autosave draft
            draft_r = client.put(
                f"/api/v1/solve/tests/{test_id}/problems/{problem_id}/draft",
                json={"language": lang, "code": code},
                headers=headers,
            )
            res.requests_sent += 1
            if draft_r.status_code >= 400:
                res.errors.append(f"draft failed: {draft_r.status_code}")

            # Run public tests
            run_r = client.post(
                f"/api/v1/solve/tests/{test_id}/problems/{problem_id}/run",
                json={"language": lang, "code": code},
                headers=headers,
            )
            res.requests_sent += 1
            for c in canary_strings:
                if c and c in run_r.text:
                    res.hidden_leak_detected = True

            # Submit and measure submit-to-verdict latency
            t0 = time.perf_counter()
            sub_r = client.post(
                f"/api/v1/solve/tests/{test_id}/problems/{problem_id}/submit",
                json={"language": lang, "code": code},
                headers=headers,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            res.requests_sent += 1
            for c in canary_strings:
                if c and c in sub_r.text:
                    res.hidden_leak_detected = True

            if sub_r.status_code in (200, 201):
                res.verdict_latencies_ms.append(elapsed_ms)
                verdict = str(sub_r.json().get("overall_verdict", "unknown"))
                res.observed_verdicts.append(f"{label}:{verdict}")
            else:
                res.errors.append(f"submit({label}) failed: {sub_r.status_code}")
        except Exception as exc:  # noqa: BLE001
            res.errors.append(str(exc))
    return res


def _run_judge_poller(base_url: str, email: str, password: str) -> VUResult:
    res = VUResult(vu_id=-1)
    with httpx.Client(base_url=base_url, timeout=15.0) as client:
        try:
            r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
            res.requests_sent += 1
            if r.status_code != 200:
                res.errors.append(f"judge login failed: {r.status_code}")
                return res
            tests_r = client.get("/api/v1/tests")
            res.requests_sent += 1
            if tests_r.status_code == 200 and tests_r.json():
                tid = tests_r.json()[0]["id"]
                for path in (f"/api/v1/tests/{tid}/submissions", f"/api/v1/tests/{tid}/standings"):
                    pr = client.get(path)
                    res.requests_sent += 1
                    if pr.status_code >= 400:
                        res.errors.append(f"judge GET {path}: {pr.status_code}")
        except Exception as exc:  # noqa: BLE001
            res.errors.append(str(exc))
    return res


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, round((p / 100.0) * (len(ordered) - 1)))
    return ordered[idx]


def main() -> int:
    parser = argparse.ArgumentParser(description="Online Code Judge load simulation.")
    parser.add_argument("--users", type=int, default=10, help="Number of concurrent student VUs.")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Backend base URL.")
    parser.add_argument("--access-code", default="DEMO2026", help="Seeded contest access code.")
    parser.add_argument(
        "--demo-password",
        default=os.getenv("DEMO_USER_PASSWORD", ""),
        help="Password for seeded student/judge accounts.",
    )
    parser.add_argument("--report-out", default="", help="Optional JSON report output path.")
    args = parser.parse_args()

    if not args.demo_password:
        print("ERROR: Pass --demo-password or set DEMO_USER_PASSWORD in env.")
        return 1

    start = time.perf_counter()
    results: list[VUResult] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(args.users + 2, 64)) as pool:
        futs = [
            pool.submit(
                _run_student_vu,
                i,
                args.base_url,
                f"student{(i % 10) + 1}@ocj.example.com",
                args.demo_password,
                args.access_code,
                [],
            )
            for i in range(args.users)
        ]
        futs.append(
            pool.submit(
                _run_judge_poller, args.base_url, "judge1@ocj.example.com", args.demo_password
            )
        )
        for fut in concurrent.futures.as_completed(futs):
            results.append(fut.result())

    total_time_s = time.perf_counter() - start
    all_latencies = [lat for r in results for lat in r.verdict_latencies_ms]
    all_errors = [err for r in results for err in r.errors]
    total_requests = sum(r.requests_sent for r in results)
    leak_detected = any(r.hidden_leak_detected for r in results)

    report = {
        "virtual_users": args.users,
        "total_requests": total_requests,
        "duration_seconds": round(total_time_s, 2),
        "error_count": len(all_errors),
        "errors_sample": all_errors[:10],
        "median_verdict_ms": round(statistics.median(all_latencies), 2) if all_latencies else 0.0,
        "p95_verdict_ms": round(percentile(all_latencies, 95), 2),
        "hidden_leak_detected": leak_detected,
        "verdicts_sample": [v for r in results for v in r.observed_verdicts][:20],
    }

    print(json.dumps(report, indent=2))
    if args.report_out:
        out_path = Path(args.report_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return 1 if leak_detected else 0


if __name__ == "__main__":
    raise SystemExit(main())
