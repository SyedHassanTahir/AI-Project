# Phase 7 Security (OWASP ZAP) & 50-VU Load Simulation Runbook

> **Integrity Rule:** Never fabricate scan findings or simulation latencies. Execute these commands against the running Docker Compose stack and paste the actual observed outputs into the final report.

---

## 1. OWASP ZAP Baseline Scan (`TEST-09`, `TC-042`)

```powershell
# Start full stack
docker compose up -d --build
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.seed --mode demo

# Run OWASP ZAP baseline scan against frontend and backend
docker run --rm --network host -t ghcr.io/zaproxy/zaproxy:stable `
  zap-baseline.py -t http://localhost:3000 -r zap-frontend-report.html

docker run --rm --network host -t ghcr.io/zaproxy/zaproxy:stable `
  zap-baseline.py -t http://localhost:8000/health -r zap-backend-report.html
```

---

## 2. Configurable Load Simulation (`TEST-10`, `TC-045`, `TC-046`)

```powershell
# Small smoke run (CI size)
python scripts/simulate_load.py --users 10 --base-url http://localhost:8000 --demo-password "$env:DEMO_USER_PASSWORD" --report-out reports/sim_10.json

# Full SLA benchmark (median submit-to-verdict < 10s)
python scripts/simulate_load.py --users 50 --base-url http://localhost:8000 --demo-password "$env:DEMO_USER_PASSWORD" --report-out reports/sim_50.json

# Capture container CPU & memory snapshot during load
docker stats --no-stream
```

### Status Tracker
- Automated Python hidden-leak sweep (`TC-015`, `TC-016`): Verified in `backend/tests/test_security_and_leaks.py`.
- Automated SQLi/XSS & server-clock timer/cap tests (`TC-007`, `TC-043`, `TC-044`): Verified in `backend/tests/test_security_and_leaks.py`.
- Live Docker OWASP ZAP scan (`TC-042`): *Pending execution with Docker Desktop running.*
- Live Docker 50-VU simulation (`TC-045`, `TC-046`): *Pending execution with Docker Desktop running.*
