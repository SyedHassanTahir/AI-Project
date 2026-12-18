export type UserRole = "admin" | "teacher" | "student";

export interface UserPublic {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_verified: boolean;
  is_active: boolean;
  created_at: string;
}

export interface AuthResponse {
  user: UserPublic;
  csrf_token: string;
  message: string;
}

export interface MessageResponse {
  message: string;
}

export interface PlatformSettings {
  enabled_languages: string[];
  max_time_ms: number;
  max_memory_kb: number;
  ai_enabled: boolean;
  smtp_from: string | null;
  smtp_enabled: boolean;
  updated_at: string;
}

export interface AuditLogEntry {
  id: string;
  actor_id: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  metadata_json: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export interface ComponentHealth {
  status: string;
  detail: string | null;
}

export interface SystemStatusResponse {
  components: Record<string, ComponentHealth>;
  user_counts: Record<string, number>;
  submission_counts: Record<string, number>;
  email_counts: Record<string, number>;
}

export interface CSVImportResult {
  created_count: number;
  skipped_count: number;
  errors: { line: number; email: string | null; reason: string }[];
}

