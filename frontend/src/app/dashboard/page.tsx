"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { apiFetch } from "@/lib/api";
import type { UserPublic } from "@/types/api";

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserPublic | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<UserPublic>("/api/v1/auth/me")
      .then((me) => {
        if (me.role === "admin") {
          router.replace("/admin");
          return;
        }
        setUser(me);
      })
      .catch(() => {
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} />
        <main className="mx-auto max-w-5xl px-4 py-12 text-sm text-slate-500">
          Loading dashboard...
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h1 className="text-2xl font-bold text-slate-900">Welcome, {user.full_name}</h1>
          <p className="mt-1 text-sm text-slate-600">
            Signed in as <span className="font-semibold uppercase">{user.role}</span> ({user.email})
          </p>
        </div>

        <div className="mt-6 grid gap-5 md:grid-cols-2">
          {user.role === "teacher" ? (
            <>
              <Link
                href="/teacher/problems"
                className="block rounded-xl border border-indigo-200 bg-white p-6 shadow-sm transition hover:border-indigo-400"
              >
                <h2 className="text-base font-semibold text-indigo-700">
                  Problem Bank &amp; Test Cases &rarr;
                </h2>
                <p className="mt-2 text-sm text-slate-600">
                  Author coding problems, starter code, public examples, hidden test suites, bulk
                  ZIP/JSON/CSV uploads, and comparison modes.
                </p>
              </Link>
              <Link
                href="/teacher/tests"
                className="block rounded-xl border border-indigo-200 bg-white p-6 shadow-sm transition hover:border-indigo-400"
              >
                <h2 className="text-base font-semibold text-indigo-700">
                  Timed Tests, Grading &amp; AI Review &rarr;
                </h2>
                <p className="mt-2 text-sm text-slate-600">
                  Schedule tests with access codes, inspect unsubmitted drafts, review AI Judge
                  assessments, override marks, and release results.
                </p>
              </Link>
            </>
          ) : (
            <>
              <Link
                href="/tests"
                className="block rounded-xl border border-indigo-200 bg-white p-6 shadow-sm transition hover:border-indigo-400"
              >
                <h2 className="text-base font-semibold text-indigo-700">
                  Assigned &amp; Available Tests &rarr;
                </h2>
                <p className="mt-2 text-sm text-slate-600">
                  Join timed assessments using your access code and solve problems in the
                  split-pane workspace with live verdicts.
                </p>
              </Link>
              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <h2 className="text-base font-semibold text-slate-900">
                  Submission History &amp; Released Feedback (Phase 4–5)
                </h2>
                <p className="mt-2 text-sm text-slate-600">
                  Track execution verdicts, time/memory usage, and teacher-released scores and AI
                  feedback.
                </p>
              </div>
            </>
          )}
        </div>
      </main>
    </div>
  );
}

