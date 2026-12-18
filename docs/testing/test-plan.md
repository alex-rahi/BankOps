# Test plan

Automated:

| Suite | Command | What it covers |
| --- | --- | --- |
| API | `make test` | Login, MFA, balances, transfers, idempotency, insufficient funds, cross-customer access, revoked and idle sessions, deposits, roles, rate limit, incident switch, DORA math |
| Mobile rules | `cd mobile && npm test` | Amount parsing and transfer or deposit validation |

Cases that the API tests execute:

- Successful transfer conserves the sum of balances.
- Repeating the idempotency key does not move the money again.
- A transfer larger than the balance returns `INSUFFICIENT_FUNDS` and does not change the balance.
- Another customer receives 404 for an account they do not own.
- Logout makes the access token return `TOKEN_REVOKED`.
- An idle session cannot refresh.
- Deposits above $10,000 stay in `pending_review` and do not credit the balance.
- With the maintenance switch on, transfers return `TRANSFERS_UNAVAILABLE`.

Not automated here:

- XCTest and Gradle instrumentation. The jobs exist and are manual because they need Xcode or an Android SDK.
- Load tests. A short script can be added against a running gateway. No load number is claimed.
- OWASP ZAP. Needs a staging URL.

Defects are tracked with `.gitlab/issue_templates/Defect.md`. Record the correlation id from the error body.

Sample data is the seeded ledger in `services/common/securebank_common/seeddata.py`. Tests compute the expected balance from that ledger instead of hard-coding a dollar figure that can drift.
