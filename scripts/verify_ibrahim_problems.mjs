#!/usr/bin/env node
/**
 * Executes the JavaScript reference solution for every problem in
 * backend/app/seed_data/ibrahim_problems.json against ALL public & hidden
 * test cases using the exact comparison mode declared on each problem.
 */
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { resolve } from "node:path";

const dataPath = resolve(process.cwd(), "backend/app/seed_data/ibrahim_problems.json");
const pack = JSON.parse(readFileSync(dataPath, "utf8"));

const REQUIRED_LANGS = ["python", "cpp", "java", "javascript"];

function normalizeLineEndings(s) {
  return s.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
}

function compareOutputs(actual, expected, mode, epsilon = 1e-6) {
  const a = normalizeLineEndings(actual);
  const e = normalizeLineEndings(expected);

  if (mode === "exact") {
    return a === e;
  }
  if (mode === "ignore_trailing_whitespace") {
    const clean = (text) =>
      text
        .split("\n")
        .map((line) => line.replace(/[ \t]+$/g, ""))
        .join("\n")
        .replace(/\n+$/g, "");
    return clean(a) === clean(e);
  }
  if (mode === "token") {
    const ta = a.trim() ? a.trim().split(/\s+/) : [];
    const te = e.trim() ? e.trim().split(/\s+/) : [];
    return ta.length === te.length && ta.every((v, i) => v === te[i]);
  }
  if (mode === "float_tolerance") {
    const ta = a.trim() ? a.trim().split(/\s+/) : [];
    const te = e.trim() ? e.trim().split(/\s+/) : [];
    if (ta.length !== te.length) return false;
    return ta.every((tokA, i) => {
      const tokE = te[i];
      const na = Number(tokA);
      const ne = Number(tokE);
      if (Number.isNaN(na) || Number.isNaN(ne)) return false;
      if (!Number.isFinite(na) || !Number.isFinite(ne)) return na === ne;
      return Math.abs(na - ne) <= epsilon * Math.max(1, Math.abs(ne));
    });
  }
  throw new Error(`Unknown comparison_mode: ${mode}`);
}

let totalCases = 0;
let passedCases = 0;
let failures = 0;

for (const prob of pack.problems) {
  const pubCount = prob.test_cases.filter((tc) => tc.is_public).length;
  const hidCount = prob.test_cases.filter((tc) => !tc.is_public).length;
  const langs = new Set(prob.starter_codes.map((sc) => sc.language));
  const missingLangs = REQUIRED_LANGS.filter((l) => !langs.has(l));
  const jsRef = prob.reference_solutions_by_lang?.javascript;

  if (pubCount < 2 || hidCount < 8 || missingLangs.length > 0 || !jsRef) {
    console.error(
      `[SCHEMA FAIL] #${prob.problem_number} ${prob.title}: pub=${pubCount}, hid=${hidCount}, missingLangs=${missingLangs.join(",")}, hasJsRef=${Boolean(jsRef)}`
    );
    failures += 1;
    continue;
  }

  let probPassed = 0;
  for (let i = 0; i < prob.test_cases.length; i++) {
    const tc = prob.test_cases[i];
    totalCases += 1;
    const res = spawnSync(process.execPath, ["-e", jsRef], {
      input: tc.input_data,
      encoding: "utf8",
      timeout: 5000,
    });
    if (res.status !== 0) {
      console.error(
        `[RUNTIME FAIL] #${prob.problem_number} case #${i + 1}: exit=${res.status} stderr=${res.stderr}`
      );
      failures += 1;
      continue;
    }
    const ok = compareOutputs(
      res.stdout,
      tc.expected_output,
      prob.comparison_mode,
      prob.float_epsilon
    );
    if (!ok) {
      console.error(
        `[WA] #${prob.problem_number} ${prob.title} case #${i + 1} (${tc.is_public ? "public" : "hidden"}) mode=${prob.comparison_mode}\n  expected: ${JSON.stringify(tc.expected_output)}\n  actual:   ${JSON.stringify(res.stdout)}`
      );
      failures += 1;
    } else {
      passedCases += 1;
      probPassed += 1;
    }
  }

  console.log(
    `[OK] #${prob.problem_number} ${prob.title} (${prob.comparison_mode}) — ${probPassed}/${prob.test_cases.length} cases verified (pub=${pubCount}, hid=${hidCount})`
  );
}

console.log(`\nSummary: ${passedCases}/${totalCases} cases passed, ${failures} failure(s).`);
if (failures > 0) process.exit(1);
