# Disaster recovery

Targets used for the design, not a tested AWS failover:

| Item | Target |
| --- | --- |
| RPO | 15 minutes, based on RDS point-in-time recovery once backups exist |
| RTO | 4 hours to rebuild from Terraform and redeploy the last good image |

Those numbers are planning targets. They were not measured against AWS because no AWS environment was created.

Backup design when infrastructure is enabled:

- RDS backup retention is 14 days in production and 3 days otherwise.
- The audit bucket is versioned and encrypted.
- Terraform can rebuild the network and cluster. It cannot invent the data. Restore the database, then deploy the application image, then run the health checks.

Application redeploy is the Helm release or the Compose stack. `make cleanup` deletes local Docker volumes, which deletes local data on purpose.

## Exercise that was run

On 2026-12-18 the local process stack was already running. `scripts/dr_exercise.py` did the following and printed these results:

- Jordan Hale signed in with the simulated MFA code.
- Checking balance before the exercise: 1,569,770 cents.
- Opening an incident made the next transfer return `TRANSFERS_UNAVAILABLE`.
- Rollback cleared the switch.
- A 100-cent transfer then completed.
- Checking balance after the transfer: 1,569,670 cents.

That exercises the application switch and the ledger. It does not restore a database snapshot or rebuild a region. A real recovery test would add a snapshot restore in a non-production account and record the clock time.
