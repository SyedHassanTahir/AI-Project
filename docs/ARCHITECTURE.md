# Technical Architecture Blueprint — Online Code Judge Platform

**Related Documents:** [PRD.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/PRD.md) | [DECISIONS.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/DECISIONS.md) | [ROADMAP.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/ROADMAP.md)

---

## 1. System Overview & Container Topology

The platform runs via a single `docker compose up` command (`RULE-04`), enforcing strict trust boundaries between the public-facing web application, background workers, the isolated sandboxed runner, the database, and external/mocked AI providers.

```mermaid
flowchart LR
    Browser["Student / Teacher / Admin Browser"] -->|"HTTPS / WS"| Frontend["frontend (Next.js App Router)<br/>Non-root, NO Docker Socket"]
    Frontend -->|"/api/* Internal Proxy"| Web["backend (FastAPI)<br/>Non-root, NO Docker Socket"]
    Web -->|"SQLAlchemy"| DB[("db (PostgreSQL 16)<br/>Named Volume")]
    Web -->|"Enqueue / Rate Limits / PubSub"| Redis[("redis (Redis 7)")]
    Worker["worker (Judge, AI Judge, Email, Auto-Submit)"] -->|"Dequeue / PubSub"| Redis
    Worker -->|"Read/Write Submissions & Tests"| DB
    Worker -->|"Internal HTTP RPC<br/>(Code + stdin ONLY)"| Runner["runner (Minimal Execution Service)"]
    Runner -->|"Ephemeral Containers<br/>(--network=none, --read-only)"| Sandbox["Language Sandboxes<br/>(Python, C++17, Java 21, Node)"]
    Web -->|"Phase 1 Base SMTP / Async Worker"| Mailpit["mailpit (Dev/Demo Mail Catcher)"]
    Worker -->|"SMTP Async + Retries"| Mailpit
    Worker -->|"Sanitized Payload ONLY<br/>(No PII, No Hidden Tests)"| LLM["LLM Provider / MockLLMProvider"]
```

### Trust & Isolation Boundaries
1. **Web Isolation (`FR-EXEC-07`):** Neither `frontend` (Next.js) nor `backend` (FastAPI) ever has access to `/var/run/docker.sock`. Only the minimal `runner` service manages ephemeral execution containers (mitigated further via socket proxy / rootless / gVisor options documented in `RESPONSIBLE_AI_AND_SECURITY_REPORT.md`).
2. **Hidden Test Isolation (`FR-PROB-03`, `FR-EXEC-06`):** `test_cases` rows where `is_public = false` remain strictly inside `db` / `worker`. They never enter `runner` as files (only raw `input_data` passes via `stdin`), never enter student API DTOs, and never enter outbound LLM payloads.
3. **Resilient Judging (`FR-AI-07`):** Deterministic execution verdicts are saved and pushed to the student **before** or **independently of** the asynchronous AI Judge job. LLM failures never block or corrupt execution verdicts.

---

## 2. End-to-End Submission & Judging Flow

```mermaid
sequenceDiagram
    actor Student
    participant Web as web (FastAPI)
    participant Redis as redis
    participant Worker as worker
    participant Runner as runner + Sandbox
    participant DB as PostgreSQL
    participant AI as LLM / MockLLM

    Student->>Web: POST /api/v1/solve/tests/{id}/problems/{pid}/submit
    Web->>Redis: Check rate limit + 1 active submission lock
    Web->>DB: Insert Submission (status=queued)
    Web->>Redis: Enqueue judge_submission(submission_id)
    Web-->>Student: 202 Accepted (submission_id, queued)

    Worker->>Redis: Pop job
    Worker->>DB: Update status=running & fetch Problem + TestCases (public + hidden)
    Worker->>Runner: Compile (if compiled lang) + Run each test via stdin
    Runner-->>Worker: stdout, stderr, exit_code, time_ms, memory_kb
    Note over Worker: Compare stdout vs expected_output OUTSIDE sandbox
    Worker->>DB: Save SubmissionTestResult & execution_score & overall_verdict
    Worker->>Redis: Publish live status update -> Web pushes to Student
    Worker->>Redis: Enqueue email_confirmation & run_ai_judge

    par Async AI Judge (if enabled & ai_weight > 0 or audit active)
        Worker->>AI: Send statement, constraints, marking_notes, code, public summary ONLY
        AI-->>Worker: Strict JSON assessment
        Worker->>DB: Validate & save AIJudgeAssessment, compute hybrid score & disagreement flag
    and Async Email
        Worker->>DB: Log email_logs & send confirmation via SMTP/Mailpit
    end
```

