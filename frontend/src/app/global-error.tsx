"use client";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-4 text-center text-slate-900">
        <div className="max-w-md rounded-2xl border border-red-200 bg-white p-8 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wider text-red-600">Error 500</p>
          <h1 className="mt-1 text-2xl font-bold">Application Error</h1>
          <p className="mt-2 text-sm text-slate-600">
            The Online Code Judge interface encountered a critical error. Please reload to recover.
          </p>
          {error.digest && (
            <p className="mt-3 font-mono text-[11px] text-slate-500">Ref: {error.digest}</p>
          )}
          <button
            type="button"
            onClick={reset}
            className="mt-6 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Reload Application
          </button>
        </div>
      </body>
    </html>
  );
}
