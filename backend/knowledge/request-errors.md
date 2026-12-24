## Deployment regression
A spike in HTTP 5xx errors can follow a release that fails on a common request path.
Compare errors by application version and inspect the deployment timeline.

## Unavailable dependency
A sudden increase in HTTP 5xx errors may indicate a dependency rejecting connections.
Check dependency health and connection refusal counts before attributing the incident to that service.
