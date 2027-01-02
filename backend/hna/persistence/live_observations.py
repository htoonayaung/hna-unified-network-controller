"""HNA-010 persisted validated live observations (PostgreSQL; SQLite in tests).

Reuses existing schema/migration chain (new table via migration 01001,
down_revision 004d01). Only observation_contract-validated live snapshots
are stored; provenance is never upgraded. Latest state recomputes
LIVE/STALE from collected_at at read time, so poll interruption shows
STALE and recovery (a newer snapshot) shows LIVE again.
"""
import hashlib, json
from datetime import datetime, timezone
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from ..observation_contract import validate_snapshot, ContractError
from ..live_state import live_state_from_snapshot
from ..trust_gate import validate_ted_sources

metadata = sa.MetaData()
live_observation = sa.Table(
    "hna_live_observation", metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False, unique=True),
    sa.Column("digest", sa.String(64), nullable=False, unique=True),
    sa.Column("provenance", sa.String(16), nullable=False),
    sa.Column("healthy", sa.Boolean, nullable=False),
    sa.Column("payload", JSONB().with_variant(sa.JSON, "sqlite"), nullable=False),
    sa.Column("normalized", JSONB().with_variant(sa.JSON, "sqlite"), nullable=False),
    sa.CheckConstraint("provenance = 'live'", name="ck_hna_live_obs_provenance"),
)
sa.Index("ix_hna_live_obs_collected", live_observation.c.collected_at)


def _digest(snap):
    return hashlib.sha256(json.dumps(snap, sort_keys=True).encode()).hexdigest()


class LiveObservationStore:
    def __init__(self, engine):
        self.engine = engine

    @classmethod
    def from_url(cls, url):
        return cls(sa.create_engine(url))

    def create_all(self):
        metadata.create_all(self.engine)

    def ingest(self, snap, *, now=None):
        """Validate then persist. Returns (inserted: bool, normalized)."""
        normalized = validate_snapshot(snap, now=now)  # raises ContractError
        collected = datetime.fromisoformat(
            str(snap["collected_at"]).replace("Z", "+00:00"))
        if collected.tzinfo is None:
            collected = collected.replace(tzinfo=timezone.utc)
        if normalized["mode"] in ("LIVE", "STALE"):
            sources = {d["id"]: d["sections"].get("ted", {}).get("data") for d in snap["devices"]}
            if len(sources) != 10 or any(not isinstance(ted, dict) for ted in sources.values()):
                raise ContractError("missing normalized TED sources")
            report = validate_ted_sources(sources, now=collected, expected_nodes=10, expected_directed=36)
            if not report["cspf_ready"] or report["physical_link_count"] != 18:
                raise ContractError("TED validation failed")
        digest = _digest(snap)
        with self.engine.begin() as conn:
            exists = conn.execute(sa.select(live_observation.c.id).where(
                live_observation.c.digest == digest)).first()
            if exists:
                return False, normalized
            conn.execute(sa.insert(live_observation).values(
                collected_at=collected, digest=digest, provenance="live",
                healthy=True, payload=snap, normalized=normalized))
        return True, normalized

    def latest_snapshot(self):
        with self.engine.connect() as conn:
            row = conn.execute(sa.select(live_observation.c.payload)
                               .order_by(live_observation.c.collected_at.desc())
                               .limit(1)).first()
        return row[0] if row else None

    def latest_state(self, *, now=None, stale_after_s=180):
        snap = self.latest_snapshot()
        st = live_state_from_snapshot(snap, now=now, stale_after_s=stale_after_s)
        st["source"] = "persisted_observation" if snap else "none"
        return st

    def count(self):
        with self.engine.connect() as conn:
            return conn.execute(sa.select(sa.func.count())
                                .select_from(live_observation)).scalar_one()
