import os
from sqlalchemy import Column, MetaData, String, Table, create_engine

DATABASE_URL = os.environ.get("AGENTLOCK_DATABASE_URL", "sqlite:///agentlock.db")
engine = create_engine(DATABASE_URL)
metadata = MetaData()
agents = Table("agents", metadata,
               Column("id", String(24), primary_key=True),
               Column("name", String(80), nullable=False))

from sqlalchemy import BigInteger, ForeignKey, JSON, text

SCHEMA = "004_comparison"
calls = Table("gateway_calls", metadata,
              Column("id", String(36), primary_key=True),
              Column("agent", String(24), nullable=False),
              Column("action", String(80), nullable=False),
              Column("resource", String(80), nullable=False),
              Column("decision", String(20), nullable=False),
              Column("reason", String(120), nullable=False),
              Column("created", BigInteger, nullable=False),
              Column("review", String(16)),
              Column("reviewed_at", BigInteger))
receipts = Table("tool_receipts", metadata,
                 Column("call_id", ForeignKey("gateway_calls.id"), primary_key=True),
                 Column("result", JSON, nullable=False))


def schema_ready(connection):
    return connection.execute(text("SELECT version_num FROM alembic_version")).scalars().all() == [SCHEMA]

from sqlalchemy import Float, Integer

runtime = Table("guardian_runtime", metadata,
    Column("id", String(24), primary_key=True),
    Column("status", String(16), nullable=False),
    Column("context", JSON, nullable=False),
    Column("checkpoint", JSON, nullable=False),
    Column("checkpoint_hash", String(64), nullable=False))
ledger = Table("guardian_ledger", metadata,
    Column("id", Integer, primary_key=True, autoincrement=False),
    Column("payload", JSON, nullable=False),
    Column("previous_hash", String(64), nullable=False),
    Column("hash", String(64), nullable=False))
ledger_head = Table("guardian_head", metadata,
    Column("id", Integer, primary_key=True),
    Column("sequence", Integer, nullable=False),
    Column("digest", String(64), nullable=False))
incidents = Table("guardian_incidents", metadata,
    Column("id", String(36), primary_key=True),
    Column("agent", String(24), nullable=False),
    Column("status", String(16), nullable=False),
    Column("at", BigInteger, nullable=False),
    Column("call_id", String(36), nullable=False),
    Column("severity", String(16), nullable=False),
    Column("category", String(48), nullable=False),
    Column("containment_ms", Float, nullable=False),
    Column("detail", String(250), nullable=False))