---

## 3. Database Schema Blueprint

| Table | Key Columns | Purpose & Key Constraints |
| --- | --- | --- |
| `users` | `id (UUID PK)`, `email (UNIQUE)`, `password_hash`, `full_name`, `role (admin/teacher/student)`, `is_verified`, `is_active`, `created_at` | Stores all accounts; Argon2id password hashes; indexed by `email`, `role`. |
| `platform_settings` | `id (PK=1)`, `enabled_languages (JSONB)`, `max_time_ms`, `max_memory_kb`, `ai_enabled`, `smtp_settings (JSONB)`, `updated_at` | Singleton configuration controlled by Admin. |
| `audit_logs` | `id`, `actor_id (FK users)`, `action`, `target_type`, `target_id`, `metadata (JSONB)`, `ip_address`, `created_at` | Immutable log of logins, account edits, overrides, rejudges, result releases. |
| `problems` | `id`, `title`, `slug (UNIQUE)`, `statement_md`, `input_format`, `output_format`, `constraints`, `difficulty`, `tags (JSONB)`, `time_limit_ms`, `memory_limit_kb`, `max_marks`, `comparison_mode`, `float_epsilon`, `stop_on_first_fail`, `count_public_in_score`, `ai_weight_pct`, `marking_notes`, `reference_solution_code`, `reference_solution_lang`, `status (draft/published/archived)`, `author_id (FK)` | Reusable question bank items; cannot become `published` until reference solution passes all tests. |
| `problem_starter_codes` | `id`, `problem_id (FK)`, `language`, `code`, `UNIQUE(problem_id, language)` | Language-specific starter templates loaded into Monaco. |
| `test_cases` | `id`, `problem_id (FK)`, `is_public (bool)`, `input_data (text)`, `expected_output (text)`, `weight (float)`, `order_index (int)` | Public examples (`is_public=true`) and strictly server-side hidden cases (`is_public=false`). |
| `tests` | `id`, `title`, `description`, `opens_at`, `closes_at`, `duration_minutes`, `allowed_languages (JSONB)`, `max_submissions_per_problem`, `scoring_mode (partial/all_or_nothing)`, `aggregation_mode (best/last)`, `wrong_attempt_penalty`, `access_code`, `access_password_hash`, `results_released`, `show_standings`, `show_ai_feedback`, `created_by (FK)` | Timed assessments composed from the question bank. |
| `test_problems` | `id`, `test_id (FK)`, `problem_id (FK)`, `order_index`, `marks_override`, `UNIQUE(test_id, problem_id)` | Ordered problem membership in a test. |
| `test_enrollments` | `id`, `test_id (FK)`, `student_id (FK)`, `started_at`, `expires_at`, `auto_submitted_at`, `UNIQUE(test_id, student_id)` | Tracks student assignment/join state and personal deadline (`min(started_at + duration, closes_at)`). |
| `drafts` | `id`, `student_id`, `test_id`, `problem_id`, `language`, `code`, `updated_at`, `UNIQUE(student_id, test_id, problem_id, language)` | Autosaved editor contents; viewable by Teachers during/after test (`FR-SOLVE-06`). |
| `submissions` | `id`, `student_id`, `test_id`, `problem_id`, `language`, `code`, `is_auto_submitted`, `status (queued/running/finished)`, `overall_verdict`, `passed_count`, `total_count`, `execution_score`, `ai_score`, `final_score`, `override_score`, `teacher_feedback`, `flagged_for_review`, `flag_reason`, `execution_time_ms`, `memory_kb`, `created_at`, `finished_at` | Official submissions; indexed by `(test_id, student_id, problem_id)` and `status`. |
| `submission_test_results` | `id`, `submission_id (FK)`, `test_case_id (FK)`, `verdict`, `time_ms`, `memory_kb`, `actual_output_snippet`, `error_message` | Per-case results; student serializer strips all fields except `verdict`, `time_ms`, `memory_kb`, `is_public=false` for hidden cases. |
| `ai_judge_assessments` | `id`, `submission_id (UNIQUE FK)`, `status (completed/unavailable)`, `assessment`, `score`, `reasoning`, `detected_issues (JSONB)`, `time_complexity`, `space_complexity`, `quality_notes`, `confidence`, `model_name`, `prompt_version`, `raw_response (text)`, `created_at` | Full AI Judge output and audit metadata (`FR-AI-09`). |
| `integrity_events` | `id`, `student_id`, `test_id`, `problem_id`, `event_type (tab_switch/focus_loss/paste/fullscreen_exit)`, `metadata (JSONB)`, `created_at` | Optional integrity telemetry surfaced on Teacher submission page (`FR-INT`). |
| `email_logs` | `id`, `recipient`, `email_type`, `subject`, `status (pending/sent/failed)`, `attempts`, `last_error`, `sent_at`, `created_at` | Audit & retry log for all 6 background email types. |

