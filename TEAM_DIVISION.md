# Team Work Division — Online Code Judge Platform

**Course:** AI-Driven Software Development (PBL Project)  
**Team Constraint (`RULE-01`):** Exactly **2 Students**  
**Related Documents:** [PRD.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/PRD.md) | [ROADMAP.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/ROADMAP.md) | [CONTRIBUTING.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/CONTRIBUTING.md) | [MEMORY.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/MEMORY.md)

---

## 1. Team Roster & Primary Ownership Tracks

| Role ID | Team Member | Primary Focus & Core Tracks |
| :---: | --- | --- |
| **Member A** | **Syed Hassan Tahir** | **Backend Core, Database & Infrastructure:** FastAPI APIs, PostgreSQL + Alembic migrations, Redis queue & rate limiting, Docker Compose & multi-stage Dockerfiles, `start.ps1`, Sandboxed Code Execution Runner (`runner/`), Worker pipeline (`worker/`), Hybrid Scoring & AI Backend Adapter, Security Audit (OWASP ZAP), and Configurable Load Simulation (`10`/`50`/`100` VUs). |
| **Member B** | **Ibrahim Wasim** | **Frontend UX, AI Prompts & Verification:** Next.js 15 App Router UI (Auth, Admin Console, Teacher Studio, Student Split-Pane Monaco Solve View), Integrity Monitoring, AI Judge & Test Assistant Prompt Engineering (`prompts/`), Execution/Malicious/Mocked-AI/Email/Seed/Playwright E2E Test Suites, `docs/TEST_CASES.md`, `docs/AI_USAGE_LOG.md` consolidation, and Fairness/Integrity/Oversight report sections. |

> **Collaboration Principle (`RULE-07`):** Both members review each other's Pull Requests, maintain balanced Git commit history across `main`, and share responsibility for understanding every security and architectural invariant before live evaluation.

---

## 2. Phase-by-Phase Work Division (Phases 0–8)

