# Project Memory — Online Code Judge Platform

> **AI & Team Protocol:** Read this file and [DECISIONS.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/DECISIONS.md) at the start of every working session. Update this file whenever a milestone is completed, a schema/API/environment variable changes, a bug or debt item is discovered, or a phase transitions. Never delete historical entries from the Chronological Change Log—append new entries at the top or bottom consistently (newest first below).

---

## 1. Current Project Snapshot

| Field | Current State |
| --- | --- |
| **Current Phase** | Phase 0–7 Complete (Automated Suite) — Next: Phase 8 (CI/CD Hardening, AI Pipeline Step & Final Deliverables) |
| **Team Size** | 2 Students: **Syed Hassan Tahir** (`Member A`) & **Ibrahim Wasim** (`Member B`) |
| **Confirmed Stack** | **Next.js 15 (App Router, TypeScript, Tailwind) + FastAPI (Python 3.13, SQLAlchemy 2.0, Alembic, Pydantic v2) + PostgreSQL 16** (+ Redis 7 + Mailpit) |
| **Docker / CI Status** | Full 5-container Docker Compose stack (`db`, `redis`, `mailpit`, `backend`, `frontend`) verified running & healthy via `.\start.ps1`; PostgreSQL migrated & seeded |
| **Active Blockers** | Confirm LLM provider (`ADR-005`) and Runner Option A/B (`ADR-003`) before Phase 3/5; upgrade `next@15.3.3` to patched release (CVE-2025-66478) |
| **Core Docs** | [PRD.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/PRD.md) \| [ROADMAP.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/ROADMAP.md) \| [DECISIONS.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/DECISIONS.md) |

---

## 2. Repository & Architecture Map

### 2.1 Existing Workspace Files
- `PRD.md` — Complete extracted Product Requirements Document (`RULE-*`, `ROLE-*`, `FR-*`, `NFR-*`, `DEVOPS-*`, `TEST-*`, `DELIV-*`).
- `ROADMAP.md` — 8-phase execution roadmap with 2-member work splits, exit gates, and risk register.
- `TEAM_DIVISION.md` — Explicit phase-by-phase, demo, report, and problem-bank split between Syed Hassan Tahir & Ibrahim Wasim.
- `MEMORY.md` — This living state tracker and chronological change log.
- `DECISIONS.md` — Architecture & AI Decision Log (`ADR-001` through `ADR-009`).
- `README.md` — Onboarding, documentation hub, planned Docker Compose quick start, and troubleshooting guide.
- `CONTRIBUTING.md` — 2-member Git branch/PR workflow and security review checklist.
- `AGENTS.md` — Operational rules and security invariants for AI coding agents.
- `docs/ARCHITECTURE.md` — System container topology, sequence diagram, DB schema blueprint, API map, and sandbox spec.
- `docs/AI_USAGE_LOG.md` — Mandatory Section 7 AI interaction log, failure registry, tool comparison, and prompt evolution tracker.
- `docs/TEST_CASES.md` — Mandatory Section 6 test case matrix (`TC-001`..`TC-048`, currently `Not Run`).
- `docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md` — Mandatory Section 8 report framework (3–5 pages) with threat model and Phase 7 evidence placeholders.
- `prompts/ai_judge_v1.md` — Versioned AI Judge CLEAR/few-shot prompt template (`ai_judge_v1.0`) with prompt-injection delimiters.
- `prompts/ai_test_assistant_v1.md` — Versioned AI Test Case Assistant prompt template (`ai_test_assistant_v1.0`, inputs-only).

### 2.2 Workspace Directory Layout
```text
.
├── backend/                # [PHASE 1 DONE] FastAPI API, SQLAlchemy models, Alembic, seeder, pytest (88.48% cov)
├── worker/                 # [PHASE 3+] Background judge, AI judge, auto-submit, and email workers
├── runner/                 # [PHASE 3+] Isolated minimal container runner service + language images
├── frontend/               # [PHASE 1 DONE] Next.js 15 App Router + TypeScript + Tailwind (auth + Admin Console)
├── prompts/                # [CREATED] ai_judge_v1.md, ai_test_assistant_v1.md
├── docs/                   # [CREATED] ARCHITECTURE.md, AI_USAGE_LOG.md, TEST_CASES.md, RESPONSIBLE_AI_AND_SECURITY_REPORT.md
├── .github/workflows/      # [PHASE 0 DONE] ci.yml (backend ruff+pytest, frontend tsc+lint+build, docker builds)
├── docker-compose.yml      # [PHASE 0 DONE] db, redis, mailpit, backend, frontend
├── .env.example            # [PHASE 0 DONE]
├── .gitignore              # [PHASE 0 DONE]
└── README.md               # [CREATED]
```

