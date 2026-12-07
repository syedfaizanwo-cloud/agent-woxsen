from alembic import op
import sqlalchemy as sa

revision = "001_agents"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    agents = op.create_table("agents",
        sa.Column("id", sa.String(24), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False))
    op.bulk_insert(agents, [{"id": role, "name": role.title() + " Agent"}
                            for role in ("database", "email", "finance")])


def downgrade():
    op.drop_table("agents")
