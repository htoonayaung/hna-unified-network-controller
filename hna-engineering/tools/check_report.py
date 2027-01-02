"""HNA 1.1: compare a report with a separately pinned acceptance manifest.

An internally consistent claim is NOT proof of execution or release approval.
Use only a digest received independently from the lead/owner, not the reporter.
"""
import argparse
import hashlib
import hmac
import json
import re
import sys
from pathlib import Path

STATUSES = {"PASS", "FAIL", "BLOCKED", "NOT_RUN"}
VERDICTS = STATUSES | {"OFFLINE_CANDIDATE"}
MODES = {"static", "fixture", "runtime", "browser"}
PROFILES = {"offline-qualification", "hna-live-qualification"}
SHA = re.compile(r"^[0-9a-f]{40}$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")
ACTIONS = ("production_access", "router_config_changes", "merge", "deploy", "live_cspf_activation")

def nonempty(v):
    return isinstance(v, str) and bool(v.strip())

def member(v, choices):
    return isinstance(v, str) and v in choices

def full_sha(v):
    return isinstance(v, str) and SHA.fullmatch(v) is not None and v != "0"*40

def strict_json(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k}")
            out[k] = v
        return out
    def reject_constant(v):
        raise ValueError(f"nonfinite JSON constant: {v}")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=reject_constant)

def read_manifest(raw, expected_digest):
    if not isinstance(raw, bytes) or not isinstance(expected_digest, str) or not DIGEST.fullmatch(expected_digest):
        raise ValueError("separately supplied lowercase SHA256 manifest digest required")
    actual = hashlib.sha256(raw).hexdigest()
    if not hmac.compare_digest(actual, expected_digest):
        raise ValueError("manifest SHA256 does not match approved digest")
    manifest = strict_json(raw)
    errors = validate_manifest(manifest)
    if errors:
        raise ValueError("; ".join(errors))
    return manifest

def validate_manifest(m):
    if not isinstance(m, dict):
        return ["manifest must be a JSON object"]
    errors = []
    if m.get("schema") != "hna.acceptance/1.1":
        errors.append("invalid manifest schema")
    for k in ("manifest_id", "batch", "qualification", "approval_ref", "reporter", "independent_reviewer"):
        if not nonempty(m.get(k)):
            errors.append(f"manifest invalid {k}")
    if not member(m.get("profile"), PROFILES):
        errors.append("manifest invalid profile")
    if type(m.get("example_only")) is not bool:
        errors.append("manifest example_only must be boolean")
    if m.get("example_only") is False and nonempty(m.get("approval_ref")) and m["approval_ref"].strip().upper().startswith("DEMO"):
        errors.append("demo approval reference cannot be used for a non-example manifest")
    if not full_sha(m.get("candidate_sha")):
        errors.append("manifest needs full nonzero lowercase candidate SHA")
    if nonempty(m.get("reporter")) and nonempty(m.get("independent_reviewer")) and m["reporter"].strip().casefold() == m["independent_reviewer"].strip().casefold():
        errors.append("reporter and independent reviewer must differ")
    checks = m.get("required_checks")
    if not isinstance(checks, list) or not checks:
        return errors + ["manifest needs nonempty required_checks"]
    ids, modes = set(), set()
    for i, c in enumerate(checks):
        if not isinstance(c, dict):
            errors.append(f"manifest check {i} invalid")
            continue
        cid = c.get("id")
        if not nonempty(cid) or cid in ids:
            errors.append(f"manifest check {i} missing/duplicate id")
        else:
            ids.add(cid)
        mode = c.get("mode")
        if not member(mode, MODES):
            errors.append(f"manifest check {i} invalid mode")
        else:
            modes.add(mode)
        for k in ("criterion", "environment"):
            if not nonempty(c.get(k)):
                errors.append(f"manifest check {i} invalid {k}")
    if m.get("profile") == "hna-live-qualification" and not {"runtime", "browser"} <= modes:
        errors.append("HNA live profile requires runtime AND browser checks")
    if m.get("profile") == "offline-qualification" and modes & {"runtime", "browser"}:
        errors.append("offline profile cannot declare live runtime/browser qualification")
    return errors

