# Interview notes

These are points the project can support. They are not claims about a production bank.

- The gateway is the only public API. Each service still checks the token and the role, so a missed gateway rule is not the only control.
- Transfers use an idempotency key and a per-user lock. Replaying the key does not move the money twice. The test covers that.
- Customers get 404 for an account they do not own, rather than a message that confirms the account exists.
- Production deploy, Terraform apply, and store upload are separate manual gates, and the flags default to off. That is the separation of duties you can show without a paid GitLab approval feature.
- DORA numbers on the dashboard use a labeled simulation history. Local rollbacks are excluded so a laptop exercise does not look like a production failure.
- The recovery exercise that was actually run paused transfers, proved the gateway returned `TRANSFERS_UNAVAILABLE`, restored the switch, and then posted a 100-cent transfer. It did not restore an AWS snapshot.
- Docker Compose is defined. This machine's Docker daemon was not running, so the verified path is the local process stack plus pytest.
