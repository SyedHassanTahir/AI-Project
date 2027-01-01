"use client";

import { useParams, useRouter } from "next/navigation";
import { Clock, Play, Send, ShieldAlert } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { ApiError, apiFetch } from "@/lib/api";
import type { UserPublic } from "@/types/api";

interface SolveProblemSummary {
  id: string;
  title: string;
  difficulty: string;
  max_marks: number;
  status: string;
  submissions_used: number;
}

interface SolveProblemDetail {
  id: string;
  title: string;
  statement_md: string;
  input_format: string;
  output_format: string;
  constraints: string;
  time_limit_ms: number;
  memory_limit_kb: number;
  allowed_languages: string[];
  starter_codes: { language: string; code: string }[];
  public_test_cases: { id: string; input_data: string; expected_output: string }[];
  drafts: Record<string, string>;
}

interface RunResult {
  label: string;
  input_data: string;
  expected_output: string | null;
  actual_output: string;
  verdict: string;
  time_ms: number;
  error_message: string | null;
}

interface StudentSubmission {
  id: string;
  problem_id: string;
  language: string;
  status: string;
  overall_verdict: string | null;
  passed_count: number;
  total_count: number;
  execution_time_ms: number;
  final_score: number | null;
  teacher_feedback: string;
  ai_feedback: {
    assessment: string | null;
    reasoning: string | null;
    estimated_time_complexity: string | null;
  } | null;
}

function formatTime(totalSeconds: number): string {
  const s = Math.max(0, totalSeconds);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
}

