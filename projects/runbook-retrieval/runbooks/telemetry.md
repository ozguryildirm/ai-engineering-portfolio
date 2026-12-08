# Monitoring data quality

## Stale samples

Treat a queue snapshot older than 120 seconds as stale. Check the collector heartbeat and obtain a fresh sample before recommending an operational action. Hand the incident to an operator when fresh measurements remain unavailable.

## Missing fields

A null consumer count or a missing measurement means that value is unknown. Request a complete snapshot from the metrics collector and send the decision for human review. Keep missing values distinct from measured zeroes.
