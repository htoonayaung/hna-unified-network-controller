"""Offline consistency validator. Does not verify evidence, trust or permissions."""
import argparse
import json
import re
import sys
from pathlib import Path

STATUSES = {"PASS", "FAIL", "BLOCKED", "NOT_RUN"}
VERDICTS = STATUSES | {"OFFLINE_CANDIDATE"}
MODES = {"static", "fixture", "runtime", "browser"}
SHA = re.compile(r"^[0-9a-f]{40}$")

def nonempty(value):
    return isinstance(value, str) and bool(value.strip())

def validate(report):
    if not isinstance(report, dict):
        return ["report must be a JSON object"]
    errors = []
    for k in ("batch", "role", "qualification", "environment"):
        if not nonempty(report.get(k)):
            errors.append(f"missing/invalid {k}")
    head = report.get("candidate_sha")
    if not isinstance(head, str) or not SHA.fullmatch(head):
        errors.append("candidate_sha must be a full 40-character Git SHA")
    verdict = report.get("verdict")
    if not isinstance(verdict, str) or verdict not in VERDICTS:
        errors.append("invalid verdict")
    checks = report.get("checks")
    if not isinstance(checks, list) or not checks:
        return errors + ["checks must be a nonempty list"]
    ids = set()
    required = []
    for i, c in enumerate(checks):
        if not isinstance(c, dict):
            errors.append(f"check {i} must be an object")
            continue
        cid = c.get("id")
        if not nonempty(cid) or cid in ids:
            errors.append(f"check {i} missing/duplicate id")
        else:
            ids.add(cid)
        if type(c.get("required")) is not bool:
            errors.append(f"check {i} required must be boolean")
        if c.get("required") is True:
            required.append(c)
        status = c.get("status")
        mode = c.get("mode")
        if not isinstance(status, str) or status not in STATUSES:
            errors.append(f"check {i} invalid status")
        if not isinstance(mode, str) or mode not in MODES:
            errors.append(f"check {i} invalid mode")
        if status in ("PASS", "FAIL"):
            if not nonempty(c.get("evidence")):
                errors.append(f"check {i} executed status requires evidence reference")
            if mode != "static":
                if not nonempty(c.get("command")):
                    errors.append(f"check {i} executed status requires command")
                code = c.get("exit_code")
                if type(code) is not int:
                    errors.append(f"check {i} executed status requires integer exit_code")
                elif status == "PASS" and code != 0:
                    errors.append(f"check {i} PASS requires exit_code 0")
        elif status in ("BLOCKED", "NOT_RUN") and not nonempty(c.get("reason")):
            errors.append(f"check {i} needs blocker/not-run reason")
    if not required:
        errors.append("at least one required check expected")
    live = report.get("live_required")
    independent = report.get("independent_required")
    if type(live) is not bool or type(independent) is not bool:
        errors.append("live_required and independent_required must be boolean")
    review = report.get("independent_review")
    if not isinstance(review, dict):
        errors.append("independent_review object required")
        review = {}
    rs = review.get("status")
    if not isinstance(rs, str) or rs not in STATUSES:
        errors.append("invalid independent review status")
    if rs == "PASS":
        if review.get("candidate_sha") != head or not nonempty(review.get("reviewer")) or not nonempty(review.get("evidence")):
            errors.append("independent PASS requires same SHA, reviewer and evidence reference")
        if review.get("method") not in ("static", "executed"):
            errors.append("independent PASS method must be static or executed")
    elif rs in ("BLOCKED", "NOT_RUN") and not nonempty(review.get("reason")):
        errors.append("independent review blocker/not-run reason required")
    findings = report.get("findings")
    if not isinstance(findings, list):
        errors.append("findings list required")
        findings = []
    for i, f in enumerate(findings):
        if not isinstance(f, dict) or f.get("severity") not in ("CRITICAL","HIGH","MEDIUM","LOW") or f.get("status") not in ("OPEN","RESOLVED") or not nonempty(f.get("summary")):
            errors.append(f"finding {i} invalid")
    actions = report.get("actions")
    if not isinstance(actions, dict):
        errors.append("actions object required")
        actions = {}
    for name in ("production_access", "router_config_changes", "merge", "deploy", "live_cspf_activation"):
        if actions.get(name) not in ("NO","YES","UNKNOWN"):
            errors.append(f"actions.{name} must be NO, YES or UNKNOWN")
    if verdict == "PASS":
        if any(c.get("status") != "PASS" for c in required):
            errors.append("PASS forbidden with incomplete required checks")
        if live is True and not any(c.get("mode") == "runtime" and c.get("status") == "PASS" for c in required):
            errors.append("live PASS requires a required runtime PASS")
        if independent is True and (rs != "PASS" or review.get("method") != "executed"):
            errors.append("PASS requires independent executed review")
        if any(isinstance(f, dict) and f.get("severity") in ("HIGH","CRITICAL") and f.get("status") != "RESOLVED" for f in findings):
            errors.append("PASS forbidden with unresolved high/critical findings")
        if any(actions.get(name) != "NO" for name in ("production_access", "router_config_changes", "merge", "deploy", "live_cspf_activation")):
            errors.append("read-only qualification PASS requires all guarded actions NO; a separate approval workflow is needed for writes")
    return errors

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("report", type=Path)
    args = p.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        errors = validate(report)
    except (OSError, UnicodeError, ValueError) as exc:
        errors = [f"cannot read report: {exc}"]
    if errors:
        print(json.dumps({"structure": "INVALID", "errors": errors}, indent=2))
        return 1
    print(json.dumps({"structure": "VALID", "declared_verdict": report["verdict"],
                      "notice": "Consistency only; evidence not verified. Not release approval."}, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