---

## 4. API & Real-Time Surface Map

| Prefix / Route | Auth / Role | Core Responsibilities |
| --- | --- | --- |
| `GET /health` | Public | Returns DB, Redis, Worker heartbeat, and Runner health JSON (`NFR-REL-01`). |
| `POST /admin/login` | Public → `admin` | Dedicated Admin login endpoint; rejects Teacher/Student accounts; audit-logged. |
| `/api/v1/admin/*` | `admin` only | User CRUD, CSV student bulk import, platform settings, queue/worker/runner monitor, audit log viewer. |
| `/api/v1/auth/*` | Public / Auth | Register, email verification, login, logout, forgot/reset password, CSRF/session refresh. |
| `/api/v1/problems/*` | `teacher`, `admin` | Problem CRUD, starter code, public/hidden test cases, ZIP/JSON/CSV bulk upload, reference validation & publish gate, AI test case assistant. |
| `/api/v1/tests/*` | `teacher`, `admin` | Create/configure timed tests, assign students, view unsubmitted drafts, inspect submissions, rejudge, override marks/feedback, release results/standings, analytics, CSV export. |
| `/api/v1/solve/*` | `student` (enrolled) | List assigned/available tests, join with access code, fetch problem (public tests ONLY), server clock sync, autosave/load drafts, `POST /run` (rate-limited), `POST /submit` (1 active + max limit), log integrity events, view own history & released results. |
| `WS /api/v1/ws/submissions/{id}` (or SSE) | Owner / `teacher` / `admin` | Live `queued` → `running` → `finished` updates (`FR-SOLVE-05`). |

---

## 5. Sandbox Execution & Output Comparison Specification

### 5.1 Container Hardening Flags (`FR-EXEC-04..06`)
Every compile or test execution spawns a fresh container with:
- `--network=none` (zero outbound or internal network access)
- `--user 65534:65534` (unprivileged `nobody` user)
- `--read-only` root filesystem + bounded `--tmpfs /work:rw,nosuid,nodev,size=64m` (executable flag only during compile/run of compiled binary inside `/work`, cleaned up immediately via container removal)
- `--cap-drop=ALL` and `--security-opt=no-new-privileges:true`
- `--pids-limit=<configured_max_pids>` (blocks fork bombs)
- `--memory=<limit_kb>` and `--memory-swap=<limit_kb>` (prevents swap evasion; OOMKilled → `MLE`)
- `--cpus=<cpu_quota>` + strict wall-clock kill timer (`TLE`)
- Output cap enforced on captured `stdout`/`stderr` streams (`OLE` when exceeded)
- Guaranteed `docker rm -f <container_id>` in `finally` block.

### 5.2 Verdict Mapping Precedence
1. **Runner/Docker Failure** → `Internal Error` (never blamed on student; job requeued up to max retries).
2. **Compile Step Failure / Compile Timeout** → `Compilation Error` (compiler stderr sanitized and capped).
3. **Output Size > Max Output Bytes** → `Output Limit Exceeded` (`OLE`).
4. **Wall/CPU Time > Limit** → `Time Limit Exceeded` (`TLE`).
5. **OOM Killed or Memory > Limit** → `Memory Limit Exceeded` (`MLE`).
6. **Non-Zero Exit Code / Signal (SIGSEGV, SIGFPE, etc.)** → `Runtime Error` (`RE`).
7. **External Comparison Fails** → `Wrong Answer` (`WA`).
8. **External Comparison Passes** → `Accepted` (`AC`).

### 5.3 Output Comparison Modes (`FR-PROB-05`)
1. **`exact`:** Byte-for-byte string equality after normalizing `\r\n` → `\n`.
2. **`ignore_trailing_whitespace` *(default)*:** Normalize `\r\n` → `\n`, strip trailing whitespace per line, strip trailing empty lines.
3. **`token`:** Split both outputs on any whitespace into ordered tokens and assert exact token sequence equality.
4. **`float_tolerance`:** Tokenize both outputs; numeric tokens pass if `abs(a - b) <= epsilon` or relative error `<= epsilon` (handling `NaN`/`Inf` safely); non-numeric tokens must match exactly.
