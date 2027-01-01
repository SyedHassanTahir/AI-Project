"use client";

export default function GlobalError({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="en">
      <body className="flex min-h-screen items-center justify-center bg-slate-50 p-6 font-sans text-slate-900">
        <div className="max-w-md rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
          <p className="text-sm font-semibold uppercase tracking-wide text-red-600">500 Error</p>
          <h1 className="mt-2 text-2xl font-bold">Application error</h1>
          <p className="mt-2 text-sm text-slate-600">
            The platform encountered a critical error. Please refresh or try again.
          </p>
          <button
            type="button"
            onClick={reset}
            className="mt-5 rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            Reload page
          </button>
        </div>
      </body>
    </html>
  );
}
