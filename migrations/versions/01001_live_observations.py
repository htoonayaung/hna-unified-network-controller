"""HNA-010 persisted validated live observations."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
revision = "01001"
down_revision = "004d01"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("hna_live_observation",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False, unique=True),
        sa.Column("digest", sa.String(64), nullable=False, unique=True),
        sa.Column("provenance", sa.String(16), nullable=False),
        sa.Column("healthy", sa.Boolean, nullable=False),
        sa.Column("payload", pg.JSONB, nullable=False),
        sa.Column("normalized", pg.JSONB, nullable=False),
        sa.CheckConstraint("provenance = 'live'", name="ck_hna_live_obs_provenance"))
    op.create_index("ix_hna_live_obs_collected", "hna_live_observation", ["collected_at"])

def downgrade():
    op.drop_index("ix_hna_live_obs_collected", table_name="hna_live_observation")
    op.drop_table("hna_live_observation")