def validate(report, manifest_bytes=None, expected_digest=None):
    try:
        manifest = read_manifest(manifest_bytes, expected_digest)
    except (ValueError, UnicodeError, RecursionError) as exc:
        return [f"manifest: {exc}"]
    if not isinstance(report, dict):
        return ["report must be a JSON object"]
    errors = []
    if report.get("schema") != "hna.report/1.1":
        errors.append("invalid report schema")
    for k in ("manifest_id", "batch", "qualification", "profile", "candidate_sha", "reporter"):
        if report.get(k) != manifest[k]:
            errors.append(f"report {k} differs from pinned manifest")
    if report.get("manifest_sha256") != expected_digest:
        errors.append("report manifest_sha256 differs from approved digest")
    if {"live_required", "independent_required", "required_checks"} & report.keys():
        errors.append("report cannot declare acceptance flags or required checks")
    verdict = report.get("verdict")
    if not member(verdict, VERDICTS):
        errors.append("invalid verdict")
    expected = {c["id"]: c for c in manifest["required_checks"]}
    checks = report.get("checks")
    if not isinstance(checks, list):
        return errors + ["report checks must be a list"]
    seen = {}
    for i, c in enumerate(checks):
        if not isinstance(c, dict):
            errors.append(f"check {i} must be an object")
            continue
        cid = c.get("id")
        if not nonempty(cid) or cid in seen:
            errors.append(f"check {i} missing/duplicate id")
            continue
        seen[cid] = c
        e = expected.get(cid)
        if e is None:
            errors.append(f"unexpected check {cid}; manifest owns check set")
        else:
            for k in ("mode", "environment"):
                if c.get(k) != e[k]:
                    errors.append(f"check {cid} {k} differs from manifest")
        if "required" in c:
            errors.append(f"check {cid}: report cannot set required flag")
        if c.get("candidate_sha") != manifest["candidate_sha"]:
            errors.append(f"check {cid} candidate SHA mismatch")
        status, mode = c.get("status"), c.get("mode")
        if not member(status, STATUSES):
            errors.append(f"check {cid} invalid status")
        if not member(mode, MODES):
            errors.append(f"check {cid} invalid mode")
        if status in ("PASS", "FAIL"):
            if not nonempty(c.get("evidence")):
                errors.append(f"check {cid} requires evidence reference")
            if mode != "static":
                if not nonempty(c.get("command")):
                    errors.append(f"check {cid} requires command")
                code = c.get("exit_code")
                if type(code) is not int:
                    errors.append(f"check {cid} requires integer exit_code")
                elif status == "PASS" and code != 0:
                    errors.append(f"check {cid} PASS requires exit_code 0")
        elif status in ("BLOCKED", "NOT_RUN") and not nonempty(c.get("reason")):
            errors.append(f"check {cid} requires blocker/not-run reason")
    for cid in sorted(expected.keys() - seen.keys()):
        errors.append(f"missing required check {cid}; explicitly report BLOCKED/NOT_RUN when applicable")
    review = report.get("independent_review")
    if not isinstance(review, dict):
        errors.append("independent_review object required")
        review = {}
    if review.get("reviewer") != manifest["independent_reviewer"]:
        errors.append("independent reviewer differs from manifest")
    if review.get("candidate_sha") != manifest["candidate_sha"]:
        errors.append("independent review candidate SHA mismatch")
    rs = review.get("status")
    if not member(rs, STATUSES):
        errors.append("invalid independent review status")
    if rs in ("PASS", "FAIL"):
        if not nonempty(review.get("evidence")):
            errors.append("independent review evidence required")
        if review.get("method") not in ("static", "executed"):
            errors.append("invalid independent review method")
        if review.get("method") == "executed":
            if not nonempty(review.get("command")) or type(review.get("exit_code")) is not int:
                errors.append("executed independent review requires command and integer exit code")
            elif rs == "PASS" and review["exit_code"] != 0:
                errors.append("independent PASS requires exit_code 0")
    elif rs in ("BLOCKED", "NOT_RUN") and not nonempty(review.get("reason")):
        errors.append("independent review blocker/not-run reason required")
    findings = report.get("findings")
    if not isinstance(findings, list):
        errors.append("findings list required")
        findings = []
    for i, f in enumerate(findings):
        if not isinstance(f, dict) or f.get("severity") not in ("CRITICAL", "HIGH", "MEDIUM", "LOW") or f.get("status") not in ("OPEN", "RESOLVED") or not nonempty(f.get("summary")):
            errors.append(f"finding {i} invalid")
        elif f["status"] == "RESOLVED" and (f.get("candidate_sha") != manifest["candidate_sha"] or not nonempty(f.get("evidence"))):
            errors.append(f"resolved finding {i} requires evidence on exact SHA")
    actions = report.get("actions")
    if not isinstance(actions, dict):
        errors.append("actions object required")
        actions = {}
    for name in ACTIONS:
        if actions.get(name) not in ("NO", "YES", "UNKNOWN"):
            errors.append(f"actions.{name} must be NO, YES or UNKNOWN")
    if verdict == "PASS":
        if any(seen.get(cid, {}).get("status") != "PASS" for cid in expected):
            errors.append("PASS forbidden: required checks not all PASS")
        if rs != "PASS" or review.get("method") != "executed":
            errors.append("PASS requires independent executed review")
        if any(isinstance(f, dict) and f.get("severity") in ("HIGH", "CRITICAL") and f.get("status") != "RESOLVED" for f in findings):
            errors.append("PASS forbidden: unresolved high/critical findings")
        if any(actions.get(name) != "NO" for name in ACTIONS):
            errors.append("PASS forbidden: guarded actions must all be NO")
    return errors

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("report", type=Path)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--manifest-sha256", required=True, help="approved digest obtained independently of reporter")
    p.add_argument("--require-pass", action="store_true", help="exit 2 unless a non-example PASS claim is consistent; not approval")
    args = p.parse_args(argv)
    try:
        raw = args.manifest.read_bytes()
        manifest = read_manifest(raw, args.manifest_sha256)
        report = strict_json(args.report.read_bytes())
        errors = validate(report, raw, args.manifest_sha256)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        errors = [f"invalid input: {exc}"]
    if errors:
        print(json.dumps({"structure": "INVALID", "errors": errors}, indent=2))
        return 1
    gate = "DEMO_ONLY" if manifest["example_only"] else (
        "CONSISTENT_PASS_CLAIM" if report["verdict"] == "PASS" else "NOT_PASSED")
    print(json.dumps({"structure": "VALID", "declared_verdict": report["verdict"],
                      "profile": manifest["profile"], "candidate_sha": manifest["candidate_sha"],
                      "manifest_sha256": args.manifest_sha256, "gate": gate,
                      "notice": "Evidence not authenticated; independently verify. Not release authorization."}, indent=2))
    if args.require_pass and gate != "CONSISTENT_PASS_CLAIM":
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
