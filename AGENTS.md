# AI Agent Workspace Instructions (`AGENTS.md`)

Any AI coding assistant operating in this repository MUST follow these rules and read the project context before modifying code or documents.

---

## 1. Mandatory Session Startup Context

Before proposing or implementing changes, read:
1. [MEMORY.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/MEMORY.md) — Current phase, existing files, module status, and open blockers.
2. [DECISIONS.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/DECISIONS.md) — Accepted and proposed ADRs (`ADR-001`..`ADR-009`).
3. [PRD.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/PRD.md) — Authoritative requirements and verification gates.

---

## 2. Non-Negotiable Engineering & Security Invariants

1. **Zero Hidden Test Leakage (`FR-PROB-03`, `TEST-03`):**
   - Hidden test `input_data` and `expected_output` must **never** appear in student API responses, HTML/JS bundles, student error messages, sandbox filesystems, or outbound AI Judge payloads.
   - Use dedicated student response schemas that omit hidden details completely.
2. **Container & Docker Socket Isolation (`FR-EXEC-05..07`):**
   - The `web` service must **never** have access to `/var/run/docker.sock`.
   - Every student execution must run in a fresh disposable container with `--network=none`, non-root UID, `--read-only` root FS + bounded `tmpfs`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, and strict CPU, memory, PID, output-size, compile-time, and wall-time limits.
   - Output comparison happens **outside** the sandbox.
3. **Server-Side RBAC & Ownership (`Section 2`, `NFR-SEC-01`):**
   - Enforce `Admin`, `Teacher`, and `Student` permissions and ownership checks on the server for every route and WebSocket/SSE channel.
   - Admin uses a separate login route (`/admin/login`).
4. **AI Judge Safety & Resilience (`FR-AI-01..09`, `TEST-06`):**
   - Never send student names, emails, or hidden test data to external LLM providers.
   - Validate AI JSON strictly; retry bounded times, then fall back to `unavailable` without blocking the execution verdict, and flag for manual review.
   - Isolate student code in prompt delimiters (`prompts/ai_judge_v1.md`) to resist prompt injection.
   - Automated tests must **never** call a real LLM provider—always inject `MockLLMProvider`.
   - Expected outputs in the AI Test Case Assistant must **always** come from executing the teacher's reference solution, never from the LLM.
5. **Zero Hard-Coded Secrets (`RULE-09`, `DEVOPS-05`):**
   - Never commit API keys or default passwords. Read admin seed credentials from environment variables and fail closed in production if unset.
6. **Single-Command Docker & Self-Hosting (`RULE-04`, `RULE-05`):**
   - Everything runs via `docker compose up` with zero external compiler APIs.

---

## 3. Mandatory Bookkeeping After Work

- **Update [MEMORY.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/MEMORY.md):** Update the module tracker, schema/env/prompt contracts, and append a dated Change Log entry.
- **Update [DECISIONS.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/DECISIONS.md):** Record any new architectural choice, trade-off, or stack deviation as a numbered ADR.
- **Log Significant AI Usage (`docs/AI_USAGE_LOG.md`):** Remind the user (or append structured draft notes clearly marked for human review) whenever a significant AI interaction occurs—especially when AI-generated code had bugs or security flaws that were caught and corrected.
- **Never Fabricate Test Results or Metrics:** Only record `Pass`/`Fail` outcomes, coverage numbers, ZAP findings, or simulation timings in `docs/TEST_CASES.md` and reports after actually running and observing them.
