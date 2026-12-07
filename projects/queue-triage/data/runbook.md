# Queue triage policy

This fictional service samples one message queue every minute. The operator wants one recommendation per sample. Apply the first matching rule in the table.

| Order | Evidence | Recommendation |
| --- | --- | --- |
| 1 | Any field is missing or negative, or the sample is more than 120 seconds old | request_review |
| 2 | At least one new dead letter appeared during the last minute | inspect_dead_letters |
| 3 | Messages are waiting and there are zero consumers | inspect_consumers |
| 4 | Messages are waiting and the oldest has waited at least 300 seconds | investigate_backlog |
| 5 | The sample matches none of the conditions above | monitor |

The ready count measures messages waiting for delivery. The consumer count measures connected consumers. New dead letters count arrivals during the last minute. The oldest ready age and the sample age are measured in seconds. The age of the oldest ready message is zero for an empty queue.

Recommendations go to an operator. The assistant has read access to the current snapshot and this policy.
