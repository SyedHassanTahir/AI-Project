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

export type ProblemDifficulty = "easy" | "medium" | "hard";
export type ProblemStatus = "draft" | "published" | "archived";
export type ComparisonMode =
  | "exact"
  | "ignore_trailing_whitespace"
  | "token"
  | "float_tolerance";

export interface StarterCodeItem {
  language: string;
  code: string;
}

export interface TestCaseStaff {
  id: string;
  problem_id: string;
  is_public: boolean;
  input_data: string;
  expected_output: string;
  weight: number;
  order_index: number;
  created_at: string;
}

export interface ProblemStaffSummary {
  id: string;
  title: string;
  slug: string;
  difficulty: ProblemDifficulty;
  tags: string[];
  time_limit_ms: number;
  memory_limit_kb: number;
  max_marks: number;
  status: ProblemStatus;
  reference_verified: boolean;
  public_test_count: number;
  hidden_test_count: number;
  updated_at: string;
}

export interface ProblemStaffRead {
  id: string;
  title: string;
  slug: string;
  statement_md: string;
  input_format: string;
  output_format: string;
  constraints: string;
  difficulty: ProblemDifficulty;
  tags: string[];
  time_limit_ms: number;
  memory_limit_kb: number;
  max_marks: number;
  comparison_mode: ComparisonMode;
  float_epsilon: number;
  stop_on_first_fail: boolean;
  count_public_in_score: boolean;
  ai_weight_pct: number;
  marking_notes: string;
  reference_solution_code: string;
  reference_solution_lang: string;
  reference_verified: boolean;
  status: ProblemStatus;
  author_id: string | null;
  created_at: string;
  updated_at: string;
  starter_codes: StarterCodeItem[];
  test_cases: TestCaseStaff[];
}

export interface BulkUploadResult {
  created_count: number;
  skipped_count: number;
  errors: { item: string; reason: string }[];
}

export interface TestCasePublic {
  id: string;
  input_data: string;
  expected_output: string;
  order_index: number;
}

export interface ProblemStudentSummary {
  id: string;
  title: string;
  slug: string;
  difficulty: ProblemDifficulty;
  tags: string[];
  time_limit_ms: number;
  memory_limit_kb: number;
  max_marks: number;
}

export interface ProblemStudentRead {
  id: string;
  title: string;
  slug: string;
  statement_md: string;
  input_format: string;
  output_format: string;
  constraints: string;
  difficulty: ProblemDifficulty;
  tags: string[];
  time_limit_ms: number;
  memory_limit_kb: number;
  max_marks: number;
  comparison_mode: ComparisonMode;
  starter_codes: StarterCodeItem[];
  public_test_cases: TestCasePublic[];
}

