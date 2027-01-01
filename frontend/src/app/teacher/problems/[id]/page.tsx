"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Circle,
  Code2,
  Eye,
  FileCode2,
  FlaskConical,
  Lock,
  Pencil,
  Save,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { MarkdownViewer } from "@/components/MarkdownViewer";
import { Navbar } from "@/components/Navbar";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  BulkUploadResult,
  ComparisonMode,
  ProblemDifficulty,
  ProblemStaffRead,
  TestCaseStaff,
  UserPublic,
} from "@/types/api";

type TabId = "details" | "code" | "tests";

const LANGUAGES = ["python", "cpp", "java", "javascript", "c"] as const;

export default function TeacherProblemEditorPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const problemId = params.id;

  const [user, setUser] = useState<UserPublic | null>(null);
  const [problem, setProblem] = useState<ProblemStaffRead | null>(null);
  const [activeTab, setActiveTab] = useState<TabId>("details");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Editable form state
  const [title, setTitle] = useState("");
  const [statementMd, setStatementMd] = useState("");
  const [inputFormat, setInputFormat] = useState("");
  const [outputFormat, setOutputFormat] = useState("");
  const [constraints, setConstraints] = useState("");
  const [difficulty, setDifficulty] = useState<ProblemDifficulty>("medium");
  const [tagsText, setTagsText] = useState("");
  const [timeLimitMs, setTimeLimitMs] = useState(2000);
  const [memoryLimitKb, setMemoryLimitKb] = useState(262144);
  const [maxMarks, setMaxMarks] = useState(100);
  const [comparisonMode, setComparisonMode] = useState<ComparisonMode>(
    "ignore_trailing_whitespace"
  );
  const [floatEpsilon, setFloatEpsilon] = useState(1e-6);
  const [stopOnFirstFail, setStopOnFirstFail] = useState(false);
  const [countPublicInScore, setCountPublicInScore] = useState(false);
  const [aiWeightPct, setAiWeightPct] = useState(20);
  const [markingNotes, setMarkingNotes] = useState("");
  const [refLang, setRefLang] = useState("python");
  const [refCode, setRefCode] = useState("");
  const [starterMap, setStarterMap] = useState<Record<string, string>>({});
  const [selectedLang, setSelectedLang] = useState<string>("python");

  // New test case state
  const [tcPublic, setTcPublic] = useState(false);
  const [tcInput, setTcInput] = useState("");
  const [tcExpected, setTcExpected] = useState("");
  const [tcWeight, setTcWeight] = useState(1);

  // Bulk upload state
  const [bulkFile, setBulkFile] = useState<File | null>(null);
  const [bulkResult, setBulkResult] = useState<BulkUploadResult | null>(null);

  // Inline edit test case state
  const [editingCaseId, setEditingCaseId] = useState<string | null>(null);
  const [editPublic, setEditPublic] = useState(false);
  const [editInput, setEditInput] = useState("");
  const [editExpected, setEditExpected] = useState("");
  const [editWeight, setEditWeight] = useState(1);
  // Reference verification state
  const [verifying, setVerifying] = useState(false);
  const [verifySummary, setVerifySummary] = useState<{
    verified: boolean;
    overall_verdict: string;
    passed_count: number;
    total_count: number;
    cases: {
      test_case_id: string;
      order_index: number;
      is_public: boolean;
      verdict: string;
      time_ms: number;
      reason: string | null;
    }[];
  } | null>(null);

  const hydrate = useCallback((p: ProblemStaffRead) => {
    setProblem(p);
    setTitle(p.title);
    setStatementMd(p.statement_md);
    setInputFormat(p.input_format);
    setOutputFormat(p.output_format);
    setConstraints(p.constraints);
    setDifficulty(p.difficulty);
    setTagsText(p.tags.join(", "));
    setTimeLimitMs(p.time_limit_ms);
    setMemoryLimitKb(p.memory_limit_kb);
    setMaxMarks(p.max_marks);
    setComparisonMode(p.comparison_mode);
    setFloatEpsilon(p.float_epsilon);
    setStopOnFirstFail(p.stop_on_first_fail);
    setCountPublicInScore(p.count_public_in_score);
    setAiWeightPct(p.ai_weight_pct);
    setMarkingNotes(p.marking_notes);
    setRefLang(p.reference_solution_lang);
    setRefCode(p.reference_solution_code);
    const nextMap: Record<string, string> = {};
    for (const sc of p.starter_codes) {
      nextMap[sc.language] = sc.code;
    }
    setStarterMap(nextMap);
  }, []);

  const loadProblem = useCallback(async () => {
    const data = await apiFetch<ProblemStaffRead>(`/api/v1/problems/${problemId}`);
    hydrate(data);
  }, [problemId, hydrate]);

  useEffect(() => {
    apiFetch<UserPublic>("/api/v1/auth/me")
      .then(async (me) => {
        if (me.role !== "teacher" && me.role !== "admin") {
          router.replace("/forbidden");
          return;
        }
        setUser(me);
        await loadProblem();
      })
      .catch(() => router.replace("/login"))
      .finally(() => setLoading(false));
  }, [router, loadProblem]);

  async function handleSave() {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const starter_codes = LANGUAGES.filter((lang) => starterMap[lang] !== undefined).map(
        (lang) => ({ language: lang, code: starterMap[lang] || "" })
      );
      const updated = await apiFetch<ProblemStaffRead>(`/api/v1/problems/${problemId}`, {
        method: "PATCH",
        body: JSON.stringify({
          title,
          statement_md: statementMd,
          input_format: inputFormat,
          output_format: outputFormat,
          constraints,
          difficulty,
          tags: tagsText
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
          time_limit_ms: timeLimitMs,
          memory_limit_kb: memoryLimitKb,
          max_marks: maxMarks,
          comparison_mode: comparisonMode,
          float_epsilon: floatEpsilon,
          stop_on_first_fail: stopOnFirstFail,
          count_public_in_score: countPublicInScore,
          ai_weight_pct: aiWeightPct,
          marking_notes: markingNotes,
          reference_solution_lang: refLang,
          reference_solution_code: refCode,
          starter_codes,
        }),
      });
      hydrate(updated);
      setNotice("Problem saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save problem.");
    } finally {
      setSaving(false);
    }
  }

  async function handleVerifyReference() {
    setVerifying(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<{
        verified: boolean;
        overall_verdict: string;
        passed_count: number;
        total_count: number;
        cases: {
          test_case_id: string;
          order_index: number;
          is_public: boolean;
          verdict: string;
          time_ms: number;
          reason: string | null;
        }[];
      }>(`/api/v1/problems/${problemId}/verify-reference`, { method: "POST" });
      setVerifySummary(res);
      if (res.verified) {
        setNotice(
          `Reference solution verified: ${res.passed_count}/${res.total_count} cases Accepted.`
        );
      } else {
        setError(
          `Verification failed (${res.overall_verdict}): ${res.passed_count}/${res.total_count} passed.`
        );
      }
      await loadProblem();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Verification request failed.");
    } finally {
      setVerifying(false);
    }
  }

  async function handlePublish() {
    setError(null);
    setNotice(null);
    try {
      const updated = await apiFetch<ProblemStaffRead>(`/api/v1/problems/${problemId}/publish`, {
        method: "POST",
      });
      hydrate(updated);
      setNotice("Problem published.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Cannot publish problem yet.");
    }
  }

  async function handleAddTestCase(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiFetch<TestCaseStaff>(`/api/v1/problems/${problemId}/test-cases`, {
        method: "POST",
        body: JSON.stringify({
          is_public: tcPublic,
          input_data: tcInput,
          expected_output: tcExpected,
          weight: tcWeight,
        }),
      });
      setTcInput("");
      setTcExpected("");
      setTcWeight(1);
      setNotice(`Added ${tcPublic ? "public" : "hidden"} test case.`);
      await loadProblem();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add test case.");
    }
  }

  async function handleDeleteTestCase(caseId: string) {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/problems/${problemId}/test-cases/${caseId}`, {
        method: "DELETE",
      });
      if (editingCaseId === caseId) setEditingCaseId(null);
      setNotice("Test case deleted.");
      await loadProblem();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete test case.");
    }
  }

  function startEditTestCase(tc: TestCaseStaff) {
    setEditingCaseId(tc.id);
    setEditPublic(tc.is_public);
    setEditInput(tc.input_data);
    setEditExpected(tc.expected_output);
    setEditWeight(tc.weight);
  }

  async function handleUpdateTestCase(e: FormEvent) {
    e.preventDefault();
    if (!editingCaseId) return;
    setError(null);
    setNotice(null);
    try {
      await apiFetch<TestCaseStaff>(
        `/api/v1/problems/${problemId}/test-cases/${editingCaseId}`,
        {
          method: "PATCH",
          body: JSON.stringify({
            is_public: editPublic,
            input_data: editInput,
            expected_output: editExpected,
            weight: editWeight,
          }),
        }
      );
      setEditingCaseId(null);
      setNotice("Test case updated. Reference verification status reset until re-verified.");
      await loadProblem();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update test case.");
    }
  }

  async function handleBulkUpload(e: FormEvent) {
    e.preventDefault();
    if (!bulkFile) return;
    setError(null);
    setNotice(null);
    try {
      const formData = new FormData();
      formData.append("file", bulkFile);
      const result = await apiFetch<BulkUploadResult>(
        `/api/v1/problems/${problemId}/test-cases/bulk-upload`,
        { method: "POST", body: formData }
      );
      setBulkResult(result);
      setNotice(
        `Bulk upload complete: ${result.created_count} created, ${result.skipped_count} skipped.`
      );
      await loadProblem();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bulk upload failed.");
    }
  }

  if (loading || !user || !problem) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} />
        <main className="mx-auto max-w-7xl px-4 py-12 text-sm text-slate-500">
          Loading problem editor...
        </main>
      </div>
    );
  }

  const publicCases = problem.test_cases.filter((tc) => tc.is_public);
  const hiddenCases = problem.test_cases.filter((tc) => !tc.is_public);
  const readinessChecks = [
    { label: "Markdown statement written", ok: Boolean(statementMd.trim()) },
    { label: `Public examples (${publicCases.length}/2 min)`, ok: publicCases.length >= 2 },
    { label: `Hidden test cases (${hiddenCases.length}/8 min)`, ok: hiddenCases.length >= 8 },
    { label: "Reference solution saved", ok: Boolean(refCode.trim()) },
    {
      label: "Reference solution verified by runner (FR-PROB-08)",
      ok: problem.reference_verified,
      note: problem.reference_verified ? undefined : "Requires Phase 3 sandboxed runner",
    },
  ];

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <Link
              href="/teacher/problems"
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Problem Bank
            </Link>
            <h1 className="mt-1 text-2xl font-bold text-slate-900">{problem.title}</h1>
            <p className="text-xs text-slate-500">
              Status: <span className="font-semibold uppercase">{problem.status}</span> · Public:{" "}
              <span
                className={publicCases.length >= 2 ? "text-emerald-700 font-semibold" : "text-amber-700"}
              >
                {publicCases.length}/2+
              </span>{" "}
              · Hidden:{" "}
              <span
                className={hiddenCases.length >= 8 ? "text-emerald-700 font-semibold" : "text-amber-700"}
              >
                {hiddenCases.length}/8+
              </span>{" "}
              · Ref Verified: {problem.reference_verified ? "Yes" : "Pending Phase 3 Runner"}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={handleSave}
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <Save className="h-4 w-4" />
              {saving ? "Saving..." : "Save Changes"}
            </button>
            <button
              type="button"
              onClick={handleVerifyReference}
              disabled={verifying}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-300 bg-indigo-50 px-4 py-2 text-sm font-semibold text-indigo-800 hover:bg-indigo-100 disabled:opacity-50"
            >
              <FlaskConical className="h-4 w-4" />
              {verifying ? "Verifying..." : "Verify Reference"}
            </button>
            <button
              type="button"
              onClick={handlePublish}
              className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-2 text-sm font-semibold text-emerald-800 hover:bg-emerald-100"
            >
              <CheckCircle2 className="h-4 w-4" />
              Publish
            </button>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap gap-2">
          {(
            [
              { id: "details", label: "Statement & Settings", icon: FileCode2 },
              { id: "code", label: "Starter & Reference Code", icon: Code2 },
              { id: "tests", label: `Test Cases (${problem.test_cases.length})`, icon: FlaskConical },
            ] as const
          ).map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setActiveTab(id)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
                activeTab === id
                  ? "bg-slate-900 text-white"
                  : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}
        {notice && (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
            {notice}
          </div>
        )}
        {verifySummary && (
          <div className="mt-4 rounded-lg border border-slate-200 bg-white p-4 text-xs shadow-sm">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-slate-900">
                Reference Verification: {verifySummary.overall_verdict} ({verifySummary.passed_count}/
                {verifySummary.total_count})
              </span>
            </div>
            <ul className="mt-2 grid gap-1 sm:grid-cols-2 lg:grid-cols-4">
              {verifySummary.cases.map((c) => (
                <li
                  key={c.test_case_id}
                  className={`rounded px-2 py-1 ${
                    c.verdict === "Accepted"
                      ? "bg-emerald-50 text-emerald-800"
                      : "bg-red-50 text-red-700"
                  }`}
                >
                  #{c.order_index + 1} ({c.is_public ? "pub" : "hid"}): {c.verdict} ({c.time_ms}ms)
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* FR-PROB-08 Publish Readiness Gate Checklist */}
        <section className="mt-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
              Publish Readiness Checklist (FR-PROB-08)
            </h2>
            <span className="text-xs text-slate-500">
              {readinessChecks.filter((c) => c.ok).length}/{readinessChecks.length} checks passed
            </span>
          </div>
          <ul className="mt-2.5 grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
            {readinessChecks.map((check) => (
              <li
                key={check.label}
                className={`flex items-start gap-2 rounded-lg border px-2.5 py-2 text-xs ${
                  check.ok
                    ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                    : "border-amber-200 bg-amber-50/70 text-amber-900"
                }`}
              >
                {check.ok ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                ) : check.note ? (
                  <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                ) : (
                  <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-500" />
                )}
                <span>
                  <span className="block font-medium leading-tight">{check.label}</span>
                  {check.note && (
                    <span className="mt-0.5 block text-[10px] text-amber-700">{check.note}</span>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </section>

        {activeTab === "details" && (
          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div>
                <label className="block text-sm font-medium text-slate-700">Title</label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700">Difficulty</label>
                  <select
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value as ProblemDifficulty)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                  >
                    <option value="easy">Easy</option>
                    <option value="medium">Medium</option>
                    <option value="hard">Hard</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Time Limit (ms)</label>
                  <input
                    type="number"
                    min={100}
                    value={timeLimitMs}
                    onChange={(e) => setTimeLimitMs(Number(e.target.value))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Memory (KB)</label>
                  <input
                    type="number"
                    min={16384}
                    value={memoryLimitKb}
                    onChange={(e) => setMemoryLimitKb(Number(e.target.value))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                  />
                </div>
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700">Max Marks</label>
                  <input
                    type="number"
                    min={1}
                    value={maxMarks}
                    onChange={(e) => setMaxMarks(Number(e.target.value))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">AI Weight (%)</label>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    value={aiWeightPct}
                    onChange={(e) => setAiWeightPct(Number(e.target.value))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Comparison Mode</label>
                  <select
                    value={comparisonMode}
                    onChange={(e) => setComparisonMode(e.target.value as ComparisonMode)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                  >
                    <option value="ignore_trailing_whitespace">Ignore trailing WS</option>
                    <option value="exact">Exact match</option>
                    <option value="token">Token-by-token</option>
                    <option value="float_tolerance">Float tolerance</option>
                  </select>
                </div>
              </div>
              {comparisonMode === "float_tolerance" && (
                <div>
                  <label className="block text-xs font-medium text-slate-700">Float Epsilon</label>
                  <input
                    type="number"
                    step="any"
                    value={floatEpsilon}
                    onChange={(e) => setFloatEpsilon(Number(e.target.value))}
                    className="mt-1 w-48 rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                  />
                </div>
              )}
              <div>
                <label className="block text-xs font-medium text-slate-700">Tags (comma-separated)</label>
                <input
                  type="text"
                  value={tagsText}
                  onChange={(e) => setTagsText(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="space-y-2 text-sm">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={stopOnFirstFail}
                    onChange={(e) => setStopOnFirstFail(e.target.checked)}
                  />
                  Stop judging at first failed test case
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={countPublicInScore}
                    onChange={(e) => setCountPublicInScore(e.target.checked)}
                  />
                  Count public example test cases toward score
                </label>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Judge Marking Notes (Sent to AI Judge, never shown to students)
                </label>
                <textarea
                  rows={3}
                  value={markingNotes}
                  onChange={(e) => setMarkingNotes(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Problem Statement (Markdown)
                </label>
                <textarea
                  rows={7}
                  value={statementMd}
                  onChange={(e) => setStatementMd(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs"
                  placeholder="Write the problem statement in Markdown..."
                />
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <p className="text-xs font-semibold uppercase text-slate-500">
                  Safe Markdown Preview (XSS-Protected)
                </p>
                <div className="mt-2 max-h-72 overflow-y-auto">
                  <MarkdownViewer content={statementMd} />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Input Format</label>
                <textarea
                  rows={2}
                  value={inputFormat}
                  onChange={(e) => setInputFormat(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Output Format</label>
                <textarea
                  rows={2}
                  value={outputFormat}
                  onChange={(e) => setOutputFormat(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Constraints</label>
                <textarea
                  rows={2}
                  value={constraints}
                  onChange={(e) => setConstraints(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
          </div>
        )}

        {activeTab === "code" && (
          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-base font-semibold text-slate-900">Starter Code per Language</h2>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {LANGUAGES.map((lang) => {
                  const hasCode = Boolean((starterMap[lang] || "").trim());
                  return (
                    <button
                      key={lang}
                      type="button"
                      onClick={() => setSelectedLang(lang)}
                      className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-semibold uppercase ${
                        selectedLang === lang
                          ? "bg-indigo-600 text-white"
                          : "border border-slate-300 text-slate-700 hover:bg-slate-100"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          hasCode
                            ? selectedLang === lang
                              ? "bg-emerald-300"
                              : "bg-emerald-500"
                            : "bg-slate-300"
                        }`}
                      />
                      {lang}
                    </button>
                  );
                })}
              </div>
              <textarea
                rows={12}
                value={starterMap[selectedLang] || ""}
                onChange={(e) =>
                  setStarterMap({ ...starterMap, [selectedLang]: e.target.value })
                }
                placeholder={`Starter template for ${selectedLang}...`}
                className="mt-3 w-full rounded-lg border border-slate-300 bg-slate-950 p-3 font-mono text-xs text-slate-100"
              />
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  Reference Solution (Server-Only)
                </h2>
                <select
                  value={refLang}
                  onChange={(e) => setRefLang(e.target.value)}
                  className="rounded border border-slate-300 px-2 py-1 text-xs uppercase"
                >
                  {LANGUAGES.map((lang) => (
                    <option key={lang} value={lang}>
                      {lang}
                    </option>
                  ))}
                </select>
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Used to verify all public and hidden test cases before publishing (wired to the
                sandboxed runner in Phase 3).
              </p>
              <textarea
                rows={12}
                value={refCode}
                onChange={(e) => setRefCode(e.target.value)}
                placeholder="Paste verified reference solution here..."
                className="mt-3 w-full rounded-lg border border-slate-300 bg-slate-950 p-3 font-mono text-xs text-slate-100"
              />
            </div>
          </div>
        )}

        {activeTab === "tests" && (
          <div className="mt-6 grid gap-6 lg:grid-cols-3">
            <div className="space-y-6">
              <form
                onSubmit={handleAddTestCase}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
              >
                <h2 className="text-base font-semibold text-slate-900">Add Test Case</h2>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={tcPublic}
                    onChange={(e) => setTcPublic(e.target.checked)}
                  />
                  Public example (visible to students)
                </label>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Input (stdin)</label>
                  <textarea
                    rows={3}
                    value={tcInput}
                    onChange={(e) => setTcInput(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">
                    Expected Output (stdout)
                  </label>
                  <textarea
                    rows={3}
                    value={tcExpected}
                    onChange={(e) => setTcExpected(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Weight</label>
                  <input
                    type="number"
                    min={0.1}
                    step="0.5"
                    value={tcWeight}
                    onChange={(e) => setTcWeight(Number(e.target.value))}
                    className="mt-1 w-28 rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <button
                  type="submit"
                  className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
                >
                  Add Test Case
                </button>
              </form>

              <form
                onSubmit={handleBulkUpload}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
              >
                <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                  <Upload className="h-4 w-4 text-indigo-600" />
                  Bulk Upload (JSON / CSV / ZIP)
                </h2>
                <p className="text-xs text-slate-500">
                  ZIP accepts paired <code>.in</code> + <code>.out</code>/<code>.ans</code> files
                  or <code>tests.json</code>/<code>tests.csv</code>.
                </p>
                <input
                  type="file"
                  accept=".json,.csv,.zip"
                  onChange={(e) => setBulkFile(e.target.files?.[0] || null)}
                  className="block w-full text-xs text-slate-600"
                />
                <button
                  type="submit"
                  disabled={!bulkFile}
                  className="w-full rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-40"
                >
                  Upload Test Cases
                </button>
                {bulkResult && bulkResult.errors.length > 0 && (
                  <ul className="max-h-32 overflow-y-auto text-xs text-red-700">
                    {bulkResult.errors.map((errItem, idx) => (
                      <li key={`${errItem.item}-${idx}`}>
                        {errItem.item}: {errItem.reason}
                      </li>
                    ))}
                  </ul>
                )}
              </form>
            </div>

            <div className="space-y-6 lg:col-span-2">
              {editingCaseId && (
                <form
                  onSubmit={handleUpdateTestCase}
                  className="rounded-xl border border-indigo-300 bg-indigo-50/40 p-5 shadow-sm space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-indigo-900">
                      Edit Test Case
                    </h2>
                    <button
                      type="button"
                      onClick={() => setEditingCaseId(null)}
                      className="inline-flex items-center gap-1 text-xs text-slate-600 hover:text-slate-900"
                    >
                      <X className="h-3.5 w-3.5" />
                      Cancel
                    </button>
                  </div>
                  <div className="flex flex-wrap items-center gap-4">
                    <label className="flex items-center gap-2 text-xs font-medium text-slate-800">
                      <input
                        type="checkbox"
                        checked={editPublic}
                        onChange={(e) => setEditPublic(e.target.checked)}
                      />
                      Public example (visible to students)
                    </label>
                    <label className="flex items-center gap-2 text-xs font-medium text-slate-800">
                      Weight
                      <input
                        type="number"
                        min={0.1}
                        step="0.5"
                        value={editWeight}
                        onChange={(e) => setEditWeight(Number(e.target.value))}
                        className="w-24 rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                      />
                    </label>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="block text-xs font-medium text-slate-700">Input (stdin)</label>
                      <textarea
                        rows={4}
                        value={editInput}
                        onChange={(e) => setEditInput(e.target.value)}
                        className="mt-1 w-full rounded border border-slate-300 bg-white p-2 font-mono text-xs"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-700">
                        Expected Output (stdout)
                      </label>
                      <textarea
                        rows={4}
                        value={editExpected}
                        onChange={(e) => setEditExpected(e.target.value)}
                        className="mt-1 w-full rounded border border-slate-300 bg-white p-2 font-mono text-xs"
                      />
                    </div>
                  </div>
                  <button
                    type="submit"
                    className="rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                  >
                    Save Test Case Changes
                  </button>
                </form>
              )}

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                  <Eye className="h-4 w-4 text-emerald-600" />
                  Public Test Cases ({publicCases.length})
                </h2>
                <div className="mt-3 space-y-3">
                  {publicCases.length === 0 ? (
                    <p className="text-sm text-slate-500">No public examples yet (add at least 2).</p>
                  ) : (
                    publicCases.map((tc, i) => (
                      <div key={tc.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-slate-800">
                            Public #{i + 1} (weight: {tc.weight})
                          </span>
                          <div className="flex items-center gap-3">
                            <button
                              type="button"
                              onClick={() => startEditTestCase(tc)}
                              className="inline-flex items-center gap-1 text-indigo-600 hover:underline"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                              Edit
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDeleteTestCase(tc.id)}
                              className="inline-flex items-center gap-1 text-red-600 hover:underline"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                              Remove
                            </button>
                          </div>
                        </div>
                        <div className="mt-2 grid gap-2 sm:grid-cols-2">
                          <pre className="overflow-x-auto rounded bg-slate-100 p-2">
                            {tc.input_data || "(empty)"}
                          </pre>
                          <pre className="overflow-x-auto rounded bg-slate-100 p-2">
                            {tc.expected_output || "(empty)"}
                          </pre>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                  <Lock className="h-4 w-4 text-indigo-600" />
                  Hidden Test Cases — Server-Only ({hiddenCases.length})
                </h2>
                <div className="mt-3 space-y-3">
                  {hiddenCases.length === 0 ? (
                    <p className="text-sm text-slate-500">No hidden cases yet (add at least 8).</p>
                  ) : (
                    hiddenCases.map((tc, i) => (
                      <div key={tc.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-slate-800">
                            Hidden #{i + 1} (weight: {tc.weight})
                          </span>
                          <div className="flex items-center gap-3">
                            <button
                              type="button"
                              onClick={() => startEditTestCase(tc)}
                              className="inline-flex items-center gap-1 text-indigo-600 hover:underline"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                              Edit
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDeleteTestCase(tc.id)}
                              className="inline-flex items-center gap-1 text-red-600 hover:underline"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                              Remove
                            </button>
                          </div>
                        </div>
                        <div className="mt-2 grid gap-2 sm:grid-cols-2">
                          <pre className="overflow-x-auto rounded bg-slate-900 p-2 text-slate-100">
                            {tc.input_data || "(empty)"}
                          </pre>
                          <pre className="overflow-x-auto rounded bg-slate-900 p-2 text-slate-100">
                            {tc.expected_output || "(empty)"}
                          </pre>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
