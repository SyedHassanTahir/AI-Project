# AI Usage Log (Mandatory — Section 7)

**Related Documents:** [PRD.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/PRD.md) | [DECISIONS.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/DECISIONS.md) | [RESPONSIBLE_AI_AND_SECURITY_REPORT.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md)

> **Requirement (`RULE-08`, `DELIV-06`):** Keep this document continuously updated with every significant AI interaction during development. It **must** contain:
> 1. Running log entries (date, tool, task, prompt, output summary, what was wrong/missing, what you changed).
> 2. **At least 5 real examples** where AI produced wrong, insecure, or hallucinated code (e.g., sandbox/runner, RBAC, Docker, validation), how you detected it, and how you fixed it.
> 3. **A comparison of at least 2 AI tools** on the same task, with conclusions.
> 4. **The evolution of the AI Judge prompt** across versions (`v1` → `v2` → ...), with measured results on sample submissions.

---

## Section A — Running AI Interaction Log

### Entry Template
```markdown
### Log #XXX — YYYY-MM-DD
- **Team Member:** <Name>
- **AI Tool & Model:** <e.g., Antigravity / Claude / ChatGPT / Copilot>
- **Task:** <Feature / bug / test / doc>
- **Prompt Summary:** <Exact prompt or faithful summary>
- **Output Summary:** <What the AI generated>
- **What Was Wrong or Missing:** <Bugs, security gaps, hallucinations, missing edge cases, or "None after verification">
- **What We Changed:** <Exact edits, tests added, or design corrections applied>
```

---

### Log #008 — 2027-01-01
- **Team Member:** Ibrahim Wasim (Member B)
- **AI Tool & Model:** Antigravity Coding Assistant
- **Task:** Complete Ibrahim Wasim's Phase 2–6 independent deliverables per `TEAM_DIVISION.md`: safe Markdown viewer, friendly 403/404/500 error pages, Teacher Problem Editor upgrades (test-case edit, FR-PROB-08 readiness checklist, starter-code status dots), Student Problem Catalog/Detail UI, Admin live monitor refresh, 5 curated problems (Problems 6–10), `prompts/ai_judge_v2.md` draft, `prompts/evaluation/ai_judge_samples.json`, expanded comparator/email/problem-pack tests, Playwright E2E scaffold, and draft Responsible AI report sections.
- **Prompt Summary:** Do Ibrahim's project work according to `TEAM_DIVISION.md`.
- **Output Summary:** Added `MarkdownViewer.tsx`, `not-found.tsx`, `error.tsx`, `global-error.tsx`, `/forbidden`, `/student/problems` (+ `[id]`), updated Teacher Problem Editor & Admin System Monitor, authored 5 problems (`ibrahim_problems.json`, 52 total test cases, 4 starter languages each), `scripts/verify_ibrahim_problems.mjs`, `prompts/ai_judge_v2.md` (draft), `prompts/evaluation/ai_judge_samples.json`, Playwright E2E scaffold, and expanded Python tests.
- **What Was Wrong or Missing:** Initial expected output for Problem #9 (*Minimum Coins to Make Amount*, case #9: `coins=[1, 5, 25], amount=9999`) was mentally calculated as `403` instead of `407`. Also `frontend/tsconfig.json` would have checked `e2e/` where `@playwright/test` is not yet installed.
- **What We Changed:** Ran `node scripts/verify_ibrahim_problems.mjs`, caught the arithmetic mismatch (`FAIL-05`), corrected expected output to `407`, re-ran verification (**52/52 passed**), and excluded `e2e` / `playwright.config.ts` from `frontend/tsconfig.json`.

