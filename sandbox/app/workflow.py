import hashlib, json, time
class AuditLog:
    def __init__(self): self.events=[]; self._prev="GENESIS"
    def add(self,actor,action,detail):
        e={"ts":time.time(),"actor":actor,"action":action,"detail":detail,"prev_hash":self._prev}
        e["hash"]=hashlib.sha256(json.dumps(e,sort_keys=True).encode()).hexdigest()
        self._prev=e["hash"]; self.events.append(e); return e
    def verify(self):
        prev="GENESIS"
        for e in self.events:
            if e["prev_hash"]!=prev: return False
            h=hashlib.sha256(json.dumps({k:v for k,v in e.items() if k!="hash"},sort_keys=True).encode()).hexdigest()
            if h!=e["hash"]: return False
            prev=e["hash"]
        return True
class ChangePlan:
    STATES=["DRAFT","PLAN_VALIDATED","BACKUP_OK","APPROVED","EXECUTING","VERIFYING","SUCCEEDED","RECOVERY_REQUIRED","ROLLED_BACK"]
    def __init__(self,plan,config_fingerprint,ttl=900):
        self.plan=plan; self.fingerprint=config_fingerprint; self.state="DRAFT"
        self.created=time.time(); self.expires=self.created+ttl
        self.hash=hashlib.sha256(json.dumps({"plan":plan,"fp":config_fingerprint},sort_keys=True).encode()).hexdigest()
        self.approved_hash=None
    def approve(self,approver,plan_hash):
        if time.time()>self.expires: raise ValueError("approval expired")
        if plan_hash!=self.hash: raise ValueError("plan hash mismatch")
        self.approved_hash=plan_hash; self.state="APPROVED"; return True
    def validate_before_execute(self,current_fingerprint):
        if self.state!="APPROVED": raise ValueError("not approved")
        if time.time()>self.expires: raise ValueError("approval expired")
        if current_fingerprint!=self.fingerprint: raise ValueError("config fingerprint changed — re-plan required")
        return True
