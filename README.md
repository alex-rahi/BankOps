# SecureBank Mobile DevSecOps

Synthetic mobile banking platform for demonstrating GitLab delivery, service operations, and controlled releases. Customers, balances, and transfers are invented. This is not a licensed bank, and it is not a compliance certification.

## What runs here

| Area | State |
| --- | --- |
| Auth, accounts, transactions, transfers, notifications, audit, gateway | Tested in-process with pytest. Also runnable as local processes. |
| Operations dashboard and DORA math | Tested. Dashboard is served at port 8090 when the stack is up. |
| Mobile app | Expo web was exercised in a browser: login, simulated MFA, balances, search, a $1 transfer, a $40 deposit, alerts, theme, phone validation, and sign-out. Store upload is disabled. |
| Docker Compose, Helm, Terraform | Defined. Docker was not running in the development session, so Compose was not executed here. Terraform `create_infrastructure` defaults to false. |
| GitLab CI | Defined as parent, backend, mobile, and infrastructure pipelines. Not executed against a GitLab instance in this workspace. |
| SonarQube, OWASP ZAP, Trivy, Gitleaks | Job and config definitions exist. The local `make security-scan` run used the built-in secret check. Those external tools were not installed. |

## Local start

```bash
make setup
make test
make dev
make security-scan
```

`make dev` uses Docker Compose when Docker is running. Otherwise it starts one process per service with SQLite and a shared in-memory session store.

| Surface | URL |
| --- | --- |
| Mobile API | http://127.0.0.1:8080/docs |
| Operations dashboard | http://127.0.0.1:8090 |
| Prometheus (Compose only) | http://127.0.0.1:9090 |
| Grafana (Compose only) | http://127.0.0.1:3000 |

Mobile web:

```bash
cd mobile
npm start
```

The app reads `EXPO_PUBLIC_API_URL` and defaults to `http://127.0.0.1:8080`.

### Synthetic sign-in

| Person | Email | Password | Simulated MFA |
| --- | --- | --- | --- |
| Jordan Hale | jordan.hale@example.test | SecureBank#Demo1 | 482913 |
| Priya Nair | priya.nair@example.test | SecureBank#Demo1 | 193847 |
| Sam Okonkwo, support | sam.okonkwo@example.test | SecureBank#Ops1 | 550192 |
| Avery Chen, auditor | avery.chen@example.test | SecureBank#Audit1 | 771264 |

Emails use the reserved `.test` domain. Phones use the `+1-555-` exchange. Account numbers are stored only as a four-digit mask.

Other commands: `make build`, `make deploy-local`, `make simulate-incident`, `make rollback`, `make cleanup`.

`make deploy-local` records a local release. It does not deploy to AWS or an app store. `make simulate-incident` pauses transfers. `make rollback` clears that pause.

## Architecture

```mermaid
flowchart LR
  phone[Mobile app] --> gateway[API gateway]
  opsui[Operations dashboard] --> ops[Ops API]
  gateway --> auth[Auth]
  gateway --> accounts[Accounts]
  gateway --> tx[Transactions]
  gateway --> transfers[Transfers]
  gateway --> notes[Notifications]
  gateway --> audit[Audit]
  transfers --> accounts
  transfers --> tx
  transfers --> notes
  transfers --> audit
  auth --> redis[(Redis)]
  accounts --> pg[(PostgreSQL or SQLite)]
  ops --> audit
```

The gateway is the only public banking API. Internal ledger and audit routes require a service token and are not exposed by the gateway.

```mermaid
flowchart TD
  validate[Validate] --> install[Install]
  install --> lint[Lint]
  lint --> unit[Unit test]
  unit --> security[Security scan]
  security --> build[Build]
  build --> integration[Integration test]
  integration --> package[Package]
  package --> dev[Deploy development]
  dev --> staging[Deploy staging]
  staging --> uat[UAT]
  uat --> approval[Production approval]
  approval --> prod[Deploy production]
  prod --> verify[Verify]
  prod --> rollback[Rollback]
```

Production jobs are manual. `ENABLE_PRODUCTION_DEPLOY` and `ENABLE_STORE_DISTRIBUTION` default to false, and those jobs exit rather than publish.

## Banking behavior that is implemented

- Password check, simulated six-digit MFA, device registration, refresh rotation, logout revocation, and idle timeout.
- Customers see only their own accounts and transactions. Staff can read another customer's accounts. Support cannot transfer. Auditors can read the audit log.
- Internal transfers move cents between a customer's own accounts, lock the user, and replay the same idempotency key without moving money twice.
- Insufficient funds leaves the balance unchanged. A paused transfer switch returns `TRANSFERS_UNAVAILABLE`.
- Check deposit posts amounts up to $10,000 and holds larger amounts for review. Image bytes are hashed and not stored. The demo accepts the tokens `simulated-front` and `simulated-back`.

## What was executed in this workspace

- `pytest`: 12 tests passed, covering login, MFA, transfers, idempotency, insufficient funds, cross-customer access, session revocation, idle timeout, deposits, roles, rate limiting, and the operations incident switch.
- Mobile `npm test`: 3 validation tests passed.
- `make security-scan`: built-in secret scan passed. Bandit, Gitleaks, and Trivy were skipped because they are not installed.
- Local recovery exercise on 2026-12-18: Jordan's checking balance started at 1,569,770 cents. A transfer during the incident returned `TRANSFERS_UNAVAILABLE`. After rollback, a 100-cent transfer completed and the balance was 1,569,670 cents.
- Browser walkthrough of the Expo web app and the operations dashboard, including a later $1.00 transfer, a $40.00 deposit, and a local approval that is stored only on this machine.

Docker Compose, GitLab, AWS, TestFlight, and Google Play were not executed here.

## More detail

- [GitLab workflow and paid-tier notes](docs/gitlab-workflow.md)
- [Runners](docs/runners.md)
- [Mobile delivery](docs/mobile-delivery.md)
- [Infrastructure](docs/infrastructure.md)
- [Security and exceptions](docs/security.md)
- [Control mapping](docs/compliance/control-mapping.md)
- [Testing](docs/testing/test-plan.md)
- [Operations, incidents, and runbooks](docs/operations.md)
- [Disaster recovery](docs/disaster-recovery.md)
- [Cost notes](docs/cost-estimates.md)
- [Specifications and release records](docs/specifications.md)
- [Interview notes](docs/interview-notes.md)
