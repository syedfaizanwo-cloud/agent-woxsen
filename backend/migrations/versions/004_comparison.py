from alembic import op
import sqlalchemy as sa

revision="004_comparison"
down_revision="003_guardian"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("comparison_runs",sa.Column("id",sa.String(36),primary_key=True),
                    sa.Column("doc",sa.JSON(),nullable=False),sa.Column("checksum",sa.String(64),nullable=False))
    table=op.create_table("comparison_pointer",sa.Column("slot",sa.Integer(),primary_key=True),
                          sa.Column("active",sa.String(36)))
    op.bulk_insert(table,[{"slot":1,"active":None}])

def downgrade():
    op.drop_table("comparison_pointer")
    op.drop_table("comparison_runs")
