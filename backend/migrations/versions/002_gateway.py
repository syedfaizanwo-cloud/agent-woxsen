"""Decision journal and transactional mock tool receipts."""
from alembic import op
import sqlalchemy as sa

revision = "002_gateway"
down_revision = "001_agents"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("gateway_calls",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("agent", sa.String(24), nullable=False),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("resource", sa.String(80), nullable=False),
        sa.Column("decision", sa.String(20), nullable=False),
        sa.Column("reason", sa.String(120), nullable=False),
        sa.Column("created", sa.BigInteger(), nullable=False),
        sa.Column("review", sa.String(16)),
        sa.Column("reviewed_at", sa.BigInteger()))
    op.create_table("tool_receipts",
        sa.Column("call_id", sa.String(36), sa.ForeignKey("gateway_calls.id"), primary_key=True),
        sa.Column("result", sa.JSON(), nullable=False))


def downgrade():
    op.drop_table("tool_receipts")
    op.drop_table("gateway_calls")
