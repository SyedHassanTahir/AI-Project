# Online Code Judge Platform (PBL Project)

> **Status:** Phase 0 & Phase 1 Implemented — **Stack:** Next.js 15 (App Router, TypeScript) + FastAPI (Python) + PostgreSQL 16 + Redis 7 + Mailpit. Phases 2–8 (Problem Bank, Sandboxed Runner, Solve View, AI Judge) are planned next per [ROADMAP.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/ROADMAP.md).

A containerized, self-hosted online coding judge platform built for the **AI-Driven Software Development** course. Teachers publish coding problems and timed tests, students write and submit solutions in a split-pane browser IDE, a hardened self-hosted sandbox executes code against public and hidden test cases, and an in-product **AI Judge** evaluates code quality, algorithmic complexity, and honesty (such as hard-coding detection) while keeping the teacher in final control.

---

## 1. Key Capabilities

- **Three Server-Enforced Roles:**
  - **Admin** (separate `/admin/login`): user & CSV bulk student management, platform language/resource/AI/SMTP settings, worker & runner monitoring, full audit log.
  - **Teacher / Judge:** problem authoring (Markdown, starter code, ≥2 public + ≥8 hidden tests, ZIP/JSON/CSV bulk import, mandatory reference-solution publish gate), timed test management, unsubmitted draft inspection, rejudging, mark overrides, AI test case assistant, result release, standings, analytics, and CSV export.
  - **Student:** email verification & password reset, access-code test joining, split-pane Monaco solve view with server-clock timer, Run (public + custom input), Submit (live status), autosave + auto-submit on expiry, submission history, and released feedback.
- **Self-Hosted Sandboxed Runner:** Fresh disposable containers (`--network=none`, non-root user, read-only root FS + bounded `tmpfs`, CPU/memory/PID/output/wall/compile limits, dropped capabilities), `stdin`-only input piping, external output comparison, and zero Docker socket access in the web app.
- **In-Product AI Judge & Test Assistant:** Versioned CLEAR/few-shot prompts, strict JSON validation, prompt-injection resistance, zero PII/hidden-test leakage, graceful degradation on AI outage, and reference-solution-grounded test input suggestions.
- **Background Email & Mailpit:** Async SMTP delivery with retries and persistent `EmailLog`, paired with Mailpit for local inspection.

---

## 2. Documentation Hub

| Document | Purpose |
| --- | --- |
| [PRD.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/PRD.md) | Complete extracted requirements (`RULE-*`, `ROLE-*`, `FR-*`, `NFR-*`, `DEVOPS-*`, `TEST-*`, `DELIV-*`) |
| [ROADMAP.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/ROADMAP.md) | 8-phase execution roadmap, 2-member work split, exit gates, and risk register |
| [TEAM_DIVISION.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/TEAM_DIVISION.md) | Complete work split between Syed Hassan Tahir and Ibrahim Wasim (Phases 0–8, 10 problems, reports, live demo) |
| [MEMORY.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/MEMORY.md) | Living project state, module tracker, open confirmations, and change log |
| [DECISIONS.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/DECISIONS.md) | Architecture & AI Decision Log (`ADR-001` through `ADR-009`) |
| [CONTRIBUTING.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/CONTRIBUTING.md) | 2-member Git branch/PR workflow, code review & security checklist |
| [AGENTS.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/AGENTS.md) | Rules and invariants for AI coding assistants working on this repo |
| [docs/ARCHITECTURE.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/docs/ARCHITECTURE.md) | Container topology, sequence diagrams, DB schema blueprint, API map, sandbox spec |
| [docs/AI_USAGE_LOG.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/docs/AI_USAGE_LOG.md) | Mandatory Section 7 AI log, ≥5 AI failure analyses, tool comparison, prompt evolution |
| [docs/TEST_CASES.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/docs/TEST_CASES.md) | Mandatory Section 6 test case matrix (`TC-001`..`TC-048`) |
| [docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md) | Mandatory Section 8 report (Fairness, Reliability, Transparency, Privacy, Integrity, Threat Model, Audit) |
| [prompts/ai_judge_v1.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/prompts/ai_judge_v1.md) | Versioned AI Judge prompt template (v1.0) |
| [prompts/ai_test_assistant_v1.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/prompts/ai_test_assistant_v1.md) | Versioned AI Test Case Assistant prompt template (v1.0) |

