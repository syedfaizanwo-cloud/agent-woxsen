"""Persistent guardian state and journal."""
import hashlib
import json

from alembic import op
import sqlalchemy as sa

revision = "003_guardian"
down_revision = "002_gateway"
branch_labels = None
depends_on = None


def upgrade():
    runtime = op.create_table("guardian_runtime",
        sa.Column("id", sa.String(24), primary_key=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("context", sa.JSON(), nullable=False),
        sa.Column("checkpoint", sa.JSON(), nullable=False),
        sa.Column("checkpoint_hash", sa.String(64), nullable=False))
    op.create_table("guardian_ledger",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("previous_hash", sa.String(64), nullable=False),
        sa.Column("hash", sa.String(64), nullable=False))
    head = op.create_table("guardian_head",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False))
    op.create_table("guardian_incidents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("agent", sa.String(24), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("at", sa.BigInteger(), nullable=False),
        sa.Column("call_id", sa.String(36), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("category", sa.String(48), nullable=False),
        sa.Column("containment_ms", sa.Float(), nullable=False),
        sa.Column("detail", sa.String(250), nullable=False))
    conn = op.get_bind()
    conn.execute(head.insert().values(id=1, sequence=0, digest="0"*64))
    initial = {"completed_calls": 0, "last_action": None, "last_resource": None}
    for agent in ("email", "finance", "database"):
        material = json.dumps([agent, initial], sort_keys=True, separators=(",", ":")).encode()
        conn.execute(runtime.insert().values(id=agent, status="active", context=initial,
                     checkpoint=initial, checkpoint_hash=hashlib.sha256(material).hexdigest()))


    # Bind pre-upgrade history to this journal from migration time onwards.
    from database import calls, receipts
    from sqlalchemy import select
    from guardian import attest
    query = select(calls, receipts.c.result).outerjoin(receipts, receipts.c.call_id == calls.c.id)
    for row in conn.execute(query).mappings():
        attest(conn, dict(row))


def downgrade():
    for name in ("guardian_incidents", "guardian_head", "guardian_ledger", "guardian_runtime"):
        op.drop_table(name)
