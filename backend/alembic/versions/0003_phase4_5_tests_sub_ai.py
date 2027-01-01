"""Phase 4 & 5 tables: tests, enrollments, drafts, submissions, AI judge, integrity events.

Revision ID: 0003_phase4_5_tests_sub_ai
Revises: 0002_phase2_problems_and_tests
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_phase4_5_tests_sub_ai"
down_revision: str | None = "0002_phase2_problems_and_tests"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "tests",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("opens_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closes_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("allowed_languages", json_type, nullable=False),
        sa.Column("max_submissions_per_problem", sa.Integer(), nullable=False),
        sa.Column(
            "scoring_mode",
            sa.Enum("partial", "all_or_nothing", name="scoring_mode_enum"),
            nullable=False,
        ),
        sa.Column(
            "aggregation_mode",
            sa.Enum("best", "last", name="aggregation_mode_enum"),
            nullable=False,
        ),
        sa.Column("wrong_attempt_penalty", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("access_code", sa.String(length=64), nullable=True),
        sa.Column("access_password_hash", sa.String(length=255), nullable=True),
        sa.Column("results_released", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("show_standings", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("show_ai_feedback", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_by",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tests_access_code", "tests", ["access_code"], unique=False)

    op.create_table(
        "test_problems",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "test_id",
            sa.String(length=36),
            sa.ForeignKey("tests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "problem_id",
            sa.String(length=36),
            sa.ForeignKey("problems.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("marks_override", sa.Float(), nullable=True),
        sa.UniqueConstraint("test_id", "problem_id", name="uq_test_problem"),
    )
    op.create_index("ix_test_problems_test_id", "test_problems", ["test_id"], unique=False)
    op.create_index("ix_test_problems_problem_id", "test_problems", ["problem_id"], unique=False)

    op.create_table(
        "test_enrollments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "test_id",
            sa.String(length=36),
            sa.ForeignKey("tests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("auto_submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("test_id", "student_id", name="uq_test_enrollment"),
    )
    op.create_index("ix_test_enrollments_test_id", "test_enrollments", ["test_id"], unique=False)
    op.create_index(
        "ix_test_enrollments_student_id", "test_enrollments", ["student_id"], unique=False
    )

    op.create_table(
        "drafts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "student_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_id",
            sa.String(length=36),
            sa.ForeignKey("tests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "problem_id",
            sa.String(length=36),
            sa.ForeignKey("problems.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("code", sa.Text(), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "student_id", "test_id", "problem_id", "language", name="uq_draft_key"
        ),
    )

    op.create_table(
        "submissions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "student_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_id",
            sa.String(length=36),
            sa.ForeignKey("tests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "problem_id",
            sa.String(length=36),
            sa.ForeignKey("problems.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("is_auto_submitted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "status",
            sa.Enum("queued", "running", "finished", name="submission_status_enum"),
            nullable=False,
        ),
        sa.Column("overall_verdict", sa.String(length=64), nullable=True),
        sa.Column("passed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("execution_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("ai_score", sa.Float(), nullable=True),
        sa.Column("final_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("override_score", sa.Float(), nullable=True),
        sa.Column("teacher_feedback", sa.Text(), nullable=False, server_default=""),
        sa.Column("flagged_for_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("flag_reason", sa.Text(), nullable=True),
        sa.Column("execution_time_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("memory_kb", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_submissions_student_id", "submissions", ["student_id"], unique=False)
    op.create_index("ix_submissions_test_id", "submissions", ["test_id"], unique=False)
    op.create_index("ix_submissions_problem_id", "submissions", ["problem_id"], unique=False)
    op.create_index("ix_submissions_status", "submissions", ["status"], unique=False)

    op.create_table(
        "submission_test_results",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "submission_id",
            sa.String(length=36),
            sa.ForeignKey("submissions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_case_id",
            sa.String(length=36),
            sa.ForeignKey("test_cases.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("verdict", sa.String(length=64), nullable=False),
        sa.Column("time_ms", sa.Integer(), nullable=False, default=0),
        sa.Column("memory_kb", sa.Integer(), nullable=False, default=0),
        sa.Column("actual_output_snippet", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_sub_test_results_sub_id", "submission_test_results", ["submission_id"], unique=False
    )

    op.create_table(
        "ai_judge_assessments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "submission_id",
            sa.String(length=36),
            sa.ForeignKey("submissions.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "status",
            sa.Enum("pending", "completed", "unavailable", "disabled", name="ai_status_enum"),
            nullable=False,
        ),
        sa.Column("assessment", sa.String(length=64), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("reasoning", sa.Text(), nullable=True),
        sa.Column("detected_issues_json", json_type, nullable=False),
        sa.Column("estimated_time_complexity", sa.String(length=64), nullable=True),
        sa.Column("estimated_space_complexity", sa.String(length=64), nullable=True),
        sa.Column("code_quality_notes", sa.Text(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column(
            "hardcoding_or_cheating_suspected",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("model_name", sa.String(length=100), nullable=False),
        sa.Column("prompt_version", sa.String(length=64), nullable=False),
        sa.Column("raw_response", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "integrity_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "student_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_id",
            sa.String(length=36),
            sa.ForeignKey("tests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "problem_id",
            sa.String(length=36),
            sa.ForeignKey("problems.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "event_type",
            sa.Enum(
                "tab_switch",
                "focus_loss",
                "paste",
                "fullscreen_exit",
                name="integrity_event_type_enum",
            ),
            nullable=False,
        ),
        sa.Column("metadata_json", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("integrity_events")
    op.drop_table("ai_judge_assessments")
    op.drop_table("submission_test_results")
    op.drop_table("submissions")
    op.drop_table("drafts")
    op.drop_table("test_enrollments")
    op.drop_table("test_problems")
    op.drop_table("tests")
    for enum_name in (
        "integrity_event_type_enum",
        "ai_status_enum",
        "submission_status_enum",
        "aggregation_mode_enum",
        "scoring_mode_enum",
    ):
        op.execute(f"DROP TYPE IF EXISTS {enum_name}")