---

## 3. Prerequisites (`RULE-04`)

- **Docker** and **Docker Compose v2** (`docker compose`)
- Nothing else needs to be installed on the host machine.

---

## 4. Quick Start (`RULE-04`, `DEVOPS-02..05`)

### 4.1 Environment Configuration
1. Copy `.env.example` to `.env` (never commit `.env` or real secrets):
   ```bash
   cp .env.example .env
   ```
2. Set required environment variables in `.env`:
   - `ADMIN_EMAIL` and `ADMIN_PASSWORD` (required; seeding refuses to run if `ADMIN_PASSWORD` is unset)
   - `DATABASE_URL`, `REDIS_URL`, `SESSION_SECRET`
   - `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM` (defaults to `mailpit` in dev)
   - `AI_PROVIDER` (`mock`, `gemini`, `openai`, `groq`, or `ollama`) and provider API key if using a live LLM

### 4.2 One-Line Start (Windows PowerShell)
Run the whole platform (auto-starts Docker Desktop if installed, runs `docker compose up --build -d`, migrates, and seeds; falls back to local FastAPI + Next.js if Docker Engine is unavailable):
```powershell
.\start.ps1          # Essentials mode (Docker + local fallback)
.\start.ps1 -Demo    # Demo accounts seeder
.\start.ps1 -Local   # Force local SQLite + FastAPI + Next.js without Docker
.\start.ps1 -Stop    # Stop all running services
```

### 4.3 Start the Platform Manually (Docker Compose)
```bash
docker compose up --build
```
Service endpoints:
- **Frontend UI (Next.js App Router):** `http://localhost:3000`
- **Separate Admin Login:** `http://localhost:3000/admin/login`
- **Backend API & Health Check:** `http://localhost:8000/health` (also proxied at `http://localhost:3000/health`)
- **Mailpit Web UI (Dev/Demo Mail Catcher):** `http://localhost:8025`

### 4.3 Run Database Migrations (Explicit Container Step — `DEVOPS-03`)
```bash
docker compose run --rm backend alembic upgrade head
```

### 4.4 Seed the Database (`DEVOPS-04`, `DEVOPS-05`)
- **Essentials only** (Admin account from env vars + default platform settings; idempotent):
  ```bash
  docker compose run --rm backend python -m app.seed --mode essentials
  ```
- **Full demo data** (Phase 6 full 10-problem dataset; idempotent):
  ```bash
  docker compose run --rm backend python -m app.seed --mode demo
  ```

---

## 5. Testing & Verification Commands (`TEST-01`..`TEST-12`)

- **Backend unit, integration, RBAC, email, and seed tests + coverage (`≥70%` gate):**
  ```bash
  docker compose run --rm backend pytest --cov=app --cov-report=term-missing --cov-fail-under=70
  ```
- **Frontend TypeScript, ESLint, and Next.js production build:**
  ```bash
  cd frontend && npm ci && npx tsc --noEmit && npm run lint && npm run build
  ```
- **Planned Phase 3–7 Execution Engine, Playwright E2E & Load Simulation:**
  ```bash
  docker compose run --rm backend pytest tests/execution tests/malicious
  docker compose run --rm e2e npx playwright test
  docker compose run --rm sim python scripts/simulate.py --users 50
  ```

---

## 6. Troubleshooting Checklist

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Seeder exits with error about `ADMIN_PASSWORD` | Production/strict mode requires explicit admin credentials in `.env` | Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env` and re-run seeder |
| Submissions stay in `queued` | `worker` or `runner` container not healthy, or language image missing | Check `docker compose ps`, `GET /health`, and worker/runner logs |
| AI Judge marks submissions `unavailable` | Missing/invalid LLM API key, rate limit, or AI disabled by Admin | Verify `AI_PROVIDER` / API key in `.env` and Admin Platform Settings; test with `AI_PROVIDER=mock` |
| Emails not arriving in inbox | Local stack routes SMTP to Mailpit | Open `http://localhost:8025` or inspect `email_logs` table |
| Hidden test case fails publish gate | Teacher reference solution timed out or failed a test case | Inspect per-test diagnostic on the problem editor and fix test case or limits |
