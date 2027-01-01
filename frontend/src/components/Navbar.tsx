"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Code2, LogOut, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { UserPublic } from "@/types/api";

interface NavbarProps {
  user: UserPublic | null;
}

export function Navbar({ user }: NavbarProps) {
  const router = useRouter();

  async function handleLogout() {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" });
    } finally {
      router.push(user?.role === "admin" ? "/admin/login" : "/login");
    }
  }

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <Link href="/" className="flex items-center gap-2 font-semibold text-slate-900">
          <Code2 className="h-6 w-6 text-indigo-600" />
          <span>Online Code Judge</span>
        </Link>

        <nav className="flex flex-wrap items-center gap-3 text-sm sm:gap-4">
          {user ? (
            <>
              <span className="hidden text-slate-600 lg:inline">
                {user.full_name} ({user.email})
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium uppercase tracking-wide text-indigo-700">
                {user.role === "admin" && <ShieldCheck className="h-3.5 w-3.5" />}
                {user.role}
              </span>
              {(user.role === "teacher" || user.role === "admin") && (
                <>
                  <Link
                    href="/teacher/problems"
                    className="font-medium text-slate-700 hover:text-indigo-600"
                  >
                    Problem Bank
                  </Link>
                  <Link
                    href="/teacher/tests"
                    className="font-medium text-slate-700 hover:text-indigo-600"
                  >
                    Tests
                  </Link>
                </>
              )}
              {user.role === "student" && (
                <Link
                  href="/tests"
                  className="font-medium text-slate-700 hover:text-indigo-600"
                >
                  My Tests
                </Link>
              )}
              {user.role === "student" && (
                <Link
                  href="/student/problems"
                  className="font-medium text-slate-700 hover:text-indigo-600"
                >
                  Problems
                </Link>
              )}
              <Link
                href={user.role === "admin" ? "/admin" : "/dashboard"}
                className="font-medium text-slate-700 hover:text-indigo-600"
              >
                {user.role === "admin" ? "Admin Console" : "Dashboard"}
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-100"
              >
                <LogOut className="h-4 w-4" />
                Sign Out
              </button>
            </>
          ) : (
            <>
              <Link href="/login" className="font-medium text-slate-700 hover:text-indigo-600">
                Sign In
              </Link>
              <Link
                href="/register"
                className="rounded-md bg-indigo-600 px-3 py-1.5 font-medium text-white hover:bg-indigo-700"
              >
                Register
              </Link>
              <Link
                href="/admin/login"
                className="font-medium text-slate-500 hover:text-slate-900"
              >
                Admin Portal
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}

