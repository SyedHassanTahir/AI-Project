"""Phase 2 tables: problems, problem_starter_codes, test_cases.

Revision ID: 0002_phase2_problems_and_tests
Revises: 0001_phase1_core_tables
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_phase2_problems_and_tests"
down_revision: str | None = "0001_phase1_core_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "problems",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=220), nullable=False),
        sa.Column("statement_md", sa.Text(), nullable=False, server_default=""),
        sa.Column("input_format", sa.Text(), nullable=False, server_default=""),
        sa.Column("output_format", sa.Text(), nullable=False, server_default=""),
        sa.Column("constraints", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "difficulty",
            sa.Enum("easy", "medium", "hard", name="problem_difficulty_enum"),
            nullable=False,
        ),
        sa.Column("tags", json_type, nullable=False),
        sa.Column("time_limit_ms", sa.Integer(), nullable=False),
        sa.Column("memory_limit_kb", sa.Integer(), nullable=False),
        sa.Column("max_marks", sa.Float(), nullable=False),
        sa.Column(
            "comparison_mode",
            sa.Enum(
                "exact",
                "ignore_trailing_whitespace",
                "token",
                "float_tolerance",
                name="comparison_mode_enum",
            ),
            nullable=False,
        ),
        sa.Column("float_epsilon", sa.Float(), nullable=False),
        sa.Column("stop_on_first_fail", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("count_public_in_score", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ai_weight_pct", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("marking_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("reference_solution_code", sa.Text(), nullable=False, server_default=""),
        sa.Column("reference_solution_lang", sa.String(length=32), nullable=False, server_default="python"),
        sa.Column("reference_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "status",
            sa.Enum("draft", "published", "archived", name="problem_status_enum"),
            nullable=False,
        ),
        sa.Column(
            "author_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_problems_slug", "problems", ["slug"], unique=True)
    op.create_index("ix_problems_difficulty", "problems", ["difficulty"], unique=False)
    op.create_index("ix_problems_status", "problems", ["status"], unique=False)
    op.create_index("ix_problems_author_id", "problems", ["author_id"], unique=False)

    op.create_table(
        "problem_starter_codes",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "problem_id",
            sa.String(length=36),
            sa.ForeignKey("problems.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("code", sa.Text(), nullable=False, server_default=""),
        sa.UniqueConstraint("problem_id", "language", name="uq_starter_problem_lang"),
    )
    op.create_index(
        "ix_problem_starter_codes_problem_id",
        "problem_starter_codes",
        ["problem_id"],
        unique=False,
    )

    op.create_table(
        "test_cases",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "problem_id",
            sa.String(length=36),
            sa.ForeignKey("problems.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("input_data", sa.Text(), nullable=False, server_default=""),
        sa.Column("expected_output", sa.Text(), nullable=False, server_default=""),
        sa.Column("weight", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_test_cases_problem_id", "test_cases", ["problem_id"], unique=False)
    op.create_index("ix_test_cases_is_public", "test_cases", ["is_public"], unique=False)


def downgrade() -> None:
    op.drop_table("test_cases")
    op.drop_table("problem_starter_codes")
    op.drop_table("problems")
    op.execute("DROP TYPE IF EXISTS problem_status_enum")
    op.execute("DROP TYPE IF EXISTS comparison_mode_enum")
    op.execute("DROP TYPE IF EXISTS problem_difficulty_enum")
