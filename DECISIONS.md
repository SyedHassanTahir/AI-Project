# Architecture & AI Decision Log (DECISIONS.md)

**Related Documents:** [PRD.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/PRD.md) | [ROADMAP.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/ROADMAP.md) | [MEMORY.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/MEMORY.md)

---

## 1. Decision Logging Protocol

Every significant architectural, security, AI-design, or tooling decision made by an **AI Agent** or **Team Member** must be recorded here as an Architecture Decision Record (`ADR-XXX`).

- **Statuses:**
  - `Proposed (AI Agent — Pending Team Confirmation)`: Suggested by the AI planning assistant during initial design; must be reviewed and either `Accepted`, `Superseded`, or `Rejected` by the 2-student team.
  - `Accepted`: Agreed upon by the team and actively implemented.
  - `Superseded`: Replaced by a newer ADR (reference the new ADR ID).
  - `Rejected`: Evaluated and intentionally not chosen.
- **Required ADR Fields:** Date, Author/Decider, Status, Context, Decision, Alternatives Considered, Consequences & Trade-offs, Verification / Revisit Trigger.

---

## 2. Decision Summary Index

| ID | Title | Status | Date | Author |
| --- | --- | --- | --- | --- |
| [ADR-001](#adr-001-primary-application-stack-nextjs--fastapi--postgresql) | Primary Application Stack (Next.js + FastAPI + PostgreSQL) | **Accepted** | 2026-12-18 | Team + AI Agent |
| [ADR-002](#adr-002-persistence-job-queue--real-time-updates) | Persistence, Job Queue & Real-Time Updates | **Accepted** | 2026-12-18 | Team + AI Agent |
| [ADR-003](#adr-003-self-hosted-execution-engine--sandbox-isolation) | Self-Hosted Execution Engine & Sandbox Isolation (Option A) | Proposed (AI Agent) | 2026-12-18 | AI Agent |
| [ADR-004](#adr-004-supported-programming-languages) | Supported Programming Languages | Proposed (AI Agent) | 2026-12-18 | AI Agent |
| [ADR-005](#adr-005-ai-judge--test-case-assistant-architecture) | AI Judge & Test Case Assistant Architecture | Proposed (AI Agent) | 2026-12-18 | AI Agent |
| [ADR-006](#adr-006-security-authentication--hidden-test-isolation) | Security, Authentication & Hidden Test Isolation | **Accepted** | 2026-12-18 | Team + AI Agent |
| [ADR-007](#adr-007-background-email-delivery--mail-catcher) | Background Email Delivery & Mail Catcher | **Accepted** | 2026-12-18 | Team + AI Agent |
| [ADR-008](#adr-008-testing-load-simulation--cicd-pipeline) | Testing, Load Simulation & CI/CD Pipeline | Proposed (AI Agent) | 2026-12-18 | AI Agent |
| [ADR-009](#adr-009-project-documentation--ai-governance-layout) | Project Documentation & AI Governance Layout | **Accepted** | 2026-12-18 | AI Agent |

---

## 3. Architecture Decision Records

### ADR-001: Primary Application Stack (Next.js + FastAPI + PostgreSQL)
- **Date:** 2026-12-18
- **Author / Decider:** Team (Confirmed) + AI Agent
- **Status:** **Accepted**
- **Context:** `RULE-02` allows any web stack with SSR or SPA, and `RULE-03` recommends PostgreSQL. The team confirmed **Next.js + FastAPI + PostgreSQL** as the stack. We need strong typed schema validation (Pydantic DTOs for strict hidden-test isolation and AI Judge JSON), high async concurrency, straightforward `≥70%` test coverage, clean App Router SSR/client routing, and an IDE-grade split-pane solve view (`FR-SOLVE-01`).
- **Decision:** Use **Next.js 15 (App Router, TypeScript, Tailwind CSS, standalone Docker output + `@monaco-editor/react` in Phase 4)** for the `frontend` service, **Python 3.12+/3.13 + FastAPI + SQLAlchemy 2.0 + Alembic + Pydantic v2** for the `backend` API and workers, and **PostgreSQL 16** for persistence. Next.js proxies `/api/*` and `/health` internally to `backend:8000` so browser sessions use same-origin HttpOnly cookies cleanly without CORS cookie issues.
- **Alternatives Considered:**
  1. *Vite + React SPA + FastAPI*: simpler static build, but Next.js App Router was explicitly selected by the team and provides clean route organization and internal server proxy rewrites.
  2. *Node.js (NestJS/Express) + Prisma*: rejected per team preference for Python/FastAPI backend.
- **Consequences & Trade-offs:**
  - *Pros:* Team-preferred stack; strict Pydantic DTO boundaries against hidden-test leaks; clean `pytest --cov` reporting; standalone Next.js production container (`output: "standalone"`).
  - *Cons:* Two build ecosystems (Python + Node) in CI and Dockerfiles.
- **Verification / Revisit Trigger:** Implemented in Phase 0 and Phase 1 (`backend/`, `frontend/`, `docker-compose.yml`).

---

### ADR-002: Persistence, Job Queue & Real-Time Updates
- **Date:** 2026-12-18
- **Author / Decider:** Team (Confirmed) + AI Agent
- **Status:** **Accepted**
- **Context:** `RULE-03` recommends PostgreSQL. `FR-EXEC-08` requires background workers with configurable concurrency, internal-error retries, stuck-job recovery, and zero lost submissions across restarts. `FR-SOLVE-05` and `FR-SOLVE-07` need live status updates and rate limiting.
- **Decision:** Use **PostgreSQL 16** (with a named Docker volume) as the source of truth for all entities, and **Redis 7** for the async worker queue (ARQ or Celery), distributed rate limiting (`runs/min`, `login lockouts`, `1 active submission per student/problem`), and WebSocket/SSE status notifications.
- **Alternatives Considered:**
  1. *PostgreSQL-only `SELECT FOR UPDATE SKIP LOCKED` queue*: fewer services, but lacks native fast rate-limiting counters and pub/sub for live status updates.
- **Consequences & Trade-offs:**
  - *Pros:* Sub-millisecond rate limiting, clean worker scaling, easy stuck-job recovery combined with DB state reconciliation.
  - *Cons:* Adds one extra lightweight container (`redis`) to `docker-compose.yml`.
- **Verification / Revisit Trigger:** Verify restart durability and stuck-job recovery in Phase 3.

---

### ADR-003: Self-Hosted Execution Engine & Sandbox Isolation (Option A)
- **Date:** 2026-12-18
- **Author / Decider:** AI Agent
- **Status:** Proposed (AI Agent — Pending Team Confirmation)
- **Context:** `RULE-05` forbids external execution APIs. `RULE-06` prefers **Option A (custom sandboxed runner)** over Option B (Judge0/Piston). `FR-EXEC-05..07` mandate per-run disposable containers, no network, non-root, read-only root FS + tiny writable temp space, dropped capabilities, strict CPU/memory/PID/output/wall/compile limits, **no Docker socket in the `web` container**, and hidden test cases never placed inside the sandbox.
- **Decision:** Implement **Option A** as a **separate minimal `runner` microservice** on an internal Docker network:
  1. `web` enqueues jobs and **never** mounts `/var/run/docker.sock`.
  2. `worker` sends code + test input batch to `runner` over internal HTTP/RPC.
  3. `runner` spawns a fresh disposable container from prebuilt language images with: `--network=none`, `--read-only`, bounded `--tmpfs /work:rw,noexec,nosuid,size=64m` (or compiler-only scratch), `--user 65534:65534`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--pids-limit`, `--memory`, `--memory-swap`, `--cpus`, and hard wall-timeout kill + `docker rm -f` cleanup.
  4. Test `input_data` is streamed via `stdin` (or mounted read-only single-case pipe without expected output); `expected_output` never leaves the `worker`/`web` boundary; comparison happens outside the sandbox.
  5. Document Docker-socket risk on `runner` and harden with a Docker socket proxy (limiting allowed Docker API endpoints) or rootless/gVisor guidance in the threat model.
- **Alternatives Considered:**
  1. *Option B (Self-hosted Judge0 / Piston)*: faster initial setup, but heavier compose footprint, less fine-grained control over custom limits/telemetry, and `RULE-06` explicitly marks Option A as preferred.
- **Consequences & Trade-offs:**
  - *Pros:* Full control over all 8 verdicts, resource metrics, and security hardening; directly demonstrates sandbox engineering in the Security Report and Live Demo.
  - *Cons:* Requires careful testing against all 8 malicious attack vectors (`TEST-05`).
- **Verification / Revisit Trigger:** Revisit if `runner` performance under 50 concurrent users cannot stay below the `<10s` median verdict SLA; optimize container pooling/pre-warming if needed without violating fresh-disposable isolation.

---

### ADR-004: Supported Programming Languages
- **Date:** 2026-12-18
- **Author / Decider:** AI Agent
- **Status:** Proposed (AI Agent — Pending Team Confirmation)
- **Context:** `FR-EXEC-01` requires at least 3 languages from `{C, C++, Java, JavaScript, Python}`, with Python and at least one compiled language mandatory.
- **Decision:** Support **4 languages**: **Python 3** (interpreted), **C++17** (compiled, `g++`), **Java 21** (compiled + JVM, `javac`/`java`), and **JavaScript** (Node.js LTS). Maintain prebuilt minimal Docker images for each.
- **Alternatives Considered:** Adding C as a 5th language (easy to add later alongside `g++` in the C/C++ image), or dropping JavaScript to reduce image count.
- **Consequences & Trade-offs:**
  - *Pros:* Exceeds the minimum 3-language requirement and covers scripting, systems/compiled, JVM, and JS ecosystems; great for the Fairness analysis in Section 8 (comparing AI Judge across languages).
  - *Cons:* Java requires careful heap (`-Xmx`) vs container memory limit tuning (`MLE` accuracy) and slightly higher cold-start budget.
- **Verification / Revisit Trigger:** Confirm all 4 languages pass `TEST-04` (all verdicts) in Phase 3.

---

### ADR-005: AI Judge & Test Case Assistant Architecture
- **Date:** 2026-12-18
- **Author / Decider:** AI Agent
- **Status:** Proposed (AI Agent — Pending Team Confirmation)
- **Context:** `FR-AI-01..09` require an AI Judge and AI Test Case Assistant with versioned CLEAR/few-shot prompts, strict JSON validation, retry + `unavailable` fallback, zero PII/hidden test leakage, prompt-injection resistance, audit storage, and **no real LLM calls in automated tests (`TEST-06`)**.
- **Decision:**
  1. Build an abstract `LLMClient` interface supporting configurable real providers (e.g., Gemini, OpenAI, Groq, or local Ollama via env vars) plus a deterministic **`MockLLMProvider`** selectable via config/DI for unit, integration, simulation, and CI runs.
  2. Store versioned prompts in `prompts/` (e.g., `ai_judge_v1.md`, `ai_test_assistant_v1.md`) using CLEAR structure, explicit role/instructions, few-shot examples, and random/structural delimiters isolating untrusted student code.
  3. Validate responses with strict Pydantic schemas; retry up to 2 times on malformed JSON/invalid values, then mark `status="unavailable"`, score with execution engine only, and set `flagged_for_review=True`.
  4. Never pass `student.name`, `student.email`, or any hidden test `input_data`/`expected_output` to the LLM.
  5. For the AI Test Case Assistant, accept **only inputs** from the LLM and compute `expected_output` exclusively by running the teacher's reference solution through `runner`.
- **Alternatives Considered:** Coupling directly to a single vendor SDK (rejected: breaks offline/CI testing and provider flexibility).
- **Consequences & Trade-offs:**
  - *Pros:* Deterministic CI, safe prompt iteration tracking (`AI_USAGE_LOG.md`), zero blocking of execution verdicts during LLM outages.
  - *Cons:* Requires maintaining prompt fixtures and mock responses alongside prompt version upgrades.
- **Verification / Revisit Trigger:** Track prompt v1 → v2 → v3 accuracy in `docs/AI_USAGE_LOG.md` during Phase 5.

---

### ADR-006: Security, Authentication & Hidden Test Isolation
- **Date:** 2026-12-18
- **Author / Decider:** Team + AI Agent
- **Status:** **Accepted**
- **Context:** `ROLE-*`, `FR-AUTH-*`, `FR-PROB-03`, and `NFR-SEC-01` require separate Admin login, secure sessions, brute-force lockouts, OWASP Top 10 protections, and absolute guarantee that hidden test inputs/outputs never reach students.
- **Decision:**
  1. Hash passwords with **Argon2id**.
  2. Use signed **HttpOnly, SameSite=Lax, Secure (in prod) session cookies** backed by server-side session state + CSRF protection on mutating routes (or strict token header + origin check).
  3. Enforce a **dedicated `/admin/login` endpoint & UI** that rejects non-Admin credentials even if valid.
  4. Enforce Redis-backed failed-login lockouts and audit-log every login attempt.
  5. Enforce **Repository-Level Hidden Test Isolation**: student-facing service methods query only `is_public == True` test cases for inputs/outputs; failed hidden `SubmissionTestResult` rows return only `id`, `order_index`, `is_public=False`, `verdict`, `time_ms`, and `memory_kb`—never `input_data`, `expected_output`, `actual_output`, or `stderr` containing test data.
- **Alternatives Considered:** Returning full test case objects to the frontend and filtering in React (strictly rejected—violates `FR-PROB-03` and server-side RBAC).
- **Consequences & Trade-offs:**
  - *Pros:* Defense-in-depth against IDOR and accidental serialization leaks.
  - *Cons:* Requires separate Admin vs Teacher/Student serialization schemas (`StudentSubmissionRead` vs `StaffSubmissionRead`).
- **Verification / Revisit Trigger:** Proven continuously by `TEST-03` (Hidden Test Case Leak Test) and `TEST-09` (OWASP ZAP).

---

### ADR-007: Background Email Delivery & Mail Catcher
- **Date:** 2026-12-18
- **Author / Decider:** Team + AI Agent
- **Status:** **Accepted**
- **Context:** `FR-EMAIL-01..04` require 6 email types sent asynchronously with retries, persistent sent/failed logs, non-blocking error handling, and a mail-catching container in Docker Compose.
- **Decision:** Enqueue all emails onto the Redis worker via an `EmailService` abstraction backed by `aiosmtplib`/SMTP env vars, persist status/attempts/errors in PostgreSQL `email_logs`, retry with exponential backoff, and run **Mailpit** in `docker-compose.yml` (SMTP port `1025`, Web/API port `8025` for live demos and simulation verification).
- **Alternatives Considered:** MailHog (older, less actively maintained than Mailpit) or synchronous SMTP inside HTTP requests (violates `FR-EMAIL-03`).
- **Consequences & Trade-offs:**
  - *Pros:* Mailpit exposes a clean REST API (`/api/v1/messages`) making `TEST-10` simulation assertions effortless.
  - *Cons:* Requires worker container to be running for emails to dispatch.
- **Verification / Revisit Trigger:** Tested with fake transport (`TEST-07`) and Mailpit in Phase 6–7.

---

### ADR-008: Testing, Load Simulation & CI/CD Pipeline
- **Date:** 2026-12-18
- **Author / Decider:** AI Agent
- **Status:** Proposed (AI Agent — Pending Team Confirmation)
- **Context:** Section 5 & Section 6 mandate comprehensive automated testing, ≥70% backend coverage, OWASP ZAP baseline scan, Trivy/dependency scanning, an AI CI step, and a configurable virtual-user load simulation (`10`, `50`, `100` users) proving `<10s` median time-to-verdict.
- **Decision:**
  - **Backend & Security Suites:** `pytest` + `pytest-cov` (`--cov-fail-under=70`), covering unit, integration, hidden-leak, execution-matrix, malicious-submission, mocked-AI, email, and seed tests.
  - **E2E Suite:** **Playwright** (TypeScript or Python) automating the full Admin → Judge → Student → Release journey.
  - **Load Simulation:** Configurable Python `asyncio`/`httpx` or **Locust** script parameterized by `--users` (`10`/`50`/`100`) that verifies verdict correctness, zero hidden-test leaks, AI assessment existence, Mailpit delivery, queue/verdict p50 & p95 latency, and Docker container CPU/memory stats.
  - **CI/CD:** GitHub Actions running lint (`ruff`, `eslint`, `tsc`), `bandit`, `pip-audit`/`npm audit`, `pytest` (`≥70%` cov), small simulation smoke test, Playwright E2E, OWASP ZAP baseline, Trivy image scan, AI PR review action, and `main`-only Docker image publish.
- **Alternatives Considered:** k6 (great load generator, but Python script/Locust makes deep DB/Mailpit/per-submission verdict assertions simpler in one tool).
- **Consequences & Trade-offs:**
  - *Pros:* Every test runs inside containers and CI with deterministic assertions.
  - *Cons:* CI workflow runtime needs job parallelization to stay fast.
- **Verification / Revisit Trigger:** Full 50-user benchmark run in Phase 7.

---

### ADR-009: Project Documentation & AI Governance Layout
- **Date:** 2026-12-18
- **Author / Decider:** AI Agent
- **Status:** **Accepted**
- **Context:** The team and AI coding assistants need a shared source of truth across sessions for requirements, roadmap sequencing, current implementation state, and architectural decisions, alongside mandatory course reports (`DELIV-06`, `DELIV-07`, `TEST-13`).
- **Decision:** Maintain four root-level governance files (`PRD.md`, `ROADMAP.md`, `MEMORY.md`, `DECISIONS.md`) and store course verification/audit deliverables under `docs/` (`docs/AI_USAGE_LOG.md`, `docs/TEST_CASES.md`, `docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md`).
- **Alternatives Considered:** Keeping only a `README.md` (rejected: loses architectural rationale, living session memory, and requirement traceability).
- **Consequences & Trade-offs:**
  - *Pros:* Clear onboarding for both team members and AI assistants across sessions; direct traceability from PRD IDs to Roadmap phases and Test Cases.
  - *Cons:* Requires discipline to update `MEMORY.md` and `DECISIONS.md` after milestones.
- **Verification / Revisit Trigger:** Reviewed at every phase exit gate.
