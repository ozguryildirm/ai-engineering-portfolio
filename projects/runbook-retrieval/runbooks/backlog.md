# Queue backlog

## Old ready messages

Investigate when the oldest ready message has waited at least 300 seconds. Compare the incoming publish rate with the acknowledgement rate over the same interval. A rising oldest-message age with arrivals outpacing completions indicates a sustained backlog.

## Short traffic bursts

A large ready count immediately after a traffic spike can be normal. When consumers are connected, acknowledgements are increasing, and the oldest waiting message is young, monitor the next two samples before escalating. Record whether the queue drains as the burst subsides.
