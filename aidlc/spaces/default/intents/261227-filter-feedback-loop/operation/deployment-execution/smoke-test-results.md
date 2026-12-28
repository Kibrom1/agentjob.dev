# Smoke Test Results

`scripts/smoke-test.sh` against https://www.agenticroles.dev. It is read-only.

| When (2026-12-28 UTC) | State | Passed | Failed | Skipped |
|---|---|---|---|---|
| About 02:25 | Migrated database, old app | 16 | 0 | 1 |
| 02:28 | Migrated database, new app | 16 | 0 | 1 |
| After the import | New app, 253 jobs | 16 | 0 | 1 |

The checks cover the health endpoint, home page, share card, four static pages, recent jobs, sitemap (212 jobs, then 253), robots.txt, admin login, three protected endpoints, a missing job page and security headers.

The skipped check is the signed-in ops report, which needs `CRON_SECRET`.

## Not tested on the live site

- Rejecting a job with a reason. It passed in the browser scenario, locally and on GitHub.
- The relevance check on GitHub, which waits for its secret.
