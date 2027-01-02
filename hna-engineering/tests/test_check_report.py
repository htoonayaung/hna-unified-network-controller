import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_report", ROOT / "tools/check_report.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class ReportTests(unittest.TestCase):
    def setUp(self):
        self.r = json.loads((ROOT/"examples/sample-offline-report.json").read_text())

    def complete(self):
        r = copy.deepcopy(self.r)
        r["candidate_sha"] = "b"*40
        r["verdict"] = "PASS"
        for c in r["checks"]:
            c.update(status="PASS", command="test command", evidence="test log", exit_code=0)
        r["independent_review"] = {"status":"PASS","method":"executed","candidate_sha":r["candidate_sha"],"reviewer":"Nora","evidence":"independent test log"}
        return r

    def test_offline_example_consistent(self):
        self.assertEqual(mod.validate(self.r), [])

    def test_complete_example_consistent(self):
        self.assertEqual(mod.validate(self.complete()), [])

    def test_blocked_pass_rejected(self):
        self.r["verdict"] = "PASS"
        self.assertTrue(any("incomplete required" in e for e in mod.validate(self.r)))

    def test_wrong_review_sha(self):
        r = self.complete()
        r["independent_review"]["candidate_sha"] = "a"*40
        self.assertTrue(any("same SHA" in e for e in mod.validate(r)))

    def test_missing_evidence(self):
        r = self.complete()
        del r["checks"][0]["evidence"]
        self.assertTrue(any("evidence reference" in e for e in mod.validate(r)))

    def test_fixture_not_runtime(self):
        r = self.complete()
        r["checks"][1]["mode"] = "fixture"
        self.assertTrue(any("runtime PASS" in e for e in mod.validate(r)))

    def test_open_high(self):
        r = self.complete()
        r["findings"] = [{"severity":"HIGH","status":"OPEN","summary":"example bug"}]
        self.assertTrue(any("high/critical" in e for e in mod.validate(r)))

    def test_static_not_independent_execution(self):
        r = self.complete()
        r["independent_review"]["method"] = "static"
        self.assertTrue(any("independent executed" in e for e in mod.validate(r)))

    def test_actions_unknown(self):
        r = self.complete()
        r["actions"]["production_access"] = "UNKNOWN"
        self.assertTrue(any("guarded actions" in e for e in mod.validate(r)))

    def test_duplicate_check(self):
        self.r["checks"].append(copy.deepcopy(self.r["checks"][0]))
        self.assertTrue(any("duplicate id" in e for e in mod.validate(self.r)))

    def test_failed_exit_code(self):
        self.r["checks"][0]["exit_code"] = 1
        self.assertTrue(any("exit_code 0" in e for e in mod.validate(self.r)))

    def test_invalid_report(self):
        self.assertTrue(mod.validate([]))

    # Nora findings: false PASS via flag flips / ignored checks must be rejected.
    def test_pass_live_flag_false_rejected(self):
        r = self.complete()
        r["live_required"] = False
        for c in r["checks"]:
            c["mode"] = "fixture"
        self.assertTrue(any("live_required=false" in e for e in mod.validate(r)))

    def test_pass_independent_flag_false_rejected(self):
        r = self.complete()
        r["independent_required"] = False
        r["independent_review"] = {"status":"NOT_RUN","reason":"not done"}
        self.assertTrue(any("independent_required=false" in e for e in mod.validate(r)))

    def test_pass_optional_fail_check_rejected(self):
        r = self.complete()
        r["checks"].append({"id":"OPT-1","required":False,"mode":"fixture","status":"FAIL",
                            "command":"test command","exit_code":1,"evidence":"test log"})
        self.assertTrue(any("required or not" in e for e in mod.validate(r)))

    def test_pass_placeholder_sha_rejected(self):
        r = self.complete()
        r["candidate_sha"] = "0"*40
        r["independent_review"]["candidate_sha"] = "0"*40
        self.assertTrue(any("placeholder candidate_sha" in e for e in mod.validate(r)))

    def test_pass_placeholder_evidence_rejected(self):
        r = self.complete()
        r["checks"][0]["evidence"] = "example log (not actual evidence)"
        self.assertTrue(any("placeholder evidence" in e for e in mod.validate(r)))

    def test_fail_exit_code_zero_inconsistent(self):
        r = self.complete()
        r["verdict"] = "FAIL"
        r["checks"][0].update(status="FAIL", exit_code=0)
        self.assertTrue(any("FAIL inconsistent with exit_code 0" in e for e in mod.validate(r)))

    def test_fail_verdict_without_fail_rejected(self):
        r = self.complete()
        r["verdict"] = "FAIL"
        self.assertTrue(any("FAIL verdict inconsistent" in e for e in mod.validate(r)))

    # Nora finding: self-review must be rejected, including aliases/author fields.
    def test_self_review_rejected(self):
        r = self.complete()
        r["independent_review"]["reviewer"] = "Luna"
        self.assertTrue(any("self-review forbidden" in e for e in mod.validate(r)))

    def test_self_review_alias_rejected(self):
        r = self.complete()
        r["independent_review"]["reviewer"] = "Muse-01"
        self.assertTrue(any("self-review forbidden" in e for e in mod.validate(r)))

    def test_self_review_author_field_rejected(self):
        r = self.complete()
        r["role"] = "Muse01"
        r["author"] = "Nora"
        self.assertTrue(any("self-review forbidden" in e for e in mod.validate(r)))

    def test_self_review_rejected_even_when_not_pass(self):
        r = copy.deepcopy(self.r)
        r["independent_review"] = {"status":"BLOCKED","reason":"waiting","reviewer":"luna"}
        self.assertTrue(any("self-review forbidden" in e for e in mod.validate(r)))

if __name__ == "__main__":
    unittest.main()
