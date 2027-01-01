"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Code2, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { ApiError, apiFetch } from "@/lib/api";
import type { ProblemStudentSummary, UserPublic } from "@/types/api";

const DIFFICULTY_STYLES: Record<string, string> = {
  easy: "bg-emerald-50 text-emerald-700",
  medium: "bg-amber-50 text-amber-800",
  hard: "bg-rose-50 text-rose-700",
};

export default function StudentProblemCatalogPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserPublic | null>(null);
  const [problems, setProblems] = useState<ProblemStudentSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [difficulty, setDifficulty] = useState("");

  const loadCatalog = useCallback(async () => {
    const params = new URLSearchParams();
    if (difficulty) params.set("difficulty", difficulty);
    if (search.trim()) params.set("search", search.trim());
    const qs = params.toString();
    const list = await apiFetch<ProblemStudentSummary[]>(
      qs ? `/api/v1/problems/student/catalog?${qs}` : "/api/v1/problems/student/catalog"
    );
    setProblems(list);
  }, [difficulty, search]);

  useEffect(() => {
    apiFetch<UserPublic>("/api/v1/auth/me")
      .then(async (me) => {
        setUser(me);
        await loadCatalog();
      })
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) {
          router.replace("/login");
          return;
        }
        setError(err instanceof ApiError ? err.message : "Failed to load problem catalog.");
      })
      .finally(() => setLoading(false));
  }, [router, loadCatalog]);

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} />
        <main className="mx-auto max-w-6xl px-4 py-12 text-sm text-slate-500">
          Loading published problems...
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Published Problems</h1>
            <p className="mt-1 text-sm text-slate-600">
              Explore problem statements, constraints, public examples, and starter code templates.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700">
            <Code2 className="h-3.5 w-3.5 text-indigo-600" />
            {problems.length} available
          </span>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}

        <div className="mt-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center gap-3">
            <div className="relative w-full max-w-xs">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                placeholder="Search problem title..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm"
              />
            </div>
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">All Difficulties</option>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Problem</th>
                  <th className="py-2 pr-3">Difficulty</th>
                  <th className="py-2 pr-3">Limits</th>
                  <th className="py-2 pr-3">Marks</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {problems.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-8 text-center text-slate-500">
                      No published problems match your filters yet.
                    </td>
                  </tr>
                ) : (
                  problems.map((problem) => (
                    <tr key={problem.id} className="hover:bg-slate-50">
                      <td className="py-3 pr-3">
                        <Link
                          href={`/student/problems/${problem.id}`}
                          className="font-semibold text-indigo-700 hover:underline"
                        >
                          {problem.title}
                        </Link>
                        {problem.tags.length > 0 && (
                          <div className="mt-1 flex flex-wrap gap-1">
                            {problem.tags.map((tag) => (
                              <span
                                key={tag}
                                className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600"
                              >
                                {tag}
                              </span>
                            ))}
                          </div>
                        )}
                      </td>
                      <td className="py-3 pr-3">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${
                            DIFFICULTY_STYLES[problem.difficulty] || "bg-slate-100 text-slate-700"
                          }`}
                        >
                          {problem.difficulty}
                        </span>
                      </td>
                      <td className="py-3 pr-3 text-xs text-slate-600">
                        {problem.time_limit_ms} ms / {Math.round(problem.memory_limit_kb / 1024)} MB
                      </td>
                      <td className="py-3 pr-3 text-xs font-medium text-slate-800">
                        {problem.max_marks}
                      </td>
                      <td className="py-3 text-right">
                        <Link
                          href={`/student/problems/${problem.id}`}
                          className="inline-flex items-center rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                        >
                          Open &rarr;
                        </Link>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </main>
    </div>
  );
}
