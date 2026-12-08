# Dead-letter handling

## New dead letters

When the dead-letter queue receives a new entry, inspect its recorded rejection reason, routing metadata and original message identifier. Group failures by reason to distinguish an expired message from repeated handler rejection. Record the identifier in the incident timeline.

## Replay approval

The incident owner approves a replay after the handler fix has been verified and the consumer's idempotency check has passed. Start with one previously rejected message, verify its acknowledgement, and observe the dead-letter counter before releasing a larger batch.
