## Slow queries
High P95 latency may indicate a slow database query on a frequent request path.
Compare query duration and application traces for the same time interval.

## Queue saturation
High P95 latency can occur when queued work exceeds available worker capacity.
Inspect queue depth, worker utilization and request wait times.
