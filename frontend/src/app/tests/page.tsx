"use client";

import { useRouter } from "next/navigation";
import { KeyRound, PlayCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { ApiError, apiFetch } from "@/lib/api";
import type { UserPublic } from "@/types/api";

interface StudentTestItem {
  id: string;
  title: string;
  description: string;
  duration_minutes: number;
  opens_at: string;
  closes_at: string;
  requires_access_code: boolean;
  enrolled: boolean;
  results_released: boolean;
}

export default function StudentTestsPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserPublic | null>(null);
  const [tests, setTests] = useState<StudentTestItem[]>([]);
  const [accessCodes, setAccessCodes] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadTests = useCallback(async () => {
    const data = await apiFetch<{ tests: StudentTestItem[] }>("/api/v1/solve/tests");
    setTests(data.tests);
  }, []);

  useEffect(() => {
    apiFetch<UserPublic>("/api/v1/auth/me")
      .then(async (me) => {
        setUser(me);
        await loadTests();
      })
      .catch(() => router.replace("/login"))
      .finally(() => setLoading(false));
  }, [router, loadTests]);

  async function handleJoin(testId: string) {
    setError(null);
    try {
      await apiFetch(`/api/v1/solve/tests/${testId}/join`, {
        method: "POST",
        body: JSON.stringify({ access_code: accessCodes[testId] || null }),
      });
      router.push(`/tests/${testId}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not join test.");
    }
  }

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} />
        <main className="mx-auto max-w-5xl px-4 py-12 text-sm text-slate-500">
          Loading tests...
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
        <h1 className="text-2xl font-bold text-slate-900">Available &amp; Assigned Tests</h1>
        <p className="mt-1 text-sm text-slate-600">
          Notice: During active tests, tab switches, focus loss, paste events, and fullscreen exits
          may be logged for academic integrity review.
        </p>

        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
            {error}
          </div>
        )}

        <div className="mt-6 grid gap-4 md:grid-cols-2">
          {tests.length === 0 ? (
            <p className="text-sm text-slate-500">No tests are currently available.</p>
          ) : (
            tests.map((t) => (
              <div key={t.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="font-semibold text-slate-900">{t.title}</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Duration: {t.duration_minutes} min ·{" "}
                  {t.enrolled ? "Enrolled" : t.requires_access_code ? "Requires Code" : "Open"}
                </p>
                {!t.enrolled && t.requires_access_code && (
                  <div className="mt-3 flex items-center gap-2">
                    <KeyRound className="h-4 w-4 text-slate-400" />
                    <input
                      type="text"
                      placeholder="Access code"
                      value={accessCodes[t.id] || ""}
                      onChange={(e) =>
                        setAccessCodes({ ...accessCodes, [t.id]: e.target.value })
                      }
                      className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                )}
                <button
                  type="button"
                  onClick={() => handleJoin(t.id)}
                  className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
                >
                  <PlayCircle className="h-4 w-4" />
                  {t.enrolled ? "Enter Solve View" : "Join & Start"}
                </button>
              </div>
            ))
          )}
        </div>
      </main>
    </div>
  );
}
