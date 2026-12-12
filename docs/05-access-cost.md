# StageSignal access and recording policy
This reference describes the fictional platform's internal approval rules, archival storage, and cost controls.

## Staging access token lifespan
StageSignal staging access tokens expire after sixty minutes. The deployment service gets a new short-lived credential through the workload identity broker. Tokens must not be copied into a ticket, a status message, or a terminal recording shared outside the team.

## Production access review
Production access is granted through a scoped role specific to the service. Temporary review access expires automatically and cannot be inherited by another account. The access request must name the affected event and the incident or planned change ticket. Review the access log after recovery to remove permissions that were granted manually.

## Rehearsal artifact retention and deletion
Staging rehearsal media is retained for seven days after the event team's final rehearsal. The lifecycle policy deletes expired rehearsal files and leaves health metrics available for operational review. Incident evidence may be retained longer only when an authorized reviewer marks the evidence as subject to a hold.

## Preview bitrate and budget controls
StageSignal staging previews cap the video bitrate at two megabits per second. Lower bitrate reduces transfer consumption during rehearsals. The event owner can authorize a higher production bitrate for the published feed using the venue connection assessment and the distribution budget.

## Release ticket evidence
Attach the approved image digest, the pre-event checklist, the observed availability window, and the rollback verification to the release ticket. When linking to a report, include the recording date in the attachment metadata rather than pasting the entire transcript. Close the ticket only after the backup encoder has returned to a ready state.
