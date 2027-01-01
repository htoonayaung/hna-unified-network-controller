"""Explicit transaction boundary; only synthetic records.
Caller owns engine, authentication, external anchor custody. No automatic migration.
"""
from uuid import UUID
import sqlalchemy as sa
from ..domain import Snapshot,digest,utcnow
from ..collectors.contracts import Observation
from .schema import environment,snapshot,observation,audit_event
from .audit import Event,EventBody,Anchor,make_event,verify,ZERO

class IntegrityFailure(RuntimeError):
    pass

class PostgresFixtureRepository:
    def __init__(self,engine):
        if engine.dialect.name!="postgresql":
            raise ValueError("PostgreSQL required")
        self.engine=engine

    def _events(self,conn,scope):
        rows=conn.execute(sa.select(audit_event).where(audit_event.c.environment_id==scope)
                          .order_by(audit_event.c.sequence)).mappings()
        for row in rows:
            event=Event.model_validate(row["payload"])
            if (event.body.environment!=scope or event.body.sequence!=row["sequence"]
                or event.event_hash!=row["event_hash"]):
                raise IntegrityFailure("audit row mismatch")
            yield event

    def verify_checkpoint(self,scope:UUID,trusted:Anchor):
        if trusted.environment!=scope:
            return False
        try:
            with self.engine.connect() as conn:
                return verify(self._events(conn,scope),trusted)
        except (ValueError,IntegrityFailure):
            return False

    def _record(self,scope,record_id,record,actor,trusted,table,values,action):
        if record.environment!=scope or trusted.environment!=scope:
            raise IntegrityFailure("scope mismatch")
        with self.engine.begin() as conn:
            # Serialize all writers per environment across processes.
            mode=conn.execute(sa.select(environment.c.mode).where(environment.c.id==scope)
                              .with_for_update()).scalar_one_or_none()
            if mode!="synthetic":
                raise IntegrityFailure("synthetic environment not provisioned")
            if not verify(self._events(conn,scope),trusted):
                raise IntegrityFailure("trusted audit checkpoint mismatch")
            conn.execute(sa.insert(table).values(environment_id=scope,id=record_id,
                digest=digest(record),payload=record.model_dump(mode="json"),**values))
            body=EventBody(environment=scope,sequence=trusted.count+1,actor=actor,action=action,
                           outcome="OK",subject=record_id,subject_digest=digest(record),
                           observed_at=utcnow(),previous_hash=trusted.tail_hash)
            event=make_event(body)
            conn.execute(sa.insert(audit_event).values(environment_id=scope,sequence=body.sequence,
                         event_hash=event.event_hash,payload=event.model_dump(mode="json")))
        # A candidate, NOT a trusted anchor. Until separately checkpointed,
        # subsequent writes with the old checkpoint fail closed.
        return Anchor(environment=scope,count=body.sequence,tail_hash=event.event_hash)

    def record_snapshot(self,scope:UUID,value:Snapshot,actor:UUID,trusted:Anchor):
        if not isinstance(value,Snapshot) or value.provenance!="synthetic":
            raise ValueError("synthetic snapshot required")
        return self._record(scope,value.id,value,actor,trusted,snapshot,
                            {"observed_at":value.observed_at},"SNAPSHOT_RECORDED")

    def record_observation(self,scope:UUID,record_id:UUID,value:Observation,actor:UUID,trusted:Anchor):
        if not isinstance(value,Observation) or value.provenance!="synthetic":
            raise ValueError("synthetic observation required")
        return self._record(scope,record_id,value,actor,trusted,observation,
            {"device_id":value.device,"command":value.command,"observed_at":value.observed_at},"POLL_RECORDED")

    def get_snapshot(self,scope:UUID,record_id:UUID,trusted:Anchor):
        if trusted.environment!=scope:
            raise IntegrityFailure("scope mismatch")
        with self.engine.begin() as conn:
            mode=conn.execute(sa.select(environment.c.mode).where(environment.c.id==scope)
                              .with_for_update()).scalar_one_or_none()
            if mode!="synthetic":
                raise IntegrityFailure("synthetic environment not provisioned")
            events=list(self._events(conn,scope))
            if not verify(events,trusted):
                raise IntegrityFailure("trusted audit checkpoint mismatch")
            row=conn.execute(sa.select(snapshot).where(snapshot.c.environment_id==scope,
                             snapshot.c.id==record_id)).mappings().one_or_none()
            recorded=[e.body.subject_digest for e in events
                      if e.body.action=="SNAPSHOT_RECORDED" and e.body.subject==record_id]
            if row is None:
                if recorded:
                    raise IntegrityFailure("anchored snapshot missing")
                return None
            value=Snapshot.model_validate(row["payload"])
            if (value.environment!=scope or value.id!=record_id or digest(value)!=row["digest"]
                or value.observed_at!=row["observed_at"] or recorded!=[row["digest"]]):
                raise IntegrityFailure("snapshot integrity mismatch")
            return value