### Log #007 — 2026-12-31
- **Team Member:** Team (Phase 7 Testing & Security)
- **AI Tool & Model:** Antigravity Coding Assistant
- **Task:** Build Phase 7 hidden-test leak sweep, SQLi/XSS & server-clock/cap tests, configurable 10/50/100-VU load simulator, and live Docker ZAP/simulation runbook.
- **Prompt Summary:** Do next phase (Phase 7).
- **Output Summary:** Added `backend/tests/test_security_and_leaks.py`, `scripts/simulate_load.py`, and `docs/PHASE7_SECURITY_AND_SIMULATION_RUNBOOK.md`.
- **What Was Wrong or Missing:** Initial test draft and `simulate_load.py` assumed `/api/v1/problems/student`, `/api/v1/solve/tests/join`, and HTTP `200` on submit (actual routes are `/api/v1/problems/student/catalog`, `/api/v1/solve/tests/{test_id}/join`, and `201 Created`).
- **What We Changed:** Aligned both `test_security_and_leaks.py` and `simulate_load.py` with the actual route contracts, added `/join` before asserting `remaining_seconds` against `duration_minutes`, and verified `py_compile`, `ruff`, and `pytest tests/test_security_and_leaks.py -vv` (`3/3 passed`).

### Log #006 — 2026-12-31
- **Team Member:** Team (Phase 6 Build)
- **AI Tool & Model:** Antigravity Coding Assistant
- **Task:** Implement Phase 6 complete idempotent demo seeder (`10` problems × `10` tests × `4` starter codes, `1` ready test `DEMO2026`, `5` varied sample submissions), friendly Next.js error pages (`404`/`500`/`global-error`), and full `TEST-07` + `TEST-11` verification tests.
- **Prompt Summary:** Do next phase (Phase 6).
- **Output Summary:** Added `backend/app/seed_data.py`, extended `backend/app/seed.py`, created `frontend/src/app/{not-found,error,global-error}.tsx`, expanded `backend/tests/test_seeder.py`, and added `backend/tests/test_email_templates.py`.
- **What Was Wrong or Missing:** Initial draft of `test_email_templates.py` used assumed helper names (`send_invitation_email`) and kwargs, and `test_seeder.py` imported `compare_output` (singular) instead of `compare_outputs` (plural). Also 5 `E501` line-length wraps in `seed_data.py`.
- **What We Changed:** Checked exact signatures in `email.py` and `comparator.py`, corrected both test files and wrapped `seed_data.py` lines, then verified `ruff` (`All checks passed!`), `pytest` (`30/30 passed`, `88.35%` cov, `100/100` reference test cases passed), and frontend `tsc`/`eslint`/`next build` across all 16 routes.

### Log #005 — 2026-12-31
- **Team Member:** Team (Phase 4 & 5 Build)
- **AI Tool & Model:** Antigravity Coding Assistant
- **Task:** Complete and verify Phase 4 (Timed Tests, Student Solve View, Autosave/Auto-Submit, Integrity Monitoring) and Phase 5 (AI Judge, AI Test Case Assistant, Hybrid Scoring, Overrides, Analytics, 6/6 Email Helpers).
- **Prompt Summary:** Complete Phase 4 and Phase 5.
- **Output Summary:** Added `assessment.py` models & Alembic `0003_phase4_5_tests_sub_ai`, `scoring.py`, `ai_service.py` (using `MockLLMProvider`, strict Pydantic validation, retry+fallback, prompt-injection delimiters, zero PII/hidden-test leakage, reference-solution-derived expected outputs), `/api/v1/tests/*` & `/api/v1/solve/*` routes, `POST /api/v1/problems/{id}/ai-test-assistant/propose`, remaining 3 email helpers (`test assigned`, `submission received`, `results released`), Next.js Teacher Tests & Student Solve View UI (`/teacher/tests`, `/teacher/tests/[id]`, `/tests`, `/tests/[id]`), and 4 new backend tests (`27/27` total passing, `87.98%` line coverage).
- **What Was Wrong or Missing:** Initial lint pass reported 8 `ruff` issues (3 `I001` import ordering issues and 5 `E501` lines over 100 chars) in `solve.py`, `tests.py`, `models/__init__.py`, `scoring.py`, and `test_tests_and_solve_flow.py`.
- **What We Changed:** Auto-sorted imports via `ruff check --fix`, wrapped the 5 long lines cleanly, and verified `ruff` (`All checks passed!`), `alembic upgrade head` (`0001 -> 0002 -> 0003`), `pytest --cov=app --cov-fail-under=70` (`27/27 passed`, `87.98%` coverage), and frontend `tsc`/`eslint`/`next build` across all 16 routes.

