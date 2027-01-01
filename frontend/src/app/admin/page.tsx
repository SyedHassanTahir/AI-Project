"use client";

import { useRouter } from "next/navigation";
import { Activity, FileSpreadsheet, RefreshCw, ScrollText, Settings2, Users } from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  AuditLogEntry,
  CSVImportResult,
  PlatformSettings,
  SystemStatusResponse,
  UserPublic,
  UserRole,
} from "@/types/api";

type TabId = "users" | "settings" | "status" | "audit";

const ALL_LANGUAGES = ["python", "cpp", "java", "javascript", "c"] as const;

export default function AdminConsolePage() {
  const router = useRouter();
  const [currentUser, setCurrentUser] = useState<UserPublic | null>(null);
  const [activeTab, setActiveTab] = useState<TabId>("users");
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Users state
  const [users, setUsers] = useState<UserPublic[]>([]);
  const [roleFilter, setRoleFilter] = useState<string>("");
  const [newEmail, setNewEmail] = useState("");
  const [newName, setNewName] = useState("");
  const [newRole, setNewRole] = useState<UserRole>("teacher");
  const [newPassword, setNewPassword] = useState("");
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvResult, setCsvResult] = useState<CSVImportResult | null>(null);

  // Settings state
  const [settings, setSettings] = useState<PlatformSettings | null>(null);

  // System & Audit state
  const [systemStatus, setSystemStatus] = useState<SystemStatusResponse | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [statusRefreshedAt, setStatusRefreshedAt] = useState<string | null>(null);
  const [refreshingStatus, setRefreshingStatus] = useState(false);

  const loadAdminData = useCallback(async () => {
    const [userList, platformSettings, statusData, logs] = await Promise.all([
      apiFetch<UserPublic[]>(
        roleFilter ? `/api/v1/admin/users?role=${encodeURIComponent(roleFilter)}` : "/api/v1/admin/users"
      ),
      apiFetch<PlatformSettings>("/api/v1/admin/settings"),
      apiFetch<SystemStatusResponse>("/api/v1/admin/system/status"),
      apiFetch<AuditLogEntry[]>("/api/v1/admin/audit-logs?limit=100"),
    ]);
    setUsers(userList);
    setSettings(platformSettings);
    setSystemStatus(statusData);
    setStatusRefreshedAt(new Date().toLocaleTimeString());
    setAuditLogs(logs);
  }, [roleFilter]);

  async function handleRefreshStatus() {
    setRefreshingStatus(true);
    setError(null);
    try {
      const fresh = await apiFetch<SystemStatusResponse>("/api/v1/admin/system/status");
      setSystemStatus(fresh);
      setStatusRefreshedAt(new Date().toLocaleTimeString());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to refresh system status.");
    } finally {
      setRefreshingStatus(false);
    }
  }

  useEffect(() => {
    apiFetch<UserPublic>("/api/v1/auth/me")
      .then(async (me) => {
        if (me.role !== "admin") {
          router.replace("/admin/login");
          return;
        }
        setCurrentUser(me);
        await loadAdminData();
      })
      .catch(() => {
        router.replace("/admin/login");
      })
      .finally(() => setLoading(false));
  }, [router, loadAdminData]);

  async function handleCreateUser(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiFetch<UserPublic>("/api/v1/admin/users", {
        method: "POST",
        body: JSON.stringify({
          email: newEmail,
          full_name: newName,
          role: newRole,
          password: newPassword.trim() ? newPassword : null,
          is_verified: true,
          send_invite_email: true,
        }),
      });
      setNewEmail("");
      setNewName("");
      setNewPassword("");
      setNotice("Account created successfully.");
      await loadAdminData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create account.");
    }
  }

  async function handleToggleActive(u: UserPublic) {
    setError(null);
    setNotice(null);
    try {
      await apiFetch<UserPublic>(`/api/v1/admin/users/${u.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !u.is_active }),
      });
      setNotice(`Updated status for ${u.email}.`);
      await loadAdminData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update user.");
    }
  }

  async function handleDeleteUser(u: UserPublic) {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/admin/users/${u.id}`, { method: "DELETE" });
      setNotice(`Deleted ${u.email}.`);
      await loadAdminData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete user.");
    }
  }

  async function handleCsvImport(e: FormEvent) {
    e.preventDefault();
    if (!csvFile) return;
    setError(null);
    setNotice(null);
    try {
      const formData = new FormData();
      formData.append("file", csvFile);
      const res = await apiFetch<CSVImportResult>("/api/v1/admin/users/import-csv", {
        method: "POST",
        body: formData,
      });
      setCsvResult(res);
      setNotice(`CSV import finished: ${res.created_count} created, ${res.skipped_count} skipped.`);
      await loadAdminData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "CSV import failed.");
    }
  }

  async function handleSaveSettings(e: FormEvent) {
    e.preventDefault();
    if (!settings) return;
    setError(null);
    setNotice(null);
    try {
      const updated = await apiFetch<PlatformSettings>("/api/v1/admin/settings", {
        method: "PUT",
        body: JSON.stringify({
          enabled_languages: settings.enabled_languages,
          max_time_ms: settings.max_time_ms,
          max_memory_kb: settings.max_memory_kb,
          ai_enabled: settings.ai_enabled,
          smtp_from: settings.smtp_from,
          smtp_enabled: settings.smtp_enabled,
        }),
      });
      setSettings(updated);
      setNotice("Platform settings saved.");
      await loadAdminData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save settings.");
    }
  }

  function toggleLanguage(lang: string) {
    if (!settings) return;
    const exists = settings.enabled_languages.includes(lang);
    const next = exists
      ? settings.enabled_languages.filter((item) => item !== lang)
      : [...settings.enabled_languages, lang];
    setSettings({ ...settings, enabled_languages: next });
  }

  if (loading || !currentUser) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} />
        <main className="mx-auto max-w-7xl px-4 py-12 text-sm text-slate-500">
          Loading Admin Console...
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={currentUser} />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Administrator Console</h1>
            <p className="text-sm text-slate-600">
              Manage accounts, platform limits, AI &amp; email switches, system health, and audit
              trails.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {(
              [
                { id: "users", label: "Users & CSV", icon: Users },
                { id: "settings", label: "Platform Settings", icon: Settings2 },
                { id: "status", label: "System Monitor", icon: Activity },
                { id: "audit", label: "Audit Log", icon: ScrollText },
              ] as const
            ).map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => setActiveTab(id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
                  activeTab === id
                    ? "bg-indigo-600 text-white"
                    : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
              </button>
            ))}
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

        {activeTab === "users" && (
          <div className="mt-6 grid gap-6 lg:grid-cols-3">
            <div className="space-y-6">
              <form
                onSubmit={handleCreateUser}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <h2 className="text-base font-semibold text-slate-900">Create Account</h2>
                <div className="mt-4 space-y-3">
                  <input
                    type="text"
                    required
                    minLength={2}
                    placeholder="Full Name"
                    value={newName}
                    onChange={(e) => setNewName(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    type="email"
                    required
                    placeholder="Email address"
                    value={newEmail}
                    onChange={(e) => setNewEmail(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <select
                    value={newRole}
                    onChange={(e) => setNewRole(e.target.value as UserRole)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    <option value="teacher">Teacher / Judge</option>
                    <option value="student">Student</option>
                    <option value="admin">Admin</option>
                  </select>
                  <input
                    type="password"
                    placeholder="Password (optional — auto-generated if blank)"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <button
                    type="submit"
                    className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
                  >
                    Create User
                  </button>
                </div>
              </form>

              <form
                onSubmit={handleCsvImport}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                  <FileSpreadsheet className="h-4 w-4 text-indigo-600" />
                  Bulk Import Students (CSV)
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  Required columns: <code>email,full_name</code> (optional <code>password</code>).
                </p>
                <input
                  type="file"
                  accept=".csv,text/csv"
                  onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                  className="mt-3 block w-full text-xs text-slate-600"
                />
                <button
                  type="submit"
                  disabled={!csvFile}
                  className="mt-3 w-full rounded-lg border border-slate-300 bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-40"
                >
                  Upload &amp; Import CSV
                </button>
                {csvResult && csvResult.errors.length > 0 && (
                  <ul className="mt-3 max-h-32 overflow-y-auto text-xs text-red-700">
                    {csvResult.errors.map((item) => (
                      <li key={`${item.line}-${item.reason}`}>
                        Line {item.line}: {item.reason} ({item.email || "n/a"})
                      </li>
                    ))}
                  </ul>
                )}
              </form>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
              <div className="flex items-center justify-between gap-4">
                <h2 className="text-base font-semibold text-slate-900">
                  Accounts ({users.length})
                </h2>
                <select
                  value={roleFilter}
                  onChange={(e) => setRoleFilter(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                >
                  <option value="">All Roles</option>
                  <option value="admin">Admin</option>
                  <option value="teacher">Teacher</option>
                  <option value="student">Student</option>
                </select>
              </div>
              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="py-2 pr-3">Name</th>
                      <th className="py-2 pr-3">Email</th>
                      <th className="py-2 pr-3">Role</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {users.map((u) => (
                      <tr key={u.id}>
                        <td className="py-2.5 pr-3 font-medium text-slate-900">{u.full_name}</td>
                        <td className="py-2.5 pr-3 text-slate-600">{u.email}</td>
                        <td className="py-2.5 pr-3 uppercase text-xs font-semibold text-indigo-700">
                          {u.role}
                        </td>
                        <td className="py-2.5 pr-3 text-xs">
                          <span
                            className={`rounded-full px-2 py-0.5 font-medium ${
                              u.is_active
                                ? "bg-emerald-50 text-emerald-700"
                                : "bg-slate-100 text-slate-600"
                            }`}
                          >
                            {u.is_active ? "Active" : "Inactive"}
                          </span>
                        </td>
                        <td className="py-2.5 text-right space-x-2">
                          <button
                            type="button"
                            onClick={() => handleToggleActive(u)}
                            disabled={u.id === currentUser.id}
                            className="rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-100 disabled:opacity-40"
                          >
                            {u.is_active ? "Deactivate" : "Activate"}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteUser(u)}
                            disabled={u.id === currentUser.id}
                            className="rounded border border-red-200 px-2 py-1 text-xs text-red-700 hover:bg-red-50 disabled:opacity-40"
                          >
                            Delete
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {activeTab === "settings" && settings && (
          <form
            onSubmit={handleSaveSettings}
            className="mt-6 max-w-2xl rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5"
          >
            <h2 className="text-base font-semibold text-slate-900">Platform Configuration</h2>
            <div>
              <span className="block text-sm font-medium text-slate-700">Enabled Languages</span>
              <div className="mt-2 flex flex-wrap gap-3">
                {ALL_LANGUAGES.map((lang) => (
                  <label key={lang} className="inline-flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={settings.enabled_languages.includes(lang)}
                      onChange={() => toggleLanguage(lang)}
                    />
                    <span className="uppercase">{lang}</span>
                  </label>
                ))}
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Max Time Limit (ms)
                </label>
                <input
                  type="number"
                  min={500}
                  max={60000}
                  value={settings.max_time_ms}
                  onChange={(e) =>
                    setSettings({ ...settings, max_time_ms: Number(e.target.value) })
                  }
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Max Memory Limit (KB)
                </label>
                <input
                  type="number"
                  min={16384}
                  max={2097152}
                  value={settings.max_memory_kb}
                  onChange={(e) =>
                    setSettings({ ...settings, max_memory_kb: Number(e.target.value) })
                  }
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div className="space-y-2">
              <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={settings.ai_enabled}
                  onChange={(e) => setSettings({ ...settings, ai_enabled: e.target.checked })}
                />
                Enable AI Judge &amp; AI Features Globally
              </label>
              <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={settings.smtp_enabled}
                  onChange={(e) => setSettings({ ...settings, smtp_enabled: e.target.checked })}
                />
                Enable Outbound Email Delivery
              </label>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700">
                Sender Address Override (SMTP From)
              </label>
              <input
                type="email"
                value={settings.smtp_from || ""}
                onChange={(e) =>
                  setSettings({ ...settings, smtp_from: e.target.value || null })
                }
                placeholder="noreply@ocj.example.com"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <button
              type="submit"
              className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Save Settings
            </button>
          </form>
        )}

        {activeTab === "status" && systemStatus && (
          <div className="mt-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-5 py-3 shadow-sm">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">
                  Live Queue, Worker &amp; Runner Monitor
                </h2>
                <p className="text-xs text-slate-500">
                  Last refreshed: {statusRefreshedAt || "just now"}
                </p>
              </div>
              <button
                type="button"
                onClick={handleRefreshStatus}
                disabled={refreshingStatus}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${refreshingStatus ? "animate-spin" : ""}`} />
                {refreshingStatus ? "Refreshing..." : "Refresh Health"}
              </button>
            </div>

            <div className="grid gap-5 md:grid-cols-3">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Service Health
                </h3>
                <ul className="mt-3 space-y-2.5 text-sm">
                  {Object.entries(systemStatus.components).map(([name, info]) => {
                    const statusLower = info.status.toLowerCase();
                    const badgeClass =
                      statusLower === "ok" || statusLower === "healthy"
                        ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                        : statusLower === "disabled" || statusLower === "not_configured"
                          ? "bg-amber-50 text-amber-800 border-amber-200"
                          : "bg-red-50 text-red-700 border-red-200";
                    return (
                      <li key={name} className="rounded-lg border border-slate-100 bg-slate-50/70 p-2.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="capitalize font-medium text-slate-800">{name}</span>
                          <span
                            className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold uppercase ${badgeClass}`}
                          >
                            {info.status}
                          </span>
                        </div>
                        {info.detail && (
                          <p className="mt-1 text-[11px] text-slate-500">{info.detail}</p>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Accounts by Role
                </h3>
                <ul className="mt-3 space-y-2 text-sm">
                  {Object.entries(systemStatus.user_counts).map(([role, count]) => (
                    <li
                      key={role}
                      className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2"
                    >
                      <span className="capitalize text-slate-700">{role}</span>
                      <span className="text-base font-bold text-slate-900">{count}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Queue &amp; Email Delivery
                </h3>
                <ul className="mt-3 space-y-2 text-sm">
                  {Object.entries(systemStatus.submission_counts).map(([key, count]) => (
                    <li
                      key={`sub-${key}`}
                      className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2"
                    >
                      <span className="capitalize text-slate-700">Submissions ({key})</span>
                      <span className="font-bold text-slate-900">{count}</span>
                    </li>
                  ))}
                  {Object.entries(systemStatus.email_counts).map(([key, count]) => (
                    <li
                      key={`mail-${key}`}
                      className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2"
                    >
                      <span className="capitalize text-slate-700">Emails ({key})</span>
                      <span className="font-bold text-slate-900">{count}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        )}

        {activeTab === "audit" && (
          <div className="mt-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-base font-semibold text-slate-900">
              Audit Trail (Latest {auditLogs.length})
            </h2>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 uppercase text-slate-500">
                  <tr>
                    <th className="py-2 pr-3">Timestamp</th>
                    <th className="py-2 pr-3">Action</th>
                    <th className="py-2 pr-3">Actor ID</th>
                    <th className="py-2 pr-3">Target</th>
                    <th className="py-2">IP</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {auditLogs.map((entry) => (
                    <tr key={entry.id}>
                      <td className="py-2 pr-3 text-slate-600">
                        {new Date(entry.created_at).toLocaleString()}
                      </td>
                      <td className="py-2 pr-3 font-mono font-medium text-slate-900">
                        {entry.action}
                      </td>
                      <td className="py-2 pr-3 font-mono text-slate-600">
                        {entry.actor_id || "system"}
                      </td>
                      <td className="py-2 pr-3 text-slate-600">
                        {entry.target_type ? `${entry.target_type}:${entry.target_id}` : "—"}
                      </td>
                      <td className="py-2 text-slate-600">{entry.ip_address || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

