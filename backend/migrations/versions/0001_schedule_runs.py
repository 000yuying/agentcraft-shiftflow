from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("schedule_runs", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("status", sa.String(32), nullable=False, server_default="draft"))

def downgrade():
    op.drop_table("schedule_runs")
