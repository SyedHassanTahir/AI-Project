import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Online Code Judge Platform",
  description:
    "Self-hosted containerized coding assessment platform with sandboxed execution and AI Judge.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900">{children}</body>
    </html>
  );
}

