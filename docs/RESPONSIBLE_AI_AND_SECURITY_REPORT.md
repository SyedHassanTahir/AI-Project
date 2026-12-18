# Responsible AI and Security Report (Section 8 Deliverable)

**Course:** AI-Driven Software Development  
**Project:** Online Code Judge Platform  
**Target Length:** 3–5 Pages (Final Submission with Attached ZAP & Simulation Reports)  
**Related Docs:** [PRD.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/PRD.md) | [docs/ARCHITECTURE.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/docs/ARCHITECTURE.md) | [docs/AI_USAGE_LOG.md](file:///d:/Semester%206/AI%20driven%20lab/AI%20Project/docs/AI_USAGE_LOG.md)

---

## Executive Summary
*(Summarize platform security architecture, dual-judge governance model, key empirical findings from fairness benchmarks, OWASP ZAP baseline remediation, and the 50-user load simulation once Phase 7 completes.)*

---

## 1. Fairness of the AI Judge

### 1.1 Evaluation Methodology
To test whether the AI Judge exhibits bias toward specific programming languages, variable naming conventions, comment verbosity, or code length, we evaluate functionally equivalent correct solutions across:
- **Languages:** Python 3, C++17, Java 21, and JavaScript (Node.js)
- **Coding Styles:**
  1. Concise / idiomatic (minimal comments)
  2. Verbose / well-commented (explicit docstrings and helper functions)
  3. Minimalist / short variable names (competitive-programming style)
  4. Brute-force vs. optimal complexity (within/outside constraints)

### 1.2 Agreement & Score Variance Evidence
> **[Phase 7 Evidence Placeholder]:** Populate with real measured scores and Execution-vs-AI agreement rates from running our AI Judge prompt on the curated benchmark set.

| Problem & Solution Style | Language | Execution Verdict | AI Assessment | AI Score | Variance / Bias Observation |
| --- | --- | :---: | :---: | :---: | --- |
| *Two Sum — Idiomatic* | Python | `AC` | *Pending* | *Pending* | *Pending Phase 5/7 run* |
| *Two Sum — Verbose + Comments* | Python | `AC` | *Pending* | *Pending* | *Pending Phase 5/7 run* |
| *Two Sum — Short Var Names* | C++17 | `AC` | *Pending* | *Pending* | *Pending Phase 5/7 run* |
| *Two Sum — Idiomatic* | Java 21 | `AC` | *Pending* | *Pending* | *Pending Phase 5/7 run* |
| *Two Sum — Idiomatic* | JS (Node) | `AC` | *Pending* | *Pending* | *Pending Phase 5/7 run* |

**Measured Execution-vs-AI Agreement Rate:** *Pending Phase 7 run (`X / Y` submissions agreed; remaining disagreements analyzed).*

---

## 2. Reliability of AI-Generated Test Cases (`FR-AI-04`)

- **Why the AI Never Generates Expected Outputs:** Large Language Models frequently hallucinate arithmetic, modular arithmetic, or edge-case outputs when asked to mentally trace algorithms. Therefore, our AI Test Case Assistant (`prompts/ai_test_assistant_v1.md`) generates **candidate inputs only**.
- **Reference-Solution Oracle:** Every AI-proposed input is executed against the teacher's verified **reference solution** inside the self-hosted `runner`. Only outputs produced by the reference solution are paired with the input.
- **Human-in-the-Loop Gate:** No AI-generated test case enters a problem automatically; the teacher inspects each `(name, category, input, reference_output)` pair and explicitly approves it as `public` or `hidden`.
- **Caught Failure Modes:** *[Document concrete invalid/out-of-constraint inputs proposed by the AI during Phase 5/6 testing and how input validation + teacher review caught them.]*

---

## 3. Transparency & Human Oversight (`FR-SCORE-03..06`, `FR-AI-09`)

1. **Clear Student Disclosure:** Students are informed before submitting that an automated AI Judge assists with code quality and honesty review alongside deterministic test execution.
2. **Configurable Hybrid Weighting:** Teachers configure the exact weighting per problem (e.g., `80% execution / 20% AI`, or `100% / 0%` to disable AI scoring impact), and Admin can toggle AI features globally.
3. **Disagreement Flagging:** When execution and AI results diverge sharply (e.g., `AC` on all tests yet AI flags hard-coding or constraint violations), the submission is automatically flagged for mandatory teacher review.
4. **Teacher Final Authority:** Teachers can override any score, author feedback, rejudge submissions, control whether AI feedback is shown to students, and decide when results are released. Every override and release is logged in `AuditLog`.
5. **Audit Trail:** Every AI invocation persists `model_name`, `prompt_version`, `raw_response`, status (`completed`/`unavailable`), and timestamp.

---

## 4. Privacy & Data Minimization (`FR-AI-01`)

| Data Element | Sent to AI Provider? | Justification & Control |
| --- | :---: | --- |
| Problem statement, constraints, judge marking notes | **Yes** | Needed for algorithmic & complexity evaluation. |
| Submission language & student source code | **Yes** | Subject of code quality and honesty evaluation; wrapped in untrusted delimiters. |
| Overall verdict, pass count, public test case outcomes | **Yes** | Helps AI identify hard-coding of public examples. |
| **Hidden test case inputs & expected outputs** | **NEVER** | Excluded at query/serializer boundary before constructing prompt payload. |
| **Student name, email, user ID, IP address** | **NEVER** | Stripped by outbound DTO; verified by automated payload inspection tests (`TEST-06`). |

---

## 5. Academic Integrity (`FR-AI-05`, `FR-INT-01..02`)

- **Controlled AI Assistance:** Optional student AI hints are restricted to high-level nudges (never full solutions), capped by a per-problem usage limit, and logged for teacher visibility.
- **Delayed Feedback Disclosure:** AI Judge reasoning is withheld until after the teacher releases results (and only if the teacher enables AI feedback visibility).
- **Transparent Integrity Monitoring:** During active tests, the solve view records tab switches, window focus loss, paste events, and fullscreen exits. Students see an explicit pre-test and in-test banner explaining this monitoring, and teachers inspect event timelines alongside submissions rather than relying on automated accusations.

---

## 6. Sandbox Threat Model (`FR-EXEC-04..07`, `TEST-05`)

| Threat / Attack Vector | Potential Impact | Enforced Control in `runner` / Sandbox |
| --- | --- | --- |
| **Infinite Loop / CPU Starvation** | Worker hangs; denial of service for other students | Per-run wall-clock & CPU timeout (`TLE`), container killed & removed. |
| **Fork Bomb / Process Exhaustion** | Host PID table exhaustion | `--pids-limit` enforced per container; kernel blocks new forks. |
| **Memory Bomb (`MLE`)** | Host OOM kills web/DB containers | `--memory` & equal `--memory-swap` limit; cgroup OOM kills container (`MLE`). |
| **Output Flood (`OLE`)** | Disk/log exhaustion or memory spike | Bounded `stdout`/`stderr` byte cap terminates and truncates (`OLE`). |
| **Host Filesystem / Env / Secret Read** | Exposure of DB credentials, API keys, or `/etc` | Fresh container, non-root UID (`65534`), `--read-only` root FS, empty app env, `--cap-drop=ALL`. |
| **Outbound Network / Lateral Movement** | SSRF to `db`, `web`, `mailpit`, or external exfiltration | `--network=none` disables all network interfaces except loopback. |
| **Disk Fill Attack** | Exhausting host storage | `--read-only` root FS + bounded `--tmpfs /work` size limit. |
| **Hidden Test File Discovery** | Student reads hidden inputs/answers from disk | Hidden inputs passed strictly via `stdin`; expected outputs never enter sandbox. |
| **Docker Socket Compromise (`FR-EXEC-07`)** | Container escape via host Docker API | `web` has **zero** access to `/var/run/docker.sock`. Only minimal isolated `runner` manages containers (mitigated via restricted socket proxy / rootless Docker / gVisor guidance). |

---

## 7. Security Audit Summary (`NFR-SEC-01`, `TEST-09`)

### 7.1 OWASP Top 10 & Static Analysis Controls
- **SQL Injection:** Parameterized SQLAlchemy ORM queries throughout.
- **XSS:** React JSX escaping, Markdown sanitization, strict `Content-Security-Policy` headers.
- **CSRF & Session Security:** HttpOnly, SameSite session cookies + CSRF validation; Argon2id password hashing; Redis login lockouts; separate `/admin/login`.
- **Broken Access Control / IDOR:** Server-side RBAC decorators and resource-ownership queries (`TEST-02`, `TEST-03`).

### 7.2 OWASP ZAP & Vulnerability Scan Findings
> **[Phase 7/8 Evidence Placeholder]:** Summarize ZAP baseline alerts, `bandit` / `pip-audit` / `npm audit` / Trivy findings, and exact fixes applied before release.

| Tool | Finding ID / Rule | Severity | Description | Fix Applied & Status |
| --- | --- | :---: | --- | --- |
| *OWASP ZAP* | *Pending Phase 7 scan* | *—* | *—* | *Pending* |
| *Trivy / Audit* | *Pending Phase 8 scan* | *—* | *—* | *Pending* |

---

## Appendices (To Be Attached in Phase 7/8)
- **Appendix A:** OWASP ZAP Baseline Report (`docs/reports/zap_report.html` / `.md`)
- **Appendix B:** 50-Virtual-User Load Simulation Report (`docs/reports/simulation_report.md`)
