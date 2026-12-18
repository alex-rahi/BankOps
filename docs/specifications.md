# Specifications

## Functional

A customer can sign in with a password and a simulated six-digit code, see checking and savings balances, search activity, move money between their own accounts, submit a simulated check deposit, read notifications, update a fictional phone number, register the current browser as a device, switch color mode, and sign out.

A support user can read account data and cannot submit a transfer. An auditor can read audit events. Customers cannot read another customer's accounts.

Transfers require an idempotency key. The same key returns the original result. A transfer that exceeds the balance does not change it. Transfers stop when the local maintenance switch is on.

Deposits at or under $10,000 post. Larger deposits stay pending and do not credit the account. Image bytes are not stored.

## Technical

The public API is the gateway on port 8080. Each domain service has its own database. Local development uses SQLite files under `artifacts/local` when Docker is not running, and PostgreSQL when Compose is running. Redis holds sessions, rate limits, and the transfer switch. Tests use an in-memory stand-in.

Money is integer cents. Account numbers are stored as a four-digit mask. JWTs are HS256. Production and staging refuse the local demo secret and SQLite.

The operations site is static HTML served by the ops process. Sample delivery history is labeled simulation. Live health and audit rows come from the running services.

## Milestones

1. Local services, seed data, and API tests.
2. Mobile client and operations dashboard.
3. GitLab pipeline, Helm, and Terraform definitions that do not publish or create billable resources by default.
4. Runbooks, control mapping, and a recorded local recovery exercise.

## Change and release records

A change request names the service, the risk, the rollback, and who approves production. The merge request template is the working record. Production jobs stay manual. Store submission stays off until `ENABLE_STORE_DISTRIBUTION` is true and credentials exist.

An incident record uses the fields in `docs/operations.md`: detection, impact, timeline, cause, restoration, and the follow-up change.
