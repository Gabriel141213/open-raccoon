from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    Uuid,
)

metadata = MetaData()

tasks = Table(
    "tasks",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("number", Integer, Identity(), unique=True, nullable=False),
    Column("title", Text, nullable=False),
    Column("description", Text, nullable=False),
    Column("source", String(200), nullable=False),
    Column("source_ref", Text),
    Column("repository", String(300)),
    Column("status", String(20), nullable=False),
    Column("position", Float, nullable=False),
    Column("run_number", Integer),
    Column("run_phase", String(10)),
    Column("run_token", String(100)),
    Column("run_started_at", DateTime(timezone=True)),
    Column("run_last_report_at", DateTime(timezone=True)),
    Column("stuck_from", String(10)),
    Column("stuck_reason", Text),
    Column("result_summary", Text),
    Column("result_branch", Text),
    Column("result_links", JSON, nullable=False),
    Column("final_link", Text),
    Column("version", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Index("tasks_status", "status"),
    Index("tasks_source_ref", "source", "source_ref", unique=True, postgresql_where="source_ref IS NOT NULL"),
)

task_events = Table(
    "task_events",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("task_id", Uuid, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
    Column("kind", String(30), nullable=False),
    Column("actor", String(20), nullable=False),
    Column("text", Text, nullable=False),
    Column("at", DateTime(timezone=True), nullable=False),
    Index("task_events_task", "task_id", "id"),
)

sources = Table(
    "sources",
    metadata,
    Column("name", String(200), primary_key=True),
    Column("approve_start", Boolean, nullable=False),
    Column("approve_finish", Boolean, nullable=False),
    Column("final_action", String(30), nullable=False),
)

agent_replies = Table(
    "agent_replies",
    metadata,
    Column("key", String(200), primary_key=True),
    Column("task_id", Uuid, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
    Column("reply", JSON, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)
