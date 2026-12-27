# Project Roadmap — Online Code Judge Platform

**Related Documents:** [PRD.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/PRD.md) | [MEMORY.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/MEMORY.md) | [DECISIONS.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/DECISIONS.md)

---

## 1. Team Collaboration & Git Workflow

- **Team Structure (`RULE-01`):** Exactly **2 members** (**Member A — Syed Hassan Tahir**: Backend / Infrastructure / Execution Engine / Security; **Member B — Ibrahim Wasim**: Frontend / Teacher & Student UX / AI Integration / E2E & Docs), with cross-reviews on every pull request. See [TEAM_DIVISION.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/TEAM_DIVISION.md) for the complete 50/50 split.
- **Branching & PR Policy (`RULE-07`):**
  - `main` is always deployable and protected (CI must pass before merge).
  - Work happens on short-lived branches: `feat/<module>`, `fix/<issue>`, `docs/<topic>`, `test/<suite>`.
  - Every PR requires review + approval from the other team member.
- **Continuous Documentation:**
  - Update [MEMORY.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/MEMORY.md) at the end of every phase or significant change.
  - Record architectural/AI-driven choices in [DECISIONS.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/DECISIONS.md).
  - Log every meaningful AI coding/prompting session in `docs/AI_USAGE_LOG.md` as you build (`RULE-08`), including real bugs caught in AI output.

---

## 2. Phase Overview

```
Phase 0 (Setup & Governance)
   ├──> Phase 1 (Auth, RBAC, Admin & Audit)
   │       └──> Phase 2 (Problem Bank & Test Cases)
   │               └──> Phase 3 (Sandboxed Runner & Worker Pipeline)
   │                       ├──> Phase 4 (Timed Tests & Student Solve View)
   │                       └──> Phase 5 (AI Judge, AI Assistant & Hybrid Scoring)
   │                               └──> Phase 6 (Demo Seeding, Email & UI Polish)
   │                                       └──> Phase 7 (Full Testing, ZAP & Load Simulation)
   │                                               └──> Phase 8 (CI/CD Hardening & Final Deliverables)
```

---

## 3. Detailed Phase Breakdown

### Phase 0: Project Setup, Governance & Architecture Alignment
- **Goal:** Finalize technology choices (**Confirmed: Next.js + FastAPI + PostgreSQL**), scaffold the repository, establish the single-command Docker Compose skeleton, and configure linting/CI from day one.
- **Requirements Covered:** `RULE-01`..`RULE-09`, `DEVOPS-01`, `DEVOPS-02`, `NFR-REL-01`
- **Parallel Split:**
  - **Member A:** Confirm `ADR-001`..`ADR-002` (FastAPI + PostgreSQL + Redis), create `backend/` skeleton, multi-stage non-root `Dockerfile`, base `docker-compose.yml` (`frontend`, `backend`, `db`, `redis`, `mailpit`), `.env.example`, and `/health` endpoint.
  - **Member B:** Scaffold `frontend/` (Next.js App Router + TypeScript + Tailwind) + multi-stage non-root `Dockerfile`, set up `.github/workflows/ci.yml` and `docs/AI_USAGE_LOG.md`.
- **Deliverables:** Repository structure, working `docker compose up` skeleton, `.env.example`, CI lint check passing on PR.
- **Exit Gate:** Both members merge initial PRs via review; `docker compose up` starts DB, Redis, Mailpit, and `/health` responds `200 OK`.

---

### Phase 1: Core Infrastructure, Auth, RBAC & Admin Panel
- **Goal:** Implement secure authentication, strict server-side RBAC, Admin workflows, audit logging, and database migration + essentials seeding.
- **Requirements Covered:** `FR-AUTH-01`..`05`, `ROLE-ADMIN`, `FR-EMAIL-01`..`03` (base mailer), `DEVOPS-03`, `DEVOPS-04`, `NFR-SEC-01`, `NFR-SEC-02`, `NFR-REL-02`
- **Parallel Split:**
  - **Member A:** DB schema & Alembic migrations (`User`, `PlatformSettings`, `AuditLog`, `EmailLog`), Argon2id auth, secure session/CSRF middleware, login lockout/rate limiter, RBAC guards, CSV student bulk importer, essentials seeder, structured logging & security headers.
  - **Member B:** Separate `/admin/login` page, standard login/register/verify/forgot-reset pages, Admin dashboard (user CRUD, CSV import UI, platform settings form, AuditLog viewer, system health panel).