export default function StudentSolveViewPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const testId = params.id;

  const [user, setUser] = useState<UserPublic | null>(null);
  const [testTitle, setTestTitle] = useState("");
  const [remaining, setRemaining] = useState(0);
  const [problems, setProblems] = useState<SolveProblemSummary[]>([]);
  const [selectedPid, setSelectedPid] = useState<string>("");
  const [detail, setDetail] = useState<SolveProblemDetail | null>(null);
  const [language, setLanguage] = useState("python");
  const [code, setCode] = useState("");
  const [customInput, setCustomInput] = useState("");
  const [runResults, setRunResults] = useState<RunResult[]>([]);
  const [submissions, setSubmissions] = useState<StudentSubmission[]>([]);
  const [busy, setBusy] = useState(false);
  const [saveState, setSaveState] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    const ov = await apiFetch<{
      title: string;
      remaining_seconds: number;
      problems: SolveProblemSummary[];
    }>(`/api/v1/solve/tests/${testId}`);
    setTestTitle(ov.title);
    setRemaining(ov.remaining_seconds);
    setProblems(ov.problems);
    if (ov.problems.length > 0 && !selectedPid) {
      setSelectedPid(ov.problems[0].id);
    }
    const subs = await apiFetch<StudentSubmission[]>(`/api/v1/solve/tests/${testId}/submissions`);
    setSubmissions(subs);
  }, [testId, selectedPid]);

  const loadProblem = useCallback(
    async (pid: string) => {
      const p = await apiFetch<SolveProblemDetail>(
        `/api/v1/solve/tests/${testId}/problems/${pid}`
      );
      setDetail(p);
      const nextLang = p.allowed_languages[0] || "python";
      setLanguage(nextLang);
      const starter = p.starter_codes.find((s) => s.language === nextLang)?.code || "";
      setCode(p.drafts[nextLang] ?? starter);
    },
    [testId]
  );

  useEffect(() => {
    apiFetch<UserPublic>("/api/v1/auth/me")
      .then(async (me) => {
        setUser(me);
        await loadOverview();
      })
      .catch(() => router.replace("/login"));
  }, [router, loadOverview]);

  useEffect(() => {
    if (selectedPid) {
      loadProblem(selectedPid).catch(() => {});
    }
  }, [selectedPid, loadProblem]);

  // Countdown tick (server-synced baseline)
  useEffect(() => {
    const timer = setInterval(() => setRemaining((prev) => Math.max(0, prev - 1)), 1000);
    return () => clearInterval(timer);
  }, []);

  // Integrity monitoring events (FR-INT-01)
  useEffect(() => {
    if (!selectedPid) return;
    const sendEvent = (eventType: string) => {
      apiFetch(`/api/v1/solve/tests/${testId}/problems/${selectedPid}/integrity`, {
        method: "POST",
        body: JSON.stringify({ event_type: eventType }),
      }).catch(() => {});
    };
    const onVis = () => {
      if (document.hidden) sendEvent("tab_switch");
    };
    const onBlur = () => sendEvent("focus_loss");
    const onPaste = () => sendEvent("paste");
    document.addEventListener("visibilitychange", onVis);
    window.addEventListener("blur", onBlur);
    window.addEventListener("paste", onPaste);
    return () => {
      document.removeEventListener("visibilitychange", onVis);
      window.removeEventListener("blur", onBlur);
      window.removeEventListener("paste", onPaste);
    };
  }, [testId, selectedPid]);

  function handleLanguageChange(nextLang: string) {
    setLanguage(nextLang);
    if (!detail) return;
    const starter = detail.starter_codes.find((s) => s.language === nextLang)?.code || "";
    setCode(detail.drafts[nextLang] ?? starter);
  }

  async function handleSaveDraft() {
    if (!selectedPid) return;
    setSaveState("Saving...");
    try {
      await apiFetch(`/api/v1/solve/tests/${testId}/problems/${selectedPid}/draft`, {
        method: "PUT",
        body: JSON.stringify({ language, code }),
      });
      setSaveState("Draft saved");
    } catch {
      setSaveState("Save failed");
    }
  }

  async function handleRun() {
    if (!selectedPid) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<{ results: RunResult[] }>(
        `/api/v1/solve/tests/${testId}/problems/${selectedPid}/run`,
        {
          method: "POST",
          body: JSON.stringify({
            language,
            code,
            custom_input: customInput.length > 0 ? customInput : null,
          }),
        }
      );
      setRunResults(res.results);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Run failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmit() {
    if (!selectedPid) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const sub = await apiFetch<StudentSubmission>(
        `/api/v1/solve/tests/${testId}/problems/${selectedPid}/submit`,
        { method: "POST", body: JSON.stringify({ language, code }) }
      );
      setNotice(
        `Verdict: ${sub.overall_verdict} (${sub.passed_count}/${sub.total_count} passed)`
      );
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Submission failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <div className="border-b border-amber-200 bg-amber-50 px-4 py-1.5 text-center text-xs text-amber-900">
        <ShieldAlert className="mr-1 inline h-3.5 w-3.5" />
        Integrity monitoring active: tab switches, focus loss, and paste events are logged for
        your instructor. AI Judge assists in evaluating code quality and honesty.
      </div>

      <main className="mx-auto max-w-[1400px] px-4 py-4">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-2.5 shadow-sm">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-slate-900">{testTitle}</span>
            {problems.map((p, idx) => (
              <button
                key={p.id}
                type="button"
                onClick={() => setSelectedPid(p.id)}
                className={`rounded px-2.5 py-1 text-xs font-medium ${
                  selectedPid === p.id
                    ? "bg-indigo-600 text-white"
                    : p.status === "solved"
                    ? "bg-emerald-50 text-emerald-700"
                    : "bg-slate-100 text-slate-700"
                }`}
              >
                {idx + 1}. {p.title}
              </button>
            ))}
          </div>
          <div className="inline-flex items-center gap-1.5 rounded bg-slate-900 px-3 py-1 font-mono text-xs font-semibold text-white">
            <Clock className="h-3.5 w-3.5" />
            {formatTime(remaining)}
          </div>
        </div>

        {error && (
          <div className="mt-3 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
            {error}
          </div>
        )}
        {notice && (
          <div className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
            {notice}
          </div>
        )}

        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            {detail ? (
              <>
                <h1 className="text-xl font-bold text-slate-900">{detail.title}</h1>
                <p className="mt-1 text-xs text-slate-500">
                  Limits: {detail.time_limit_ms}ms / {Math.round(detail.memory_limit_kb / 1024)}MB
                </p>
                <div className="mt-4 whitespace-pre-wrap text-sm text-slate-800">
                  {detail.statement_md}
                </div>
                {detail.constraints && (
                  <div className="mt-4">
                    <h2 className="text-xs font-semibold uppercase text-slate-500">Constraints</h2>
                    <p className="mt-1 text-xs text-slate-700">{detail.constraints}</p>
                  </div>
                )}
                <div className="mt-5 space-y-3">
                  <h2 className="text-xs font-semibold uppercase text-slate-500">
                    Public Examples
                  </h2>
                  {detail.public_test_cases.map((tc, idx) => (
                    <div key={tc.id} className="grid gap-2 rounded-lg border border-slate-200 p-3 text-xs sm:grid-cols-2">
                      <div>
                        <span className="font-semibold">Input #{idx + 1}</span>
                        <pre className="mt-1 rounded bg-slate-100 p-2">{tc.input_data}</pre>
                      </div>
                      <div>
                        <span className="font-semibold">Expected #{idx + 1}</span>
                        <pre className="mt-1 rounded bg-slate-100 p-2">{tc.expected_output}</pre>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <p className="text-sm text-slate-500">Select a problem to begin.</p>
            )}
          </section>

          <section className="space-y-3">
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <select
                  value={language}
                  onChange={(e) => handleLanguageChange(e.target.value)}
                  className="rounded border border-slate-300 px-2.5 py-1 text-xs font-semibold uppercase"
                >
                  {(detail?.allowed_languages || ["python", "cpp", "java", "javascript"]).map(
                    (lang) => (
                      <option key={lang} value={lang}>
                        {lang}
                      </option>
                    )
                  )}
                </select>
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-slate-500">{saveState}</span>
                  <button
                    type="button"
                    onClick={handleSaveDraft}
                    className="rounded border border-slate-300 px-2.5 py-1 hover:bg-slate-100"
                  >
                    Save Draft
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleRun}
                    className="inline-flex items-center gap-1 rounded bg-slate-800 px-3 py-1.5 font-semibold text-white hover:bg-slate-700 disabled:opacity-50"
                  >
                    <Play className="h-3.5 w-3.5" />
                    Run
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleSubmit}
                    className="inline-flex items-center gap-1 rounded bg-indigo-600 px-3 py-1.5 font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    <Send className="h-3.5 w-3.5" />
                    Submit
                  </button>
                </div>
              </div>
              <textarea
                rows={15}
                value={code}
                onChange={(e) => setCode(e.target.value)}
                spellCheck={false}
                className="mt-3 w-full rounded-lg border border-slate-700 bg-slate-950 p-3 font-mono text-xs text-slate-100"
              />
              <textarea
                rows={2}
                placeholder="Optional custom stdin for Run..."
                value={customInput}
                onChange={(e) => setCustomInput(e.target.value)}
                className="mt-2 w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
              />
            </div>

            {runResults.length > 0 && (
              <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs shadow-sm">
                <h2 className="font-semibold text-slate-900">Run Output</h2>
                <div className="mt-2 space-y-2">
                  {runResults.map((r) => (
                    <div key={r.label} className="rounded border border-slate-200 p-2">
                      <strong>{r.label}</strong>: {r.verdict} ({r.time_ms}ms)
                      <pre className="mt-1 rounded bg-slate-100 p-1.5">{r.actual_output}</pre>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs shadow-sm">
              <h2 className="font-semibold text-slate-900">
                My Submissions ({submissions.length})
              </h2>
              <div className="mt-2 space-y-1.5">
                {submissions.map((s) => (
                  <div key={s.id} className="rounded border border-slate-100 bg-slate-50 px-3 py-2">
                    <div className="flex justify-between">
                      <span className="font-semibold">
                        {s.overall_verdict} ({s.passed_count}/{s.total_count})
                      </span>
                      <span>
                        {s.final_score !== null ? `Score: ${s.final_score}` : "Score pending release"}
                      </span>
                    </div>
                    {s.ai_feedback && (
                      <p className="mt-1 text-slate-600">
                        AI Feedback: {s.ai_feedback.reasoning}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
