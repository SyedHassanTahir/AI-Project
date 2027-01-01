"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, Clock, Copy, Check, HardDrive, Info } from "lucide-react";
import { useEffect, useState } from "react";
import { MarkdownViewer } from "@/components/MarkdownViewer";
import { Navbar } from "@/components/Navbar";
import { ApiError, apiFetch } from "@/lib/api";
import type { ProblemStudentRead, UserPublic } from "@/types/api";

export default function StudentProblemDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const problemId = params.id;

  const [user, setUser] = useState<UserPublic | null>(null);
  const [problem, setProblem] = useState<ProblemStudentRead | null>(null);
  const [selectedLang, setSelectedLang] = useState("python");
  const [copied, setCopied] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<UserPublic>("/api/v1/auth/me")
      .then(async (me) => {
        setUser(me);
        const data = await apiFetch<ProblemStudentRead>(
          `/api/v1/problems/student/${problemId}`
        );
        setProblem(data);
        if (data.starter_codes.length > 0) {
          setSelectedLang(data.starter_codes[0].language);
        }
      })
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) {
          router.replace("/login");
          return;
        }
        setError(
          err instanceof ApiError
            ? err.message
            : "Problem not found or not published yet."
        );
      })
      .finally(() => setLoading(false));
  }, [problemId, router]);

  async function handleCopyStarter(code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable in insecure contexts
    }
  }

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} />
        <main className="mx-auto max-w-7xl px-4 py-12 text-sm text-slate-500">
          Loading problem statement...
        </main>
      </div>
    );
  }

  if (error || !problem) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={user} />
        <main className="mx-auto max-w-3xl px-4 py-12">
          <div className="rounded-xl border border-red-200 bg-white p-6 shadow-sm">
            <h1 className="text-lg font-semibold text-slate-900">Problem unavailable</h1>
            <p className="mt-2 text-sm text-red-700">{error || "Problem not found."}</p>
            <Link
              href="/student/problems"
              className="mt-4 inline-flex items-center gap-1.5 text-sm font-medium text-indigo-600 hover:underline"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Published Problems
            </Link>
          </div>
        </main>
      </div>
    );
  }

  const activeStarter =
    problem.starter_codes.find((sc) => sc.language === selectedLang)?.code || "";

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <Link
              href="/student/problems"
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Published Problems
            </Link>
            <h1 className="mt-1 text-2xl font-bold text-slate-900">{problem.title}</h1>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-700">
            <span className="rounded-full bg-indigo-50 px-2.5 py-1 font-semibold uppercase text-indigo-700">
              {problem.difficulty}
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-1 border border-slate-200">
              <Clock className="h-3.5 w-3.5 text-slate-500" />
              {problem.time_limit_ms} ms
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-1 border border-slate-200">
              <HardDrive className="h-3.5 w-3.5 text-slate-500" />
              {Math.round(problem.memory_limit_kb / 1024)} MB
            </span>
            <span className="rounded-full bg-white px-2.5 py-1 border border-slate-200 font-medium">
              {problem.max_marks} marks
            </span>
          </div>
        </div>

        {/* Laptop-friendly split-pane preview (prepares layout for Phase 4 Monaco solve view) */}
        <div className="mt-5 grid gap-5 lg:grid-cols-2">
          <section className="space-y-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div>
              <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                Statement
              </h2>
              <MarkdownViewer content={problem.statement_md} className="mt-2" />
            </div>

            {problem.input_format && (
              <div>
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                  Input Format
                </h2>
                <MarkdownViewer content={problem.input_format} className="mt-1.5" />
              </div>
            )}

            {problem.output_format && (
              <div>
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                  Output Format
                </h2>
                <MarkdownViewer content={problem.output_format} className="mt-1.5" />
              </div>
            )}

            {problem.constraints && (
              <div>
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                  Constraints
                </h2>
                <MarkdownViewer content={problem.constraints} className="mt-1.5" />
              </div>
            )}

            <div>
              <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                Public Examples ({problem.public_test_cases.length})
              </h2>
              <div className="mt-2 space-y-3">
                {problem.public_test_cases.length === 0 ? (
                  <p className="text-sm text-slate-500">No public examples listed.</p>
                ) : (
                  problem.public_test_cases.map((tc, idx) => (
                    <div key={tc.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                      <p className="text-xs font-semibold text-slate-700">Example #{idx + 1}</p>
                      <div className="mt-2 grid gap-2 sm:grid-cols-2">
                        <div>
                          <span className="text-[11px] font-medium uppercase text-slate-500">
                            Input
                          </span>
                          <pre className="mt-1 overflow-x-auto rounded border border-slate-200 bg-white p-2 font-mono text-xs">
                            {tc.input_data || "(empty)"}
                          </pre>
                        </div>
                        <div>
                          <span className="text-[11px] font-medium uppercase text-slate-500">
                            Expected Output
                          </span>
                          <pre className="mt-1 overflow-x-auto rounded border border-slate-200 bg-white p-2 font-mono text-xs">
                            {tc.expected_output || "(empty)"}
                          </pre>
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </section>

          <section className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                Starter Code Template
              </h2>
              <div className="flex flex-wrap items-center gap-1.5">
                {problem.starter_codes.map((sc) => (
                  <button
                    key={sc.language}
                    type="button"
                    onClick={() => setSelectedLang(sc.language)}
                    className={`rounded px-2.5 py-1 text-xs font-semibold uppercase ${
                      selectedLang === sc.language
                        ? "bg-indigo-600 text-white"
                        : "border border-slate-300 text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    {sc.language}
                  </button>
                ))}
              </div>
            </div>

            <div className="relative mt-3 flex-1">
              {activeStarter && (
                <button
                  type="button"
                  onClick={() => handleCopyStarter(activeStarter)}
                  className="absolute right-2.5 top-2.5 inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 text-[11px] font-medium text-slate-200 hover:bg-slate-700"
                >
                  {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                  {copied ? "Copied" : "Copy"}
                </button>
              )}
              <pre className="min-h-[340px] overflow-x-auto rounded-lg bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-100">
                <code>
                  {activeStarter || "// No starter template provided for this language."}
                </code>
              </pre>
            </div>

            <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-indigo-200 bg-indigo-50 p-3 text-xs text-indigo-900">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
              <p>
                Interactive code execution (Run / Submit), Monaco editor, server countdown, and live
                judging verdicts unlock once the Phase 3 sandboxed runner and Phase 4 timed test
                APIs are connected. Only public examples are ever sent to the browser
                (comparison mode: <code className="font-mono">{problem.comparison_mode}</code>).
              </p>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