| Phase | Status | Syed Hassan Tahir (Member A) | Ibrahim Wasim (Member B) | PRD Refs |
| --- | :---: | --- | --- | --- |
| **Phase 0: Setup, Governance & Docker** | **Done** | Confirm backend/DB ADRs (`ADR-001`..`02`), `docker-compose.yml`, `.env.example`, `.gitignore`, `backend/Dockerfile`, `start.ps1` | Confirm frontend/AI ADRs, Next.js App Router scaffold, `frontend/Dockerfile`, `.github/workflows/ci.yml`, `docs/AI_USAGE_LOG.md` & `docs/TEST_CASES.md` setup | `RULE-01..09`, `DEVOPS-01..02` |
| **Phase 1: Auth, RBAC, Admin & Mailer** | **Done** | PostgreSQL/SQLite models & `0001` migration, Argon2id + cookie/CSRF auth, Redis/memory lockout, RBAC deps, CSV student importer, `EmailService`, idempotent `seed.py`, backend `pytest` (`88.48%` cov) | `/login`, `/register`, `/verify-email`, `/forgot-password`, `/reset-password`, `/dashboard`, separate `/admin/login`, 4-tab Admin Console (`/admin`), `tsc`/`eslint`/`next build` verification | `FR-AUTH-01..05`, `ROLE-ADMIN`, `FR-EMAIL-01..03`, `DEVOPS-03..04` |
| **Phase 2: Problem Bank & Test Cases** | Upcoming | `Problem`, `ProblemStarterCode`, `TestCase` models & migrations; CRUD APIs enforcing Admin max caps; 4 output comparison modes (`exact`, `ignore_trailing_ws`, `token`, `float_tolerance`); bulk ZIP/JSON/CSV parser; strict student DTO isolation | Teacher Question Bank UI: Markdown problem editor + preview, per-language starter-code tabs, public/hidden test case manager, bulk upload modal, comparison mode & weight controls, unit tests for all 4 comparison modes | `FR-PROB-01..07`, `FR-PROB-09..10` |
| **Phase 3: Sandboxed Runner & Worker** | Upcoming | Prebuilt Python/C++17/Java 21/Node images; isolated `runner` microservice (no Docker socket in `backend`/`frontend`, `--network=none`, `--read-only`, `--cap-drop=ALL`, non-root, CPU/mem/PID/output/wall/compile limits); Redis worker with retries & stuck-job recovery | Reference-solution publish gate UI & API integration (`FR-PROB-08`); Admin live queue/worker/runner monitor UI; Language × Verdict matrix tests (`TEST-04`); 8-vector Malicious Submission containment tests (`TEST-05`) | `FR-EXEC-01..09`, `FR-PROB-08`, `TEST-04..05` |
| **Phase 4: Timed Tests & Solve View** | Upcoming | `Test`, `TestProblem`, `TestEnrollment`, `Draft`, `Submission`, `SubmissionTestResult`, `IntegrityEvent` models & APIs; server-clock timer; Redis rate/concurrency limits (`1` active submit); auto-submit expiry handler; WebSocket/SSE live status; Teacher draft inspector API | Teacher Test Builder UI (schedule, duration, access code/password, scoring/penalty settings, student assignment); Student Test Lobby & Split-Pane Monaco Solve View (starter code loader, server countdown, Run public/custom, Submit live status, autosave restore, integrity notice + event capture) | `FR-SOLVE-01..07`, `FR-INT-01..02`, `NFR-UX-01` |
| **Phase 5: AI Judge & Hybrid Scoring** | Upcoming | Provider-agnostic `LLMClient` + deterministic `MockLLMProvider`; strict Pydantic JSON validator + bounded retries + `unavailable` fallback; hybrid score calculator & disagreement flagger; Teacher override/rejudge/release/analytics/CSV export APIs; AI Test Case Assistant running reference solution | Prompt iteration (`prompts/ai_judge_v1.md` → `v2`/`v3`) & prompt-injection test suite (`TEST-06`); Teacher Submission Review UI (AI card, disagreement alert, override/feedback, rejudge, release/standings toggles, analytics charts, CSV download); AI Test Assistant approval modal; optional AI Hints UI | `FR-AI-01..09`, `FR-SCORE-01..08`, `TEST-06` |
| **Phase 6: Demo Seed, Email & UI Polish** | Upcoming | Background email worker with exponential retries across all 6 templates; demo seeder runner + **5 of 10** curated problems (public/hidden tests, 4 starter codes, verified reference solutions) + ready-to-use demo test & sample submissions | **5 of 10** curated problems (public/hidden tests, 4 starter codes, verified reference solutions); friendly 403/404/500 pages; responsive laptop layout check; Mailpit verification of all 6 emails; fake-transport email tests (`TEST-07`) & seed tests (`TEST-11`) | `FR-EMAIL-01..04`, `DEVOPS-04..05`, `TEST-07`, `TEST-11` |
| **Phase 7: Testing, ZAP & Simulation** | Upcoming | Automated Hidden Test Case Leak sweep (`TEST-03`); configurable Virtual-User Load Simulation (`10`/`50`/`100` VUs, `<10s` median verdict, CPU/mem report, `TEST-10`); OWASP ZAP baseline scan & fixes (`TEST-09`); `≥70%` backend coverage verification | Playwright full E2E suite (`TEST-08`: Admin → Teacher → Student → Release); automated XSS/SQLi/RBAC/rate-limit security tests; complete `docs/TEST_CASES.md` (`TC-001`..`TC-048`, `TEST-13`) marking AI-generated cases & human edits | `TEST-01..13`, `NFR-SEC-01`, `NFR-PERF-01` |
| **Phase 8: CI/CD & Final Deliverables** | Upcoming | Harden `.github/workflows/ci.yml` (coverage gate, `pip-audit`/Trivy scan, AI PR review step, `main`-only publish); finalize `README.md`; write Sandbox Threat Model, Privacy, ZAP & Simulation sections of `RESPONSIBLE_AI_AND_SECURITY_REPORT.md` | Finalize `docs/AI_USAGE_LOG.md` (`≥5` real AI bugs/fixes, `≥2` AI tool comparison, prompt evolution); write Fairness, Test Reliability, Transparency & Integrity sections of `RESPONSIBLE_AI_AND_SECURITY_REPORT.md` (3–5 pages); prepare live demo script | `DEVOPS-06..07`, `DELIV-01..08` |

