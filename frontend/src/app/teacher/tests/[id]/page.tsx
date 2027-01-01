"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, Download, RefreshCw, ShieldAlert } from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { ApiError, apiFetch } from "@/lib/api";
import type { ProblemStaffSummary, UserPublic } from "@/types/api";

interface StaffSubmission {
  id: string;
  student_email: string;
  student_name: string;
  problem_title: string;
  language: string;
  overall_verdict: string | null;
  passed_count: number;
  total_count: number;
  execution_score: number;
  ai_score: number | null;
  final_score: number;
  override_score: number | null;
  teacher_feedback: string;
  flagged_for_review: boolean;
  flag_reason: string | null;
  integrity_event_count: number;
  is_auto_submitted: boolean;
  ai_assessment: {
    status: string;
    assessment: string | null;
    score: number | null;
    reasoning: string | null;
    detected_issues_json: string[];
    estimated_time_complexity: string | null;
    confidence: number | null;
  } | null;
}

interface DraftRow {
  id: string;
  student_email: string;
  problem_title: string;
  language: string;
  code: string;
  updated_at: string;
}

interface StandingRow {
  rank: number;
  student_name: string;
  solved_count: number;
  total_score: number;
}

interface Analytics {
  total_submissions: number;
  acceptance_rate_pct: number;
  average_score: number;
  flagged_count: number;
  verdict_distribution: Record<string, number>;
}