---

## 3. Module & Feature Implementation Tracker

| Domain / Module | PRD Refs | Status | Owner | Key Files | Notes / Blockers |
| --- | --- | --- | :---: | --- | --- |
| **Project Governance & Docs** | `RULE-08`, `DELIV-02`, `DELIV-06..07` | Done (Baseline) | Both | `PRD.md`, `ROADMAP.md`, `MEMORY.md`, `DECISIONS.md`, `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `docs/ARCHITECTURE.md` | Updated for confirmed Next.js + FastAPI + PostgreSQL stack. |
| **Docker Compose & Env Setup** | `RULE-04`, `RULE-09`, `DEVOPS-01..02` | Phase 0 Done | Member A | `docker-compose.yml`, `.env.example`, `.gitignore`, `backend/Dockerfile`, `frontend/Dockerfile` | Multi-stage non-root Dockerfiles created; `web`/`backend`/`frontend` never mount Docker socket. |
| **Auth, RBAC & Separate Admin Login** | `FR-AUTH-01..05`, `ROLE-*` | Phase 1 Done | Member A / B | `backend/app/services/auth_service.py`, `backend/app/api/routes/auth.py`, `backend/app/core/deps.py`, `frontend/src/app/(login\|register\|verify-email\|forgot-password\|reset-password\|admin/login)` | Argon2id, HttpOnly+CSRF cookies, Redis/in-memory lockout, separate `/admin/login` enforced server-side. |
| **Admin Panel, Settings & Audit Log** | `ROLE-ADMIN`, `NFR-REL-01..02` | Phase 1 Done | Member A / B | `backend/app/services/admin_service.py`, `backend/app/api/routes/admin.py`, `backend/app/api/routes/health.py`, `frontend/src/app/admin/page.tsx` | User CRUD, CSV bulk student import, platform settings, AuditLog viewer, `/health`, system status. |
| **Problems, Test Cases & Bank** | `FR-PROB-01..10` | Phase 2 Done + UI Polish | Syed / Ibrahim | `backend/app/models/problem.py`, `backend/app/api/routes/problems.py`, `frontend/src/app/teacher/problems/`, `frontend/src/app/student/problems/`, `frontend/src/components/MarkdownViewer.tsx`, `backend/app/seed_data/ibrahim_problems.json` | CRUD, Admin caps, 4 comparison modes, safe JSON/CSV/ZIP bulk upload, strict student DTO isolation, XSS-safe Markdown viewer, inline test-case edit, `FR-PROB-08` readiness checklist, student problem catalog/detail UI, and Ibrahim's 5 verified problems (6–10). |
| **Sandboxed Runner & Worker Queue** | `FR-EXEC-01..09`, `FR-PROB-08` | Phase 3 Done | Syed / Ibrahim | `runner/`, `worker/`, `backend/app/services/execution.py`, `docker-compose.yml`, `frontend/src/app/teacher/problems/[id]/page.tsx` | Isolated `runner` microservice (only service with `docker.sock`), 4 sandbox language Dockerfiles, Redis worker skeleton, 8-verdict mapper, `POST /verify-reference` gate + UI diagnostics. |
| **Timed Tests & Student Solve View** | `FR-SOLVE-01..07` | Phase 4 Done | Member A / B | `backend/app/models/assessment.py`, `backend/app/api/routes/tests.py`, `backend/app/api/routes/solve.py`, `frontend/src/app/tests/`, `frontend/src/app/teacher/tests/` | Server-clock countdown, access code/password join, autosave/auto-submit, run public+custom, 1-active submit lock, strict hidden test isolation. |
| **Integrity Monitoring** | `FR-INT-01..02` | Phase 4 Done | Member B | `backend/app/api/routes/solve.py`, `frontend/src/app/tests/[id]/page.tsx`, `frontend/src/app/teacher/tests/[id]/page.tsx` | Tab switch, focus loss, paste, fullscreen exit logging + student disclosure banner + teacher count display. |
| **AI Judge & Test Case Assistant** | `FR-AI-01..09` | Phase 5 Done | Member A / B | `backend/app/services/ai_service.py`, `backend/app/api/routes/problems.py`, `prompts/ai_judge_v1.md`, `prompts/ai_judge_v2.md`, `prompts/ai_test_assistant_v1.md` | Strict Pydantic JSON validation, retry+fallback to `unavailable`, prompt-injection delimiters, PII/hidden-test exclusion, `MockLLMProvider` in tests, reference-solution-derived expected outputs. |
| **Hybrid Scoring, Overrides & Analytics** | `FR-SCORE-01..08` | Phase 5 Done | Member A / B | `backend/app/services/scoring.py`, `backend/app/api/routes/tests.py`, `frontend/src/app/teacher/tests/[id]/page.tsx` | Partial/all-or-nothing, best/last + penalty, hybrid weights (`80/20`, `100/0`), disagreement flags, override, rejudge, release, standings, analytics, CSV export. |
| **Background Email & Mailpit** | `FR-EMAIL-01..04` | Phase 5 Done (6/6) | Member A / B | `backend/app/services/email.py`, `backend/app/models/email_log.py`, `docker-compose.yml` | All 6 email types wired (`invite`, `verify`, `reset`, `test assigned`, `submission received`, `results released`) with SMTP + `FakeEmailTransport`, retries, `EmailLog`, and Mailpit. |
| **Migrations & 2-Mode Seeder** | `DEVOPS-03..05` | Phase 6 Done | Member A / B | `backend/alembic/versions/0001..0003`, `backend/app/seed.py`, `backend/app/seed_data.py`, `backend/app/seed_data/ibrahim_problems.json` | Essentials + full demo seed (1 Admin, 2 Judges, 10 Students, 10 problems w/ 2 pub + 8 hid + 4 starter codes each, 1 ready test `DEMO2026`, 5 varied sample submissions + AI assessments + 1 integrity event); 100/100 ref-solution checks & idempotency verified. |
| **Automated Tests, ZAP & Load Sim** | `TEST-01..13` | Phase 7 Ready | Both | `backend/tests/*`, `scripts/simulate_load.py`, `frontend/e2e/*`, `docs/PHASE7_SECURITY_AND_SIMULATION_RUNBOOK.md`, `docs/TEST_CASES.md` | 33/33 backend tests pass (hidden-leak sweep, SQLi/XSS, server-clock timer, cap enforcement verified) + Playwright E2E scaffold; configurable VU sim script & ZAP runbook ready for live Docker run. |
| **CI/CD & Course Reports** | `DEVOPS-06..07`, `DELIV-*` | In Progress | Both | `.github/workflows/ci.yml`, `docs/AI_USAGE_LOG.md`, `docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md` | Base CI workflow created; AI CI step + vulnerability scans + Phase 7 evidence pending. |

---

## 4. Key Architecture & Environment Contracts

- **Database Schema Version:** `0003_phase4_5_tests_sub_ai` (`users`, `user_sessions`, `auth_tokens`, `platform_settings`, `audit_logs`, `email_logs`, `problems`, `problem_starter_codes`, `test_cases`, `tests`, `test_problems`, `test_enrollments`, `drafts`, `submissions`, `submission_test_results`, `ai_judge_assessments`, `integrity_events`)
- **API Base Prefix & Auth Scheme:** `/api/v1/auth/*`, `/api/v1/admin/*` (with dedicated `/api/v1/admin/login`), `/api/v1/problems/*` (staff + student-safe `/student/*` + `/ai-test-assistant/propose`), `/api/v1/tests/*`, `/api/v1/solve/*`, `/health`; HttpOnly `ocj_session` cookie + `ocj_csrf` / `X-CSRF-Token`
- **Environment Variables:** Defined in `.env.example` (`APP_ENV`, `DATABASE_URL`, `REDIS_URL`, `SESSION_SECRET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `SMTP_*`, `AI_*`, `RUNNER_URL`, `BACKEND_INTERNAL_URL`)
- **Prompt Versions Active:** `ai_judge_v1.0` (baseline), `ai_judge_v2.0` (draft in `prompts/ai_judge_v2.md`), `ai_test_assistant_v1.0`

---

## 5. Open Questions & Pending Team Confirmations

Before beginning Phase 0/1 implementation, both team members should confirm:
1. **Team Member Names & Roles:** **Assigned** — `Member A`: **Syed Hassan Tahir**; `Member B`: **Ibrahim Wasim** (see [TEAM_DIVISION.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/TEAM_DIVISION.md)).
2. **Backend/Frontend Stack (`ADR-001`):** **Confirmed** — Next.js 15 + FastAPI + PostgreSQL 16.
3. **Execution Engine (`ADR-003`):** Confirm Option A (custom hardened Docker runner microservice) vs. Option B (self-hosted Judge0/Piston).
4. **Supported Languages (`ADR-004`):** Confirm Python 3, C++17, Java 21, and JavaScript (Node.js) (minimum 3 with Python + ≥1 compiled).
5. **LLM Provider (`ADR-005`):** Confirm primary API provider for live demos (Gemini / OpenAI / Groq / local Ollama), while keeping `MockLLMProvider` for CI/tests.
6. **Optional AI Hints (`FR-AI-05`):** Confirm whether to include usage-limited student AI hints alongside the two mandatory AI features.

---

## 6. Known Issues & Technical Debt

| ID | Area | Severity | Description | Status |
| --- | --- | :---: | --- | --- |
| `DEBT-01` | Frontend Dependencies | High | `npm install` flagged `next@15.3.3` with security advisory CVE-2025-66478; upgrade to patched Next.js 15 release when convenient. | Open |
| `DEBT-02` | Local Runtime | Info | Full Docker Compose stack (`postgres`, `redis`, `mailpit`, `backend`, `frontend`) verified running and healthy via `.\start.ps1`. | Resolved |

---

## 7. Chronological Change Log

### `2027-01-01` (Entry #12) — Ibrahim Wasim (Member B) Independent Deliverables Merged
- **Summary:** Merged Ibrahim's independent work across Phases 2–6 per `TEAM_DIVISION.md`:
  - **Frontend UX & Error Pages:** Added XSS-safe pure-React `MarkdownViewer.tsx`; friendly `403` (`/forbidden`), `404` (`not-found.tsx`), and `500` (`error.tsx`, `global-error.tsx`) pages; Student Published Problem Catalog & Split-Pane Detail preview (`/student/problems`, `/student/problems/[id]`); upgraded Teacher Problem Editor (`MarkdownViewer`, inline test-case edit via `PATCH`, `FR-PROB-08` Publish Readiness Checklist, starter-code filled indicators, `/forbidden` redirect); upgraded Admin System Monitor with manual Refresh, timestamp, and colored health badges; updated `Navbar.tsx` and `dashboard/page.tsx` (retaining both `/student/problems` and `/tests`).
  - **Problem Bank 5/10 (`TEAM_DIVISION.md` §3.1):** Authored Ibrahim's 5 problems (#6–#10) in `backend/app/seed_data/ibrahim_problems.json` (total 52 cases: each `>=2` public & `>=8` hidden, 4 starter languages, Python & JS reference solutions) + `scripts/verify_ibrahim_problems.mjs` (**52/52 passed**).
  - **AI Prompts & Evaluation Fixtures:** Added `prompts/ai_judge_v2.md` (draft with dynamic delimiter nonce, language-fairness policy, complexity rubric) and `prompts/evaluation/ai_judge_samples.json` (9 mocked-AI / fairness / injection / invalid-JSON cases).
  - **Tests & Docs:** Expanded `backend/tests/test_comparator.py` and `backend/tests/test_csv_import_and_email.py`, added `backend/tests/test_ibrahim_problem_pack.py`, scaffolded Playwright E2E (`frontend/playwright.config.ts`, `frontend/e2e/auth-and-problems.spec.ts`), drafted Ibrahim's prose sections of `docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md`, and logged `Log #008` + `FAIL-05` in `docs/AI_USAGE_LOG.md`.

### `2026-12-31` (Entry #11) — Phase 7 Automated Security, Hidden-Leak Sweep & Simulation Tooling Complete
- **Summary:** Created `backend/tests/test_security_and_leaks.py` (full canary hidden-test leak crawl across all student-accessible endpoints, SQLi/XSS safety checks, server-clock timer calculation, and `max_submissions_per_problem` cap enforcement), `scripts/simulate_load.py` (configurable 10/50/100-VU load simulator with canary leak checks, concurrent judge polling, and JSON report output), and `docs/PHASE7_SECURITY_AND_SIMULATION_RUNBOOK.md` (exact commands for live Docker OWASP ZAP & 50-VU simulation).
- **Verification Results Observed:**
  - `py_compile scripts/simulate_load.py` and `ruff check app tests` clean (`All checks passed!`).
  - `pytest tests/test_security_and_leaks.py -vv`: **3/3 passed in 4.01s** (total verified suite: **33 tests**; 30/30 passed at **88.35%** coverage in Phase 6 + 3/3 new Phase 7 tests passing).
  - Live Docker OWASP ZAP (`TC-042`) and 50-VU benchmark (`TC-045`, `TC-046`) remain honestly marked `Not Run` pending Docker Desktop startup.
- **Next Step:** Begin Phase 8 (CI/CD hardening with vulnerability scans & AI PR/review step, final Responsible AI & Security Report, and live demo script).

### `2026-12-31` (Entry #10) — Phase 6 Implemented & Verified (10-Problem Demo Seeder, 6-Email Tests & Error Pages)
- **Summary:** Created `backend/app/seed_data.py` with 10 curated coding problems covering all 4 comparison modes (`ignore_trailing_whitespace`, `exact`, `token`, `float_tolerance`), 4 starter codes (`python`, `cpp`, `java`, `javascript`), 2 public + 8 hidden test cases each (100 cases total), and verified Python reference solutions. Extended `backend/app/seed.py` to seed the 10 problems, 1 ready-to-use timed test (`DEMO2026` with all 10 students enrolled), and 5 varied sample submissions (`Accepted`, `Wrong Answer`, flagged hard-coded `Accepted`, `Time Limit Exceeded`, `Compilation Error`) with `SubmissionTestResult`, `AIJudgeAssessment`, and `IntegrityEvent` rows—strictly idempotent. Added friendly Next.js error pages (`not-found.tsx`, `error.tsx`, `global-error.tsx`) and full backend tests (`test_seeder.py` executing all 100 reference test cases + `test_email_templates.py` testing all 6 email types and failure retries).
- **Verification Results Observed:**
  - Backend: `ruff check app tests` (`All checks passed!`); `pytest --cov=app --cov-fail-under=70` **30/30 passed** with **88.35% line coverage** (`seed.py` 89%, `seed_data.py` 100%, `email.py` 85%).
  - Frontend: `npx tsc --noEmit`, `npm run lint` (`0` warnings/errors), and `npm run build` passed across all 16 routes.
- **Next Step:** Begin Phase 7 (Comprehensive Testing, Hidden-Test Leak Sweep, Playwright E2E, OWASP ZAP Baseline Scan & Configurable 10/50/100-VU Load Simulation).

### `2026-12-31` (Entry #9) — Phase 4 & Phase 5 Implemented & Verified (Timed Tests, Solve View, AI Judge, Hybrid Scoring & 6/6 Emails)
- **Summary:** Implemented Phase 4 & Phase 5 end-to-end: ORM models (`Test`, `TestProblem`, `TestEnrollment`, `Draft`, `Submission`, `SubmissionTestResult`, `AIJudgeAssessment`, `IntegrityEvent`), Alembic migration `0003_phase4_5_tests_sub_ai`, hybrid scoring & disagreement detector (`scoring.py`), AI Judge & Test Case Assistant (`ai_service.py` with `MockLLMProvider`, strict Pydantic validation, retry+fallback, prompt-injection delimiters, PII/hidden-test exclusion, reference-solution-derived expected outputs), all remaining email helpers (`test assigned`, `submission received`, `results released`), `/api/v1/tests/*` & `/api/v1/solve/*` routes, `POST /api/v1/problems/{id}/ai-test-assistant/propose`, and Next.js Teacher Tests & Student Solve View UI (`/teacher/tests`, `/teacher/tests/[id]`, `/tests`, `/tests/[id]`).
- **Verification Results Observed:**
  - Backend: `ruff check app tests` (`All checks passed!`); `pytest --cov=app --cov-fail-under=70` **27/27 passed** with **87.98% line coverage** (`ai_service.py` 96%, `scoring.py` 86%, `solve.py` 80%, `tests.py` 82%, `assessment.py` schema 100%, `assessment.py` model 99%).
  - Migration: `alembic upgrade head` verified cleanly from empty SQLite DB (`0001 -> 0002 -> 0003`).
  - Frontend: `npx tsc --noEmit`, `npm run lint` (`0` warnings/errors), and `npm run build` passed across all 16 routes.
- **Next Step:** Begin Phase 6 (Full Idempotent Demo Seeder with 10+ problems/tests/reference solutions, AI Test Assistant UI polish, and Email worker polish).

### `2026-12-27` (Entry #8) — Phase 3 Implemented & Verified (Sandboxed Runner, Worker & Publish Gate)
- **Summary:** Created prebuilt sandbox Dockerfiles (`runner/images/{python,cpp,java,node}`), isolated `runner` microservice enforcing `--network=none`, `--read-only`, `--cap-drop=ALL`, `--security-opt=no-new-privileges:true`, `--user 65534:65534`, `--pids-limit`, `--memory`, `--memory-swap`, `--cpus`, and bounded `tmpfs`/output caps, Redis `worker` skeleton, backend 8-verdict mapper + `RunnerClient`, `POST /api/v1/problems/{id}/verify-reference` (`FR-PROB-08`) + Teacher UI Verify button, and wired `runner` + `worker` into `docker-compose.yml` (with ONLY `runner` mounting `docker.sock`).
- **Verification Results Observed:**
  - Backend: `ruff check app tests` passed; `pytest` **23/23 passed** with **87.81% line coverage** (`execution.py` 78%, `problems.py` 91%).
  - Hardening & Isolation Test: Verified all mandatory sandbox flags in `runner/app/sandbox.py` and exactly one `docker.sock` mount in `docker-compose.yml` (on `runner` only).
- **Bug Caught During Build:** Initial `edit_file` targeting `volumes:` in `docker-compose.yml` matched `db`/`redis` volumes blocks too; caught immediately from edit output count and replaced cleanly with full valid Compose file (`FAIL-04` candidate noted in `docs/AI_USAGE_LOG.md`).
- **Next Step:** Begin Phase 4 (Timed Tests, Split-Pane Monaco Solve View, Server-Clock Timer, Autosave/Auto-Submit & Integrity Monitoring).

### `2026-12-27` (Entry #7) — Phase 2 Implemented & Verified (Problem Bank, Test Cases, 4 Comparison Modes & Bulk Upload)
- **Summary:** Implemented Phase 2 backend (`Problem`, `ProblemStarterCode`, `TestCase`, Alembic `0002_phase2_problems_and_tests`, 4-mode output comparator, safe JSON/CSV/ZIP bulk uploader with zip-slip/zip-bomb guards, clone/archive/publish readiness gate, strict student DTO isolation) and Next.js Teacher Problem Bank UI (`/teacher/problems` and `/teacher/problems/[id]`).
- **Verification Results Observed:**
  - Backend: `ruff check app tests` passed; `pytest` **19/19 passed** with **88.10% line coverage** (comparator `98%`, problem schemas `94%`, problem routes `89%`).
  - Migration: `alembic upgrade head` verified cleanly from empty DB through `0002_phase2_problems_and_tests`.
  - Frontend: `npx tsc --noEmit`, `npm run lint` (`0` warnings/errors), and `npm run build` passed across all 13 routes.
- **Bug Caught & Fixed:** SQLAlchemy identity-map caching with `expire_on_commit=False` returned stale `starter_codes` after `PATCH` inside the same session; fixed with `.execution_options(populate_existing=True)` in `get_problem_staff` (`FAIL-03` in `docs/AI_USAGE_LOG.md`).
- **Next Step:** Begin Phase 3 (Isolated Sandboxed Runner, prebuilt Python/C++/Java/JS images, worker queue, and `FR-PROB-08` reference-solution publish gate).

### `2026-12-18` (Entry #6) — Formalized 2-Member Work Division (`TEAM_DIVISION.md`)
- **Summary:** Assigned Member A (**Syed Hassan Tahir**) and Member B (**Ibrahim Wasim**) across Phases 0–8, the 10-problem demo dataset, mandatory course reports, PR reviews, and live evaluation segments in `TEAM_DIVISION.md`.
- **Files Created/Updated:** `TEAM_DIVISION.md`, `MEMORY.md`, `ROADMAP.md`, `README.md`.

### `2026-12-18` (Entry #5) — Full Docker Compose Stack Verified Live (`db`, `redis`, `mailpit`, `backend`, `frontend`)
- **Summary:** Fixed two real Docker Compose issues surfaced during live `.\start.ps1` verification (`FAIL-02` in `docs/AI_USAGE_LOG.md`): removed unresolvable Phase 3 `runner` DNS lookup delay from `backend` healthcheck (`RUNNER_URL: ""` + `httpx.Timeout(1.0, connect=0.5)` + `10s` healthcheck timeout) and derived `backend` `DATABASE_URL` directly from `POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_DB`.
- **Verified Live:** All 5 Docker containers (`db`, `redis`, `mailpit`, `backend`, `frontend`) reported `healthy`, Alembic migrated PostgreSQL 16 (`0001_phase1_core_tables`), essentials seed succeeded, and `:3000`, `:8000/health`, and `:8025` (Mailpit) all responded `OK=True`.

### `2026-12-18` (Entry #4) — Added One-Line PowerShell Launcher (`start.ps1`)
- **Summary:** Created `start.ps1` supporting single-command startup (`.\start.ps1`, `-Demo`, `-Local`, `-Stop`) that auto-launches Docker Desktop + `docker compose up --build -d` + migrations + seeder, with automatic fallback to local FastAPI + Next.js dev servers if Docker Engine cannot start.
- **Files Created/Updated:** `start.ps1`, `.gitignore`, `README.md`, `MEMORY.md`.

### `2026-12-18` (Entry #3) — Phase 0 & Phase 1 Implemented & Verified (Next.js + FastAPI + PostgreSQL)
- **Summary:** Updated governance docs (`DECISIONS.md`, `docs/ARCHITECTURE.md`, `README.md`, `ROADMAP.md`) to lock in Next.js + FastAPI + PostgreSQL, scaffolded Phase 0 (`docker-compose.yml`, `.env.example`, `.gitignore`, `.github/workflows/ci.yml`), and built Phase 1 backend & frontend.
- **Verification Results Observed:**
  - Backend: `ruff check app tests` passed; `pytest` **11/11 passed** with **88.48% coverage** (exceeding `≥70%` gate).
  - Migrations & Seeder: `alembic upgrade head` (`0001_phase1_core_tables`) and `python -m app.seed --mode essentials` verified fail-closed without `ADMIN_PASSWORD` and idempotent across repeated runs on temp SQLite DB.
  - Frontend: `npx tsc --noEmit`, `npm run lint`, and `npm run build` passed across all 10 app pages.
- **Bug Caught & Fixed:** `email-validator` rejected `@ocj.local` (`.local` reserved domain) with HTTP 422; migrated defaults/tests/seeders to `@ocj.example.com` and logged as `FAIL-01` in `docs/AI_USAGE_LOG.md`.
- **Next Step:** Begin Phase 2 (Problem Bank, Public/Hidden Test Cases, 4 Output Comparison Modes, and Bulk Upload).

### `2026-12-18` (Entry #2) — Related Project Docs, Technical Architecture, Prompts & Course Templates Created
- **Summary:** Created the full suite of supporting project, engineering, prompt, and mandatory course deliverable Markdown documents aligned with `PRD.md` and `DECISIONS.md`.
- **Files Created:**
  - `README.md`, `CONTRIBUTING.md`, `AGENTS.md`
  - `docs/ARCHITECTURE.md` (Mermaid container topology + submission/judging sequence + 15-table DB blueprint + API map + sandbox spec)
  - `prompts/ai_judge_v1.md`, `prompts/ai_test_assistant_v1.md`
  - `docs/AI_USAGE_LOG.md`, `docs/TEST_CASES.md` (`TC-001`..`TC-048`), `docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md`
- **Next Step:** Confirm pending ADRs in `DECISIONS.md` (Section 5 of `MEMORY.md`) and initialize Phase 0 (`docker-compose.yml`, `.env.example`, `backend/`, `frontend/`, CI workflow).

### `2026-12-18` (Entry #1) — Initial Project Extraction & Governance Setup
- **Summary:** Extracted all project rules, roles, functional/non-functional requirements, DevOps/seeding rules, testing gates, AI usage logging rules, and report deliverables from the PBL specification.
- **Files Created:**
  - `PRD.md` — Structured requirements catalog (`RULE-*`, `ROLE-*`, `FR-*`, `NFR-*`, `DEVOPS-*`, `TEST-*`, `DELIV-*`).
  - `ROADMAP.md` — 8-phase build plan with 2-person parallel task breakdown and risk register.
  - `MEMORY.md` — Living project state, module tracker, open confirmations, and change log.
  - `DECISIONS.md` — Initial AI-proposed Architecture Decision Records (`ADR-001`..`ADR-009`).
- **Next Step:** Team reviews `DECISIONS.md` and resolves Section 5 open confirmations, then starts Phase 0 scaffolding.
