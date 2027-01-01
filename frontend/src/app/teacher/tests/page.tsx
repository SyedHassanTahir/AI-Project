"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { CalendarPlus, ArrowRight } from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { ApiError, apiFetch } from "@/lib/api";
import type { UserPublic } from "@/types/api";

interface TestSummary {
  id: string;
  title: string;
  duration_minutes: number;
  opens_at: string;
  closes_at: string;
  scoring_mode: string;
  aggregation_mode: string;
  access_code: string | null;
  results_released: boolean;
}

export default function TeacherTestsPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserPublic | null>(null);
  const [tests, setTests] = useState<TestSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [duration, setDuration] = useState(60);
  const [accessCode, setAccessCode] = useState("");
  const [scoringMode, setScoringMode] = useState("partial");
  const [aggregationMode, setAggregationMode] = useState("best");
  const [penalty, setPenalty] = useState(0);

  const loadTests = useCallback(async () => {
    const data = await apiFetch<TestSummary[]>("/api/v1/tests");
    setTests(data);
  }, []);

  useEffect(() => {
    apiFetch<UserPublic>("/api/v1/auth/me")
      .then(async (me) => {
        if (me.role !== "teacher" && me.role !== "admin") {
          router.replace("/dashboard");
          return;
        }
        setUser(me);
        await loadTests();
      })
      .catch(() => router.replace("/login"))
      .finally(() => setLoading(false));
  }, [router, loadTests]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const now = new Date();
    const closes = new Date(now.getTime() + 7 * 24 * 60 * 60 * 1000);
    try {
      const created = await apiFetch<TestSummary>("/api/v1/tests", {
        method: "POST",
        body: JSON.stringify({
          title,
          opens_at: now.toISOString(),
          closes_at: closes.toISOString(),
          duration_minutes: duration,
          scoring_mode: scoringMode,
          aggregation_mode: aggregationMode,
          wrong_attempt_penalty: penalty,
          access_code: accessCode.trim() || null,
          show_standings: true,
          show_ai_feedback: true,
        }),
      });
      setTitle("");
      router.push(`/teacher/tests/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create test.");
    }
  }

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} />
        <main className="mx-auto max-w-6xl px-4 py-12 text-sm text-slate-500">Loading tests...</main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <h1 className="text-2xl font-bold text-slate-900">Timed Tests &amp; Grading</h1>
        <p className="text-sm text-slate-600">
          Schedule coding assessments, attach problems, review AI Judge assessments, override marks,
          and release results.
        </p>

        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}

        <form
          onSubmit={handleCreate}
          className="mt-6 grid gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:grid-cols-6"
        >
          <input
            type="text"
            required
            minLength={3}
            placeholder="Test title (e.g., Midterm Coding Exam)"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm md:col-span-2"
          />
          <input
            type="number"
            min={5}
            value={duration}
            onChange={(e) => setDuration(Number(e.target.value))}
            title="Duration (minutes)"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="text"
            placeholder="Access code"
            value={accessCode}
            onChange={(e) => setAccessCode(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            value={scoringMode}
            onChange={(e) => setScoringMode(e.target.value)}
            className="rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
          >
            <option value="partial">Partial</option>
            <option value="all_or_nothing">All-or-Nothing</option>
          </select>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <CalendarPlus className="h-4 w-4" />
            Create Test
          </button>
          <div className="flex items-center gap-4 text-xs text-slate-600 md:col-span-6">
            <label className="flex items-center gap-2">
              Aggregation:
              <select
                value={aggregationMode}
                onChange={(e) => setAggregationMode(e.target.value)}
                className="rounded border border-slate-300 px-2 py-1"
              >
                <option value="best">Best submission</option>
                <option value="last">Last submission</option>
              </select>
            </label>
            <label className="flex items-center gap-2">
              Wrong-attempt penalty:
              <input
                type="number"
                min={0}
                step="0.5"
                value={penalty}
                onChange={(e) => setPenalty(Number(e.target.value))}
                className="w-20 rounded border border-slate-300 px-2 py-1"
              />
            </label>
          </div>
        </form>

        <div className="mt-6 grid gap-4 md:grid-cols-2">
          {tests.length === 0 ? (
            <p className="text-sm text-slate-500">No tests created yet.</p>
          ) : (
            tests.map((t) => (
              <Link
                key={t.id}
                href={`/teacher/tests/${t.id}`}
                className="block rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-400"
              >
                <div className="flex items-start justify-between">
                  <h2 className="font-semibold text-slate-900">{t.title}</h2>
                  <ArrowRight className="h-4 w-4 text-indigo-600" />
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {t.duration_minutes} min · {t.scoring_mode} · {t.aggregation_mode} ·{" "}
                  {t.access_code ? `Code: ${t.access_code}` : "Open"}
                </p>
                <span
                  className={`mt-3 inline-block rounded-full px-2.5 py-0.5 text-[11px] font-semibold uppercase ${
                    t.results_released
                      ? "bg-emerald-50 text-emerald-700"
                      : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {t.results_released ? "Results Released" : "Results Hidden"}
                </span>
              </Link>
            ))
          )}
        </div>
      </main>
    </div>
  );
}
