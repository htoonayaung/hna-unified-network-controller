import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_report", ROOT / "tools/check_report.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def encode(m):
    raw = (json.dumps(m, indent=2) + "\n").encode()
    return raw, hashlib.sha256(raw).hexdigest()

class ReportTests(unittest.TestCase):
    def setUp(self):
        self.raw = (ROOT/"examples/sample-acceptance-manifest.json").read_bytes()
        self.digest = hashlib.sha256(self.raw).hexdigest()
        self.manifest = json.loads(self.raw)
        self.r = json.loads((ROOT/"examples/sample-offline-report.json").read_text())

    def validate(self, r):
        return mod.validate(r, self.raw, self.digest)

    def complete(self):
        r = copy.deepcopy(self.r)
        r["verdict"] = "PASS"
        for c in r["checks"]:
            c.update(status="PASS", command="illustrative test", evidence="illustrative log", exit_code=0)
            c.pop("reason", None)
        r["independent_review"] = {"status":"PASS","method":"executed","candidate_sha":r["candidate_sha"],"reviewer":"Nora","evidence":"illustrative independent log","command":"illustrative reproduction","exit_code":0}
        return r

    def test_offline_candidate_consistent(self):
        self.assertEqual(self.validate(self.r), [])

    def test_complete_demo_claim_consistent(self):
        self.assertEqual(self.validate(self.complete()), [])

    def test_required_flags_cannot_be_disabled(self):
        r = self.complete()
        r.update(live_required=False, independent_required=False)
        self.assertTrue(any("acceptance flags" in e for e in self.validate(r)))

    def test_report_required_false_rejected(self):
        r = self.complete()
        r["checks"][1].update(required=False, status="BLOCKED", reason="VM down")
        errors = self.validate(r)
        self.assertTrue(any("required flag" in e for e in errors))
        self.assertTrue(any("not all PASS" in e for e in errors))

    def test_blocked_pass_rejected(self):
        self.r["verdict"] = "PASS"
        self.assertTrue(any("not all PASS" in e for e in self.validate(self.r)))

    def test_live_checks_deleted(self):
        r = self.complete()
        r["checks"] = r["checks"][:1]
        self.assertEqual(sum("missing required check" in e for e in self.validate(r)),3)

    def test_missing_entire_check_list(self):
        r = self.complete()
        r["checks"] = []
        self.assertTrue(any("missing required check" in e for e in self.validate(r)))

    def test_wrong_review_sha(self):
        r = self.complete()
        r["independent_review"]["candidate_sha"] = "b"*40
        self.assertTrue(any("review candidate SHA mismatch" in e for e in self.validate(r)))

    def test_wrong_check_sha(self):
        r = self.complete()
        r["checks"][0]["candidate_sha"] = "b"*40
        self.assertTrue(any("check OFFLINE-REG candidate SHA mismatch" in e for e in self.validate(r)))

    def test_wrong_report_sha(self):
        r = self.complete()
        r["candidate_sha"] = "b"*40
        self.assertTrue(any("report candidate_sha differs" in e for e in self.validate(r)))

    def test_role_cannot_self_review(self):
        r = self.complete()
        r["independent_review"]["reviewer"] = "Luna"
        self.assertTrue(any("reviewer differs" in e for e in self.validate(r)))

    def test_missing_evidence(self):
        r = self.complete()
        del r["checks"][0]["evidence"]
        self.assertTrue(any("evidence reference" in e for e in self.validate(r)))

    def test_fixture_not_runtime(self):
        r = self.complete()
        r["checks"][1]["mode"] = "fixture"
        self.assertTrue(any("mode differs" in e for e in self.validate(r)))

    def test_environment_mismatch(self):
        r = self.complete()
        r["checks"][1]["environment"] = "demo-fixture"
        self.assertTrue(any("environment differs" in e for e in self.validate(r)))

    def test_profile_downgrade(self):
        r = self.complete()
        r["profile"] = "offline-qualification"
        self.assertTrue(any("profile differs" in e for e in self.validate(r)))

    def test_open_high(self):
        r = self.complete()
        r["findings"] = [{"severity":"HIGH","status":"OPEN","summary":"example bug"}]
        self.assertTrue(any("high/critical" in e for e in self.validate(r)))

    def test_resolved_finding_requires_evidence(self):
        r = self.complete()
        r["findings"] = [{"severity":"HIGH","status":"RESOLVED","summary":"example bug"}]
        self.assertTrue(any("resolved finding" in e for e in self.validate(r)))

    def test_static_not_independent_execution(self):
        r = self.complete()
        r["independent_review"]["method"] = "static"
        self.assertTrue(any("independent executed" in e for e in self.validate(r)))

    def test_independent_execution_requires_command(self):
        r = self.complete()
        del r["independent_review"]["command"]
        self.assertTrue(any("independent review requires" in e for e in self.validate(r)))

    def test_independent_failed_exit_code(self):
        r = self.complete()
        r["independent_review"]["exit_code"] = 1
        self.assertTrue(any("independent PASS requires exit_code" in e for e in self.validate(r)))

    def test_actions_unknown(self):
        r = self.complete()
        r["actions"]["production_access"] = "UNKNOWN"
        self.assertTrue(any("guarded actions" in e for e in self.validate(r)))

    def test_duplicate_check(self):
        self.r["checks"].append(copy.deepcopy(self.r["checks"][0]))
        self.assertTrue(any("duplicate id" in e for e in self.validate(self.r)))

    def test_extra_check(self):
        r = self.complete()
        c = copy.deepcopy(r["checks"][0]); c["id"] = "UNAPPROVED"
        r["checks"].append(c)
        self.assertTrue(any("unexpected check" in e for e in self.validate(r)))

    def test_failed_exit_code(self):
        self.r["checks"][0]["exit_code"] = 1
        self.assertTrue(any("exit_code 0" in e for e in self.validate(self.r)))

    def test_boolean_exit_is_not_integer(self):
        self.r["checks"][0]["exit_code"] = False
        self.assertTrue(any("integer exit_code" in e for e in self.validate(self.r)))

    def test_invalid_report(self):
        self.assertTrue(self.validate([]))

    def test_malformed_values_fail_without_crash(self):
        r = self.complete()
        r["checks"][0].update(id=[], mode=[] , status={})
        r["verdict"]={}
        self.assertTrue(self.validate(r))

    def test_no_manifest(self):
        self.assertTrue(mod.validate(self.complete()))

    def test_tampered_manifest_even_if_report_rehashed(self):
        m = copy.deepcopy(self.manifest)
        m["required_checks"] = m["required_checks"][:1]
        raw, digest = encode(m)
        r = self.complete()
        r["manifest_sha256"] = digest
        self.assertTrue(any("SHA256 does not match" in e for e in mod.validate(r, raw, self.digest)))

    def test_wrong_report_manifest_digest(self):
        r = self.complete()
        r["manifest_sha256"]="b"*64
        self.assertTrue(any("report manifest_sha256" in e for e in self.validate(r)))

    def test_live_manifest_cannot_omit_browser(self):
        m = copy.deepcopy(self.manifest)
        m["required_checks"] = [c for c in m["required_checks"] if c["mode"] != "browser"]
        raw,digest=encode(m)
        self.assertTrue(any("runtime AND browser" in e for e in mod.validate(self.complete(),raw,digest)))

    def test_live_manifest_cannot_omit_runtime(self):
        m = copy.deepcopy(self.manifest)
        m["required_checks"] = [c for c in m["required_checks"] if c["mode"] != "runtime"]
        raw,digest=encode(m)
        self.assertTrue(any("runtime AND browser" in e for e in mod.validate(self.complete(),raw,digest)))

    def test_manifest_self_reviewer(self):
        m=copy.deepcopy(self.manifest);m["independent_reviewer"]="luna"
        raw,digest=encode(m)
        self.assertTrue(any("must differ" in e for e in mod.validate(self.complete(),raw,digest)))

    def test_duplicate_manifest_json_key(self):
        raw=b'{"schema":"hna.acceptance/1.1","schema":"other"}'
        self.assertTrue(any("duplicate JSON key" in e for e in mod.validate(self.r,raw,hashlib.sha256(raw).hexdigest())))

    def test_duplicate_report_json_key(self):
        with self.assertRaisesRegex(ValueError,"duplicate JSON key"):
            mod.strict_json(b'{"verdict":"BLOCKED","verdict":"PASS"}')

    def test_nonfinite_json_rejected(self):
        with self.assertRaisesRegex(ValueError,"nonfinite"):
            mod.strict_json(b'{"x":NaN}')

    def test_offline_manifest_cannot_have_live_checks(self):
        m=copy.deepcopy(self.manifest);m["profile"]="offline-qualification"
        raw,digest=encode(m)
        self.assertTrue(any("offline profile cannot" in e for e in mod.validate(self.r,raw,digest)))

    def test_offline_profile_positive(self):
        m=copy.deepcopy(self.manifest);m["profile"]="offline-qualification"
        m["required_checks"]=m["required_checks"][:1]
        raw,digest=encode(m)
        r=self.complete();r["checks"]=r["checks"][:1];r["profile"]=m["profile"];r["manifest_sha256"]=digest
        self.assertEqual(mod.validate(r,raw,digest),[])

    def test_cli_demo_cannot_pass_release_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"report.json";f.write_text(json.dumps(self.complete()))
            cmd=[sys.executable,str(ROOT/"tools/check_report.py"),str(f),"--manifest",str(ROOT/"examples/sample-acceptance-manifest.json"),"--manifest-sha256",self.digest,"--require-pass"]
            out=subprocess.run(cmd,capture_output=True,text=True,check=False)
            self.assertEqual(out.returncode,2,out.stderr)
            self.assertEqual(json.loads(out.stdout)["gate"],"DEMO_ONLY")

    def test_demo_approval_ref_cannot_be_promoted(self):
        m=copy.deepcopy(self.manifest);m["example_only"]=False
        raw,digest=encode(m)
        self.assertTrue(any("demo approval reference" in e for e in mod.validate(self.r,raw,digest)))

    def test_cli_consistent_non_example_claim(self):
        # Synthetic unit test only: simulates an independently provided manifest pin.
        with tempfile.TemporaryDirectory() as tmp:
            m=copy.deepcopy(self.manifest);m["example_only"]=False; m["approval_ref"]="simulated test approval record"
            raw,digest=encode(m)
            mf=Path(tmp)/"manifest.json";mf.write_bytes(raw)
            r=self.complete();r["manifest_sha256"]=digest
            rf=Path(tmp)/"report.json";rf.write_text(json.dumps(r))
            cmd=[sys.executable,str(ROOT/"tools/check_report.py"),str(rf),"--manifest",str(mf),"--manifest-sha256",digest,"--require-pass"]
            out=subprocess.run(cmd,capture_output=True,text=True,check=False)
            self.assertEqual(out.returncode,0,out.stderr)
            self.assertEqual(json.loads(out.stdout)["gate"],"CONSISTENT_PASS_CLAIM")

    def test_cli_non_example_blocked_never_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            m=copy.deepcopy(self.manifest);m["example_only"]=False; m["approval_ref"]="simulated test approval record"
            raw,digest=encode(m)
            mf=Path(tmp)/"manifest.json";mf.write_bytes(raw)
            r=copy.deepcopy(self.r);r["manifest_sha256"]=digest
            rf=Path(tmp)/"report.json";rf.write_text(json.dumps(r))
            cmd=[sys.executable,str(ROOT/"tools/check_report.py"),str(rf),"--manifest",str(mf),"--manifest-sha256",digest,"--require-pass"]
            out=subprocess.run(cmd,capture_output=True,text=True,check=False)
            self.assertEqual(out.returncode,2,out.stderr)
            self.assertEqual(json.loads(out.stdout)["gate"],"NOT_PASSED")

if __name__ == "__main__":
    unittest.main()
