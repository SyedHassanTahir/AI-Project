# Seed Data Packs

## `ibrahim_problems.json` (Member B — Ibrahim Wasim, Problems 6–10)
Complete problem specifications per `TEAM_DIVISION.md` §3.1 and `DEVOPS-05`:
- **Problem 6:** Maximum Subarray Sum (`easy`, `ignore_trailing_whitespace`, 2 public / 10 hidden)
- **Problem 7:** Run-Length String Compression (`easy`, `exact`, 2 public / 8 hidden)
- **Problem 8:** Sliding Window Maximum (`hard`, `token`, 2 public / 8 hidden)
- **Problem 9:** Minimum Coins to Make Amount (`medium`, `ignore_trailing_whitespace`, 2 public / 8 hidden)
- **Problem 10:** Closest Pair Distance in 2D (`medium`, `float_tolerance`, `epsilon=1e-6`, 2 public / 8 hidden)

Each problem includes starter code for `python`, `cpp`, `java`, and `javascript`, a Python reference solution (`reference_solution_code`), and a JavaScript reference solution (`reference_solutions_by_lang.javascript`) used to verify every expected output locally via Node.js:

```bash
node scripts/verify_ibrahim_problems.mjs
```

> Syed Hassan Tahir (Member A) can load this JSON pack directly in the Phase 6 demo seeder alongside Problems 1–5 and run every Python reference solution through the real Phase 3 sandboxed runner (`TEST-11`).