- **Deliverables:** Auth endpoints + UI, Admin portal, migration command, essentials-only idempotent seeder, unit & RBAC integration tests.
- **Exit Gate:** Admin logs in only via Admin login; student/teacher cannot reach any Admin API (`403`); failed login lockout triggers; essentials seed refuses to run in production without `ADMIN_PASSWORD`.

---

### Phase 2: Problem Bank, Test Cases & Question Management
- **Goal:** Enable Teachers/Judges to author reusable coding problems, starter code, and public/hidden test cases with strict server-side isolation.
- **Requirements Covered:** `FR-PROB-01`..`07`, `FR-PROB-09`, `FR-PROB-10`, `ROLE-TEACHER` (problem authoring)
- **Parallel Split:**
  - **Member A:** `Problem`, `ProblemStarterCode`, `TestCase` models & migrations; CRUD APIs enforcing Admin global time/memory caps; 4 output comparison modes (`exact`, `ignore_trailing_ws`, `token`, `float_tolerance`); bulk test uploader (ZIP/JSON/CSV); strict DTO isolation preventing hidden test serialization to student schemas.
  - **Member B:** Teacher Question Bank UI (Markdown statement editor + preview, starter-code tabs per language, public/hidden test manager, bulk upload modal, comparison mode & weight controls).
- **Deliverables:** Problem & Test Case APIs + Teacher Problem Editor, unit tests for all 4 comparison modes, initial hidden-test isolation checks.
- **Exit Gate:** Teacher creates draft problems with ≥2 public and ≥8 hidden test cases; all 4 comparison modes pass edge-case unit tests; student endpoints never serialize hidden cases.

---

### Phase 3: Sandboxed Code Execution Engine & Worker Pipeline
- **Goal:** Build the self-hosted, hardened execution engine and durable worker queue, and wire the mandatory reference-solution publish gate.
- **Requirements Covered:** `FR-EXEC-01`..`09`, `FR-PROB-08`, `DEVOPS-02`, `TEST-04`, `TEST-05`
- **Parallel Split:**
  - **Member A:** Prebuilt language images (`python`, `cpp`, `java`, `node`), isolated `runner` microservice (no Docker socket in `web`), container hardening (`--network=none`, non-root, `--read-only`, bounded `tmpfs`, CPU/memory/PID/output/wall/compile limits, `--cap-drop=ALL`), external `stdout` comparison, worker queue with retries (`Internal Error`) & stuck-job recovery.
  - **Member B:** Wire `FR-PROB-08` reference-solution verification gate before problem publishing, Admin queue/worker/runner monitoring API & UI integration, comprehensive language × verdict matrix test suite (`TEST-04`) and 8-vector malicious submission test suite (`TEST-05`).
- **Deliverables:** Hardened `runner` + `worker` services in `docker-compose.yml`, publish gate, passing language matrix and malicious containment tests.
- **Exit Gate:** All 4 languages produce all applicable verdicts (`AC`, `WA`, `CE`, `RE`, `TLE`, `MLE`, `OLE`); all 8 malicious attacks (fork bomb, memory bomb, network, host FS/env read, disk fill, infinite loop, huge output, test-case discovery) are contained without affecting other jobs; reference solution gate blocks bad test cases.

---

