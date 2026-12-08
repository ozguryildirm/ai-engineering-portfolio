# Publisher diagnostics

## Slow publisher confirms

If the producer waits too long for a broker confirmation, compare publisher confirm latency with broker ingress latency at the same timestamp. Inspect outstanding confirms and the producer connection. Consumer acknowledgements measure a different part of the delivery path.

## Unroutable messages

A returned publish with no matching route means the exchange accepted the message but found no destination. Compare the routing key, exchange name and queue bindings with the intended subscription. Capture the return reason before changing a binding.
