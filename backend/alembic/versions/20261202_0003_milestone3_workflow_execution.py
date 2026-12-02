"""milestone3_workflow_execution

Revision ID: 20261202_0003
Revises: 20261201_0002
Create Date: 2026-12-02 14:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261202_0003"
down_revision: str | None = "20261201_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Reports: workflow_run_id & idempotency_key
    op.add_column("reports", sa.Column("workflow_run_id", sa.Uuid(), nullable=True))
    op.add_column("reports", sa.Column("idempotency_key", sa.String(length=128), nullable=True))
    op.create_unique_constraint(
        "uq_reports_org_idempotency", "reports", ["organization_id", "idempotency_key"]
    )

    # 2. Workflow runs: integrity, expiration, execution, verification & approval columns
    op.add_column("workflow_runs", sa.Column("plan_digest", sa.String(length=64), nullable=True))
    op.add_column(
        "workflow_runs", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("workflow_runs", sa.Column("execution_attempt_id", sa.Uuid(), nullable=True))
    op.add_column(
        "workflow_runs", sa.Column("idempotency_key", sa.String(length=128), nullable=True)
    )
    op.add_column(
        "workflow_runs", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "workflow_runs", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("workflow_runs", sa.Column("execution_duration_ms", sa.Integer(), nullable=True))
    op.add_column("workflow_runs", sa.Column("error_code", sa.String(length=64), nullable=True))
    op.add_column("workflow_runs", sa.Column("error_message", sa.Text(), nullable=True))
    op.add_column(
        "workflow_runs", sa.Column("verification_status", sa.String(length=32), nullable=True)
    )
    op.add_column("workflow_runs", sa.Column("results_json", sa.JSON(), nullable=True))
    op.add_column("workflow_runs", sa.Column("approved_by", sa.Uuid(), nullable=True))
    op.add_column(
        "workflow_runs", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "workflow_runs", sa.Column("approval_status", sa.String(length=32), nullable=True)
    )
    op.add_column("workflow_runs", sa.Column("approval_note", sa.String(length=300), nullable=True))
    op.create_foreign_key(
        "fk_workflow_runs_approved_by_profiles",
        "workflow_runs",
        "profiles",
        ["approved_by"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_unique_constraint(
        "uq_workflow_runs_org_idempotency",
        "workflow_runs",
        ["organization_id", "idempotency_key"],
    )
    op.drop_constraint("valid_workflow_status", "workflow_runs", type_="check")
    op.create_check_constraint(
        "valid_workflow_status",
        "workflow_runs",
        "status IN ('planned', 'awaiting_approval', 'running', "
        "'completed', 'partially_completed', 'failed', 'cancelled', 'expired')",
    )

    # 3. Workflow steps: timing, verification, and error columns
    op.add_column(
        "workflow_steps", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "workflow_steps", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("workflow_steps", sa.Column("duration_ms", sa.Integer(), nullable=True))
    op.add_column(
        "workflow_steps", sa.Column("verification_status", sa.String(length=32), nullable=True)
    )
    op.add_column("workflow_steps", sa.Column("verification_notes_json", sa.JSON(), nullable=True))
    op.add_column("workflow_steps", sa.Column("error_code", sa.String(length=64), nullable=True))
    op.add_column("workflow_steps", sa.Column("error_message", sa.Text(), nullable=True))
    op.create_check_constraint(
        "valid_workflow_step_status",
        "workflow_steps",
        "status IN ('pending', 'running', 'succeeded', 'failed', 'skipped', 'cancelled')",
    )


def downgrade() -> None:
    op.drop_constraint("valid_workflow_step_status", "workflow_steps", type_="check")
    op.drop_column("workflow_steps", "error_message")
    op.drop_column("workflow_steps", "error_code")
    op.drop_column("workflow_steps", "verification_notes_json")
    op.drop_column("workflow_steps", "verification_status")
    op.drop_column("workflow_steps", "duration_ms")
    op.drop_column("workflow_steps", "completed_at")
    op.drop_column("workflow_steps", "started_at")

    op.drop_constraint("valid_workflow_status", "workflow_runs", type_="check")
    op.create_check_constraint(
        "valid_workflow_status",
        "workflow_runs",
        "status IN ('planned', 'awaiting_approval', 'running', "
        "'completed', 'failed', 'cancelled', 'expired')",
    )
    op.drop_constraint("uq_workflow_runs_org_idempotency", "workflow_runs", type_="unique")
    op.drop_constraint("fk_workflow_runs_approved_by_profiles", "workflow_runs", type_="foreignkey")
    op.drop_column("workflow_runs", "approval_note")
    op.drop_column("workflow_runs", "approval_status")
    op.drop_column("workflow_runs", "approved_at")
    op.drop_column("workflow_runs", "approved_by")
    op.drop_column("workflow_runs", "results_json")
    op.drop_column("workflow_runs", "verification_status")
    op.drop_column("workflow_runs", "error_message")
    op.drop_column("workflow_runs", "error_code")
    op.drop_column("workflow_runs", "execution_duration_ms")
    op.drop_column("workflow_runs", "completed_at")
    op.drop_column("workflow_runs", "started_at")
    op.drop_column("workflow_runs", "idempotency_key")
    op.drop_column("workflow_runs", "execution_attempt_id")
    op.drop_column("workflow_runs", "expires_at")
    op.drop_column("workflow_runs", "plan_digest")

    op.drop_constraint("uq_reports_org_idempotency", "reports", type_="unique")
    op.drop_column("reports", "idempotency_key")
    op.drop_column("reports", "workflow_run_id")