export default function TeacherTestDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const testId = params.id;

  const [user, setUser] = useState<UserPublic | null>(null);
  const [title, setTitle] = useState("");
  const [released, setReleased] = useState(false);
  const [showStandings, setShowStandings] = useState(false);
  const [showAiFeedback, setShowAiFeedback] = useState(false);
  const [attachedProblems, setAttachedProblems] = useState<
    { problem_id: string; title: string; max_marks: number }[]
  >([]);
  const [allProblems, setAllProblems] = useState<ProblemStaffSummary[]>([]);
  const [selectedProblemId, setSelectedProblemId] = useState("");
  const [assignEmails, setAssignEmails] = useState("");
  const [submissions, setSubmissions] = useState<StaffSubmission[]>([]);
  const [drafts, setDrafts] = useState<DraftRow[]>([]);
  const [standings, setStandings] = useState<StandingRow[]>([]);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [tab, setTab] = useState<"setup" | "submissions" | "drafts" | "analytics">("setup");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadAll = useCallback(async () => {
    const [detail, probs, subs, drs, st, an] = await Promise.all([
      apiFetch<{
        test: {
          title: string;
          results_released: boolean;
          show_standings: boolean;
          show_ai_feedback: boolean;
        };
        problems: { problem_id: string; title: string; max_marks: number }[];
      }>(`/api/v1/tests/${testId}`),
      apiFetch<ProblemStaffSummary[]>("/api/v1/problems"),
      apiFetch<StaffSubmission[]>(`/api/v1/tests/${testId}/submissions`),
      apiFetch<DraftRow[]>(`/api/v1/tests/${testId}/drafts`),
      apiFetch<StandingRow[]>(`/api/v1/tests/${testId}/standings`),
      apiFetch<Analytics>(`/api/v1/tests/${testId}/analytics`),
    ]);
    setTitle(detail.test.title);
    setReleased(detail.test.results_released);
    setShowStandings(detail.test.show_standings);
    setShowAiFeedback(detail.test.show_ai_feedback);
    setAttachedProblems(detail.problems);
    setAllProblems(probs);
    setSubmissions(subs);
    setDrafts(drs);
    setStandings(st);
    setAnalytics(an);
  }, [testId]);

  useEffect(() => {
    apiFetch<UserPublic>("/api/v1/auth/me")
      .then(async (me) => {
        if (me.role !== "teacher" && me.role !== "admin") {
          router.replace("/dashboard");
          return;
        }
        setUser(me);
        await loadAll();
      })
      .catch(() => router.replace("/login"))
      .finally(() => setLoading(false));
  }, [router, loadAll]);

  async function handleAttachProblem(e: FormEvent) {
    e.preventDefault();
    if (!selectedProblemId) return;
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/tests/${testId}/problems`, {
        method: "POST",
        body: JSON.stringify({ problem_id: selectedProblemId, order_index: attachedProblems.length }),
      });
      setSelectedProblemId("");
      setNotice("Problem attached to test.");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to attach problem.");
    }
  }

  async function handleAssign(e: FormEvent) {
    e.preventDefault();
    const list = assignEmails
      .split(/[\s,;]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    if (list.length === 0) return;
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<{ assigned_count: number; missing_emails: string[] }>(
        `/api/v1/tests/${testId}/assign`,
        { method: "POST", body: JSON.stringify({ student_emails: list }) }
      );
      setAssignEmails("");
      setNotice(
        `Assigned ${res.assigned_count} student(s). Missing: ${res.missing_emails.length}`
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to assign students.");
    }
  }

  async function handleReleaseToggle(nextReleased: boolean) {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/tests/${testId}/release`, {
        method: "POST",
        body: JSON.stringify({
          results_released: nextReleased,
          show_standings: showStandings,
          show_ai_feedback: showAiFeedback,
        }),
      });
      setNotice(nextReleased ? "Results released to students." : "Results hidden.");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update release state.");
    }
  }

  async function handleRejudge(subId: string) {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/tests/${testId}/submissions/${subId}/rejudge`, {
        method: "POST",
      });
      setNotice("Submission rejudged.");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Rejudge failed.");
    }
  }

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} />
        <main className="mx-auto max-w-7xl px-4 py-12 text-sm text-slate-500">Loading test...</main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <Link
              href="/teacher/tests"
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Tests
            </Link>
            <h1 className="mt-1 text-2xl font-bold text-slate-900">{title}</h1>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <a
              href={`/api/v1/tests/${testId}/export-csv`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
            >
              <Download className="h-4 w-4" />
              Export CSV
            </a>
            <button
              type="button"
              onClick={() => handleReleaseToggle(!released)}
              className={`rounded-lg px-4 py-2 text-xs font-semibold text-white ${
                released ? "bg-slate-700 hover:bg-slate-800" : "bg-emerald-600 hover:bg-emerald-700"
              }`}
            >
              {released ? "Hide Results" : "Release Results"}
            </button>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap gap-2">
          {(["setup", "submissions", "drafts", "analytics"] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`rounded-lg px-3.5 py-2 text-sm font-medium capitalize ${
                tab === t
                  ? "bg-slate-900 text-white"
                  : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              {t === "submissions"
                ? `Submissions (${submissions.length})`
                : t === "drafts"
                ? `Drafts (${drafts.length})`
                : t}
            </button>
          ))}
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
            {error}
          </div>
        )}
        {notice && (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
            {notice}
          </div>
        )}

        {tab === "setup" && (
          <div className="mt-6 grid gap-6 md:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-base font-semibold text-slate-900">Attached Problems</h2>
              <ul className="mt-3 space-y-2 text-sm">
                {attachedProblems.map((p, idx) => (
                  <li key={p.problem_id} className="flex justify-between rounded bg-slate-50 px-3 py-2">
                    <span>
                      {idx + 1}. {p.title}
                    </span>
                    <span className="text-xs text-slate-500">{p.max_marks} pts</span>
                  </li>
                ))}
              </ul>
              <form onSubmit={handleAttachProblem} className="mt-4 flex gap-2">
                <select
                  value={selectedProblemId}
                  onChange={(e) => setSelectedProblemId(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="">Select problem...</option>
                  {allProblems.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.title} ({p.status})
                    </option>
                  ))}
                </select>
                <button
                  type="submit"
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
                >
                  Attach
                </button>
              </form>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-base font-semibold text-slate-900">Assign Students &amp; Options</h2>
              <form onSubmit={handleAssign} className="mt-3 space-y-3">
                <textarea
                  rows={3}
                  placeholder="Enter student emails separated by comma or newline..."
                  value={assignEmails}
                  onChange={(e) => setAssignEmails(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 p-2.5 text-sm"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
                >
                  Assign Students
                </button>
              </form>
              <div className="mt-5 space-y-2 border-t border-slate-100 pt-4 text-sm">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={showStandings}
                    onChange={(e) => setShowStandings(e.target.checked)}
                  />
                  Show standings/leaderboard after release
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={showAiFeedback}
                    onChange={(e) => setShowAiFeedback(e.target.checked)}
                  />
                  Show AI Judge feedback after release
                </label>
              </div>
            </div>
          </div>
        )}

        {tab === "submissions" && (
          <div className="mt-6 space-y-4">
            {submissions.length === 0 ? (
              <p className="text-sm text-slate-500">No submissions yet.</p>
            ) : (
              submissions.map((s) => (
                <div
                  key={s.id}
                  className={`rounded-xl border bg-white p-5 shadow-sm ${
                    s.flagged_for_review ? "border-amber-400" : "border-slate-200"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold text-slate-900">
                        {s.student_name || s.student_email}
                      </span>{" "}
                      — <span className="text-sm text-slate-600">{s.problem_title}</span>{" "}
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] uppercase">
                        {s.language}
                      </span>
                      {s.is_auto_submitted && (
                        <span className="ml-1 rounded bg-blue-50 px-1.5 py-0.5 text-[11px] text-blue-700">
                          Auto-Submitted
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2 text-xs">
                      <span className="font-semibold">{s.overall_verdict}</span>
                      <span>
                        ({s.passed_count}/{s.total_count})
                      </span>
                      <span>
                        Score: <strong>{s.override_score ?? s.final_score}</strong> (Exec:{" "}
                        {s.execution_score}, AI: {s.ai_score ?? "n/a"})
                      </span>
                      <button
                        type="button"
                        onClick={() => handleRejudge(s.id)}
                        className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 hover:bg-slate-100"
                      >
                        <RefreshCw className="h-3.5 w-3.5" />
                        Rejudge
                      </button>
                    </div>
                  </div>
                  {s.flagged_for_review && (
                    <div className="mt-2 flex items-center gap-1.5 rounded bg-amber-50 px-3 py-1.5 text-xs text-amber-800">
                      <ShieldAlert className="h-4 w-4" />
                      Flagged for review: {s.flag_reason}
                    </div>
                  )}
                  {s.ai_assessment && (
                    <div className="mt-2 rounded bg-slate-50 p-3 text-xs text-slate-700">
                      <strong>AI Judge ({s.ai_assessment.status}):</strong>{" "}
                      {s.ai_assessment.assessment || "—"} | Score:{" "}
                      {s.ai_assessment.score ?? "n/a"} | Complexity:{" "}
                      {s.ai_assessment.estimated_time_complexity || "—"}
                      <p className="mt-1">{s.ai_assessment.reasoning}</p>
                    </div>
                  )}
                  {s.integrity_event_count > 0 && (
                    <p className="mt-2 text-xs text-slate-500">
                      Integrity events recorded: <strong>{s.integrity_event_count}</strong>
                    </p>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {tab === "drafts" && (
          <div className="mt-6 space-y-3">
            {drafts.length === 0 ? (
              <p className="text-sm text-slate-500">No student drafts saved yet.</p>
            ) : (
              drafts.map((d) => (
                <div key={d.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                  <p className="text-xs text-slate-600">
                    <strong>{d.student_email}</strong> · {d.problem_title} ·{" "}
                    <span className="uppercase">{d.language}</span>
                  </p>
                  <pre className="mt-2 max-h-40 overflow-auto rounded bg-slate-900 p-3 text-xs text-slate-100">
                    {d.code}
                  </pre>
                </div>
              ))
            )}
          </div>
        )}

        {tab === "analytics" && analytics && (
          <div className="mt-6 grid gap-6 md:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-base font-semibold text-slate-900">Summary Analytics</h2>
              <ul className="mt-3 space-y-2 text-sm">
                <li className="flex justify-between">
                  <span>Total Submissions</span>
                  <strong>{analytics.total_submissions}</strong>
                </li>
                <li className="flex justify-between">
                  <span>Acceptance Rate</span>
                  <strong>{analytics.acceptance_rate_pct}%</strong>
                </li>
                <li className="flex justify-between">
                  <span>Average Score</span>
                  <strong>{analytics.average_score}</strong>
                </li>
                <li className="flex justify-between">
                  <span>Flagged for Review</span>
                  <strong>{analytics.flagged_count}</strong>
                </li>
              </ul>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-base font-semibold text-slate-900">Standings</h2>
              <ul className="mt-3 space-y-2 text-sm">
                {standings.map((row) => (
                  <li key={row.rank} className="flex justify-between">
                    <span>
                      #{row.rank} {row.student_name}
                    </span>
                    <span>
                      {row.solved_count} solved · <strong>{row.total_score}</strong> pts
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
