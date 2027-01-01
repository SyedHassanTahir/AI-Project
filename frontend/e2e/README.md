# Playwright E2E Suite (`TEST-08`)

Scaffolded for Ibrahim Wasim (Member B) covering currently implemented auth, RBAC routing, separate `/admin/login`, and friendly 403/404 pages, plus an env-gated Teacher Problem Bank smoke test.

## Running Locally
Install Playwright inside `frontend/` (kept separate from the production Docker image):

```bash
npm install -D @playwright/test
npx playwright install chromium
E2E_BASE_URL=http://127.0.0.1:3000 npx playwright test
```

Optionally enable authenticated smoke checks:

```bash
E2E_TEACHER_EMAIL=teacher@ocj.example.com E2E_TEACHER_PASSWORD=<password> npx playwright test
```

> Full end-to-end journey (`Admin → Teacher → Student → Live Verdict → Teacher Release`) will be expanded here after Phase 3 (`runner/`, `worker/`), Phase 4 (timed tests & Monaco solve view), and Phase 5 (AI Judge & release) are merged.
