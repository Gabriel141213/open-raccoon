"""Initial tables.

Revision ID: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    tz = sa.DateTime(timezone=True)
    op.create_table(
        "tasks",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("number", sa.Integer, sa.Identity(), unique=True, nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("source", sa.String(200), nullable=False),
        sa.Column("source_ref", sa.Text),
        sa.Column("repository", sa.String(300)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("position", sa.Float, nullable=False),
        sa.Column("run_number", sa.Integer),
        sa.Column("run_phase", sa.String(10)),
        sa.Column("run_token", sa.String(100)),
        sa.Column("run_started_at", tz),
        sa.Column("run_last_report_at", tz),
        sa.Column("stuck_from", sa.String(10)),
        sa.Column("stuck_reason", sa.Text),
        sa.Column("result_summary", sa.Text),
        sa.Column("result_branch", sa.Text),
        sa.Column("result_links", sa.JSON, nullable=False),
        sa.Column("final_link", sa.Text),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("created_at", tz, nullable=False),
        sa.Column("updated_at", tz, nullable=False),
    )
    op.create_index("tasks_status", "tasks", ["status"])
    op.create_index(
        "tasks_source_ref",
        "tasks",
        ["source", "source_ref"],
        unique=True,
        postgresql_where=sa.text("source_ref IS NOT NULL"),
    )
    op.create_table(
        "task_events",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("task_id", sa.Uuid, sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("actor", sa.String(20), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("at", tz, nullable=False),
    )
    op.create_index("task_events_task", "task_events", ["task_id", "id"])
    op.create_table(
        "sources",
        sa.Column("name", sa.String(200), primary_key=True),
        sa.Column("approve_start", sa.Boolean, nullable=False),
        sa.Column("approve_finish", sa.Boolean, nullable=False),
        sa.Column("final_action", sa.String(30), nullable=False),
    )
    op.create_table(
        "agent_replies",
        sa.Column("key", sa.String(200), primary_key=True),
        sa.Column("task_id", sa.Uuid, sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reply", sa.JSON, nullable=False),
        sa.Column("created_at", tz, nullable=False),
    )


def downgrade() -> None:
    for table in ["agent_replies", "sources", "task_events", "tasks"]:
        op.drop_table(table)
