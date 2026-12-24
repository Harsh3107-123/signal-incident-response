## Load imbalance
A change in request volume may indicate a routing change or uneven load across instances.
Compare per-instance request counts and gateway routing events.

## Retry amplification
A spike in request volume alongside high latency or 5xx errors can be caused by overlapping client retries.
Compare unique request counts with retry attempts during the same interval.