### Log #004 — 2026-12-27
- **Team Member:** Team (Phase 3 Build)
- **AI Tool & Model:** Antigravity Coding Assistant
- **Task:** Build Phase 3 isolated `runner` microservice, 4 prebuilt sandbox language Dockerfiles (`python`, `cpp`, `java`, `node`), Redis `worker` skeleton, backend 8-verdict mapper & `RunnerClient`, `FR-PROB-08` reference verification endpoint/UI, and `docker-compose.yml` integration.
- **Prompt Summary:** Implement Phase 3 sandboxed code execution engine, worker pipeline, and reference-solution publish gate.
- **Output Summary:** Created `runner/`, `worker/`, `backend/app/services/execution.py`, `POST /api/v1/problems/{id}/verify-reference`, Teacher UI Verify button, and 4 new backend tests (`23/23` total passing, `87.81%` coverage).
- **What Was Wrong or Missing:** A non-unique `edit_file` target (`volumes:`) in `docker-compose.yml` duplicated the `runner`/`worker` block inside `db:` and `redis:`; caught immediately from edit count (`4 replacements`).
- **What We Changed:** Rewrote `docker-compose.yml` cleanly and added an automated invariant assertion verifying `/var/run/docker.sock:/var/run/docker.sock` appears **exactly once** (on `runner` only). Logged as `FAIL-04`.

### Log #003 — 2026-12-27
- **Team Member:** Team (Phase 2 Build)
- **AI Tool & Model:** Antigravity Coding Assistant
- **Task:** Implement Phase 2 Problem Bank, `ProblemStarterCode`, `TestCase`, Alembic migration `0002_phase2_problems_and_tests`, 4-mode output comparator, safe JSON/CSV/ZIP bulk upload, strict student DTO isolation, and Next.js Teacher Problem Bank Studio.
- **Prompt Summary:** Start Phase 2 implementing reusable problem authoring, public/hidden test case management, comparison modes, bulk upload, and tests.
- **Output Summary:** Added backend models, migration `0002`, comparator, schemas, service, routes, 8 new pytest tests (`19/19` total passing, `88.10%` coverage), and Next.js `/teacher/problems` + `/teacher/problems/[id]` pages (`tsc`, `eslint`, `next build` green).
- **What Was Wrong or Missing:** `get_problem_staff` returned a stale SQLAlchemy identity-map `Problem` object after `PATCH` updated `starter_codes` (because `expire_on_commit=False`), causing `len(patched.json()["starter_codes"]) == 2` to fail with `1`. Also 8 minor `ruff` `E501` line-length wraps.
- **What We Changed:** Added `.execution_options(populate_existing=True)` in `get_problem_staff` (logged as `FAIL-03`), wrapped long lines for `ruff`, and re-verified `19/19` pytest + Alembic `0002` + Next.js production build.

### Log #002 — 2026-12-18
- **Team Member:** Team (Phase 0 & Phase 1 Build)
- **AI Tool & Model:** Antigravity Coding Assistant
- **Task:** Scaffold Phase 0 infrastructure (`docker-compose.yml`, `.env.example`, `.github/workflows/ci.yml`, multi-stage Dockerfiles) and implement Phase 1 FastAPI backend + Next.js 15 frontend + pytest suite.
- **Prompt Summary:** Confirm Next.js + FastAPI + PostgreSQL tech stack, update docs, and implement Phase 0 and Phase 1 with tests.
- **Output Summary:** Built FastAPI auth/RBAC/Admin/CSV/Audit/Email/Seeder backend, Alembic migration `0001_phase1_core_tables`, 11 pytest tests (`88.48%` coverage), and Next.js 15 App Router auth + Admin Console UI (`tsc`, `eslint`, and `next build` passing).
- **What Was Wrong or Missing:** Initial AI-generated fixtures, seeder defaults, and placeholders used `@ocj.local`, which `email-validator` rejected with HTTP 422 (`special-use or reserved name`); `ruff` also flagged 8 minor formatting/unused-import items and `seed_demo` initially had a hard-coded fallback string.
- **What We Changed:** Replaced the hard-coded demo fallback with `generate_token(12)` (`RULE-09`), fixed all `ruff` issues, switched all `@ocj.local` addresses to `@ocj.example.com`, and logged the domain validation bug below as `FAIL-01`.

