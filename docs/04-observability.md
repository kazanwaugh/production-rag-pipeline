# StageSignal monitoring and operational evidence
These metrics help an operator determine where a fictional StageSignal failure occurred.

## Encoder monitoring dashboards
The first dashboard panels to check are ingest reconnects, dropped frames, publish acknowledgments, and the end-to-end delay histogram. Use the same event ID across ingest, encoding, and delivery views. Compare totals against the canary or rehearsal baseline before assuming all workers are affected.

## Alert thresholds and routing
StageSignal pages the on-call release manager when the event delivery delay exceeds twelve seconds for three consecutive checks. A single delayed rehearsal emits a warning without paging. The alert payload records the event identifier and stage so that someone can investigate without replaying user traffic.

## Log metadata and retention
StageSignal operational logs retain service and request identifiers, timestamps, deployment digests, and summarized delivery metrics for fourteen days. Credentials, stream keys, and full media payloads are excluded. Sensitive fields are stripped before the logging exporter puts a record in durable storage.

## Incident timeline notes
Record the first failed observation, any scope changes, and deployment or rollback timestamps in the same time zone. Distinguish facts from hypotheses. If a third-party provider announces a service outage, link to the public status notice and verify that the timing and service region line up with StageSignal symptoms.

## Delayed publish troubleshooting
If ingest is healthy but publish latency rises, compare segment encoding time with the time waiting for the publish acknowledgment. A long encoding time suggests a worker capacity problem. A long acknowledgment wait suggests checking the delivery gateway, queue depth, and the destination health reports.
