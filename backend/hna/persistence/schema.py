"""PostgreSQL-only, additive synthetic checkpoint schema; no auto-create."""
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

metadata=sa.MetaData()
environment=sa.Table("hna_environment",metadata,
    sa.Column("id",UUID(as_uuid=True),primary_key=True),
    sa.Column("mode",sa.String(16),nullable=False),
    sa.CheckConstraint("mode = 'synthetic'",name="ck_hna_environment_synthetic"))
snapshot=sa.Table("hna_snapshot",metadata,
    sa.Column("environment_id",UUID(as_uuid=True),sa.ForeignKey("hna_environment.id"),primary_key=True),
    sa.Column("id",UUID(as_uuid=True),primary_key=True),
    sa.Column("observed_at",sa.DateTime(timezone=True),nullable=False),
    sa.Column("digest",sa.String(64),nullable=False),
    sa.Column("payload",JSONB,nullable=False))
observation=sa.Table("hna_observation",metadata,
    sa.Column("environment_id",UUID(as_uuid=True),sa.ForeignKey("hna_environment.id"),primary_key=True),
    sa.Column("id",UUID(as_uuid=True),primary_key=True),
    sa.Column("device_id",UUID(as_uuid=True),nullable=False),
    sa.Column("command",sa.String(32),nullable=False),
    sa.Column("observed_at",sa.DateTime(timezone=True),nullable=False),
    sa.Column("digest",sa.String(64),nullable=False),
    sa.Column("payload",JSONB,nullable=False))
sa.Index("ix_hna_observation_scope_device_time",observation.c.environment_id,observation.c.device_id,observation.c.observed_at)
audit_event=sa.Table("hna_audit_event",metadata,
    sa.Column("environment_id",UUID(as_uuid=True),sa.ForeignKey("hna_environment.id"),primary_key=True),
    sa.Column("sequence",sa.BigInteger,primary_key=True,autoincrement=False),
    sa.Column("event_hash",sa.String(64),nullable=False),
    sa.Column("payload",JSONB,nullable=False),
    sa.CheckConstraint("sequence > 0",name="ck_hna_audit_sequence_positive"))
