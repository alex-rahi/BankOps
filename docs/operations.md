# Operations

The dashboard at port 8090 has two kinds of data:

- Live service health and live audit events from the process that is running.
- Simulated pipeline, release, approval, and security-queue rows. Each of those is marked `simulation`.

DORA figures use production rows in that history. Local rollbacks are excluded so a laptop exercise does not change the production window. The definitions are in `services/ops/ops_service/dora.py`.

Mutations require `X-Ops-Token`. The local default is `local-ops-demo-token`. The page injects it only when the environment is local or test.

## Incident record

When something breaks, write:

- start time and detection source
- customer impact, including "none, synthetic data" when that is true
- timeline
- cause
- what restored service
- what will change so it is less likely

## Runbooks

Failed pipeline: open the failed job log, rerun only if the log shows a runner or network timeout, otherwise fix the change. Do not rerun a production deploy to "see if it passes."

Runner offline: in GitLab, confirm the runner is paused or the tag does not match. Restart the runner service with its service account. Do not register a second runner with an admin token to get the job moving.

Signing failure: the protected variable is missing on an unprotected branch, or the certificate expired. Replace the variable. Do not commit the file.

iOS build failure: confirm the Mac runner's Xcode path and that `expo prebuild` generated the workspace. The native project is not in git.

Android build failure: confirm the SDK and that Gradle is running the generated project under `mobile/android` after prebuild.

CrashLoopBackOff: `kubectl describe pod` and the previous container log. Check the ready probe and whether the database secret is present. Roll back the deployment if the previous replica set was healthy.

Database connectivity: from the app pod, confirm DNS and the security group. Do not open Postgres to `0.0.0.0/0` to test it.

Latency: compare the gateway p95 panel in Grafana with the downstream service that is slow. Check pool exhaustion before adding replicas.

Vulnerability: if the scanner threshold fails the pipeline, fix or open a time-boxed exception. Do not lower the threshold in the same merge request that introduces the finding.

Failed deploy: stop the rollout. Use the rollback job or `make rollback` for the local transfer switch. Confirm health before sending traffic back.

Rollback: production rollback is a manual job that must select the previous image. The local command only clears the transfer maintenance switch and records a local release.
