import Link from "next/link";
import { ArrowRight, Code2, Cpu, ShieldCheck, Sparkles } from "lucide-react";
import { Navbar } from "@/components/Navbar";

export default function HomePage() {
  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={null} />

      <main className="mx-auto max-w-7xl px-4 py-14 sm:px-6">
        <div className="mx-auto max-w-3xl text-center">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
            <Sparkles className="h-3.5 w-3.5" />
            Self-Hosted Sandboxed Execution + AI Judge
          </span>
          <h1 className="mt-4 text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
            Online Code Judge Platform
          </h1>
          <p className="mt-4 text-lg text-slate-600">
            Author coding problems with server-side hidden test cases, run timed assessments,
            execute student solutions in isolated containers, and combine deterministic verdicts
            with transparent AI Judge analysis.
          </p>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/login"
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
            >
              Student &amp; Teacher Sign In
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/register"
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-100"
            >
              Register as Student
            </Link>
            <Link
              href="/admin/login"
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800"
            >
              <ShieldCheck className="h-4 w-4" />
              Separate Admin Login
            </Link>
          </div>
        </div>

        <div className="mt-16 grid gap-6 md:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <ShieldCheck className="h-7 w-7 text-indigo-600" />
            <h2 className="mt-3 text-base font-semibold text-slate-900">
              Strict RBAC &amp; Hidden Isolation
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Server-enforced Admin, Teacher, and Student permissions with dedicated Admin login,
              Argon2id hashing, CSRF protection, and login lockouts.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <Cpu className="h-7 w-7 text-indigo-600" />
            <h2 className="mt-3 text-base font-semibold text-slate-900">
              Hardened Container Runner
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Disposable network-disabled sandboxes with strict CPU, memory, PID, and output caps.
              Hidden test inputs never touch the sandbox filesystem.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <Code2 className="h-7 w-7 text-indigo-600" />
            <h2 className="mt-3 text-base font-semibold text-slate-900">
              AI Judge with Teacher Control
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Detects hard-coding, constraint violations, and prompt injections while keeping
              teachers in full control of overrides and result releases.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}

