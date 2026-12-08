# Consumer health

## No connected consumers

When messages are ready for delivery and the connected consumer count is zero, check the worker replicas and their broker connections. Compare desired replicas with running processes, then inspect the last connection error. Escalate to the worker owner if replicas are available but the queue still has no subscribers.

## Connected workers without progress

If workers remain connected but acknowledgements stay flat across two fresh samples, inspect the oldest running handler and its downstream dependencies. Compare handler duration with database latency before adding more workers. Record the first timestamp at which deliveries stopped advancing.
