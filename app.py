"""One-command cross-platform launcher for the Online Code Judge Platform.

Usage:
    python app.py           # Start full Docker Compose stack (with local fallback)
    python app.py --demo    # Same, using --mode demo seeder
    python app.py --local   # Force local SQLite + FastAPI + Next.js (no Docker)
    python app.py --stop    # Stop Docker Compose stack and local dev servers
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
ENV_PATH = ROOT_DIR / ".env"
ENV_EXAMPLE_PATH = ROOT_DIR / ".env.example"


def load_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, val = line.split("=", 1)
            values[key.strip()] = val.strip()
    return values


def docker_ready() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        info = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        if info.returncode != 0 or not info.stdout.strip():
            return False
        compose_chk = subprocess.run(
            ["docker", "compose", "ls"],
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        return compose_chk.returncode == 0
    except Exception:  # noqa: BLE001
        return False


def try_start_docker_desktop(wait_seconds: int = 90) -> bool:
    if docker_ready():
        return True
    if sys.platform != "win32":
        return False

    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "DockerDesktop" / "Docker Desktop.exe",
        Path("C:/Program Files/Docker/Docker/Docker Desktop.exe"),
    ]
    exe = next((p for p in candidates if p.exists()), None)
    if exe is None:
        return False

    print("Starting Docker Desktop and waiting for engine...")
    subprocess.Popen([str(exe)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + wait_seconds
    consecutive_ok = 0
    while time.monotonic() < deadline:
        if docker_ready():
            consecutive_ok += 1
            if consecutive_ok >= 2:
                return True
            time.sleep(2)
        else:
            consecutive_ok = 0
            time.sleep(3)
    return False


def wait_http_ok(url: str, timeout_s: int = 45) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                if 200 <= resp.status < 400:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(2)
    return False


def stop_ports_windows(ports: tuple[int, ...]) -> None:
    if sys.platform != "win32":
        return
    for port in ports:
        ps_cmd = (
            f"$c = Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue; "
            "if ($c) { $c | Select-Object -ExpandProperty OwningProcess -Unique | "
            "ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue } }"
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )


def wait_seconds_for_docker(seconds: int) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if docker_ready():
            return True
        time.sleep(2)
    return False


def run_docker_mode(seed_mode: str) -> int:
    print("Docker Engine ready. Launching full compose stack...")
    stop_ports_windows((3000, 8000))

    steps = [
        ["docker", "compose", "up", "--build", "-d"],
        ["docker", "compose", "run", "--rm", "backend", "alembic", "upgrade", "head"],
        ["docker", "compose", "run", "--rm", "backend", "python", "-m", "app.seed", "--mode", seed_mode],
    ]
    for cmd in steps:
        res = subprocess.run(cmd, cwd=ROOT_DIR, check=False)
        if res.returncode != 0:
            # Retry once if the Linux engine pipe was still settling
            if cmd[:2] == ["docker", "compose"] and wait_seconds_for_docker(15):
                res = subprocess.run(cmd, cwd=ROOT_DIR, check=False)
            if res.returncode != 0:
                return res.returncode

    backend_ok = wait_http_ok("http://127.0.0.1:8000/health", timeout_s=45)
    frontend_ok = wait_http_ok("http://127.0.0.1:3000/", timeout_s=45)
    mailpit_ok = wait_http_ok("http://127.0.0.1:8025/", timeout_s=20)

    print("\n=== Online Code Judge Platform Running (Docker Mode) ===")
    print(f"  App Home:     http://localhost:3000          (OK={frontend_ok})")
    print("  Admin Login:  http://localhost:3000/admin/login")
    print(f"  Backend API:  http://localhost:8000/health   (OK={backend_ok})")
    print(f"  Mailpit UI:   http://localhost:8025          (OK={mailpit_ok})")
    print("  Stop All:     python app.py --stop")
    return 0


def run_local_mode(env_vars: dict[str, str], seed_mode: str) -> int:
    print("Starting local dev servers (SQLite + FastAPI :8000 + Next.js :3000)...")
    stop_ports_windows((3000, 8000))

    venv_bin = BACKEND_DIR / (".venv/Scripts" if sys.platform == "win32" else ".venv/bin")
    py_exe = venv_bin / ("python.exe" if sys.platform == "win32" else "python")
    alembic_exe = venv_bin / ("alembic.exe" if sys.platform == "win32" else "alembic")
    uvicorn_exe = venv_bin / ("uvicorn.exe" if sys.platform == "win32" else "uvicorn")
    npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"

    if not py_exe.exists():
        print(f"ERROR: Virtualenv Python not found at {py_exe}", file=sys.stderr)
        return 1

    run_env = os.environ.copy()
    run_env.update(
        {
            "DATABASE_URL": "sqlite:///./ocj_dev.db",
            "REDIS_URL": "",
            "EMAIL_TRANSPORT": "fake",
            "COOKIE_SECURE": "false",
            "ADMIN_EMAIL": env_vars.get("ADMIN_EMAIL", "admin@ocj.example.com"),
            "ADMIN_PASSWORD": env_vars["ADMIN_PASSWORD"],
            "BACKEND_INTERNAL_URL": "http://127.0.0.1:8000",
        }
    )
    if env_vars.get("DEMO_USER_PASSWORD"):
        run_env["DEMO_USER_PASSWORD"] = env_vars["DEMO_USER_PASSWORD"]

    for cmd in (
        [str(alembic_exe), "upgrade", "head"],
        [str(py_exe), "-m", "app.seed", "--mode", seed_mode],
    ):
        res = subprocess.run(cmd, cwd=BACKEND_DIR, env=run_env, check=False)
        if res.returncode != 0:
            return res.returncode

    backend_proc = subprocess.Popen(
        [str(uvicorn_exe), "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=BACKEND_DIR,
        env=run_env,
    )
    frontend_proc = subprocess.Popen(
        [npm_cmd, "run", "dev"],
        cwd=FRONTEND_DIR,
        env=run_env,
    )

    backend_ok = wait_http_ok("http://127.0.0.1:8000/health", timeout_s=30)
    frontend_ok = wait_http_ok("http://127.0.0.1:3000/", timeout_s=45)

    print("\n=== Online Code Judge Platform Running (Local Mode) ===")
    print(f"  App Home:     http://localhost:3000          (OK={frontend_ok})")
    print("  Admin Login:  http://localhost:3000/admin/login")
    print(f"  Backend API:  http://localhost:8000/health   (OK={backend_ok})")
    print("  FastAPI Docs: http://localhost:8000/api/docs")
    print("  Press Ctrl+C to stop both servers.")

    try:
        while backend_proc.poll() is None and frontend_proc.poll() is None:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping local servers...")
    finally:
        for proc in (backend_proc, frontend_proc):
            if proc.poll() is None:
                proc.terminate()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Launch the Online Code Judge Platform.")
    parser.add_argument("--demo", action="store_true", help="Run seeder with --mode demo.")
    parser.add_argument("--local", action="store_true", help="Force local mode (skip Docker).")
    parser.add_argument("--stop", action="store_true", help="Stop Docker & local dev servers.")
    args = parser.parse_args()

    if args.stop:
        print("Stopping Online Code Judge services...")
        stop_ports_windows((3000, 8000))
        if docker_ready():
            subprocess.run(["docker", "compose", "down"], cwd=ROOT_DIR, check=False)
        print("All services stopped.")
        return 0

    if not ENV_PATH.exists():
        shutil.copy(ENV_EXAMPLE_PATH, ENV_PATH)
        print("Created .env from .env.example. Set ADMIN_PASSWORD in .env, then run python app.py.")
        return 1

    env_vars = load_env_file(ENV_PATH)
    if not env_vars.get("ADMIN_PASSWORD"):
        print("ERROR: ADMIN_PASSWORD is empty in .env. Please set it first.", file=sys.stderr)
        return 1

    seed_mode = "demo" if args.demo else "essentials"
    if not args.local and try_start_docker_desktop():
        rc = run_docker_mode(seed_mode)
        if rc == 0:
            return 0
        print(
            "\nWARNING: Docker Compose did not stay running. "
            "Falling back to local dev mode (SQLite + FastAPI + Next.js)..."
        )

    if not args.local and not docker_ready():
        print("WARNING: Docker Engine unavailable. Falling back to local dev mode.")
    return run_local_mode(env_vars, seed_mode)


if __name__ == "__main__":
    raise SystemExit(main())
