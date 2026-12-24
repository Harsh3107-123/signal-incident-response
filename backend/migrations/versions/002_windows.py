"""Store minute summaries without retaining raw logs."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "002"
down_revision = "001"


def upgrade():
    op.add_column("incidents", sa.Column("windows", JSONB, nullable=True))


def downgrade():
    op.drop_column("incidents", "windows")