### Phase 4: Timed Tests, Student Solve View & Live Judging
- **Goal:** Deliver the complete student test-taking experience and teacher test management, including autosave, auto-submit, rate limits, and integrity monitoring.
- **Requirements Covered:** `FR-SOLVE-01`..`07`, `FR-INT-01`, `FR-INT-02`, `ROLE-TEACHER` (test setup & draft inspection), `ROLE-STUDENT`, `NFR-UX-01`
- **Parallel Split:**
  - **Member A:** `Test`, `TestProblem`, `TestEnrollment`, `Draft`, `Submission`, `SubmissionTestResult`, `IntegrityEvent` models & APIs; server-clock timer authority; Redis rate limits (runs/min, submissions/problem, 1 active submission/student/problem); auto-submit expiry worker/handler; WebSocket/SSE live submission status; Teacher unsubmitted draft inspector.
  - **Member B:** Teacher Test Creator UI (window, duration, access code/password, problem selection, scoring/penalty settings, student assignment); Student Test Lobby & Split-Pane Solve View (Monaco editor, language switcher + starter code, problem status list, live server countdown, Run on public/custom input, Submit with live status, autosave restore, integrity notice + event tracking).
- **Deliverables:** End-to-end test creation → student solve → live verdict pipeline.
- **Exit Gate:** Student joins via access code, runs public/custom tests, submits against hidden tests without seeing hidden inputs/outputs, reloads with autosave intact, auto-submits at time expiry; Teacher views unsubmitted drafts and integrity logs.

---

### Phase 5: AI Judge, AI Test Case Assistant & Hybrid Scoring
- **Goal:** Integrate the in-product AI Judge, AI Test Case Assistant, hybrid scoring engine, teacher overrides/analytics, and prompt-injection defenses.
- **Requirements Covered:** `FR-AI-01`..`09`, `FR-SCORE-01`..`08`, `TEST-06`
- **Parallel Split:**
  - **Member A:** Provider-agnostic LLM adapter + deterministic `MockLLMProvider`; versioned CLEAR/few-shot prompt templates (`prompts/`); strict Pydantic validator + bounded retry + `unavailable` fallback; hybrid score calculator (partial/all-or-nothing, best/last, penalties, execution/AI weights, disagreement flagger); Teacher override/rejudge/release/standings/analytics/CSV export APIs; AI Test Case Assistant executing generated inputs against reference solution.
  - **Member B:** Teacher Submission Review UI (execution breakdown, AI Judge assessment card, disagreement alerts, mark override & feedback editor, batch rejudge, release/standings toggles, analytics charts, CSV export); AI Test Case Assistant review-and-approve modal; optional AI Hints UI (if enabled); Student released-results & standings view.
- **Deliverables:** Versioned prompts, AI Judge worker integration, Teacher grading & analytics UI, mocked AI + prompt-injection test suite (`TEST-06`).
- **Exit Gate:** AI Judge never receives hidden tests or student PII; prompt injection inside student code is resisted; AI outage degrades gracefully to test-case-only scoring + manual flag; AI Test Case Assistant derives expected outputs strictly from the reference solution.

---

### Phase 6: Complete Seeding, Email Workflows & UI Polish
- **Goal:** Complete all 6 background email flows with Mailpit, build the rich 10-problem demo dataset, and polish UI/UX and error pages.
- **Requirements Covered:** `FR-EMAIL-01`..`04`, `DEVOPS-04`, `DEVOPS-05`, `TEST-07`, `TEST-11`, `NFR-REL-02`
- **Parallel Split:**
  - **Member A:** Background email worker with exponential retries + `EmailLog` across all 6 templates; complete idempotent demo seeder (`≥2` judges, `≥10` students, `≥10` varied coding problems each with `≥2` public & `≥8` hidden tests + starter codes in all 4 languages + verified reference solutions, `≥1` ready-to-use test, varied sample submissions).
  - **Member B:** Friendly 403/404/500 error pages, responsive laptop layout audit across all roles, Mailpit verification of all 6 emails, fake-transport email unit/integration tests (`TEST-07`), and seed verification test (`TEST-11`).
- **Deliverables:** Full demo seed command, 6 tested email flows, Mailpit integration, polished responsive UI.
- **Exit Gate:** Fresh `docker compose up` + migrations + demo seed populates all required accounts, 10 passing problems, and sample submissions; re-running seed creates zero duplicates.

---

