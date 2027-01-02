---
name: security-review
description: "Review HNA credential hygiene, SSH host trust, least privilege, access control, network scope, public-repository safety and rollback boundaries."
---
# Security Review
Follow shared project rules and assigned role; this skill grants no additional authority.

1. Use allowlisted targets and approved management interfaces only; deny unknown, production and indirect/redirected targets. Verify actual host key against console/authorized inventory, bind expected device and address to session, reject mismatch/missing trust, no global host-key bypass. Legacy SSH only narrowly scoped lab exception with explicit documentation; never globally weaken client.
2. Use secure environment/secret manager, not code/URL/logs/chat/public git. Redact fixtures and logs including tokens, passwords, private keys, customer/production identifiers. If leak suspected, stop publication, inform owner and recommend scoped rotation/revocation; do not indiscriminately delete history.
3. Check authentication on API and UI, authorization per operation and object, read vs write separation, input validation, injection (CLI, shell, SQL), path traversal, SSRF and resource bounds. Do not let untrusted values become executable commands. Use parameterized SQL and safe structured subprocess invocation where needed.
4. Inspect compose exposure, egress, credentials, TLS, service identity, DB/audit permissions and retention. Least privilege and explicit audit for actions; no unauthenticated mutation route. No installing unapproved tools, production discovery, router config or firewall changes during review.
5. Test negative controls offline or in explicitly approved lab. Report severity, scope, evidence (sanitized), remediation and acceptance; independently verify exact candidate. Do not equate lint scan with security certification.
