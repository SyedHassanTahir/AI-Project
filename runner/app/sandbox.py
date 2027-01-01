"""Hardened ephemeral Docker container execution engine (FR-EXEC-04..06)."""

import base64
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass

from .languages import LANGUAGE_SPECS, LanguageSpec

DEFAULT_MAX_OUTPUT_BYTES = 1024 * 1024  # 1 MB
DEFAULT_MAX_PIDS = 64
DEFAULT_COMPILE_TIMEOUT_S = 15.0
DEFAULT_CPUS = "1.0"


@dataclass(frozen=True)
class CaseExecutionResult:
    """Raw execution outcome for a single test input (no expected output ever enters sandbox)."""

    status: str  # "ok" | "ce" | "re" | "tle" | "mle" | "ole" | "internal_error"
    stdout: str
    stderr: str
    exit_code: int | None
    time_ms: int
    memory_kb: int


def build_docker_run_args(
    *,
    container_name: str,
    image: str,
    memory_mb: int,
    max_pids: int = DEFAULT_MAX_PIDS,
    cpus: str = DEFAULT_CPUS,
    shell_cmd: str,
) -> list[str]:
    """Construct hardened `docker run` arguments enforcing all sandbox controls."""
    mem_flag = f"{max(16, memory_mb)}m"
    return [
        "docker",
        "run",
        "--name",
        container_name,
        "--interactive",
        "--network=none",
        "--read-only",
        "--tmpfs",
        "/work:rw,exec,nosuid,nodev,size=64m",
        "--user",
        "65534:65534",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--pids-limit",
        str(max(8, max_pids)),
        "--memory",
        mem_flag,
        "--memory-swap",
        mem_flag,
        "--cpus",
        cpus,
        image,
        "sh",
        "-c",
        shell_cmd,
    ]


def _force_remove_container(container_name: str) -> None:
    subprocess.run(
        ["docker", "rm", "-f", container_name],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=5,
        check=False,
    )