### Phase 7: Comprehensive Testing, Security Audit & Load Simulation
- **Goal:** Prove correctness, security, zero hidden-data leaks, ≥70% backend coverage, and <10s median verdict latency under 50 concurrent users.
- **Requirements Covered:** `TEST-01`..`TEST-13`, `NFR-SEC-01`, `NFR-PERF-01`
- **Parallel Split:**
  - **Member A:** Automated Hidden Test Case Leak test (`TEST-03`), configurable Load Simulation script (`10`/`50`/`100` virtual users with assertions + container CPU/memory metrics + report generation, `TEST-10`), OWASP ZAP baseline scan + remediation (`TEST-09`), coverage audit (`≥70%` backend, `TEST-12`).
  - **Member B:** Playwright full E2E suite (`TEST-08`), security tests for XSS/SQLi/RBAC/rate limiting, and compile `docs/TEST_CASES.md` (`TEST-13`) marking AI-generated cases and human corrections.
- **Deliverables:** Passing full test matrix, ZAP report + fixes, 50-user simulation report (<10s median), `docs/TEST_CASES.md`.
- **Exit Gate:** Zero hidden test leaks; ≥70% backend line coverage; 50-user simulation meets `<10s` median verdict with zero lost/duplicate submissions; ZAP high/medium issues resolved or documented.

---

### Phase 8: CI/CD Hardening, AI Pipeline Step & Final Deliverables
- **Goal:** Finalize GitHub Actions CI/CD, complete mandatory course documentation, and rehearse the live demonstration.
- **Requirements Covered:** `DEVOPS-06`, `DEVOPS-07`, `DELIV-01`..`08`
- **Parallel Split:**
  - **Member A:** Finalize CI pipeline (lint, unit/integration/leak/seed/small-sim tests, `≥70%` coverage gate, dependency + Trivy image scan, Docker build, main-only publish, AI CI step such as AI PR review/build-failure summary), write Sandbox Threat Model & Security Audit sections of report, finalize `README.md`.
  - **Member B:** Finalize `docs/AI_USAGE_LOG.md` (`≥5` real AI failures/fixes, `≥2` AI tools comparison, prompt evolution across versions), write Fairness/Reliability/Transparency/Privacy/Integrity sections of `docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md` (3–5 pages) with attached ZAP & simulation reports, prepare live demo script.
- **Deliverables:** Green CI pipeline run on `main`, complete `README.md`, `docs/AI_USAGE_LOG.md`, `docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md`, rehearsed live demo.
- **Exit Gate:** Fresh clone on a clean machine boots via `docker compose up` + documented migrate/seed commands; malicious submission containment demo verified live.

---

## 4. Risk Register & Mitigations

| Risk | Severity | Mitigation Strategy |
| --- | :---: | --- |
| **Container / Docker Socket Escape** | Critical | Web app never mounts `/var/run/docker.sock`. Dedicated minimal `runner` service enforces `--network=none`, `--read-only`, `--cap-drop=ALL`, non-root UID, PID/mem/CPU limits, and kills/removes containers immediately. Document rootless/gVisor options. |
| **Hidden Test Case Leakage** | Critical | Strict server-only query projections; separate Pydantic student DTOs that omit `input_data`/`expected_output` when `is_public=false`; automated leak test crawling every student route & error message (`TEST-03`). |
| **50-User Concurrency Bottleneck (<10s SLA)** | High | Prebuilt language images (no runtime `apt`/`pip`), configurable worker concurrency, fast container startup/reuse hygiene, Stop-on-First-Fail option, and early 50-VU simulation benchmarking in Phase 7. |
| **AI Provider Outage / Bad JSON / Prompt Injection** | High | Versioned CLEAR prompts with delimiter isolation, strict schema validation + bounded retries, automatic `unavailable` fallback preserving execution score + manual review flag, and mocked injection tests (`TEST-06`). |
| **Queue Loss or Stuck Jobs on Restart** | Medium | Persistent submission records in PostgreSQL + Redis AOF/visibility timeouts + startup recovery sweep for stale `running` jobs. |
| **Single-Member Commit Skew** | Medium | Enforce branch + PR workflow from Phase 0 with balanced Phase 1–8 ownership splits. |
