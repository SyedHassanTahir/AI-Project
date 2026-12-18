# Contributing Guide — Online Code Judge Platform

This project follows strict engineering, security, and academic governance rules defined in [PRD.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/PRD.md) (`RULE-01`..`RULE-09`).

---

## 1. Team & Git Policy (`RULE-01`, `RULE-07`)

- **Team Size:** Exactly **2 students** (`Member A` and `Member B`).
- **Protected `main` Branch:** Direct pushes to `main` are prohibited once Phase 0 CI is active. All work lands through Pull Requests.
- **Branch Naming Convention:**
  - `feat/<area>` — new features (e.g., `feat/sandbox-runner`, `feat/solve-view`)
  - `fix/<issue>` — bug or security fixes (e.g., `fix/hidden-test-dto-leak`)
  - `test/<suite>` — test suites & simulation (e.g., `test/malicious-submissions`)
  - `docs/<topic>` — documentation, logs, reports
- **Commit Attribution & Style:**
  - Both members must have regular, meaningful commits across the repository.
  - Use clear imperative commit messages: `<type>(<scope>): <short summary>` (e.g., `feat(runner): enforce pids-limit and read-only rootfs`).
- **Peer Review:** Every PR must be reviewed and approved by the other team member before merge.

---

## 2. Pull Request Checklist

Before opening or approving a PR, verify every item below:

- [ ] **Scope & Tests:** Relevant unit/integration/security tests added or updated and passing inside Docker.
- [ ] **Coverage:** Backend line coverage remains **≥ 70%** (`TEST-12`).
- [ ] **Zero Secrets (`RULE-09`):** No API keys, tokens, passwords, or `.env` files committed. New env vars added to `.env.example`.
- [ ] **Server-Side RBAC & Hidden Isolation (`FR-PROB-03`):** Student endpoints/DTOs/logs/AI payloads never include hidden test inputs or expected outputs.
- [ ] **No Real LLM Calls in Tests (`TEST-06`):** Automated tests use `MockLLMProvider` or explicit mocks.
- [ ] **Documentation Sync:**
  - Updated [MEMORY.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/MEMORY.md) (module tracker + change log).
  - Updated [DECISIONS.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/DECISIONS.md) if any architectural or AI-design decision changed.
  - Logged significant AI-assisted sessions (and any AI bugs found/fixed) in [docs/AI_USAGE_LOG.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/docs/AI_USAGE_LOG.md).

---

## 3. Code Quality & Security Standards

- **Web Container Isolation:** Never mount `/var/run/docker.sock` inside the `web` service (`FR-EXEC-07`).
- **Parameterized Queries Only:** Never build SQL strings via interpolation (`NFR-SEC-01`).
- **Untrusted Inputs:** Treat all student source code, uploaded ZIP/CSV/JSON files, and Markdown problem statements as untrusted input (validate sizes, sanitize rendered HTML, isolate student code inside delimiters for LLM prompts).
- **Migrations & Seeding:** Any DB model change must ship with an Alembic migration and verify idempotency with the seeder (`DEVOPS-03`, `DEVOPS-04`).