def _check_oom_killed(container_name: str) -> bool:
    try:
        res = subprocess.run(
            ["docker", "inspect", "--format", "{{.State.OOMKilled}}", container_name],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return res.returncode == 0 and res.stdout.strip().lower() == "true"
    except Exception:  # noqa: BLE001
        return False


def _read_bounded(stream: object, max_bytes: int, bucket: dict[str, object]) -> None:
    chunks: list[bytes] = []
    total = 0
    overflow = False
    while True:
        chunk = stream.read(4096)  # type: ignore[attr-defined]
        if not chunk:
            break
        if total + len(chunk) > max_bytes:
            remaining = max(0, max_bytes - total)
            if remaining > 0:
                chunks.append(chunk[:remaining])
            overflow = True
            break
        chunks.append(chunk)
        total += len(chunk)
    bucket["data"] = b"".join(chunks)
    bucket["overflow"] = overflow


def _run_in_container(
    *,
    spec: LanguageSpec,
    source_code: str,
    stdin_data: str,
    timeout_s: float,
    memory_mb: int,
    max_output_bytes: int,
    max_pids: int,
    compile_timeout_s: float,
) -> CaseExecutionResult:
    container_name = f"ocj-run-{uuid.uuid4().hex[:12]}"
    b64_source = base64.b64encode(source_code.encode("utf-8")).decode("ascii")

    write_cmd = f"echo '{b64_source}' | base64 -d > /work/{spec.source_file}"
    if spec.compile_cmd:
        shell_cmd = (
            f"{write_cmd} && "
            f"({spec.compile_cmd} || exit 97) && "
            f"exec {spec.run_cmd}"
        )
    else:
        shell_cmd = f"{write_cmd} && exec {spec.run_cmd}"

    effective_timeout = timeout_s + (compile_timeout_s if spec.compile_cmd else 0.0)
    cmd = build_docker_run_args(
        container_name=container_name,
        image=spec.image,
        memory_mb=memory_mb,
        max_pids=max_pids,
        shell_cmd=shell_cmd,
    )

    started = time.monotonic()
    stdout_bucket: dict[str, object] = {"data": b"", "overflow": False}
    stderr_bucket: dict[str, object] = {"data": b"", "overflow": False}

    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        t_out = threading.Thread(
            target=_read_bounded, args=(proc.stdout, max_output_bytes, stdout_bucket), daemon=True
        )
        t_err = threading.Thread(
            target=_read_bounded, args=(proc.stderr, max_output_bytes, stderr_bucket), daemon=True
        )
        t_out.start()
        t_err.start()

        if proc.stdin is not None:
            try:
                proc.stdin.write(stdin_data.encode("utf-8"))
                proc.stdin.close()
            except BrokenPipeError:
                pass

        try:
            exit_code = proc.wait(timeout=effective_timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            _force_remove_container(container_name)
            elapsed_ms = int((time.monotonic() - started) * 1000)
            return CaseExecutionResult(
                status="tle",
                stdout="",
                stderr="Time limit exceeded.",
                exit_code=None,
                time_ms=elapsed_ms,
                memory_kb=0,
            )

        t_out.join(timeout=2)
        t_err.join(timeout=2)
        elapsed_ms = int((time.monotonic() - started) * 1000)

        out_text = bytes(stdout_bucket["data"]).decode("utf-8", errors="replace")  # type: ignore[arg-type]
        err_text = bytes(stderr_bucket["data"]).decode("utf-8", errors="replace")  # type: ignore[arg-type]

        if stdout_bucket["overflow"] or stderr_bucket["overflow"]:
            return CaseExecutionResult(
                status="ole",
                stdout=out_text,
                stderr="Output limit exceeded.",
                exit_code=exit_code,
                time_ms=elapsed_ms,
                memory_kb=0,
            )

        if _check_oom_killed(container_name):
            return CaseExecutionResult(
                status="mle",
                stdout="",
                stderr="Memory limit exceeded.",
                exit_code=exit_code,
                time_ms=elapsed_ms,
                memory_kb=memory_mb * 1024,
            )

        if exit_code == 97:
            return CaseExecutionResult(
                status="ce",
                stdout="",
                stderr=err_text,
                exit_code=exit_code,
                time_ms=elapsed_ms,
                memory_kb=0,
            )

        if exit_code != 0:
            return CaseExecutionResult(
                status="re",
                stdout=out_text,
                stderr=err_text,
                exit_code=exit_code,
                time_ms=elapsed_ms,
                memory_kb=0,
            )

        return CaseExecutionResult(
            status="ok",
            stdout=out_text,
            stderr=err_text,
            exit_code=0,
            time_ms=elapsed_ms,
            memory_kb=0,
        )
    except FileNotFoundError as exc:
        return CaseExecutionResult(
            status="internal_error",
            stdout="",
            stderr=f"Docker CLI unavailable in runner: {exc}",
            exit_code=None,
            time_ms=0,
            memory_kb=0,
        )
    except Exception as exc:  # noqa: BLE001
        return CaseExecutionResult(
            status="internal_error",
            stdout="",
            stderr=f"Runner execution fault: {exc}",
            exit_code=None,
            time_ms=0,
            memory_kb=0,
        )
    finally:
        _force_remove_container(container_name)


def execute_batch(
    *,
    language: str,
    source_code: str,
    test_inputs: list[str],
    time_limit_ms: int,
    memory_limit_kb: int,
    max_output_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
    max_pids: int = DEFAULT_MAX_PIDS,
    compile_timeout_s: float = DEFAULT_COMPILE_TIMEOUT_S,
    stop_on_first_fail: bool = False,
) -> list[CaseExecutionResult]:
    """Execute source code against each test input in a fresh disposable container."""
    spec = LANGUAGE_SPECS.get(language.strip().lower())
    if spec is None:
        return [
            CaseExecutionResult(
                status="internal_error",
                stdout="",
                stderr=f"Unsupported language: {language}",
                exit_code=None,
                time_ms=0,
                memory_kb=0,
            )
            for _ in test_inputs
        ]

    timeout_s = max(0.2, time_limit_ms / 1000.0)
    memory_mb = max(32, memory_limit_kb // 1024)
    results: list[CaseExecutionResult] = []

    for stdin_data in test_inputs:
        res = _run_in_container(
            spec=spec,
            source_code=source_code,
            stdin_data=stdin_data,
            timeout_s=timeout_s,
            memory_mb=memory_mb,
            max_output_bytes=max_output_bytes,
            max_pids=max_pids,
            compile_timeout_s=compile_timeout_s,
        )
        results.append(res)
        if res.status in {"ce", "internal_error"}:
            break
        if stop_on_first_fail and res.status != "ok":
            break

    return results
