"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Archive, Copy, FilePlus2, Pencil, Trash2 } from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  ProblemDifficulty,
  ProblemStaffRead,
  ProblemStaffSummary,
  UserPublic,
} from "@/types/api";

export default function TeacherProblemsPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserPublic | null>(null);
  const [problems, setProblems] = useState<ProblemStaffSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Filters
  const [statusFilter, setStatusFilter] = useState("");
  const [difficultyFilter, setDifficultyFilter] = useState("");
  const [searchQuery, setSearchQuery] = useState("");

  // Create draft form
  const [newTitle, setNewTitle] = useState("");
  const [newDifficulty, setNewDifficulty] = useState<ProblemDifficulty>("medium");
  const [newTags, setNewTags] = useState("");

  const loadProblems = useCallback(async () => {
    const params = new URLSearchParams();
    if (statusFilter) params.set("status", statusFilter);
    if (difficultyFilter) params.set("difficulty", difficultyFilter);
    if (searchQuery.trim()) params.set("search", searchQuery.trim());
    const qs = params.toString();
    const list = await apiFetch<ProblemStaffSummary[]>(
      qs ? `/api/v1/problems?${qs}` : "/api/v1/problems"
    );
    setProblems(list);
  }, [statusFilter, difficultyFilter, searchQuery]);

  useEffect(() => {
    apiFetch<UserPublic>("/api/v1/auth/me")
      .then(async (me) => {
        if (me.role !== "teacher" && me.role !== "admin") {
          router.replace("/dashboard");
          return;
        }
        setUser(me);
        await loadProblems();
      })
      .catch(() => router.replace("/login"))
      .finally(() => setLoading(false));
  }, [router, loadProblems]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const created = await apiFetch<ProblemStaffRead>("/api/v1/problems", {
        method: "POST",
        body: JSON.stringify({
          title: newTitle,
          difficulty: newDifficulty,
          tags: newTags
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
        }),
      });
      setNewTitle("");
      setNewTags("");
      router.push(`/teacher/problems/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create problem.");
    }
  }

  async function handleClone(id: string) {
    setError(null);
    setNotice(null);
    try {
      const cloned = await apiFetch<ProblemStaffRead>(`/api/v1/problems/${id}/clone`, {
        method: "POST",
      });
      setNotice(`Cloned into new draft: ${cloned.title}`);
      await loadProblems();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to clone problem.");
    }
  }

  async function handleArchive(id: string) {
    setError(null);
    setNotice(null);
    try {
      await apiFetch<ProblemStaffRead>(`/api/v1/problems/${id}/archive`, {
        method: "POST",
      });
      setNotice("Problem archived.");
      await loadProblems();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to archive problem.");
    }
  }

  async function handleDelete(id: string) {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/problems/${id}`, { method: "DELETE" });
      setNotice("Draft problem deleted.");
      await loadProblems();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete problem.");
    }
  }

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} />
        <main className="mx-auto max-w-7xl px-4 py-12 text-sm text-slate-500">
          Loading Problem Bank...
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Problem Bank</h1>
            <p className="text-sm text-slate-600">
              Create reusable coding problems, starter templates, public examples, and server-only
              hidden test suites.
            </p>
          </div>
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

        <form
          onSubmit={handleCreate}
          className="mt-6 grid gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:grid-cols-4"
        >
          <input
            type="text"
            required
            minLength={3}
            placeholder="New problem title (e.g., Two Sum)"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm md:col-span-2"
          />
          <select
            value={newDifficulty}
            onChange={(e) => setNewDifficulty(e.target.value as ProblemDifficulty)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <FilePlus2 className="h-4 w-4" />
            Create Draft
          </button>
          <input
            type="text"
            placeholder="Tags (comma-separated, optional: arrays, dp, graphs)"
            value={newTags}
            onChange={(e) => setNewTags(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm md:col-span-4"
          />
        </form>

        <div className="mt-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center gap-3">
            <input
              type="text"
              placeholder="Search title or slug..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full max-w-xs rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            >
              <option value="">All Statuses</option>
              <option value="draft">Draft</option>
              <option value="published">Published</option>
              <option value="archived">Archived</option>
            </select>
            <select
              value={difficultyFilter}
              onChange={(e) => setDifficultyFilter(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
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
                  <th className="py-2 pr-3">Title</th>
                  <th className="py-2 pr-3">Difficulty</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Tests (Pub / Hid)</th>
                  <th className="py-2 pr-3">Limits</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {problems.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-slate-500">
                      No problems found. Create your first draft problem above.
                    </td>
                  </tr>
                ) : (
                  problems.map((p) => (
                    <tr key={p.id}>
                      <td className="py-2.5 pr-3">
                        <Link
                          href={`/teacher/problems/${p.id}`}
                          className="font-semibold text-indigo-700 hover:underline"
                        >
                          {p.title}
                        </Link>
                        {p.tags.length > 0 && (
                          <div className="mt-0.5 flex flex-wrap gap-1">
                            {p.tags.map((t) => (
                              <span
                                key={t}
                                className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600"
                              >
                                {t}
                              </span>
                            ))}
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 pr-3 capitalize text-slate-700">{p.difficulty}</td>
                      <td className="py-2.5 pr-3 text-xs">
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 font-medium uppercase text-slate-700">
                          {p.status}
                        </span>
                      </td>
                      <td className="py-2.5 pr-3 text-xs">
                        <span
                          className={
                            p.public_test_count >= 2
                              ? "font-semibold text-emerald-700"
                              : "text-amber-700"
                          }
                        >
                          {p.public_test_count}
                        </span>
                        {" / "}
                        <span
                          className={
                            p.hidden_test_count >= 8
                              ? "font-semibold text-emerald-700"
                              : "text-amber-700"
                          }
                        >
                          {p.hidden_test_count}
                        </span>
                      </td>
                      <td className="py-2.5 pr-3 text-xs text-slate-600">
                        {p.time_limit_ms}ms / {Math.round(p.memory_limit_kb / 1024)}MB
                      </td>
                      <td className="py-2.5 text-right space-x-1.5 whitespace-nowrap">
                        <Link
                          href={`/teacher/problems/${p.id}`}
                          className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-100"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                          Edit
                        </Link>
                        <button
                          type="button"
                          onClick={() => handleClone(p.id)}
                          className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-100"
                        >
                          <Copy className="h-3.5 w-3.5" />
                          Clone
                        </button>
                        {p.status !== "archived" && (
                          <button
                            type="button"
                            onClick={() => handleArchive(p.id)}
                            className="inline-flex items-center gap-1 rounded border border-amber-200 px-2 py-1 text-xs text-amber-800 hover:bg-amber-50"
                          >
                            <Archive className="h-3.5 w-3.5" />
                            Archive
                          </button>
                        )}
                        {p.status === "draft" && (
                          <button
                            type="button"
                            onClick={() => handleDelete(p.id)}
                            className="inline-flex items-center gap-1 rounded border border-red-200 px-2 py-1 text-xs text-red-700 hover:bg-red-50"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            Delete
                          </button>
                        )}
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
