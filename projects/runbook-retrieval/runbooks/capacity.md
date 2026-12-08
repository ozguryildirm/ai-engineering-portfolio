# Broker capacity

## Memory alarms

A memory watermark alarm can block publishing. Compare the broker's resident memory with the configured high watermark, identify the largest queue and check for unacknowledged deliveries. Follow the memory trend until the alarm clears.

## Disk alarms

When disk free space falls below the broker's configured limit, inspect the data volume and its free-space trend. Identify which queues account for storage growth and contact the storage owner before changing retention settings.