---

## 3. Shared 50/50 Deliverables Checklist

### 3.1 Demo Problem Bank (`DEVOPS-05` — 10 Problems Total)
Each member authors **5 complete problems** (each with `≥ 2` public examples, `≥ 8` hidden edge/stress test cases, starter code for Python/C++17/Java 21/JS, and a reference solution passing the real execution engine):
- **Syed Hassan Tahir (Problems 1–5):** e.g., Two Sum (Hash Map), Valid Parentheses (Stack), Binary Search Variant, Merge Intervals (Sorting), Shortest Path / BFS Grid.
- **Ibrahim Wasim (Problems 6–10):** e.g., Maximum Subarray (Kadane), Frequency Anagram / String Compression, Sliding Window Maximum, Dynamic Programming Coin/Knapsack, Floating-Point Geometry / Tolerance Check (exercising `float_tolerance` mode).

### 3.2 Mandatory Course Reports (`DELIV-06`, `DELIV-07`)
- **`docs/AI_USAGE_LOG.md`:** Both members add entries after every major AI coding session. Target at least **3 bug entries (`FAIL-*`) from Syed Hassan Tahir** (e.g., Docker/Sandbox/DB) and **2+ from Ibrahim Wasim** (e.g., Frontend/Prompts/E2E), plus a joint 2-tool comparison benchmark.
- **`docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md` (3–5 pages):**
  - **Syed Hassan Tahir:** Sections 4 (Privacy/Data Minimization), 6 (Sandbox Threat Model), 7 (Security Audit / ZAP + Trivy), Appendix A (ZAP Report), Appendix B (50-VU Simulation Report).
  - **Ibrahim Wasim:** Executive Summary, Sections 1 (AI Judge Fairness Benchmark), 2 (AI Test Case Reliability), 3 (Transparency & Human Oversight), 5 (Academic Integrity).

---

## 4. Git Workflow & Commit Balance Rules (`RULE-01`, `RULE-07`)

1. **Both GitHub accounts must commit regularly**—never push one member's work from the other member's machine/Git author.
2. **Branch per task:**
   - Syed Hassan Tahir branches: `feat/p2-problem-api`, `feat/p3-sandbox-runner`, `feat/p4-test-api`, `feat/p5-ai-backend`, `test/load-sim`, etc.
   - Ibrahim Wasim branches: `feat/p2-problem-ui`, `feat/p3-publish-gate-ui`, `feat/p4-solve-view`, `feat/p5-ai-review-ui`, `test/playwright-e2e`, etc.
3. **Mandatory Cross-Review:** Every PR opened by Syed Hassan Tahir is reviewed and merged by Ibrahim Wasim, and every PR opened by Ibrahim Wasim is reviewed and merged by Syed Hassan Tahir.

---

## 5. Live Evaluation & Viva Split

| Demo Segment | Lead Presenter | Backup / Q&A Support |
| --- | --- | --- |
| **1. Architecture, Docker Compose (`.\start.ps1`) & Admin Console** | Syed Hassan Tahir | Ibrahim Wasim |
| **2. Problem Authoring, Reference Publish Gate & Hidden Isolation** | Ibrahim Wasim | Syed Hassan Tahir |
| **3. Student Solve View, Run/Submit, Autosave & Live Judging** | Ibrahim Wasim | Syed Hassan Tahir |
| **4. Live Malicious Submission Containment (`fork bomb` / `network` / `file read`)** | Syed Hassan Tahir | Ibrahim Wasim |
| **5. AI Judge (Hard-Coding Flag, Disagreement, Teacher Override & Mailpit)** | Ibrahim Wasim | Syed Hassan Tahir |
| **6. Automated Tests (`≥70%` cov), OWASP ZAP, 50-VU Simulation & AI Usage Log** | Syed Hassan Tahir | Ibrahim Wasim |
