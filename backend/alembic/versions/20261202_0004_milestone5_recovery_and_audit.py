"""milestone5_recovery_and_audit

Revision ID: 20261202_0004
Revises: 20261202_0003
Create Date: 2026-12-02 20:45:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261202_0004"
down_revision: str | None = "20261202_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Workflow runs: execution ownership, lease/heartbeat, recovery & observability
    op.add_column(
        "workflow_runs", sa.Column("execution_owner", sa.String(length=128), nullable=True)
    )
    op.add_column(
        "workflow_runs",
        sa.Column("execution_generation", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "workflow_runs", sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "workflow_runs", sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("workflow_runs", sa.Column("recovery_metadata_json", sa.JSON(), nullable=True))
    op.add_column("workflow_runs", sa.Column("observability_json", sa.JSON(), nullable=True))

    op.drop_constraint("valid_workflow_status", "workflow_runs", type_="check")
    op.create_check_constraint(
        "valid_workflow_status",
        "workflow_runs",
        "status IN ('planned', 'awaiting_approval', 'running', 'recovering', "
        "'interrupted', 'completed', 'partially_completed', 'failed', "
        "'cancelled', 'rejected', 'expired')",
    )

    # 2. Workflow steps: attempt count, parameter digest, recovery metadata, retrying status
    op.add_column(
        "workflow_steps",
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("workflow_steps", sa.Column("params_digest", sa.String(length=64), nullable=True))
    op.add_column("workflow_steps", sa.Column("recovery_metadata_json", sa.JSON(), nullable=True))

    op.drop_constraint("valid_workflow_step_status", "workflow_steps", type_="check")
    op.create_check_constraint(
        "valid_workflow_step_status",
        "workflow_steps",
        "status IN ('pending', 'running', 'retrying', 'succeeded', 'failed', 'skipped', 'cancelled')",
    )

    # 3. Audit logs: targeted index for per-workflow audit timeline queries
    op.create_index(
        "ix_audit_logs_org_resource_created",
        "audit_logs",
        ["organization_id", "resource_type", "resource_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_audit_logs_org_resource_created", table_name="audit_logs")

    op.drop_constraint("valid_workflow_step_status", "workflow_steps", type_="check")
    op.create_check_constraint(
        "valid_workflow_step_status",
        "workflow_steps",
        "status IN ('pending', 'running', 'succeeded', 'failed', 'skipped', 'cancelled')",
    )
    op.drop_column("workflow_steps", "recovery_metadata_json")
    op.drop_column("workflow_steps", "params_digest")
    op.drop_column("workflow_steps", "attempt_count")

    op.drop_constraint("valid_workflow_status", "workflow_runs", type_="check")
    op.create_check_constraint(
        "valid_workflow_status",
        "workflow_runs",
        "status IN ('planned', 'awaiting_approval', 'running', "
        "'completed', 'partially_completed', 'failed', 'cancelled', 'expired')",
    )
    op.drop_column("workflow_runs", "observability_json")
    op.drop_column("workflow_runs", "recovery_metadata_json")
    op.drop_column("workflow_runs", "last_heartbeat_at")
    op.drop_column("workflow_runs", "lease_expires_at")
    op.drop_column("workflow_runs", "execution_generation")
    op.drop_column("workflow_runs", "execution_owner")
