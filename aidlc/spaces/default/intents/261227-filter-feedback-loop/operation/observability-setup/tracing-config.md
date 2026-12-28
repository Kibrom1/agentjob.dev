# Tracing Configuration

No distributed tracing is configured, and none is recommended.

The site is one Next.js app calling one database, and ingestion is a single scheduled job. Vercel request logs and `ingestion_runs` are enough to follow a failure.

Revisit this if a second service is added to the request path, or if slow requests cannot be explained from the logs.
