"""Offline immutable plan and approval guards; no execute function or job queue."""
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from typing import Literal
from hashlib import sha256
from .domain import Immutable, Request, Result, Snapshot, DomainError, digest, validate_snapshot, fresh

class Actor(Immutable):
    id: UUID
    environment: UUID
    role: Literal["requester","approver"]

class Plan(Immutable):
    id: UUID
    environment: UUID
    requester: UUID
    snapshot_digest: str
    request: Request
    result: Result
    fingerprint: str
    expires_at: datetime
    mode: Literal["OFFLINE_ONLY"] = "OFFLINE_ONLY"

class Backup(Immutable):
    environment: UUID
    headend: UUID
    fingerprint: str
    data: bytes
    checksum: str
    restore_verified: bool
    observed_at: datetime
    mode: Literal["SYNTHETIC"] = "SYNTHETIC"

class Approval(Immutable):
    plan_id: UUID
    plan_digest: str
    approved_by: UUID
    outcome: Literal["MOCK_APPROVED"] = "MOCK_APPROVED"

def create_plan(actor, snapshot, request, result, fingerprint, now):
    if actor.role != "requester" or actor.environment != snapshot.environment:
        raise DomainError("FORBIDDEN","requester scope or role invalid",403)
    validate_snapshot(snapshot,request,now)
    return Plan(id=uuid4(),environment=actor.environment,requester=actor.id,
                snapshot_digest=digest(snapshot),request=request,result=result,
                fingerprint=fingerprint,expires_at=now+timedelta(seconds=120))

def approve(*, actor, plan, expected_digest, snapshot, fingerprint, backup, recompute, now):
    if actor.role != "approver" or actor.id==plan.requester or actor.environment!=plan.environment:
        raise DomainError("FORBIDDEN","separate scoped approver required",403)
    if plan.result.status!="FEASIBLE" or plan.result.primary is None:
        raise DomainError("INFEASIBLE","plan is not feasible")
    if plan.request.backup_mode!="none" and plan.result.backup_status!="FEASIBLE":
        raise DomainError("BACKUP_PATH_UNAVAILABLE","requested alternate path unavailable")
    if (plan.expires_at<=now or expected_digest!=digest(plan) or
        plan.snapshot_digest!=digest(snapshot) or snapshot.environment!=plan.environment or
        fingerprint!=plan.fingerprint):
        raise DomainError("DRIFT","plan, snapshot or device evidence changed")
    validate_snapshot(snapshot,plan.request,now)
    if (backup is None or backup.environment!=plan.environment or backup.headend!=plan.request.src or
        not backup.data or not backup.restore_verified or backup.fingerprint!=fingerprint or
        sha256(backup.data).hexdigest()!=backup.checksum or not fresh(backup.observed_at,now)):
        raise DomainError("BACKUP_INVALID","verified scoped synthetic backup required")
    if recompute(snapshot,plan.request,now)!=plan.result:
        raise DomainError("DRIFT","path result changed")
    return Approval(plan_id=plan.id,plan_digest=digest(plan),approved_by=actor.id)
