# Worker maintenance

## Draining a worker

For a planned worker shutdown, stop accepting new deliveries, wait for in-flight handlers to finish and confirm the outstanding acknowledgement count reaches zero. Record the final delivery identifier before stopping the worker process.

## Resuming delivery

After scheduled maintenance, start one worker and observe a successful test delivery and acknowledgement. Confirm the consumer count and the oldest-message age before returning the remaining replicas to service.
