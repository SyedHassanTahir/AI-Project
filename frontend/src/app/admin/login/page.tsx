"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck } from "lucide-react";
import { FormEvent, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { ApiError, apiFetch } from "@/lib/api";
import type { AuthResponse } from "@/types/api";

export default function AdminLoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await apiFetch<AuthResponse>("/api/v1/admin/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      router.push("/admin");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Admin login failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100">
      <Navbar user={null} />
      <main className="mx-auto max-w-md px-4 py-16">
        <div className="rounded-xl border border-slate-700 bg-slate-800 p-8 shadow-xl">
          <div className="flex items-center gap-2 text-indigo-400">
            <ShieldCheck className="h-6 w-6" />
            <span className="text-xs font-semibold uppercase tracking-wider">
              Restricted Portal
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-bold text-white">Administrator Sign In</h1>
          <p className="mt-1 text-sm text-slate-300">
            Dedicated admin login. Student and Teacher accounts are rejected here.
          </p>

          {error && (
            <div className="mt-4 rounded-lg border border-red-500/40 bg-red-950/60 px-3 py-2 text-sm text-red-200">
              {error}
            </div>
          )}

          <form onSubmit={onSubmit} className="mt-6 space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-200">Admin Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-600 bg-slate-900 px-3 py-2 text-sm text-white focus:border-indigo-400 focus:outline-none"
                placeholder="admin@ocj.example.com"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-200">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-600 bg-slate-900 px-3 py-2 text-sm text-white focus:border-indigo-400 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              {submitting ? "Authenticating..." : "Sign In to Admin Console"}
            </button>
          </form>

          <p className="mt-5 text-center text-sm text-slate-400">
            Not an administrator?{" "}
            <Link href="/login" className="text-indigo-400 hover:underline">
              Standard Login
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}

