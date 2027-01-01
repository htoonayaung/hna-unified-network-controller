"""Synthetic checkpoint tables. Draft initial revision: reconcile head before merge."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
revision="004d01"
down_revision=None
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("hna_environment",
        sa.Column("id",pg.UUID(as_uuid=True),primary_key=True),
        sa.Column("mode",sa.String(16),nullable=False),
        sa.CheckConstraint("mode = 'synthetic'",name="ck_hna_environment_synthetic"))
    op.create_table("hna_snapshot",
        sa.Column("environment_id",pg.UUID(as_uuid=True),sa.ForeignKey("hna_environment.id"),primary_key=True),
        sa.Column("id",pg.UUID(as_uuid=True),primary_key=True),
        sa.Column("observed_at",sa.DateTime(timezone=True),nullable=False),
        sa.Column("digest",sa.String(64),nullable=False),
        sa.Column("payload",pg.JSONB,nullable=False))
    op.create_table("hna_observation",
        sa.Column("environment_id",pg.UUID(as_uuid=True),sa.ForeignKey("hna_environment.id"),primary_key=True),
        sa.Column("id",pg.UUID(as_uuid=True),primary_key=True),
        sa.Column("device_id",pg.UUID(as_uuid=True),nullable=False),
        sa.Column("command",sa.String(32),nullable=False),
        sa.Column("observed_at",sa.DateTime(timezone=True),nullable=False),
        sa.Column("digest",sa.String(64),nullable=False),
        sa.Column("payload",pg.JSONB,nullable=False))
    op.create_index("ix_hna_observation_scope_device_time","hna_observation",
                    ["environment_id","device_id","observed_at"])
    op.create_table("hna_audit_event",
        sa.Column("environment_id",pg.UUID(as_uuid=True),sa.ForeignKey("hna_environment.id"),primary_key=True),
        sa.Column("sequence",sa.BigInteger,primary_key=True,autoincrement=False),
        sa.Column("event_hash",sa.String(64),nullable=False),
        sa.Column("payload",pg.JSONB,nullable=False),
        sa.CheckConstraint("sequence > 0",name="ck_hna_audit_sequence_positive"))

def downgrade():
    # Destructive by design: do not run outside approved disposable DB.
    op.drop_table("hna_audit_event")
    op.drop_index("ix_hna_observation_scope_device_time",table_name="hna_observation")
    op.drop_table("hna_observation")
    op.drop_table("hna_snapshot")
    op.drop_table("hna_environment")
