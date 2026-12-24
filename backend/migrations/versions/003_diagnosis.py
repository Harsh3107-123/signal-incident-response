"""Save the diagnosis and cited passages with each incident."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "003"
down_revision = "002"


def upgrade():
    op.add_column("incidents", sa.Column("diagnosis", JSONB, nullable=True))


def downgrade():
    op.drop_column("incidents", "diagnosis")
