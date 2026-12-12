# StageSignal deployment runbook
This runbook governs the fictional deployment process for event-streaming services and their staging fixtures.

## Canary deployment traffic percentage
StageSignal starts each staging canary deployment at five percent traffic. It runs the canary for ten minutes before increasing the percentage. The release operator records the revision, traffic fraction, and event timestamp in the change ticket. Continue only if ingest failures and end-to-end delay meet the deployment acceptance criteria.

## Rollback trigger and procedure
Roll back an encoder deployment if its dropped-frame rate remains above two percent for five minutes. Restore the last approved image digest, set canary traffic to zero, and confirm that both ingest and publish probes recover. Record the rollback in the release log before closing the change ticket.

## Exact rollout flags
The StageSignal deployment CLI uses the --canary-percent flag to control the initial allocation. The --revision flag points to a signed image digest. The --simulate flag checks the deployment configuration without applying it. The CLI emits the selected environment and digest before deployment.

## Emergency release authorization
For an emergency production release, the duty release manager approves the change and the incident commander records why it could not wait. Normal working hours and ordinary staging rehearsals use the standard release review. If both roles are unavailable, keep the existing release active and escalate through the incident channel.

## Pre-event rehearsal
Start the pre-event rehearsal at least forty-five minutes before the doors open. Test one primary encoder and one backup encoder with a recorded sample. Confirm audio mapping, stream restart, and the event-specific destination. Store the observed startup latency in the event checklist so a later incident can be compared with a normal run.
