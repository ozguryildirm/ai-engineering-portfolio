# Delivery behaviour

## Repeated deliveries

If the same message identifier is delivered again with the redelivery flag, inspect the consumer disconnect and its last recorded acknowledgement. Use the idempotency record to determine whether the first delivery already performed its side effect.

## Acknowledgement timeouts

When the broker closes a channel for an acknowledgement timeout, compare handler duration with the configured deadline. Inspect slow external calls within the handler and the time between delivery and acknowledgement. Record the channel close reason.