### Log #001 — 2026-12-18
- **Team Member:** Team (Phase 0 Planning)
- **AI Tool & Model:** Antigravity Coding Assistant
- **Task:** Extract full PBL specification into `PRD.md`, `ROADMAP.md`, `MEMORY.md`, `DECISIONS.md`, `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `docs/ARCHITECTURE.md`, `prompts/*`, and course documentation skeletons.
- **Prompt Summary:** Read the full PBL specification ("Online Code Judge Platform"), extract every requirement into a PRD, build a phased roadmap, create a living `MEMORY.md` and AI `DECISIONS.md`, and scaffold all related project Markdown files.
- **Output Summary:** Generated structured requirements with traceability IDs (`RULE-*`, `ROLE-*`, `FR-*`, `NFR-*`, `DEVOPS-*`, `TEST-*`, `DELIV-*`), an 8-phase 2-member roadmap, initial ADRs (`ADR-001`..`ADR-009`), container/DB/API architecture blueprint, initial CLEAR/few-shot prompt templates (`v1.0`), and 48 draft test cases.
- **What Was Wrong or Missing:** Initial ADRs (`ADR-001`..`ADR-008`) reflect AI-proposed defaults (FastAPI + React + custom runner) and `TC-001`..`TC-048` are pre-implementation drafts; none of the services, migrations, or runtime tests exist yet.
- **What We Changed:** Marked all proposed ADRs explicitly as `Proposed (Pending Team Confirmation)` in `DECISIONS.md`, documented open stack/provider questions in `MEMORY.md`, and marked every test case in `docs/TEST_CASES.md` as `Not Run` so zero unexecuted results are misrepresented.

---

## Section B — Real AI Errors, Hallucinations & Security Bugs Registry (Minimum 5 Required)

> **Integrity Rule:** Record **only genuine bugs/vulnerabilities** discovered during actual coding, containerization, and testing. Do not invent synthetic entries.

| ID | Date | Area (e.g., Sandbox, RBAC, AI) | AI Tool | What AI Produced Wrong / Insecure / Hallucinated | How We Detected It | How We Fixed It |
| --- | --- | --- | --- | --- | --- | --- |
| `FAIL-01` | 2026-12-18 | Email Validation / Seed Defaults | Antigravity Coding Assistant | Used `@ocj.local` special-use domain in test fixtures, config defaults, and `seed_demo`, plus an initial hard-coded fallback string in `seed_demo`. | `pytest` failed 8/11 tests with HTTP `422 Unprocessable Entity` (`email-validator` rejects `.local` domains); code review caught the fallback literal violating `RULE-09`. | Migrated all default/test emails to RFC-valid `@ocj.example.com` and replaced the demo password fallback with `generate_token(12)` so zero hard-coded passwords exist. |
| `FAIL-02` | 2026-12-18 | Docker Compose / Healthcheck & DB Config | Antigravity Coding Assistant | (1) `/health` probed unconfigured Phase 3 `RUNNER_URL=http://runner:9000` with 1.5s timeout, causing ~4.1s DNS failure that timed out the 3s Docker healthcheck; (2) `docker-compose.yml` passed `DATABASE_URL` separately from `POSTGRES_PASSWORD`, causing `FATAL: password authentication failed` when `.env` values drifted. | Live `docker compose up --build -d` failed with unhealthy `backend`; `docker inspect` + `docker exec ... /health` showed `TimeoutError` then `503 password authentication failed`. | Set `RUNNER_URL: ""` in `docker-compose.yml` until Phase 3 + tightened `httpx.Timeout(1.0, connect=0.5)` + increased healthcheck timeout to `10s`; derived `DATABASE_URL` directly from `${POSTGRES_USER}`, `${POSTGRES_PASSWORD}`, `${POSTGRES_DB}` in `docker-compose.yml`. Re-ran `.\start.ps1` and verified all 5 containers healthy. |
| `FAIL-03` | 2026-12-27 | ORM Session / SQLAlchemy Identity Map | Antigravity Coding Assistant | `get_problem_staff()` queried `Problem` with `selectinload(starter_codes)` inside the same session where `expire_on_commit=False`, returning the stale cached `starter_codes` list after `PATCH` inserted a new language template. | `pytest` failed `test_teacher_problem_crud_limits_clone_and_publish_gate` (`assert 1 == 2` on `starter_codes`). | Added `.execution_options(populate_existing=True)` to `get_problem_staff()` so fresh collections are always loaded from DB after mutations. |
| `FAIL-04` | 2026-12-27 | Docker Compose / Automated Edit Safety | Antigravity Coding Assistant | Used non-unique target `volumes:` when editing `docker-compose.yml`, accidentally inserting `runner`/`worker` under `db:` and `redis:` service blocks. | Caught immediately from tool edit summary (`4 replacements` instead of `1`) and file read. | Rewrote `docker-compose.yml` cleanly and added a unit test asserting `docker.sock` appears exactly once (on `runner` only) in `test_verdict_and_execution.py`. |
| `FAIL-05` | 2027-01-01 | Test Case Expected Output / Arithmetic Hallucination | Antigravity Coding Assistant | In `backend/app/seed_data/ibrahim_problems.json`, Problem #9 (*Minimum Coins to Make Amount*, `coins=[1, 5, 25]`, `amount=9999`) had mental-math expected output `403` instead of `407` (`399×25 + 4×5 + 4×1`). | Caught by actually executing the JavaScript reference solution against all 52 cases via `node scripts/verify_ibrahim_problems.mjs` (`[WA] expected: "403\n", actual: "407\n"`). | Corrected expected output to `407` and re-ran `scripts/verify_ibrahim_problems.mjs` (**52/52 passed, 0 failures**). Also cited in `RESPONSIBLE_AI_AND_SECURITY_REPORT.md` §2 as concrete justification for `FR-AI-04`'s reference-solution oracle. |

*(Expand each `FAIL-0X` above into a short narrative subsection below as each real issue occurs, linking the commit/PR that fixed it.)*

---

## Section C — Comparison of ≥ 2 AI Tools on the Same Task

> **Plan:** During Phase 2 or Phase 3, run the exact same prompt on **at least two AI tools** (for example, Tool 1 vs. Tool 2 implementing the Sandboxed Container Runner or Output Comparison Engine) and record objective findings below.

- **Selected Benchmark Task:** *TBD (e.g., Implement `runner` container execution wrapper with TLE/MLE/OLE/PID limits)*
- **Prompt Used:** *TBD*

| Criterion | AI Tool A (`TBD`) | AI Tool B (`TBD`) |
| --- | --- | --- |
| **Functional Correctness (First Pass)** | *TBD* | *TBD* |
| **Security & Sandbox Adherence** | *TBD* | *TBD* |
| **Edge-Case Handling** | *TBD* | *TBD* |
| **Hallucinated APIs / Flags** | *TBD* | *TBD* |
| **Human Rework Required** | *TBD* | *TBD* |

- **Conclusions:** *TBD after experiment.*

---

## Section D — AI Judge Prompt Evolution Tracker

| Version | File | Key Changes Made | Sample Submissions Tested | Observed Accuracy / Issues |
| --- | --- | --- | --- | --- |
| `ai_judge_v1.0` | [ai_judge_v1.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/prompts/ai_judge_v1.md) | Initial CLEAR + Role + 3 Few-Shot examples + `<<<UNTRUSTED_STUDENT_CODE_*>>>` delimiters + strict JSON schema | *Pending Phase 5 evaluation* | *Pending Phase 5 evaluation* |
| `ai_judge_v2.0` (Draft) | [ai_judge_v2.md](file:///c:/AI-Project/prompts/ai_judge_v2.md) | Added dynamic delimiter nonce (`{{delimiter_nonce}}`), cross-language fairness calibration, complexity-vs-constraint rubric, expanded honesty checklist, raw-JSON-only rule | *Pending Phase 5 evaluation (`prompts/evaluation/ai_judge_samples.json` ready)* | *Pending Phase 5 evaluation* |
| `ai_judge_v3.0` | *TBD (Phase 5/7)* | *Final hardened prompt after prompt-injection & fairness benchmarks* | *TBD* | *TBD* |
