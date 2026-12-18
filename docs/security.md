# Security

Controls in the running services:

- bcrypt password hashes and hashed MFA codes.
- Short-lived access tokens, rotating refresh tokens, a denylist, and an idle timeout.
- Role checks. Customers cannot read another customer's accounts. The response is 404 so the id is not confirmed.
- Service-to-service calls use a separate token. The gateway blocks `/internal/*`.
- Rate limits on login and transfers.
- Idempotency keys on transfers and deposits.
- Ledger updates lock the account row on PostgreSQL. SQLite tests skip `FOR UPDATE` because SQLite does not support it.
- Structured logs redact passwords, tokens, and MFA codes.
- Staging and production refuse to start when `DEMO_MODE` is true or the JWT secret is a known local placeholder.

Pipeline checks:

- Built-in secret scan in `scripts/security_scan.py`.
- Gitleaks, Trivy filesystem scan, SBOM, and pip-audit jobs in `.gitlab/ci/backend.yml`.
- Trivy config scan in the infrastructure pipeline.
- SonarQube is not wired to a server. Add a scanner job only when `SONAR_TOKEN` exists. Do not commit the token.
- OWASP ZAP baseline belongs on a scheduled pipeline against a staging URL you control. It is not pointed at a third party.

Exception workflow:

1. Open an issue with the finding id, severity, and why it cannot be fixed in the current release.
2. A reviewer other than the author accepts or rejects it.
3. The acceptance has an expiry date. The sample row in the dashboard expires as a demonstration, and it is labeled simulation.
4. The decision is an audit event, not a comment that can disappear.

The local scanner report is separate from the sample queue on the dashboard. Do not treat sample rows as scan results.

Defense in depth is the gateway plus the service check, the database constraint plus the idempotency key, and the manual production job plus the feature flag. One of those failing should not be the only thing stopping a bad release.
