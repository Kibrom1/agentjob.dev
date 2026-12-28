# Dashboards

No custom dashboard is needed at this size. These existing views cover the site.

| Question | Where to look |
|---|---|
| Is the site up? | The uptime monitor, once set up |
| Are requests failing or slow? | Vercel project `agentjob-dev`, logs and observability |
| Is the database healthy? | Supabase project `supabase-bisque-leaf`, reports |
| Did ingestion run? | GitHub Actions, **Ingest jobs**, and its `ingest-summary` artifact |
| Is the job data healthy? | `/api/ops/report` |
| Is the filter getting worse? | The **Relevance eval** check on pull requests, once its secret exists |

## Signals for what this release added

| Part | Health signal | Error signal |
|---|---|---|
| Reject with a reason | Rejections recorded with a reason | `[admin] update failed` in Vercel logs |
| Filter rules | Jobs marked relevant on each ingestion run | Failed sources; share of jobs later rejected as `not_relevant` |
| Relevance check | A score on each pull request that triggers it | Runs that fail before scoring |
| Eval commands, run by hand | `eval collect` ends with a score | Non-zero exit |

Queries for these are in `log-queries.md`.
