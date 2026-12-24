## Upstream timeouts
High P95 latency and rising HTTP 5xx errors can occur when a slow upstream service exceeds the request timeout.
Compare dependency timings with the error window and check upstream timeout counters.

## Database contention
High P95 latency and rising HTTP 5xx errors can result from requests waiting for database connections.
Check connection wait times, active sessions and slow queries during the flagged minutes.
