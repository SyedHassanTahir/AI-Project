"""FastAPI HTTP interface for the isolated sandboxed runner service."""

import subprocess

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .languages import LANGUAGE_SPECS
from .sandbox import (
    DEFAULT_COMPILE_TIMEOUT_S,
    DEFAULT_MAX_OUTPUT_BYTES,
    DEFAULT_MAX_PIDS,
    execute_batch,
)

app = FastAPI(title="OCJ Isolated Runner", version="0.1.0")


class ExecuteRequest(BaseModel):
    language: str
    source_code: str
    test_inputs: list[str] = Field(min_length=1, max_length=200)
    time_limit_ms: int = Field(default=2000, ge=100, le=60000)
    memory_limit_kb: int = Field(default=262144, ge=32768, le=2097152)
    max_output_bytes: int = Field(default=DEFAULT_MAX_OUTPUT_BYTES, ge=1024, le=8 * 1024 * 1024)
    max_pids: int = Field(default=DEFAULT_MAX_PIDS, ge=8, le=256)
    compile_timeout_s: float = Field(default=DEFAULT_COMPILE_TIMEOUT_S, ge=1.0, le=60.0)
    stop_on_first_fail: bool = False


class ExecuteCaseResponse(BaseModel):
    status: str
    stdout: str
    stderr: str
    exit_code: int | None
    time_ms: int
    memory_kb: int


class ExecuteResponse(BaseModel):
    results: list[ExecuteCaseResponse]


@app.get("/health")
def health() -> dict[str, object]:
    docker_ok = False
    try:
        res = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        docker_ok = res.returncode == 0
    except Exception:  # noqa: BLE001
        docker_ok = False

    return {
        "status": "healthy" if docker_ok else "degraded",
        "docker_available": docker_ok,
        "languages": sorted(LANGUAGE_SPECS.keys()),
    }


@app.post("/execute", response_model=ExecuteResponse)
def execute(payload: ExecuteRequest) -> ExecuteResponse:
    raw_results = execute_batch(
        language=payload.language,
        source_code=payload.source_code,
        test_inputs=payload.test_inputs,
        time_limit_ms=payload.time_limit_ms,
        memory_limit_kb=payload.memory_limit_kb,
        max_output_bytes=payload.max_output_bytes,
        max_pids=payload.max_pids,
        compile_timeout_s=payload.compile_timeout_s,
        stop_on_first_fail=payload.stop_on_first_fail,
    )
    return ExecuteResponse(
        results=[
            ExecuteCaseResponse(
                status=r.status,
                stdout=r.stdout,
                stderr=r.stderr,
                exit_code=r.exit_code,
                time_ms=r.time_ms,
                memory_kb=r.memory_kb,
            )
            for r in raw_results
        ]
    )
