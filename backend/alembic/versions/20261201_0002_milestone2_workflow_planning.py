"""Add Milestone 2 workflow planning metadata columns

Revision ID: 20261201_0002
Revises: 20261201_0001
Create Date: 2026-12-01 21:40:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261201_0002"
down_revision: str | Sequence[str] | None = "20261201_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "workflow_runs",
        sa.Column("plan_version", sa.String(length=20), nullable=False, server_default="1.0"),
    )
    op.add_column(
        "workflow_runs",
        sa.Column("risk_level", sa.String(length=20), nullable=False, server_default="low"),
    )
    op.add_column(
        "workflow_runs",
        sa.Column("action_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "workflow_runs",
        sa.Column("planning_latency_ms", sa.Integer(), nullable=True),
    )
    op.add_column(
        "workflow_runs",
        sa.Column("provider_model", sa.String(length=80), nullable=True),
    )
    op.add_column(
        "workflow_runs",
        sa.Column("token_usage_json", sa.JSON(), nullable=True),
    )

    op.create_index(
        "ix_workflow_runs_org_status_created",
        "workflow_runs",
        ["organization_id", "status", "created_at"],
    )

    # Update workflow status check constraint to include 'expired'
    with op.batch_alter_table("workflow_runs") as batch_op:
        batch_op.drop_constraint("valid_workflow_status", type_="check")
        batch_op.create_check_constraint(
            "valid_workflow_status",
            "status IN ('planned', 'awaiting_approval', 'running', "
            "'completed', 'failed', 'cancelled', 'expired')",
        )

    op.add_column(
        "workflow_steps",
        sa.Column("step_key", sa.String(length=64), nullable=False, server_default="step_0"),
    )
    op.add_column(
        "workflow_steps",
        sa.Column("risk_level", sa.String(length=20), nullable=False, server_default="low"),
    )
    op.add_column(
        "workflow_steps",
        sa.Column("depends_on_json", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("workflow_steps", "depends_on_json")
    op.drop_column("workflow_steps", "risk_level")
    op.drop_column("workflow_steps", "step_key")

    with op.batch_alter_table("workflow_runs") as batch_op:
        batch_op.drop_constraint("valid_workflow_status", type_="check")
        batch_op.create_check_constraint(
            "valid_workflow_status",
            "status IN ('planned', 'awaiting_approval', 'running', "
            "'completed', 'failed', 'cancelled')",
        )

    op.drop_index("ix_workflow_runs_org_status_created", table_name="workflow_runs")
    op.drop_column("workflow_runs", "token_usage_json")
    op.drop_column("workflow_runs", "provider_model")
    op.drop_column("workflow_runs", "planning_latency_ms")
    op.drop_column("workflow_runs", "action_count")
    op.drop_column("workflow_runs", "risk_level")
    op.drop_column("workflow_runs", "plan_version")
